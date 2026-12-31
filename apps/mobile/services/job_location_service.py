"""
Service pour l'ajout d'un emplacement à un job depuis l'application mobile.
"""
import logging
from typing import Any, Dict, List, Optional, Tuple

from django.db import transaction

from apps.inventory.models import Assigment, Job
from apps.masterdata.models import Location
from apps.mobile.exceptions import (
    AssignmentNotFoundException,
    JobLocationNotAllowedException,
    JobNotFoundException,
    LocationAlreadyAssignedException,
    UserNotAssignedException,
)
from apps.mobile.repositories.job_location_repository import JobLocationRepository

logger = logging.getLogger(__name__)

# Mêmes statuts que la synchronisation mobile : assignments visibles sur le PDA
ACTIVE_STATUSES = ('TRANSFERT', 'ENTAME')
# Comptages initiaux : un emplacement ajouté doit être compté par les deux équipes
BASE_COUNTING_ORDERS = (1, 2)


class JobLocationService:
    """Ajout d'emplacements à un job pendant le comptage."""

    def __init__(self, repository: Optional[JobLocationRepository] = None):
        self.repository = repository or JobLocationRepository()

    @transaction.atomic
    def add_location(
        self, job_id: int, assignment_id: int, location_reference: str, user_id: int
    ) -> Dict[str, Any]:
        """
        Ajoute un emplacement au job : créé s'il est inconnu dans l'entrepôt, réutilisé
        s'il existe sans être affecté à un autre job du même inventaire.

        L'appel est idempotent : si l'emplacement est déjà dans le comptage de
        l'assignment, l'affectation existante est retournée (added=False).

        Returns:
            dict: job, job_detail, location_created, added

        Raises:
            JobNotFoundException, AssignmentNotFoundException, UserNotAssignedException
            JobLocationNotAllowedException: Inventaire ou assignment non actif, job sans emplacement
            LocationAlreadyAssignedException: Emplacement affecté à un autre job
        """
        job = self.repository.get_job(job_id)
        if job is None:
            raise JobNotFoundException(f"Job avec l'ID {job_id} non trouvé")

        # Sans ce verrou, deux PDA pourraient créer ou affecter le même emplacement
        self.repository.lock_warehouse(job.warehouse_id)
        assignments = self.repository.lock_assignments(job.id)
        assignment = self._get_active_assignment(job, assignments, assignment_id, user_id)

        location, location_created = self._get_or_create_location(job, location_reference)
        job_detail, added = self._attach_to_countings(job, location, assignment, assignments)

        logger.info(
            "Emplacement %s ajouté au job %s (créé=%s, ajouté=%s, utilisateur=%s)",
            location.id, job.id, location_created, added, user_id,
        )
        return {
            'job': job,
            'job_detail': job_detail,
            'location_created': location_created,
            'added': added,
        }

    def _get_active_assignment(
        self, job: Job, assignments: List[Assigment], assignment_id: int, user_id: int
    ) -> Assigment:
        assignment = next((a for a in assignments if a.id == assignment_id), None)
        if assignment is None:
            raise AssignmentNotFoundException(
                f"Assignment avec l'ID {assignment_id} non trouvé pour le job {job.reference}"
            )
        if assignment.session_id != user_id:
            raise UserNotAssignedException(
                f"Vous n'êtes pas affecté à l'assignment {assignment.reference}"
            )
        if job.inventory.status != 'EN REALISATION':
            raise JobLocationNotAllowedException(
                f"L'inventaire {job.inventory.label} n'est pas en réalisation"
            )
        if assignment.status not in ACTIVE_STATUSES:
            raise JobLocationNotAllowedException(
                f"Le comptage du job {job.reference} n'est pas en cours (statut : {assignment.status})"
            )
        return assignment

    def _get_or_create_location(self, job: Job, location_reference: str) -> Tuple[Location, bool]:
        candidates = self.repository.find_locations(job.warehouse_id, location_reference)

        if candidates:
            details = list(self.repository.get_job_details(job.inventory_id, candidates))
            own_detail = next((d for d in details if d.job_id == job.id), None)
            if own_detail:
                return own_detail.location, False
            if details:
                other_job = details[0].job
                raise LocationAlreadyAssignedException(
                    f"L'emplacement {location_reference} est déjà affecté au job {other_job.reference}",
                    job_reference=other_job.reference,
                )
            location = candidates[0]
            if not location.is_active:
                # Un emplacement inactif est exclu des contrôles et des stocks de l'inventaire
                self.repository.activate_location(location)
            return location, False

        template = self.repository.get_last_job_location(job.id)
        if template is None:
            raise JobLocationNotAllowedException(
                f"Le job {job.reference} n'a aucun emplacement : impossible de déterminer "
                f"la sous-zone du nouvel emplacement"
            )
        location = self.repository.create_location(
            location_reference,
            template,
            description=f"Créé depuis le mobile ({job.inventory.reference}, {job.reference})",
        )
        return location, True

    def _attach_to_countings(
        self, job: Job, location: Location, assignment: Assigment, assignments: List[Assigment]
    ) -> Tuple[Any, bool]:
        """
        Crée le JobDetail du comptage en cours, et celui de l'autre comptage initial
        s'il n'est pas terminé (sinon son assignment ne pourrait plus le compter).
        """
        existing = {
            detail.counting_id: detail
            for detail in self.repository.get_job_details(job.inventory_id, [location])
            if detail.job_id == job.id
        }
        if assignment.counting_id in existing:
            return existing[assignment.counting_id], False

        countings = {assignment.counting_id: assignment.counting}
        for other in assignments:
            if other.counting.order in BASE_COUNTING_ORDERS and other.status != 'TERMINE':
                countings[other.counting_id] = other.counting

        for counting_id, counting in countings.items():
            if counting_id not in existing:
                existing[counting_id] = self.repository.create_job_detail(job, location, counting)
        return existing[assignment.counting_id], True

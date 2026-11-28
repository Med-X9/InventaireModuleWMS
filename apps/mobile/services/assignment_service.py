from typing import Optional, List, Dict
from django.conf import settings
from django.utils import timezone
from django.db import transaction
from apps.inventory.models import Assigment, Job, JobDetail, Personne, EcartComptage
from apps.users.models import UserApp
import logging
from apps.mobile.services.counting_sync_service import CountingSyncService
from apps.mobile.exceptions import (
    AssignmentNotFoundException,
    UserNotAssignedException,
    InvalidStatusTransitionException,
    JobNotFoundException,
    AssignmentAlreadyStartedException,
    PersonValidationException,
    AssignmentNotEntameException,
    AssignmentNotBloqueException,
    MaxEntameAssignmentsException
    
)

logger = logging.getLogger(__name__)



def get_max_entame_assignments(inventory=None) -> int:
    """Limite paramétrable par inventaire (Inventory.max_entame_assignments),
    sinon valeur par défaut (settings / .env: MOBILE_MAX_ENTAME_ASSIGNMENTS_PER_INVENTORY)."""
    value = getattr(inventory, 'max_entame_assignments', None)
    if value is not None:
        return value
    return settings.MOBILE_MAX_ENTAME_ASSIGNMENTS_PER_INVENTORY


class AssignmentService:
    """
    Service pour la gestion des assignments et jobs
    """
    
    def __init__(self):
        self.allowed_status_transitions = {
            'EN ATTENTE': ['AFFECTE', 'PRET'],
            'AFFECTE': ['PRET', 'ENTAME'],
            'PRET': ['ENTAME', 'TRANSFERT'],
            'TRANSFERT': ['ENTAME', 'TERMINE'],
            'ENTAME': ['TERMINE'],
            'TERMINE': []
        }
    
    def verify_user_assignment(self, assignment_id: int, user_id: int) -> Assigment:
        """
        Vérifie que l'utilisateur est bien affecté à l'assignment
        
        Args:
            assignment_id: ID de l'assignment
            user_id: ID de l'utilisateur
            
        Returns:
            L'assignment si l'utilisateur est autorisé
            
        Raises:
            AssignmentNotFoundException: Si l'assignment n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté
        """
        try:
            assignment = Assigment.objects.get(id=assignment_id)
        except Assigment.DoesNotExist:
            raise AssignmentNotFoundException(f"Assignment avec l'ID {assignment_id} non trouvé")
        
        if assignment.session_id != user_id:
            try:
                user = UserApp.objects.get(id=user_id)
                username = user.username
            except UserApp.DoesNotExist:
                username = f"ID {user_id}"
            
            raise UserNotAssignedException(
                f"L'utilisateur {username} n'est pas affecté à l'assignment {assignment_id}"
            )
        
        return assignment
    
    def verify_user_job(self, job_id: int, user_id: int) -> tuple[Job, Assigment]:
        """
        Vérifie que l'utilisateur est bien affecté au job et récupère l'assignment associé
        
        Args:
            job_id: ID du job
            user_id: ID de l'utilisateur
            
        Returns:
            Tuple (job, assignment) si l'utilisateur est autorisé
            
        Raises:
            JobNotFoundException: Si le job n'existe pas
            AssignmentNotFoundException: Si l'assignment associé n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté
        """
        try:
            job = Job.objects.get(id=job_id)
        except Job.DoesNotExist:
            raise JobNotFoundException(f"Job avec l'ID {job_id} non trouvé")
        
        # Récupérer l'assignment associé à ce job
        try:
            assignment = Assigment.objects.get(job=job)
        except Assigment.DoesNotExist:
            raise AssignmentNotFoundException(f"Assignment non trouvé pour le job {job_id}")
        
        if assignment.session_id != user_id:
            raise UserNotAssignedException(
                f"L'utilisateur {user_id} n'est pas affecté au job {job_id}"
            )
        
        return job, assignment
    
    @transaction.atomic
    def update_assignment_and_job_status(self, assignment_id: int, user_id: int, 
                                      new_status: str) -> dict:
        """
        Met à jour simultanément le statut d'un assignment et de son job
        
        Args:
            assignment_id: ID de l'assignment
            user_id: ID de l'utilisateur
            new_status: Nouveau statut pour l'assignment et le job
            
        Returns:
            Dictionnaire avec les informations mises à jour
            
        Raises:
            AssignmentNotFoundException: Si l'assignment n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté à l'assignment
            InvalidStatusTransitionException: Si la transition de statut n'est pas autorisée
            JobNotFoundException: Si le job associé n'existe pas
            AssignmentAlreadyStartedException: Si l'assignment est déjà en statut ENTAME
            MaxEntameAssignmentsException: Si l'utilisateur a déjà atteint la limite d'assignments ENTAME pour le même inventory
        """
        # Vérifier que l'utilisateur est autorisé
        assignment = self.verify_user_assignment(assignment_id, user_id)
        
        # Vérifier si l'assignment est déjà ENTAME et qu'on tente de le mettre à ENTAME
        current_assignment_status = assignment.status
        if current_assignment_status == 'ENTAME' and new_status == 'ENTAME':
            raise AssignmentAlreadyStartedException(
                f"L'assignment {assignment_id} est déjà entamé et ne peut pas être modifié"
            )
        
        if new_status not in self.allowed_status_transitions.get(current_assignment_status, []):
            raise InvalidStatusTransitionException(
                f"Transition de statut non autorisée: {current_assignment_status} -> {new_status}"
            )
        
        job = assignment.job
        if not job:
            raise JobNotFoundException(f"Job non trouvé pour l'assignment {assignment_id}")
        
        if new_status == 'ENTAME':
            inventory = job.inventory
            entame_count = Assigment.objects.filter(
                session_id=user_id,
                job__inventory=inventory,
                status='ENTAME'
            ).exclude(id=assignment_id).count()
            
            max_entame = get_max_entame_assignments(inventory)
            if entame_count >= max_entame:
                raise MaxEntameAssignmentsException(
                    f"Vous ne pouvez pas lancer (entamer) cet assignment car vous avez déjà {entame_count} assignments "
                    f"en statut ENTAME pour le même inventaire. Maximum autorisé: {max_entame}."
                )
        
        # Mettre à jour le statut de l'assignment et la date correspondante
        assignment.status = new_status
        now = timezone.now()
        
        if new_status == 'ENTAME':
            assignment.entame_date = now
        elif new_status == 'PRET':
            assignment.pret_date = now
        elif new_status == 'TRANSFERT':
            assignment.transfert_date = now
        elif new_status == 'TERMINE':
            # Pour TERMINE, on peut aussi mettre à jour la date de fin
            pass
        
        assignment.save()
        
        # Mettre à jour le statut du job et la date correspondante
        job.status = new_status
        
        if new_status == 'ENTAME':
            job.entame_date = now
        elif new_status == 'PRET':
            job.pret_date = now
        elif new_status == 'TRANSFERT':
            job.transfert_date = now
        elif new_status == 'TERMINE':
            job.termine_date = now
        
        job.save()
        
        return {
            'assignment': {
                'id': assignment.id,
                'reference': assignment.reference,
                'status': assignment.status,
                'updated_at': assignment.updated_at
            },
            'job': {
                'id': job.id,
                'reference': job.reference,
                'status': job.status,
                'updated_at': job.updated_at
            },
            'message': f'Assignment et job mis à jour vers le statut {new_status}'
        }
    
    @transaction.atomic
    def update_assignment_and_job_status_by_job_id(self, job_id: int, user_id: int, 
                                                  new_status: str) -> dict:
        """
        Met à jour simultanément le statut d'un assignment et de son job en utilisant l'ID du job
        
        Args:
            job_id: ID du job
            user_id: ID de l'utilisateur
            new_status: Nouveau statut pour l'assignment et le job
            
        Returns:
            Dictionnaire avec les informations mises à jour
        """
        # Vérifier que l'utilisateur est autorisé et récupérer job et assignment
        job, assignment = self.verify_user_job(job_id, user_id)
        
        # Vérifier si l'assignment est déjà ENTAME et qu'on tente de le mettre à ENTAME
        current_assignment_status = assignment.status
        if current_assignment_status == 'ENTAME' and new_status == 'ENTAME':
            raise AssignmentAlreadyStartedException(
                f"L'assignment {assignment.id} est déjà entamé et ne peut pas être modifié"
            )
        
        if new_status not in self.allowed_status_transitions.get(current_assignment_status, []):
            raise InvalidStatusTransitionException(
                f"Transition de statut non autorisée: {current_assignment_status} -> {new_status}"
            )
        
        current_job_status = job.status
        if new_status not in self.allowed_status_transitions.get(current_job_status, []):
            raise InvalidStatusTransitionException(
                f"Transition de statut du job non autorisée: {current_job_status} -> {new_status}"
            )
        
        # Mettre à jour le statut de l'assignment et la date correspondante
        assignment.status = new_status
        now = timezone.now()
        
        if new_status == 'ENTAME':
            assignment.entame_date = now
        elif new_status == 'PRET':
            assignment.pret_date = now
        elif new_status == 'TRANSFERT':
            assignment.transfert_date = now
        elif new_status == 'TERMINE':
            # Pour TERMINE, on peut aussi mettre à jour la date de fin
            pass
        
        assignment.save()
        
        # Mettre à jour le statut du job et la date correspondante
        job.status = new_status
        
        if new_status == 'ENTAME':
            job.entame_date = now
        elif new_status == 'PRET':
            job.pret_date = now
        elif new_status == 'TRANSFERT':
            job.transfert_date = now
        elif new_status == 'TERMINE':
            job.termine_date = now
        
        job.save()
        
        return {
            'assignment': {
                'id': assignment.id,
                'reference': assignment.reference,
                'status': assignment.status,
                'updated_at': assignment.updated_at
            },
            'job': {
                'id': job.id,
                'reference': job.reference,
                'status': job.status,
                'updated_at': job.updated_at
            },
            'message': f'Assignment et job mis à jour vers le statut {new_status}'
        }
    
    def get_assignment_details(self, assignment_id: int, user_id: int) -> dict:
        """
        Récupère les détails d'un assignment avec vérification des permissions
        
        Args:
            assignment_id: ID de l'assignment
            user_id: ID de l'utilisateur
            
        Returns:
            Dictionnaire avec les détails de l'assignment
        """
        assignment = self.verify_user_assignment(assignment_id, user_id)
        
        return {           
            'id': assignment.id,
            'reference': assignment.reference,
            'status': assignment.status,
            'job': {
                'id': assignment.job.id,
                'reference': assignment.job.reference,
                'status': assignment.job.status
            },
            'counting': {
                'id': assignment.counting.id,
                'reference': assignment.counting.reference
            },
            'personne': {
                'id': assignment.personne.id,
                'full_name': assignment.personne.full_name
            } if assignment.personne else None,
            'personne_two': {
                'id': assignment.personne_two.id,
                'full_name': assignment.personne_two.full_name
            } if assignment.personne_two else None,
            'created_at': assignment.created_at,
            'updated_at': assignment.updated_at
        }
    
    @transaction.atomic
    def close_job(self, job_id: int, assignment_id: int, personnes_ids: Optional[List[int]] = None, user_id: Optional[int] = None) -> dict:
        """
        Clôture un assignment et vérifie si le job peut être clôturé.

        Cette méthode :
        1. Marque l'assignment comme TERMINE
        2. Vérifie si TOUS les assignments du job sont TERMINE
        3. Vérifie si TOUS les écarts du job ont été résolus (final_result != null)
        4. Si tous les assignments sont terminés ET tous les écarts sont résolus, marque le job comme TERMINE

        Args:
            job_id: ID du job
            assignment_id: ID de l'assignment
            personnes_ids: Liste des IDs des personnes (min 1, max 2)
            user_id: ID de l'utilisateur authentifié (requis pour vérifier l'affectation)

        Returns:
            Dictionnaire avec les informations du job et de l'assignment, incluant :
            - Le statut de clôture du job (job_closed)
            - Les informations sur les conditions de clôture (job_closure_status)

        Raises:
            JobNotFoundException: Si le job n'existe pas
            AssignmentNotFoundException: Si l'assignment n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté à l'assignment
            InvalidStatusTransitionException: Si tous les emplacements ne sont pas terminés
            PersonValidationException: Si la validation des personnes échoue
        """
        # Valider les personnes
        if not personnes_ids:
            raise PersonValidationException(
                "Au moins une personne est requise pour fermer le job."
            )
        
        if len(personnes_ids) > 2:
            raise PersonValidationException(
                "Un maximum de deux personnes est autorisé pour fermer le job."
            )
        
        # Vérifier que les personnes existent
        personnes = Personne.objects.filter(id__in=personnes_ids)
        if personnes.count() != len(personnes_ids):
            found_ids = set(personnes.values_list('id', flat=True))
            missing_ids = set(personnes_ids) - found_ids
            raise PersonValidationException(
                f"Les personnes suivantes n'existent pas: {', '.join(map(str, missing_ids))}"
            )
        
        # Vérifier que le job existe
        try:
            job = Job.objects.get(id=job_id)
        except Job.DoesNotExist:
            raise JobNotFoundException(f"Job avec l'ID {job_id} non trouvé")
        
        # Vérifier que l'utilisateur est affecté à l'assignment (si user_id est fourni)
        if user_id is not None:
            assignment = self.verify_user_assignment(assignment_id, user_id)
        else:
            # Si user_id n'est pas fourni, récupérer l'assignment sans vérification
            # (pour compatibilité avec les appels existants, mais déconseillé)
            try:
                assignment = Assigment.objects.get(id=assignment_id)
            except Assigment.DoesNotExist:
                raise AssignmentNotFoundException(f"Assignment avec l'ID {assignment_id} non trouvé")
        
        if assignment.job_id != job_id:
            raise InvalidStatusTransitionException(
                f"L'assignment {assignment_id} n'appartient pas au job {job_id}"
            )
        
        # Récupérer tous les JobDetails du job
        job_details = JobDetail.objects.filter(job=job,counting=assignment.counting)
        
        # Vérifier que tous les emplacements sont terminés
        for job_detail in job_details:
            if job_detail.status != 'TERMINE':
                raise InvalidStatusTransitionException(
                    f"Le job ne peut pas être clôturé car certains emplacements ne sont pas terminés. "
                    f"Emplacement {job_detail.reference} (ID: {job_detail.id}) a le statut: {job_detail.status}"
                )
        
        # Si on arrive ici, tous les emplacements sont terminés
        # Assigner les personnes à l'assignment
        personne_list = list(personnes)
        assignment.personne = personne_list[0] if len(personne_list) > 0 else None
        assignment.personne_two = personne_list[1] if len(personne_list) > 1 else None
        
        # Clôturer l'assignment
        now = timezone.now()
        assignment.status = 'TERMINE'
        assignment.termine_date = now
        assignment.save()
        
        # Synchroniser les CountingDetail entre les deux countings si nécessaire
        sync_result = self._synchronize_counting_details_if_needed(job, assignment)

        # Déclencher la génération PDF asynchrone pour l'assignment terminé.
        # Le fichier sera stocké sous pdf_tasks/JOB-xxxx/comptage-xx.pdf
        try:
            from apps.inventory.services.pdf_task_service import (
                enqueue_job_assignment_pdf_task,
            )

            job_reference = (job.reference or f"job-{job.id}").replace("\\", "-").replace("/", "-")
            counting_order = assignment.counting.order if assignment.counting and assignment.counting.order else 0
            output_subpath = f"{job_reference}/comptage-{int(counting_order):02d}.pdf"

            pdf_task = enqueue_job_assignment_pdf_task(
                job_id=job.id,
                assignment_id=assignment.id,
                equipe_id=None,
                output_subpath=output_subpath,
            )
            pdf_task_info = {
                "task_id": str(pdf_task.id),
                "status": pdf_task.status,
                "target_path": output_subpath,
            }
        except Exception as e:
            logger.error(
                f"Erreur lors du déclenchement async du PDF assignment={assignment.id}: {str(e)}",
                exc_info=True
            )
            pdf_task_info = {
                "task_id": None,
                "status": "ERROR",
                "target_path": None,
                "error": str(e),
            }
        
        # Vérifier si tous les assignments du job sont terminés
        all_assignments = Assigment.objects.filter(job=job)
        all_assignments_terminated = all_assignments.exclude(status='TERMINE').count() == 0

        # Vérifier si tous les écarts du job ont été résolus (final_result != null)
        all_ecarts_resolved = True
        if all_assignments_terminated:
            # Récupérer tous les EcartComptage liés au job via les ComptageSequence
            # EcartComptage est déjà importé au début du fichier
            unresolved_ecarts = EcartComptage.objects.filter(
                counting_sequences__counting_detail__job=job,
                final_result__isnull=True
            ).exists()

            if unresolved_ecarts:
                all_ecarts_resolved = False

        # Si tous les assignments sont terminés ET tous les écarts sont résolus, clôturer le job
        job_closed = False
        if all_assignments_terminated and all_ecarts_resolved:
            job.status = 'TERMINE'
            job.termine_date = now
            job.save()
            job_closed = True
        
        return {
            'success': True,
            'message': f'Assignment {assignment.reference} clôturé avec succès' +
                      (f' et job {job.reference} clôturé' if job_closed else ''),
            'job': {
                'id': job.id,
                'reference': job.reference,
                'status': job.status,
                'termine_date': job.termine_date,
                'total_emplacements': job_details.count(),
                'closed': job_closed
            },
            'assignment': {
                'id': assignment.id,
                'reference': assignment.reference,
                'status': assignment.status
            },
            'personnes': [
                {
                    'id': p.id,
                    'full_name': p.full_name,
                    'reference': p.reference
                } for p in personne_list
            ],
            'job_closure_status': {
                'all_assignments_terminated': all_assignments_terminated,
                'all_ecarts_resolved': all_ecarts_resolved,
                'job_closed': job_closed
            },
            'counting_detail_sync': sync_result,
            'pdf_generation': pdf_task_info,
        }
    
    def _synchronize_counting_details_if_needed(
        self,
        job: Job,
        assignment: Assigment
    ) -> dict:
        """
        Synchronise les CountingDetail entre les comptages du job à la clôture de l'assignment
        (1er / 2e, puis 3e, 4e, ... N-ième ; aucune pour l'écart par emplacement).

        Délègue à CountingSyncService (Strategy + Repository).
        """
        return CountingSyncService().synchronize(job, assignment)

    @transaction.atomic
    def block_assignment(self, assignment_id: int, user_id: int) -> dict:
        """
        Bloque un assignment en changeant son statut vers ANNULE.
        Cette opération n'est autorisée que si l'assignment est en statut ENTAME.
        
        Args:
            assignment_id: ID de l'assignment à bloquer
            user_id: ID de l'utilisateur
            
        Returns:
            Dictionnaire avec les informations de l'assignment bloqué
            
        Raises:
            AssignmentNotFoundException: Si l'assignment n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté à l'assignment
            AssignmentNotEntameException: Si l'assignment n'est pas en statut ENTAME
        """
        # Vérifier que l'utilisateur est autorisé
        assignment = self.verify_user_assignment(assignment_id, user_id)
        
        # Vérifier que l'assignment est en statut ENTAME
        if assignment.status != 'ENTAME':
            raise AssignmentNotEntameException(
                f"L'assignment {assignment_id} ne peut pas être bloqué car son statut est '{assignment.status}'. "
                f"Seuls les assignments en statut 'ENTAME' peuvent être bloqués."
            )
        
        # Mettre à jour le statut vers bloqué
        now = timezone.now()
        assignment.status = 'BLOQUE'
        assignment.bloqued_date = now
        assignment.save(update_fields=['status', 'bloqued_date', 'updated_at'])
        
        # Récupérer le job associé pour information
        job = assignment.job
        
        return {
            'assignment': {
                'id': assignment.id,
                'reference': assignment.reference,
                'status': assignment.status,
                'previous_status': 'ENTAME',
                'bloqued_date': assignment.bloqued_date,
                'updated_at': assignment.updated_at
            },
            'job': {
                'id': job.id,
                'reference': job.reference,
                'status': job.status
            } if job else None,
            'message': f'Assignment {assignment.reference} bloqué avec succès'
        }
    
    @transaction.atomic
    def unblock_assignment(self, assignment_id: int, user_id: int) -> dict:
        """
        Débloque un assignment en changeant son statut vers ENTAME.
        Cette opération n'est autorisée que si l'assignment est en statut bloqué.
        Vérifie également la limite d'assignments ENTAME pour le même utilisateur et inventaire.
        
        Args:
            assignment_id: ID de l'assignment à débloquer
            user_id: ID de l'utilisateur
            
        Returns:
            Dictionnaire avec les informations de l'assignment débloqué
            
        Raises:
            AssignmentNotFoundException: Si l'assignment n'existe pas
            UserNotAssignedException: Si l'utilisateur n'est pas affecté à l'assignment
            AssignmentNotBloqueException: Si l'assignment n'est pas en statut bloqué
            MaxEntameAssignmentsException: Si la limite d'assignments ENTAME pour le même inventory est atteinte
        """
        # Vérifier que l'utilisateur est autorisé
        assignment = self.verify_user_assignment(assignment_id, user_id)
        
        # Vérifier que l'assignment est en statut bloqué
        if assignment.status != 'BLOQUE':
            raise AssignmentNotBloqueException(
                f"L'assignment {assignment_id} ne peut pas être débloqué car son statut est '{assignment.status}'. "
                f"Seuls les assignments en statut 'BLOQUE' peuvent être débloqués."
            )
        
        inventory = assignment.job.inventory
        
        # Compter les assignments ENTAME de l'utilisateur pour le même inventory
        # (exclure l'assignment actuel qui est encore en statut bloqué)
        entame_count = Assigment.objects.filter(
            session_id=user_id,
            job__inventory=inventory,
            status='ENTAME'
        ).exclude(id=assignment_id).count()
        
        max_entame = get_max_entame_assignments(inventory)
        if entame_count >= max_entame:
            raise MaxEntameAssignmentsException(
                f"Vous ne pouvez pas débloquer cet assignment car vous avez déjà {entame_count} assignments en statut ENTAME "
                f"pour le même inventaire (maximum: {max_entame}). "
                f"Pour débloquer, vous devez terminer ou bloquer un assignment."
            )
        
        now = timezone.now()
        assignment.status = 'ENTAME'
        assignment.debloqued_date = now
        assignment.save(update_fields=['status', 'debloqued_date', 'updated_at'])
        
        job = assignment.job
        
        return {
            'assignment': {
                'id': assignment.id,
                'reference': assignment.reference,
                'status': assignment.status,
                'previous_status': 'BLOQUE',
                'debloqued_date': assignment.debloqued_date,
                'updated_at': assignment.updated_at
            },
            'job': {
                'id': job.id,
                'reference': job.reference,
                'status': job.status
            } if job else None,
            'message': f'Assignment {assignment.reference} débloqué avec succès'
        }
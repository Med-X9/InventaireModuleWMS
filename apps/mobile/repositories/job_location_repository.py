"""
Repository pour l'ajout d'emplacements à un job depuis l'application mobile.
"""
from typing import Iterable, List, Optional

from django.db.models import QuerySet

from apps.inventory.models import Assigment, Counting, Job, JobDetail
from apps.masterdata.models import Location, Warehouse


class JobLocationRepository:
    """Accès aux données pour l'ajout d'un emplacement à un job."""

    def get_job(self, job_id: int) -> Optional[Job]:
        return Job.objects.select_related('inventory', 'warehouse').filter(pk=job_id).first()

    def lock_warehouse(self, warehouse_id: int) -> None:
        """Sérialise les ajouts d'emplacements d'un même entrepôt jusqu'à la fin de la transaction."""
        list(Warehouse.objects.select_for_update(no_key=True).filter(pk=warehouse_id).values_list('pk'))

    def lock_assignments(self, job_id: int) -> List[Assigment]:
        """Verrouille les assignments du job : aucun ne peut être clôturé pendant l'ajout."""
        return list(
            Assigment.objects.select_for_update(of=('self',))
            .filter(job_id=job_id)
            .select_related('counting')
            .order_by('counting__order', 'id')
        )

    def find_locations(self, warehouse_id: int, location_reference: str) -> List[Location]:
        """Emplacements de l'entrepôt portant cette référence (casse ignorée)."""
        return list(
            Location.objects.filter(
                sous_zone__zone__warehouse_id=warehouse_id,
                location_reference__iexact=location_reference,
            ).order_by('id')
        )

    def get_job_details(self, inventory_id: int, locations: Iterable[Location]) -> QuerySet:
        """Affectations de ces emplacements aux jobs de l'inventaire."""
        return (
            JobDetail.objects.filter(location__in=locations, job__inventory_id=inventory_id)
            .select_related('job', 'location', 'counting')
            .order_by('id')
        )

    def get_last_job_location(self, job_id: int) -> Optional[Location]:
        """Dernier emplacement du job, utilisé comme modèle pour un nouvel emplacement."""
        detail = (
            JobDetail.objects.filter(job_id=job_id)
            .select_related('location')
            .order_by('-id')
            .first()
        )
        return detail.location if detail else None

    def create_location(self, location_reference: str, template: Location, description: str) -> Location:
        """Crée un emplacement avec la sous-zone, le type et le regroupement du modèle."""
        return Location.objects.create(
            location_reference=location_reference,
            sous_zone_id=template.sous_zone_id,
            location_type_id=template.location_type_id,
            regroupement_id=template.regroupement_id,
            description=description,
        )

    def activate_location(self, location: Location) -> None:
        location.is_active = True
        location.save()

    def create_job_detail(self, job: Job, location: Location, counting: Counting) -> JobDetail:
        return JobDetail.objects.create(
            reference=JobDetail().generate_reference(JobDetail.REFERENCE_PREFIX),
            job=job,
            location=location,
            counting=counting,
            status='EN ATTENTE',
        )

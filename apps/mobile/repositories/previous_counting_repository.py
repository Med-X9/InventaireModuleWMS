"""
Repository : comptages précédents (1er / 2e) des jobs affectés à une session au N-ième comptage.
"""
from typing import Dict, Iterable, List, Optional, Set, Tuple

from apps.inventory.models import Assigment, CountingDetail, Inventory, JobDetail


class PreviousCountingRepository:

    def get_inventory(self, inventory_id: int) -> Optional[Inventory]:
        return Inventory.objects.filter(pk=inventory_id, is_deleted=False).first()

    def get_nth_assignments(
        self, session_id: int, inventory_id: int, counting_order: Optional[int] = None
    ) -> List[Assigment]:
        """Assignments de la session au 3e comptage ou plus (ou à l'ordre demandé)."""
        qs = Assigment.objects.filter(
            session_id=session_id,
            job__inventory_id=inventory_id,
        ).select_related('job', 'counting')
        if counting_order is not None:
            qs = qs.filter(counting__order=counting_order)
        else:
            qs = qs.filter(counting__order__gte=3)
        return list(qs.order_by('job__reference', 'counting__order'))

    def get_location_ids_by_assignment(
        self, assignments: Iterable[Assigment]
    ) -> Dict[Tuple[int, int], Set[int]]:
        """Emplacements à recompter (JobDetail) par (job, comptage), en une requête."""
        assignments = list(assignments)
        result: Dict[Tuple[int, int], Set[int]] = {}
        if not assignments:
            return result
        rows = JobDetail.objects.filter(
            job_id__in={a.job_id for a in assignments},
            counting_id__in={a.counting_id for a in assignments},
        ).values_list('job_id', 'counting_id', 'location_id')
        for job_id, counting_id, location_id in rows:
            result.setdefault((job_id, counting_id), set()).add(location_id)
        return result

    def get_first_second_counting_details(self, job_ids: Iterable[int]) -> List[CountingDetail]:
        """CountingDetail du 1er et du 2e comptage des jobs, en une requête."""
        job_ids = list(job_ids)
        if not job_ids:
            return []
        return list(
            CountingDetail.objects.filter(job_id__in=job_ids, counting__order__in=(1, 2))
            .select_related('location', 'product', 'counting')
            .order_by('location__location_reference', 'product__reference', 'id')
        )

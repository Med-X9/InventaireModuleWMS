"""
Accès données : saisie manuelle d'un comptage (import Excel du PDA, emplacements, clôture).
"""
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

from django.db.models import Count, Q
from django.utils import timezone

from apps.masterdata.models import Location, Product

from ..models import Assigment, CountingDetail, Job, JobDetail, Personne


class ManualCountingRepository:

    def get_jobs_with_assignments(self, inventory_id: int, warehouse_id: Optional[int] = None) -> List[Job]:
        qs = Job.objects.filter(inventory_id=inventory_id)
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        return list(
            qs.prefetch_related('assigment_set__counting', 'assigment_set__session')
            .order_by('reference')
        )

    def get_assignment(self, inventory_id: int, assignment_id: int) -> Optional[Assigment]:
        return (
            Assigment.objects.select_related('job', 'counting', 'session', 'job__warehouse')
            .filter(id=assignment_id, job__inventory_id=inventory_id)
            .first()
        )

    def get_job_details(self, assignment: Assigment) -> List[JobDetail]:
        return list(
            JobDetail.objects.filter(job=assignment.job, counting=assignment.counting)
            .select_related('location')
            .order_by('location__location_reference')
        )

    def count_counting_details_by_location(self, assignment: Assigment) -> Dict[int, int]:
        rows = (
            CountingDetail.objects.filter(job=assignment.job, counting=assignment.counting)
            .values('location_id').annotate(n=Count('id'))
        )
        return {r['location_id']: r['n'] for r in rows}

    def existing_detail_keys(self, assignment: Assigment) -> set:
        """Clés (emplacement, article) déjà saisies pour ce job et ce comptage."""
        return set(
            CountingDetail.objects.filter(job=assignment.job, counting=assignment.counting)
            .values_list('location_id', 'product_id')
        )

    def locations_by_reference(self, references: Iterable[str]) -> Dict[str, Location]:
        refs = {r for r in references if r}
        if not refs:
            return {}
        return {loc.location_reference: loc for loc in Location.objects.filter(location_reference__in=refs)}

    def products_by_code(self, codes: Iterable[str]) -> Dict[str, Product]:
        codes = {c for c in codes if c}
        if not codes:
            return {}
        return {p.Internal_Product_Code: p for p in Product.objects.filter(Internal_Product_Code__in=codes)}

    def products_by_barcode(self, barcodes: Iterable[str]) -> Dict[str, List[Product]]:
        """Plusieurs articles peuvent partager un code-barres (variantes) : liste par code-barres."""
        barcodes = {b for b in barcodes if b}
        result: Dict[str, List[Product]] = defaultdict(list)
        if barcodes:
            for p in Product.objects.filter(Barcode__in=barcodes):
                result[p.Barcode].append(p)
        return result

    def products_by_id(self, ids: Iterable[int]) -> Dict[int, Product]:
        ids = {i for i in ids if i}
        return {p.id: p for p in Product.objects.filter(id__in=ids)} if ids else {}

    def job_detail_statuses(self, assignment: Assigment) -> Dict[int, tuple]:
        return {
            jd.id: (jd.status, jd.termine_date)
            for jd in JobDetail.objects.filter(job=assignment.job, counting=assignment.counting)
        }

    def restore_job_detail_statuses(self, assignment: Assigment, snapshot: Dict[int, tuple]) -> int:
        """Remet les statuts d'emplacement d'avant l'import (marquage manuel)."""
        changed = []
        for jd in JobDetail.objects.filter(job=assignment.job, counting=assignment.counting):
            previous = snapshot.get(jd.id)
            if previous is not None and (jd.status, jd.termine_date) != previous:
                jd.status, jd.termine_date = previous
                changed.append(jd)
        if changed:
            JobDetail.objects.bulk_update(changed, fields=['status', 'termine_date'])
        return len(changed)

    def mark_job_details_termine(self, assignment: Assigment, job_detail_ids: Optional[List[int]]) -> int:
        qs = JobDetail.objects.filter(job=assignment.job, counting=assignment.counting).filter(~Q(status='TERMINE'))
        if job_detail_ids is not None:
            qs = qs.filter(id__in=job_detail_ids)
        return qs.update(status='TERMINE', termine_date=timezone.now())

    def get_personnes(self) -> List[Personne]:
        return list(Personne.objects.order_by('full_name', 'numero'))

"""
Repository : accès aux données de la synchronisation des CountingDetail (clôture d'assignment).

Toutes les requêtes ORM de la synchronisation passent par ici (lectures groupées, écritures en lot).
"""
from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Set, Tuple

from apps.inventory.models import (
    Assigment, ComptageSequence, Counting, CountingDetail, EcartComptage, Inventory, Job, JobDetail,
)


class CountingSyncRepository:

    # ------------------------------------------------------------------ comptages
    def get_assignment_for_counting_order(self, job: Job, counting_order: int) -> Optional[Assigment]:
        """Assignment du job pour un ordre de comptage (un seul par comptage)."""
        return (
            Assigment.objects.filter(job=job, counting__order=counting_order)
            .select_related('counting')
            .first()
        )

    def get_previous_countings(self, job: Job, counting_order: int) -> List[Counting]:
        """Comptages du job d'ordre inférieur à `counting_order` (via les assignments)."""
        counting_ids = set(
            Assigment.objects.filter(job=job, counting__order__lt=counting_order)
            .values_list('counting_id', flat=True)
        )
        return list(Counting.objects.filter(id__in=counting_ids))

    def get_location_ids_for_counting(self, job: Job, counting: Counting) -> Set[int]:
        return set(
            JobDetail.objects.filter(job=job, counting=counting).values_list('location_id', flat=True)
        )

    # ------------------------------------------------------------------ CountingDetail
    def get_counting_details(
        self, job: Job, counting: Counting, location_ids: Optional[Set[int]] = None
    ) -> List[CountingDetail]:
        qs = CountingDetail.objects.filter(job=job, counting=counting).select_related(
            'location', 'product', 'counting'
        )
        if location_ids is not None:
            qs = qs.filter(location_id__in=location_ids)
        return list(qs)

    def create_counting_details(self, details: List[CountingDetail]) -> None:
        """Création en lot, puis références régénérées avec les IDs réels."""
        if not details:
            return
        CountingDetail.objects.bulk_create(details)
        for detail in details:
            if detail.id:
                detail.reference = detail.generate_reference(CountingDetail.REFERENCE_PREFIX)
        CountingDetail.objects.bulk_update(details, fields=['reference'])

    # ------------------------------------------------------------------ EcartComptage
    def get_existing_ecart_ids(
        self, inventory: Inventory, keys: Iterable[Tuple[int, int, int]]
    ) -> Dict[Tuple[int, int, int], int]:
        """
        Écart existant par (product_id, location_id, inventory_id), en une requête.

        Retient le premier selon l'ordre du modèle ComptageSequence (écart, numéro de séquence).
        """
        keys = list(keys)
        if not keys:
            return {}
        rows = (
            ComptageSequence.objects.filter(
                counting_detail__product_id__in={k[0] for k in keys},
                counting_detail__location_id__in={k[1] for k in keys},
                counting_detail__job__inventory=inventory,
                ecart_comptage__inventory=inventory,
            )
            .order_by('ecart_comptage', 'sequence_number')
            .values_list('counting_detail__product_id', 'counting_detail__location_id', 'ecart_comptage_id')
        )
        wanted = set(keys)
        result: Dict[Tuple[int, int, int], int] = {}
        for product_id, location_id, ecart_id in rows:
            key = (product_id, location_id, inventory.id)
            if key in wanted:
                result.setdefault(key, ecart_id)
        return result

    def get_ecarts_by_ids(self, ecart_ids: Iterable[int]) -> Dict[int, EcartComptage]:
        return EcartComptage.objects.in_bulk(set(ecart_ids))

    def create_ecarts(self, ecarts: List[EcartComptage]) -> None:
        if ecarts:
            EcartComptage.objects.bulk_create(ecarts)

    def update_ecarts(self, ecarts: List[EcartComptage]) -> None:
        if ecarts:
            EcartComptage.objects.bulk_update(
                ecarts, fields=['total_sequences', 'stopped_sequence', 'final_result', 'updated_at']
            )

    # ------------------------------------------------------------------ ComptageSequence
    def get_sequences_by_ecart(self, ecart_ids: Iterable[int]) -> Dict[int, List[ComptageSequence]]:
        """Séquences des écarts, triées par numéro, en une requête."""
        ecart_ids = list(ecart_ids)
        result: Dict[int, List[ComptageSequence]] = defaultdict(list)
        if not ecart_ids:
            return result
        for sequence in (
            ComptageSequence.objects.filter(ecart_comptage_id__in=ecart_ids)
            .select_related('counting_detail__counting')
            .order_by('sequence_number')
        ):
            result[sequence.ecart_comptage_id].append(sequence)
        return result

    def create_sequences(self, sequences: List[ComptageSequence]) -> None:
        if sequences:
            ComptageSequence.objects.bulk_create(sequences)

    def update_sequences(self, sequences: List[ComptageSequence]) -> None:
        if sequences:
            ComptageSequence.objects.bulk_update(
                sequences, fields=['quantity', 'ecart_with_previous', 'updated_at']
            )

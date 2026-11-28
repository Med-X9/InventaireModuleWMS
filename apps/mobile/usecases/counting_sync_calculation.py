"""
Use case : calculs de la synchronisation des CountingDetail (en mémoire, sans accès base).

- lignes manquantes à créer à 0 (union des lignes de tous les comptages synchronisés)
- regroupement par écart (product, location, inventory)
- séquences de chaque écart (création / mise à jour, numéro unique par écart)
- quantités dans l'ordre des comptages pour le résultat final
"""
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from django.utils import timezone

from apps.inventory.models import ComptageSequence, Counting, CountingDetail, EcartComptage, Inventory, Job

import logging

logger = logging.getLogger(__name__)

ComparisonKey = Tuple[int, Optional[int], Optional[str], Optional[str]]
EcartKey = Tuple[int, int, int]


class CountingSyncCalculator:

    # ------------------------------------------------------------------ lignes à 0
    @staticmethod
    def comparison_key(detail: CountingDetail) -> ComparisonKey:
        """Clé de comparaison : (location_id, product_id, dlc, n_lot)."""
        return (
            detail.location_id,
            detail.product_id if detail.product_id else None,
            detail.dlc.isoformat() if detail.dlc else None,
            detail.n_lot or None,
        )

    def missing_counting_details(
        self,
        job: Job,
        countings: List[Counting],
        details_by_counting: Dict[int, List[CountingDetail]],
    ) -> Tuple[List[CountingDetail], Dict[int, int]]:
        """
        Toute ligne présente dans un comptage et absente d'un autre est à créer avec la quantité 0.

        Returns:
            (CountingDetail à créer, nombre de lignes manquantes par ordre de comptage)
        """
        keys_by_counting = {
            counting_id: {self.comparison_key(d): d for d in details}
            for counting_id, details in details_by_counting.items()
        }
        union: Dict[ComparisonKey, CountingDetail] = {}
        for keyed in keys_by_counting.values():
            for key, detail in keyed.items():
                union.setdefault(key, detail)

        to_create: List[CountingDetail] = []
        missing_by_order: Dict[int, int] = {}
        for counting in countings:
            existing = keys_by_counting[counting.id]
            missing = 0
            for key, ref in union.items():
                if key in existing:
                    continue
                detail = CountingDetail(
                    quantity_inventoried=0,
                    product=ref.product,
                    dlc=ref.dlc,
                    n_lot=ref.n_lot,
                    location=ref.location,
                    counting=counting,
                    job=job,
                    last_synced_at=timezone.now(),
                )
                detail.reference = detail.generate_reference(CountingDetail.REFERENCE_PREFIX)
                to_create.append(detail)
                missing += 1
            missing_by_order[counting.order] = missing
        return to_create, missing_by_order

    # ------------------------------------------------------------------ écarts
    @staticmethod
    def group_by_ecart_key(
        details: List[CountingDetail], inventory: Inventory
    ) -> Dict[EcartKey, List[CountingDetail]]:
        """Regroupe par (product, location, inventory) ; product et location obligatoires."""
        grouped: Dict[EcartKey, List[CountingDetail]] = {}
        for detail in details:
            if not detail.product_id or not detail.location_id:
                logger.warning(f"CountingDetail {detail.id} ignoré : product ou location manquant")
                continue
            grouped.setdefault((detail.product_id, detail.location_id, inventory.id), []).append(detail)
        return grouped

    @staticmethod
    def new_ecart(inventory: Inventory) -> EcartComptage:
        ecart = EcartComptage(
            inventory=inventory,
            total_sequences=0,
            resolved=False,
            stopped_reason=None,
            final_result=None,
            justification=None,
        )
        ecart.reference = ecart.generate_reference(EcartComptage.REFERENCE_PREFIX)
        return ecart

    # ------------------------------------------------------------------ séquences
    @staticmethod
    def apply_sequences(
        ecart: EcartComptage,
        details: List[CountingDetail],
        existing_sequences: List[ComptageSequence],
        now: datetime,
    ) -> Tuple[List[ComptageSequence], List[ComptageSequence], List[ComptageSequence]]:
        """
        Crée ou met à jour une séquence par CountingDetail de l'écart.

        Returns:
            (séquences à créer, séquences à mettre à jour, toutes les séquences triées par numéro)
        """
        details = sorted(details, key=lambda d: d.counting.order)
        sequences = list(existing_sequences)
        by_detail = {s.counting_detail_id: s for s in sequences}
        to_create: List[ComptageSequence] = []
        to_update: List[ComptageSequence] = []
        # Numéro unique par écart : suite du plus grand numéro existant
        number = max((s.sequence_number for s in sequences), default=0)

        for detail in details:
            existing = by_detail.get(detail.id)
            if existing:
                existing.quantity = detail.quantity_inventoried
                previous = None
                if existing.sequence_number > 1:
                    previous = next(
                        (s for s in sequences if s.sequence_number == existing.sequence_number - 1), None
                    )
                existing.ecart_with_previous = (
                    abs(detail.quantity_inventoried - previous.quantity) if previous else None
                )
                existing.updated_at = now
                to_update.append(existing)
            else:
                number += 1
                sequence = ComptageSequence(
                    ecart_comptage=ecart,
                    sequence_number=number,
                    counting_detail=detail,
                    quantity=detail.quantity_inventoried,
                    ecart_with_previous=(
                        abs(detail.quantity_inventoried - sequences[-1].quantity) if sequences else None
                    ),
                )
                sequence.reference = sequence.generate_reference(ComptageSequence.REFERENCE_PREFIX)
                to_create.append(sequence)
                sequences.append(sequence)
                by_detail[detail.id] = sequence

        return to_create, to_update, sorted(sequences, key=lambda s: s.sequence_number)

    @staticmethod
    def quantities_in_counting_order(sequences: List[ComptageSequence]) -> List[int]:
        """
        Quantités dans l'ordre des comptages (1er, 2e, 3e, ...) et non dans l'ordre de création :
        un 0 créé après coup pour un comptage précédent n'est pas la « dernière » quantité.
        """
        ordered = sorted(sequences, key=lambda s: (s.counting_detail.counting.order, s.sequence_number))
        return [s.quantity for s in ordered]

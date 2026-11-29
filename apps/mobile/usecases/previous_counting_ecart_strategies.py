"""
Strategies : lignes en écart entre le 1er et le 2e comptage (pour le N-ième comptage mobile).
"""
from typing import Any, Dict, List, Optional, Tuple

from apps.inventory.models import CountingDetail, Inventory
from apps.inventory.utils.counting_layout import uses_location_ecart
from apps.mobile.interfaces.previous_counting_ecart_strategy_interface import (
    IPreviousCountingEcartStrategy,
)


def serialize_counting_detail(detail: CountingDetail) -> Dict[str, Any]:
    product = detail.product
    return {
        'id': detail.id,
        'reference': detail.reference,
        'counting_order': detail.counting.order,
        'quantity_inventoried': detail.quantity_inventoried,
        'product_id': detail.product_id,
        'product_reference': product.reference if product else None,
        'product_barcode': product.Barcode if product else None,
        'product_internal_code': product.Internal_Product_Code if product else None,
        'product_description': product.Short_Description if product else None,
        'dlc': detail.dlc.isoformat() if detail.dlc else None,
        'n_lot': detail.n_lot,
    }


def _location_payload(detail: CountingDetail) -> Dict[str, Any]:
    return {
        'location_id': detail.location_id,
        'location_reference': detail.location.location_reference if detail.location else None,
    }


class GeneralPreviousCountingEcartStrategy(IPreviousCountingEcartStrategy):
    """Écart par article + emplacement ; une ligne absente d'un comptage vaut 0."""

    def build_lines(self, first, second):
        groups: Dict[Tuple[int, Optional[int]], Dict[int, List[CountingDetail]]] = {}
        for detail in first + second:
            key = (detail.location_id, detail.product_id)
            groups.setdefault(key, {1: [], 2: []})[detail.counting.order].append(detail)

        lines = []
        for (location_id, product_id), by_order in groups.items():
            qty_1 = sum(d.quantity_inventoried or 0 for d in by_order[1])
            qty_2 = sum(d.quantity_inventoried or 0 for d in by_order[2])
            if qty_1 == qty_2:
                continue
            ref = (by_order[1] or by_order[2])[0]
            product = ref.product
            lines.append({
                **_location_payload(ref),
                'product_id': product_id,
                'product_reference': product.reference if product else None,
                'product_barcode': product.Barcode if product else None,
                'product_internal_code': product.Internal_Product_Code if product else None,
                'product_description': product.Short_Description if product else None,
                'quantity_1': qty_1,
                'quantity_2': qty_2,
                'ecart': qty_2 - qty_1,
                'counting_details_1': [serialize_counting_detail(d) for d in by_order[1]],
                'counting_details_2': [serialize_counting_detail(d) for d in by_order[2]],
            })
        return lines

    def strategy_key(self):
        return 'article_emplacement'


class EnVracPreviousCountingEcartStrategy(IPreviousCountingEcartStrategy):
    """Écart par emplacement : total du 1er comptage différent du total du 2e."""

    def build_lines(self, first, second):
        groups: Dict[int, Dict[int, List[CountingDetail]]] = {}
        for detail in first + second:
            groups.setdefault(detail.location_id, {1: [], 2: []})[detail.counting.order].append(detail)

        lines = []
        for location_id, by_order in groups.items():
            qty_1 = sum(d.quantity_inventoried or 0 for d in by_order[1])
            qty_2 = sum(d.quantity_inventoried or 0 for d in by_order[2])
            if qty_1 == qty_2:
                continue
            ref = (by_order[1] or by_order[2])[0]
            lines.append({
                **_location_payload(ref),
                'product_id': None,
                'quantity_1': qty_1,
                'quantity_2': qty_2,
                'ecart': qty_2 - qty_1,
                'counting_details_1': [serialize_counting_detail(d) for d in by_order[1]],
                'counting_details_2': [serialize_counting_detail(d) for d in by_order[2]],
            })
        return lines

    def strategy_key(self):
        return 'emplacement'


class PreviousCountingEcartDispatcher:
    _general = GeneralPreviousCountingEcartStrategy()
    _en_vrac = EnVracPreviousCountingEcartStrategy()

    def get_strategy(self, inventory: Inventory) -> IPreviousCountingEcartStrategy:
        return self._en_vrac if uses_location_ecart(inventory) else self._general

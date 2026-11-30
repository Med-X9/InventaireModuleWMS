"""
Lignes d'une fiche du PDF « jobs d'inventaire », selon l'état de l'assignment (Strategy).

- Fiche vierge (PRET / TRANSFERT…) : lignes de l'état de stock (ou des saisies à défaut),
  colonne QTE vide pour la saisie à la main.
- Fiche comptée (TERMINE) : lignes des quantités saisies (CountingDetail), complétées par les
  articles de l'état de stock non comptés sur les emplacements du job (QTE 0).
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List


class InventoryJobsRowsStrategy(ABC):

    @abstractmethod
    def build_rows(self, service, job, counting, job_details) -> List[Dict[str, Any]]:
        """Lignes du tableau pour l'assignment (job, comptage) et ses emplacements."""


class BlankSheetRowsStrategy(InventoryJobsRowsStrategy):
    """Fiche à remplir : comportement historique."""

    def build_rows(self, service, job, counting, job_details):
        return service._prepare_inventory_jobs_table_rows(job_details, counting, job)


class CountedSheetRowsStrategy(InventoryJobsRowsStrategy):
    """Fiche d'un comptage terminé : quantités enregistrées dans CountingDetail."""

    def build_rows(self, service, job, counting, job_details):
        location_ids = {jd.location_id for jd in job_details}
        counting_details = [
            cd for cd in service.repository.get_counting_details_by_job_and_counting(job, counting)
            if cd.location_id in location_ids
        ]
        rows = service._prepare_job_assignment_table_rows(counting_details, counting)

        is_vrac = 'vrac' in (counting.count_mode or '').lower()
        if not is_vrac:
            rows.extend(self._uncounted_stock_rows(service, job, counting, job_details, counting_details))
        else:
            counted_locations = {cd.location.location_reference for cd in counting_details}
            for jd in job_details:
                ref = jd.location.location_reference
                if ref not in counted_locations:
                    counted_locations.add(ref)
                    rows.append({'location': ref, 'quantite_physique': 0, 'quantite_theorique': '-'})

        rows.sort(key=lambda r: (str(r.get('location') or ''), str(r.get('internal_product_code') or '')))
        return rows

    @staticmethod
    def _uncounted_stock_rows(service, job, counting, job_details, counting_details):
        """Articles de l'état de stock non saisis sur les emplacements du job : QTE 0."""
        counted = {(cd.location_id, cd.product_id) for cd in counting_details}
        with_dlc = any('dlc' in row for row in service._prepare_job_assignment_table_rows(counting_details, counting))
        rows, seen_locations = [], set()
        for jd in job_details:
            if jd.location_id in seen_locations:
                continue
            seen_locations.add(jd.location_id)
            for stock in service.repository.get_stocks_by_location_and_inventory(jd.location, job.inventory):
                product = stock.product
                if product is None or (jd.location_id, product.id) in counted:
                    continue
                counted.add((jd.location_id, product.id))
                row = {
                    'location': jd.location.location_reference,
                    'internal_product_code': product.Internal_Product_Code or '-',
                    'barcode': product.Barcode or '-',
                    'designation': product.Short_Description or '-',
                    'quantite_physique': 0,
                    'quantite_theorique': '-',
                }
                if with_dlc:
                    row['dlc'] = '-'
                if counting.n_lot:
                    row['n_lot'] = '-'
                rows.append(row)
        return rows


class InventoryJobsRowsDispatcher:
    """Choisit la stratégie selon le statut de l'assignment."""

    COUNTED_STATUSES = frozenset({'TERMINE'})

    def __init__(self):
        self._blank = BlankSheetRowsStrategy()
        self._counted = CountedSheetRowsStrategy()

    def get_strategy(self, assignment) -> InventoryJobsRowsStrategy:
        if (getattr(assignment, 'status', None) or '').upper() in self.COUNTED_STATUSES:
            return self._counted
        return self._blank

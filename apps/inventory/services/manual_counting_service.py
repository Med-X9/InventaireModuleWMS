"""
Saisie manuelle d'un comptage quand le PDA ne synchronise pas :
- import du fichier Excel exporté par le PDA (upsert par emplacement + article) ;
- marquage manuel des emplacements terminés ;
- clôture du comptage quand tous les emplacements sont terminés.

L'enregistrement réutilise le traitement du PDA (CountingDetailService) pour garder la même
logique métier (écarts, séquences). Ce traitement passe les emplacements saisis en TERMINE :
l'import remet ensuite leurs statuts d'avant, le marquage restant manuel.
"""
from collections import OrderedDict
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from django.db import transaction
from openpyxl import load_workbook

from apps.mobile.services.assignment_service import AssignmentService
from apps.mobile.services.counting_detail_service import CountingDetailService

from ..repositories.manual_counting_repository import ManualCountingRepository
from ..usecases.manual_counting_file_strategies import ParsedRow, PdaExportFormatDispatcher


class ManualCountingError(Exception):
    """Erreur métier renvoyée en 400."""


class ManualCountingNotFound(Exception):
    """Assignment introuvable pour l'inventaire (404)."""


def _is_vrac(counting) -> bool:
    return 'vrac' in (counting.count_mode or '').lower()


def _dlc_value(value) -> Optional[str]:
    """DLC en ISO (AAAA-MM-JJ) depuis une date, « AAAA-MM-JJ » ou « JJ/MM/AAAA »."""
    if value in (None, ''):
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y-%m-%d')
    text = str(value).strip()
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y'):
        try:
            return datetime.strptime(text[:10], fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    raise ValueError(f"DLC invalide : « {text} »")


class ManualCountingService:

    def __init__(self, repository: Optional[ManualCountingRepository] = None,
                 dispatcher: Optional[PdaExportFormatDispatcher] = None):
        self.repository = repository or ManualCountingRepository()
        self.dispatcher = dispatcher or PdaExportFormatDispatcher()

    # ------------------------------------------------------------------ lecture
    def list_jobs(self, inventory_id: int, warehouse_id: Optional[int] = None) -> List[Dict[str, Any]]:
        jobs = []
        for job in self.repository.get_jobs_with_assignments(inventory_id, warehouse_id):
            assignments = sorted(job.assigment_set.all(), key=lambda a: a.counting.order if a.counting else 0)
            jobs.append({
                'job_id': job.id,
                'job_reference': job.reference,
                'job_status': job.status,
                'assignments': [
                    {
                        'assignment_id': a.id,
                        'counting_order': a.counting.order if a.counting else None,
                        'status': a.status,
                        'team': a.session.username if a.session else None,
                    }
                    for a in assignments
                ],
            })
        return jobs

    def _get_assignment(self, inventory_id: int, assignment_id: int):
        assignment = self.repository.get_assignment(inventory_id, assignment_id)
        if assignment is None:
            raise ManualCountingNotFound(f"Assignment {assignment_id} introuvable pour cet inventaire.")
        return assignment

    def get_context(self, inventory_id: int, assignment_id: int) -> Dict[str, Any]:
        assignment = self._get_assignment(inventory_id, assignment_id)
        job_details = self.repository.get_job_details(assignment)
        details_count = self.repository.count_counting_details_by_location(assignment)
        locations = [
            {
                'job_detail_id': jd.id,
                'location_id': jd.location_id,
                'location_reference': jd.location.location_reference,
                'status': jd.status,
                'counting_details_count': details_count.get(jd.location_id, 0),
            }
            for jd in job_details
        ]
        terminated = sum(1 for loc in locations if loc['status'] == 'TERMINE')
        return {
            'assignment_id': assignment.id,
            'assignment_status': assignment.status,
            'job_id': assignment.job_id,
            'job_reference': assignment.job.reference,
            'counting_order': assignment.counting.order,
            'count_mode': assignment.counting.count_mode,
            'team': assignment.session.username if assignment.session else None,
            'locations': locations,
            'locations_total': len(locations),
            'locations_terminated': terminated,
            'counting_details_total': sum(details_count.values()),
            'can_close': assignment.status != 'TERMINE' and len(locations) > 0 and terminated == len(locations),
        }

    # ------------------------------------------------------------------ import
    def read_file(self, file_obj) -> Any:
        try:
            # Pas de read_only : l'export du PDA n'écrit pas les dimensions de la feuille,
            # et openpyxl en lecture seule ne lirait alors que la première colonne.
            workbook = load_workbook(file_obj, data_only=True)
        except Exception:
            raise ManualCountingError("Fichier Excel illisible (.xlsx attendu).")
        sheet = workbook.worksheets[0]
        rows = [list(r) for r in sheet.iter_rows(values_only=True)]
        if not rows:
            raise ManualCountingError("Le fichier est vide.")
        try:
            return self.dispatcher.parse(rows[0], rows[1:])
        except ValueError as exc:
            raise ManualCountingError(str(exc))

    def _resolve(self, assignment, rows: List[ParsedRow]):
        """Lignes du fichier -> données CountingDetail, avec la liste des erreurs par ligne."""
        job_details = self.repository.get_job_details(assignment)
        loc_by_id = {jd.location_id: jd.location for jd in job_details}
        loc_by_ref = {jd.location.location_reference: jd.location for jd in job_details}
        vrac = _is_vrac(assignment.counting)

        by_code = self.repository.products_by_code(r.product_code for r in rows)
        by_barcode = self.repository.products_by_barcode(r.barcode for r in rows if not r.product_code or r.product_code not in by_code)
        by_id = self.repository.products_by_id(r.product_id for r in rows)

        errors: List[str] = []
        warnings: List[str] = []
        merged: "OrderedDict[tuple, Dict[str, Any]]" = OrderedDict()

        for row in rows:
            prefix = f"Ligne {row.row_number}"
            if row.job_reference and row.job_reference != assignment.job.reference:
                errors.append(f"{prefix} : job {row.job_reference} ≠ job sélectionné {assignment.job.reference}.")
                continue
            if row.counting_order and row.counting_order != assignment.counting.order:
                errors.append(f"{prefix} : comptage {row.counting_order} ≠ comptage sélectionné {assignment.counting.order}.")
                continue

            location = loc_by_id.get(row.location_id) if row.location_id else loc_by_ref.get(row.location_reference or '')
            if location is None:
                ref = row.location_reference or row.location_id
                errors.append(f"{prefix} : emplacement « {ref} » absent de ce job pour ce comptage.")
                continue

            try:
                quantity = int(float(str(row.quantity).replace(',', '.')))
            except (TypeError, ValueError):
                errors.append(f"{prefix} : quantité invalide « {row.quantity} ».")
                continue
            if quantity < 0:
                errors.append(f"{prefix} : quantité négative.")
                continue

            product = None
            if not vrac:
                if row.product_id:
                    product = by_id.get(row.product_id)
                elif row.product_code and row.product_code in by_code:
                    product = by_code[row.product_code]
                elif row.barcode:
                    candidates = by_barcode.get(row.barcode, [])
                    if len(candidates) > 1:
                        errors.append(f"{prefix} : code-barres {row.barcode} partagé par {len(candidates)} articles, "
                                      f"article à préciser.")
                        continue
                    product = candidates[0] if candidates else None
                if product is None:
                    ref = row.product_code or row.barcode or row.product_id
                    errors.append(f"{prefix} : article « {ref} » introuvable.")
                    continue

            try:
                dlc = _dlc_value(row.dlc)
            except ValueError as exc:
                errors.append(f"{prefix} : {exc}")
                continue

            key = (location.id, product.id if product else None)
            if key in merged:
                merged[key]['quantity_inventoried'] += quantity
                warnings.append(f"{prefix} : même emplacement et article qu'une ligne précédente, quantités additionnées.")
                continue
            merged[key] = {
                'counting_id': assignment.counting_id,
                'location_id': location.id,
                'assignment_id': assignment.id,
                'quantity_inventoried': quantity,
                'product_id': product.id if product else None,
                'dlc': dlc,
                'n_lot': row.n_lot,
            }
        return list(merged.values()), errors, warnings

    def import_file(self, inventory_id: int, assignment_id: int, file_obj) -> Dict[str, Any]:
        assignment = self._get_assignment(inventory_id, assignment_id)
        if assignment.status == 'TERMINE':
            raise ManualCountingError("Ce comptage est déjà clôturé.")
        parsed = self.read_file(file_obj)
        if not parsed.rows:
            raise ManualCountingError("Aucune ligne de comptage dans le fichier.")

        data, errors, warnings = self._resolve(assignment, parsed.rows)
        result = {
            'format': parsed.format_key,
            'rows_read': len(parsed.rows),
            'errors': errors,
            'warnings': warnings,
            'created': 0,
            'updated': 0,
        }
        if errors:
            # Tout ou rien : rien n'est enregistré tant qu'une ligne est en erreur
            result['success'] = False
            return result

        existing = self.repository.existing_detail_keys(assignment)
        updated = sum(1 for d in data if (d['location_id'], d['product_id']) in existing)

        with transaction.atomic():
            snapshot = self.repository.job_detail_statuses(assignment)
            batch = CountingDetailService().create_counting_details_batch(data, assignment.job_id)
            if not batch.get('success'):
                messages = [e.get('error') if isinstance(e, dict) else str(e) for e in batch.get('errors', [])]
                transaction.set_rollback(True)
                result['errors'] = [m for m in messages if m] or ["Enregistrement refusé."]
                result['success'] = False
                return result
            # Statuts d'emplacement inchangés : le marquage TERMINE reste manuel
            self.repository.restore_job_detail_statuses(assignment, snapshot)

        result['created'] = len(data) - updated
        result['updated'] = updated
        result['success'] = True
        return result

    # ------------------------------------------------------------------ emplacements / clôture
    def mark_terminated(self, inventory_id: int, assignment_id: int, job_detail_ids: Optional[List[int]]) -> int:
        assignment = self._get_assignment(inventory_id, assignment_id)
        if assignment.status == 'TERMINE':
            raise ManualCountingError("Ce comptage est déjà clôturé.")
        return self.repository.mark_job_details_termine(assignment, job_detail_ids)

    def list_personnes(self) -> List[Dict[str, Any]]:
        return [
            {'id': p.id, 'reference': p.reference, 'full_name': p.full_name, 'numero': p.numero}
            for p in self.repository.get_personnes()
        ]

    def close(self, inventory_id: int, assignment_id: int, personnes_ids: List[int]) -> Dict[str, Any]:
        context = self.get_context(inventory_id, assignment_id)
        if context['assignment_status'] == 'TERMINE':
            raise ManualCountingError("Ce comptage est déjà clôturé.")
        if not context['can_close']:
            raise ManualCountingError(
                f"Clôture impossible : {context['locations_terminated']} / {context['locations_total']} "
                f"emplacements terminés."
            )
        # Même clôture que le PDA (synchronisation, PDF, statut du job), sans contrôle de session
        try:
            return AssignmentService().close_job(context['job_id'], assignment_id, personnes_ids=personnes_ids, user_id=None)
        except Exception as exc:
            if exc.__class__.__name__ in ('PersonValidationException', 'InvalidStatusTransitionException'):
                raise ManualCountingError(str(exc))
            raise

"""
PDF des jobs d'inventaire : une feuille par assignment, 40 lignes par feuille.
Tâches PDF asynchrones bloquées (thread perdu) : passées en ERROR.
"""
import re
from datetime import timedelta
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from apps.inventory.models import PdfTask
from apps.inventory.services.pdf_service.service import PDFService
from apps.inventory.services.pdf_task_service import PdfTaskService, STALE_TASK_MESSAGE
from apps.inventory.usecases.inventory_jobs_pdf import InventoryJobsPdfUseCase
from apps.mobile.tests.test_general_sync_nth_counting import GeneralCountingFixture


def _page_count(pdf_bytes: bytes) -> int:
    return len(re.findall(rb'/Type\s*/Page[^s]', pdf_bytes))


class PadRowsTests(SimpleTestCase):

    def test_complete_a_40_lignes(self):
        rows = [{'location': 'L1', 'quantite_physique': ''}] * 6
        padded = PDFService()._pad_rows_to_page(rows, 40)
        self.assertEqual(len(padded), 40)
        self.assertEqual(padded[:6], rows)
        self.assertEqual(padded[6]['quantite_physique'], '')

    def test_garde_la_colonne_dlc(self):
        padded = PDFService()._pad_rows_to_page([{'location': 'L1', 'dlc': ''}], 40)
        self.assertTrue(all('dlc' in row for row in padded))

    def test_page_pleine_inchangee(self):
        rows = [{'location': f'L{i}'} for i in range(40)]
        self.assertEqual(PDFService()._pad_rows_to_page(rows, 40), rows)


@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class InventoryJobsPdfLayoutTests(GeneralCountingFixture):

    def test_une_feuille_par_assignment(self, _pdf):
        # Même job, deux assignments (1er et 2e comptage), 1 emplacement chacun :
        # avant la correction les deux tenaient sur une seule page.
        self._start(1)
        self._start(2)
        # Export par défaut : jobs / assignments PRET ou TRANSFERT
        self.job.status = 'TRANSFERT'
        self.job.save(update_fields=['status'])
        for asg in self.assignments.values():
            asg.status = 'TRANSFERT'
            asg.save(update_fields=['status'])
        result = InventoryJobsPdfUseCase().execute(self.inventory.id)
        pdf = result['pdf_buffer'].getvalue()
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertEqual(_page_count(pdf), 2)


class StalePdfTaskTests(TestCase):

    def _task(self, status, age_minutes):
        task = PdfTask.objects.create(task_type=PdfTask.TYPE_INVENTORY_JOBS_PDF, params={}, status=status)
        PdfTask.objects.filter(id=task.id).update(updated_at=timezone.now() - timedelta(minutes=age_minutes))
        return task

    def test_running_bloquee_passe_en_error(self):
        task = self._task(PdfTask.STATUS_RUNNING, 30)
        task = PdfTaskService().get_pdf_task_by_id(task.id)
        self.assertEqual(task.status, PdfTask.STATUS_ERROR)
        self.assertEqual(task.error_message, STALE_TASK_MESSAGE)

    def test_running_recente_inchangee(self):
        task = self._task(PdfTask.STATUS_RUNNING, 2)
        self.assertEqual(PdfTaskService().get_pdf_task_by_id(task.id).status, PdfTask.STATUS_RUNNING)

    def test_success_jamais_expiree(self):
        task = self._task(PdfTask.STATUS_SUCCESS, 120)
        self.assertEqual(PdfTaskService().get_pdf_task_by_id(task.id).status, PdfTask.STATUS_SUCCESS)


@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class CountedSheetRowsTests(GeneralCountingFixture):
    """Assignment TERMINE : la fiche affiche les quantités saisies (même avec un état de stock)."""

    def _stock(self, product):
        from apps.masterdata.models import Stock
        Stock.objects.create(reference=f'STK-{product.id}', inventory=self.inventory, warehouse=self.warehouse,
                             location=self.location, product=product, quantity_available=None)

    def _rows(self, order):
        from apps.inventory.models import JobDetail
        asg = self.assignments[order]
        asg.refresh_from_db()
        details = list(JobDetail.objects.filter(job=self.job, counting=self.countings[order])
                       .select_related('location'))
        return PDFService()._rows_for_assignment(asg, self.job, self.countings[order], details)

    def test_termine_quantites_saisies_et_stock_non_compte_a_zero(self, _pdf):
        from apps.masterdata.models import Product
        c = Product.objects.create(reference='PRD-C', Internal_Product_Code='CCC', Stock_Unit='U',
                                   Product_Family=self.a.Product_Family)
        self._stock(self.a)
        self._stock(c)  # dans l'état de stock, jamais compté
        self._run(1, [(self.a, 7), (self.b, 5)])
        rows = {r['internal_product_code']: r['quantite_physique'] for r in self._rows(1)}
        self.assertEqual(rows[self.a.Internal_Product_Code], 7)
        self.assertEqual(rows[self.b.Internal_Product_Code], 5)  # compté hors état de stock
        self.assertEqual(rows['CCC'], 0)

    def test_transfert_reste_fiche_vierge(self, _pdf):
        self._stock(self.a)
        self._start(1)
        rows = self._rows(1)
        self.assertTrue(rows)
        self.assertTrue(all(r['quantite_physique'] == '' for r in rows))


class CountingOrdersFilterTests(GeneralCountingFixture):

    def test_repository_filtre_plusieurs_ordres(self):
        from apps.inventory.repositories.pdf_repository import PDFRepository
        for order in (1, 2, 3):
            self._start(order)
        from apps.inventory.models import Assigment
        Assigment.objects.filter(job=self.job).update(status='TRANSFERT')
        self.job.status = 'TRANSFERT'
        self.job.save(update_fields=['status'])
        assignments = PDFRepository().get_assignments_by_inventory(self.inventory, counting_orders=[1, 2])
        self.assertEqual(sorted(a.counting.order for a in assignments), [1, 2])

    def test_parse_counting_orders(self):
        from apps.inventory.views.pdf_views import _parse_counting_orders
        self.assertEqual(_parse_counting_orders({'counting_orders': [2, 1, 2]}), [1, 2])
        self.assertIsNone(_parse_counting_orders({}))
        with self.assertRaises(ValueError):
            _parse_counting_orders({'counting_orders': [0]})


class ExportableStatusesTests(SimpleTestCase):

    def test_statuts_non_termines_acceptes(self):
        from apps.inventory.views.pdf_views import _parse_pdf_export_options
        statuses = ['EN ATTENTE', 'AFFECTE', 'PRET', 'TRANSFERT', 'ENTAME', 'BLOQUE', 'DEBLOQUE']
        _, parsed, _ = _parse_pdf_export_options({'assignment_statuses': statuses})
        self.assertEqual(parsed, statuses)

    def test_statut_inconnu_refuse(self):
        from apps.inventory.views.pdf_views import _parse_pdf_export_options
        with self.assertRaises(ValueError):
            _parse_pdf_export_options({'assignment_statuses': ['INCONNU']})

"""
Saisie manuelle d'un comptage : import du fichier Excel exporté par le PDA (upsert emplacement +
article), emplacements marqués à la main, clôture quand tous les emplacements sont terminés.
"""
import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import Workbook
from rest_framework.test import APIClient

from apps.inventory.models import Assigment, CountingDetail, JobDetail
from apps.inventory.usecases.manual_counting_file_strategies import PdaExportFormatDispatcher
from apps.mobile.tests.test_general_sync_nth_counting import GeneralCountingFixture

ENTRIES_HEADERS = ['#', 'Location', 'Article', 'Barcode', 'Quantity', 'Count date', 'Status']
# Export actuel de l'application (JOB-0002_C3_20261201_114501.xlsx, feuille « Comptage 3 »)
COMPTAGE_HEADERS = ['Job', 'Comptage', 'Emplacement', 'Code-barres', 'Code interne', 'Désignation', 'Quantité',
                    'N° lot', 'DLC', 'N° série', 'Date comptage', 'Synchronisé', 'Erreur de synchronisation',
                    'Référence ligne']


def xlsx(headers, rows, name='JOB-S_1_counting.xlsx'):
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(name, buf.getvalue(),
                              content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


class FormatStrategyTests(SimpleTestCase):

    def test_format_entries(self):
        parsed = PdaExportFormatDispatcher().parse(
            ENTRIES_HEADERS, [[1, 'AAA001001', 'TBA380T3', '611', 4, '24/11/2026 18:09', 'Sync'], [None] * 7])
        self.assertEqual(parsed.format_key, 'entries')
        self.assertEqual(len(parsed.rows), 1)  # ligne vide ignorée
        row = parsed.rows[0]
        self.assertEqual((row.location_reference, row.product_code, row.quantity, row.row_number),
                         ('AAA001001', 'TBA380T3', 4, 2))

    def test_format_donnees(self):
        headers = ['Référence Job', 'Ordre Counting', 'Référence Détail', 'Quantité Inventoriée',
                   'Référence Produit', 'Emplacement', 'DLC', 'N° Lot']
        parsed = PdaExportFormatDispatcher().parse(headers, [['JOB-1', 2, 'CD-1', 7, '40', '12', 'N/A', 'N/A']])
        row = parsed.rows[0]
        self.assertEqual(parsed.format_key, 'donnees')
        self.assertEqual((row.location_id, row.product_id, row.counting_order, row.dlc), (12, 40, 2, None))

    def test_format_comptage(self):
        parsed = PdaExportFormatDispatcher().parse(COMPTAGE_HEADERS, [
            ['JOB-0002', 3, 'LO001A007', '3600000000004', 'LOR-0014', 'Après-shampooing 14', 6, None, None,
             None, '01/12/2026 11:42', 'Oui', None, 'REF_21750498_7'],
            [None] * 14,
        ])
        self.assertEqual(parsed.format_key, 'comptage')
        self.assertEqual(len(parsed.rows), 1)
        row = parsed.rows[0]
        self.assertEqual((row.job_reference, row.counting_order, row.location_reference, row.product_code,
                          row.barcode, row.quantity), ('JOB-0002', 3, 'LO001A007', 'LOR-0014', '3600000000004', 6))

    def test_format_inconnu(self):
        with self.assertRaises(ValueError):
            PdaExportFormatDispatcher().parse(['a', 'b'], [])


@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class ManualCountingApiTests(GeneralCountingFixture):

    def setUp(self):
        super().setUp()
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self._start(1)
        self.asg = self.assignments[1]

    def _url(self, name, **extra):
        kwargs = {'inventory_id': self.inventory.id, 'assignment_id': self.asg.id, **extra}
        return reverse(name, kwargs=kwargs)

    def _import(self, rows, headers=ENTRIES_HEADERS):
        return self.api.post(self._url('manual-counting-import'), {'file': xlsx(headers, rows)}, format='multipart')

    def test_import_cree_les_saisies_sans_terminer_les_emplacements(self, _pdf):
        response = self._import([
            [1, 'AAA001001', self.a.Internal_Product_Code, '', 7, '', 'Sync'],
            [2, 'AAA001001', self.b.Internal_Product_Code, '', 5, '', 'Sync'],
        ])
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['data']['created'], 2)
        qty = dict(CountingDetail.objects.filter(job=self.job, counting=self.countings[1]).values_list('product_id', 'quantity_inventoried'))
        self.assertEqual(qty, {self.a.id: 7, self.b.id: 5})
        # Marquage manuel : l'emplacement reste EN ATTENTE
        self.assertEqual(JobDetail.objects.get(job=self.job, counting=self.countings[1]).status, 'EN ATTENTE')

    def test_upsert_emplacement_article(self, _pdf):
        self._import([[1, 'AAA001001', self.a.Internal_Product_Code, '', 7, '', 'Sync']])
        response = self._import([[1, 'AAA001001', self.a.Internal_Product_Code, '', 9, '', 'Sync']])
        self.assertEqual(response.json()['data']['updated'], 1)
        details = CountingDetail.objects.filter(job=self.job, counting=self.countings[1], product=self.a)
        self.assertEqual(details.count(), 1)
        self.assertEqual(details.get().quantity_inventoried, 9)

    def test_lignes_en_erreur_rien_n_est_enregistre(self, _pdf):
        response = self._import([
            [1, 'AAA001001', self.a.Internal_Product_Code, '', 7, '', 'Sync'],
            [2, 'ZZZ999999', self.a.Internal_Product_Code, '', 1, '', 'Sync'],
            [3, 'AAA001001', 'INCONNU', '', 1, '', 'Sync'],
        ])
        self.assertEqual(response.status_code, 400)
        errors = response.json()['errors']
        self.assertEqual(len(errors), 2)
        self.assertIn('Ligne 3', errors[0])  # ZZZ999999 : absent du job
        self.assertIn('Ligne 4', errors[1])  # article inconnu
        self.assertFalse(CountingDetail.objects.filter(job=self.job, counting=self.countings[1]).exists())

    def test_code_barres_partage_refuse(self, _pdf):
        self.a.Barcode = self.b.Barcode = '3600000000001'
        self.a.save(update_fields=['Barcode'])
        self.b.save(update_fields=['Barcode'])
        response = self._import([[1, 'AAA001001', '', '3600000000001', 3, '', 'Sync']])
        self.assertEqual(response.status_code, 400)
        self.assertIn('partagé', response.json()['errors'][0])

    def test_import_format_comptage_de_l_application(self, _pdf):
        response = self._import([
            [self.job.reference, 1, 'AAA001001', '', self.a.Internal_Product_Code, 'A', 4, None, None, None,
             '01/12/2026 11:42', 'Oui', None, 'REF_1'],
        ], headers=COMPTAGE_HEADERS)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['data']['format'], 'comptage')
        self.assertEqual(CountingDetail.objects.get(job=self.job, counting=self.countings[1]).quantity_inventoried, 4)

    def test_format_comptage_mauvais_job_refuse(self, _pdf):
        response = self._import([
            ['JOB-9999', 1, 'AAA001001', '', self.a.Internal_Product_Code, 'A', 4, None, None, None, '', 'Oui', None, ''],
        ], headers=COMPTAGE_HEADERS)
        self.assertEqual(response.status_code, 400)
        self.assertIn('JOB-9999', response.json()['errors'][0])

    def test_marquer_puis_cloturer(self, _pdf):
        self._import([[1, 'AAA001001', self.a.Internal_Product_Code, '', 7, '', 'Sync']])
        ctx = self.api.get(self._url('manual-counting-assignment')).json()['data']
        self.assertFalse(ctx['can_close'])
        # Clôture refusée tant que tous les emplacements ne sont pas terminés
        refused = self.api.post(self._url('manual-counting-close'), {'personnes_ids': [self.personne.id]}, format='json')
        self.assertEqual(refused.status_code, 400)

        marked = self.api.post(self._url('manual-counting-terminate-locations'), {'all': True}, format='json')
        self.assertEqual(marked.json()['data']['updated'], 1)
        self.assertTrue(self.api.get(self._url('manual-counting-assignment')).json()['data']['can_close'])

        closed = self.api.post(self._url('manual-counting-close'), {'personnes_ids': [self.personne.id]}, format='json')
        self.assertEqual(closed.status_code, 200, closed.content)
        self.assertEqual(Assigment.objects.get(id=self.asg.id).status, 'TERMINE')

    def test_cloture_sans_personne_refusee(self, _pdf):
        self.api.post(self._url('manual-counting-terminate-locations'), {'all': True}, format='json')
        response = self.api.post(self._url('manual-counting-close'), {'personnes_ids': []}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_liste_des_jobs(self, _pdf):
        response = self.api.get(reverse('manual-counting-jobs', kwargs={'inventory_id': self.inventory.id}))
        job = response.json()['data'][0]
        self.assertEqual(job['job_reference'], self.job.reference)
        self.assertEqual(job['assignments'][0]['assignment_id'], self.asg.id)


class RealPdaFileTests(SimpleTestCase):
    """Fichier réel exporté par l'application (dimensions de feuille absentes)."""

    def test_lecture_du_fichier_reel(self):
        import os
        from apps.inventory.services.manual_counting_service import ManualCountingService
        path = os.path.join(os.path.dirname(__file__), 'fixtures', 'pda_export_comptage.xlsx')
        with open(path, 'rb') as fh:
            parsed = ManualCountingService().read_file(fh)
        self.assertEqual(parsed.format_key, 'comptage')
        self.assertEqual([(r.location_reference, r.product_code, r.quantity) for r in parsed.rows],
                         [('LO001A007', 'LOR-0014', 6), ('LO001A012', 'LOR-0012', 2)])
        self.assertEqual({r.job_reference for r in parsed.rows}, {'JOB-0002'})
        self.assertEqual({r.counting_order for r in parsed.rows}, {3})

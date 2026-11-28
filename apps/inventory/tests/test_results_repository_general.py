"""
Résultats d'inventaire (GENERAL) : contenu des lignes agrégées et nombre de requêtes.

Les lignes portent, pour chaque (article, emplacement), l'écart, son résultat final, ses
indicateurs résolu / manuel et le statut de l'assignment du comptage.
"""
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.inventory.models import Assigment, EcartComptage, Job, JobDetail
from apps.inventory.repositories.counting_repository import CountingRepository
from apps.masterdata.models import Product
from apps.mobile.tests.test_general_sync_nth_counting import GeneralCountingFixture


@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class GeneralResultsRepositoryTests(GeneralCountingFixture):

    def _rows(self):
        return CountingRepository().get_inventory_results_by_warehouse(
            inventory_id=self.inventory.id, warehouse_id=self.warehouse.id)

    def test_lignes_portent_ecart_resultat_et_statut(self, _pdf):
        # A : 7 / 7 -> résultat 7 ; B trouvé au 3e (42) -> 0 / 0 / 42, sans résultat
        self._run(1, [(self.a, 7)])
        self._run(2, [(self.a, 7)])
        self._run(3, [(self.b, 42)])
        ecart_a, ecart_b = self._ecart(self.a), self._ecart(self.b)
        EcartComptage.objects.filter(id=ecart_a.id).update(resolved=True, manual_result=True)

        rows = self._rows()
        self.assertTrue(rows)
        for row in rows:
            ecart = ecart_a if row['product_id'] == self.a.id else ecart_b
            ecart.refresh_from_db()
            self.assertEqual(row['ecart_id_alias'], ecart.id, row)
            self.assertEqual(row['final_result_agg'], ecart.final_result, row)
            self.assertEqual(row['resolved_agg'], 1 if ecart.resolved else 0, row)
            self.assertEqual(row['manual_result_agg'], 1 if ecart.manual_result else 0, row)
            status = Assigment.objects.get(
                job_id=row['job_id'], counting__order=row['counting_order_alias']).status
            self.assertEqual(row['assignment_status_alias'], status, row)

        quantities = {(r['product_id'], r['counting_order_alias']): r['total_quantity'] for r in rows}
        self.assertEqual(quantities[(self.b.id, 1)], 0)
        self.assertEqual(quantities[(self.b.id, 3)], 42)
        self.assertEqual(quantities[(self.a.id, 2)], 7)

    def test_ligne_sans_ecart(self, _pdf):
        # 1er comptage seul, pas encore clôturé : pas d'écart -> champs écart vides
        self._start(1)
        self._count(1, [(self.a, 5)])
        EcartComptage.objects.filter(inventory=self.inventory).delete()
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]['ecart_id_alias'])
        self.assertIsNone(rows[0]['final_result_agg'])
        self.assertEqual(rows[0]['assignment_status_alias'], 'ENTAME')

    def _queries_for_results(self, n_articles):
        self.job = Job.objects.create(
            status='ENTAME', warehouse=self.warehouse, inventory=self.inventory, reference=f'JOB-R{n_articles}')
        self.assignments = {}
        products = [
            Product.objects.create(
                reference=f'PRD-R{n_articles}-{i}', Internal_Product_Code=f'R{n_articles}-{i}',
                Stock_Unit='U', Product_Family=self.a.Product_Family)
            for i in range(n_articles)
        ]
        self._run(1, [(p, 5) for p in products])
        self._run(2, [(p, 6) for p in products])
        with CaptureQueriesContext(connection) as ctx:
            rows = self._rows()
        self.assertEqual(len([r for r in rows if r['job_id'] == self.job.id]), 2 * n_articles)
        return len(ctx)

    def test_nombre_de_requetes_ne_croit_pas_avec_le_nombre_d_articles(self, _pdf):
        small = self._queries_for_results(4)
        large = self._queries_for_results(40)
        print(f'\n[perf] résultats : 4 articles = {small} requêtes, 40 articles = {large} requêtes')
        self.assertLessEqual(large, small + 2)
        self.assertLessEqual(large, 4)

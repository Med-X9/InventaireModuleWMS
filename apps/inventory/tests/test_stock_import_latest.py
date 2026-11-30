"""
GET .../warehouses/<wid>/stocks/import/latest/ : dernier import du stock théorique.
Import synchrone -> déduit des stocks présents ; pas de `data` si aucun stock (front : null).
"""
from django.urls import reverse
from rest_framework.test import APIClient

from apps.masterdata.models import Stock, Warehouse
from apps.mobile.tests.test_general_sync_nth_counting import GeneralCountingFixture


class StockImportLatestTests(GeneralCountingFixture):

    def setUp(self):
        super().setUp()
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def _url(self, warehouse_id=None):
        return reverse('stock-import-latest', kwargs={
            'inventory_id': self.inventory.id, 'warehouse_id': warehouse_id or self.warehouse.id})

    def _stock(self, product, warehouse=None):
        Stock.objects.create(reference=f'STK-{Stock.objects.count() + 1}',
                             inventory=self.inventory, warehouse=warehouse or self.warehouse,
                             location=self.location, product=product, quantity_available=None)

    def test_aucun_import_200_data_null(self):
        response = self.api.get(self._url())
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(response.json().get('data'))

    def test_import_existant_tache_completed(self):
        self._stock(self.a)
        self._stock(self.b)
        response = self.api.get(self._url())
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()['data']
        self.assertEqual(data['status'], 'COMPLETED')
        self.assertEqual(data['import_task_id'], 0)
        self.assertEqual((data['total_rows'], data['imported_count']), (2, 2))
        self.assertIsNotNone(data['created_at'])

    def test_filtre_par_magasin(self):
        other = Warehouse.objects.create(
            reference='WH-O', warehouse_name='Autre', warehouse_type='MAGASIN', status='ACTIVE')
        self._stock(self.a, warehouse=other)
        self.assertIsNone(self.api.get(self._url()).json().get('data'))
        self.assertEqual(self.api.get(self._url(other.id)).json()['data']['total_rows'], 1)

    def test_count_by_warehouse_pour_detail_inventaire(self):
        from apps.inventory.repositories.stock_repository import StockRepository
        other = Warehouse.objects.create(
            reference='WH-O2', warehouse_name='Autre', warehouse_type='MAGASIN', status='ACTIVE')
        self._stock(self.a)
        self._stock(self.b)
        self._stock(self.a, warehouse=other)
        with self.assertNumQueries(1):
            counts = StockRepository().count_by_warehouse(self.inventory.id)
        self.assertEqual(counts, {self.warehouse.id: 2, other.id: 1})

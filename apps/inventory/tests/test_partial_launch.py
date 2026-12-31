"""
Lancement GENERAL / MAGASIN avec des emplacements non affectés à un job (couverture partielle).
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.inventory.exceptions import InventoryValidationError
from apps.inventory.models import Counting, Inventory, Job, JobDetail, Setting
from apps.inventory.usecases.inventory_launch_validation import InventoryLaunchValidationUseCase
from apps.inventory.usecases.warehouse_launch_validation import WarehouseLaunchValidationUseCase
from apps.masterdata.models import (
    Account,
    Location,
    LocationType,
    RegroupementEmplacement,
    SousZone,
    Warehouse,
    Zone,
    ZoneType,
)


class PartialLaunchTests(TestCase):
    """3 emplacements dans le magasin ; seuls certains sont affectés à un job."""

    def setUp(self):
        self.account = Account.objects.create(
            reference='ACC-GP', account_name='Compte GP', account_statuts='ACTIVE'
        )
        self.warehouse = Warehouse.objects.create(
            reference='WH-GP', warehouse_name='WH GP', warehouse_type='CENTRAL', status='ACTIVE'
        )
        self.regroupement = RegroupementEmplacement.objects.create(
            account=self.account, warehouse=self.warehouse, nom='Regroupement GP'
        )
        zone_type = ZoneType.objects.create(reference='ZT-GP', type_name='ZT GP', status='ACTIVE')
        zone = Zone.objects.create(
            reference='Z-GP', warehouse=self.warehouse, zone_name='Z GP',
            zone_type=zone_type, zone_status='ACTIVE',
        )
        sous_zone = SousZone.objects.create(
            reference='SZ-GP', sous_zone_name='SZ GP', zone=zone, sous_zone_status='ACTIVE'
        )
        location_type = LocationType.objects.create(reference='LT-GP', name='LT GP')
        self.locations = [
            Location.objects.create(
                reference=f'LOC-GP-{i}', location_reference=f'GP-{i}', sous_zone=sous_zone,
                location_type=location_type, regroupement=self.regroupement, is_active=True,
            )
            for i in range(3)
        ]

    def _inventory(self, inventory_type='GENERAL'):
        inventory = Inventory.objects.create(
            reference=f'INV-{inventory_type}', label=f'Inv {inventory_type}',
            inventory_type=inventory_type, status='EN PREPARATION', date=timezone.now(),
        )
        self.setting = Setting.objects.create(
            reference=f'SET-{inventory_type}', account=self.account, warehouse=self.warehouse,
            inventory=inventory, status='EN ATTENTE',
        )
        Counting.objects.create(
            reference=f'CNT-{inventory_type}', order=1, count_mode='en vrac', inventory=inventory
        )
        return inventory

    def _job(self, inventory, locations, status='PRET', reference='JOB-GP'):
        job = Job.objects.create(
            reference=reference, inventory=inventory, warehouse=self.warehouse, status=status
        )
        for i, location in enumerate(locations):
            JobDetail.objects.create(reference=f'{reference}-{i}', job=job, location=location)
        return job

    def _validate_both(self, inventory):
        """Résultats des deux points d'entrée : inventaire complet et par magasin."""
        return [
            InventoryLaunchValidationUseCase().validate(inventory.id),
            WarehouseLaunchValidationUseCase().validate(inventory.id, self.warehouse.id),
        ]

    def _assert_both_refuse(self, inventory, text):
        with self.assertRaisesRegex(InventoryValidationError, text):
            InventoryLaunchValidationUseCase().validate(inventory.id)
        with self.assertRaisesRegex(InventoryValidationError, text):
            WarehouseLaunchValidationUseCase().validate(inventory.id, self.warehouse.id)

    def test_partial_is_allowed_with_info(self):
        for inventory_type in ('GENERAL', 'MAGASIN'):
            with self.subTest(inventory_type):
                inventory = self._inventory(inventory_type)
                self._job(inventory, self.locations[:1], reference=f'J-{inventory_type}')
                for result in self._validate_both(inventory):
                    self.assertTrue(result['success'])
                    self.assertTrue(any(m.startswith('2 emplacement(s)') for m in result['infos']))

    def test_full_coverage_has_no_missing_info(self):
        inventory = self._inventory()
        self._job(inventory, self.locations)
        for result in self._validate_both(inventory):
            self.assertFalse(any('aucun job' in m for m in result['infos']))

    def test_without_any_location_is_refused(self):
        for inventory_type in ('GENERAL', 'MAGASIN'):
            with self.subTest(inventory_type):
                self._assert_both_refuse(self._inventory(inventory_type), 'Au moins un emplacement')

    def test_with_job_not_ready_is_refused(self):
        for inventory_type in ('GENERAL', 'MAGASIN'):
            with self.subTest(inventory_type):
                inventory = self._inventory(inventory_type)
                self._job(inventory, self.locations[:1], reference=f'J1-{inventory_type}')
                self._job(inventory, self.locations[1:2], status='EN ATTENTE', reference=f'J2-{inventory_type}')
                self._assert_both_refuse(inventory, 'PRET')

    def test_api_launches_partial(self):
        client = APIClient()
        client.force_authenticate(
            get_user_model().objects.create_user(username='gp', password='x', type='Web')
        )
        for inventory_type in ('GENERAL', 'MAGASIN'):
            with self.subTest(inventory_type):
                inventory = self._inventory(inventory_type)
                self._job(inventory, self.locations[:1], reference=f'J-{inventory_type}')
                response = client.post(
                    f'/web/api/inventory/{inventory.id}/warehouse/{self.warehouse.id}/launch/'
                )
                self.assertEqual(response.status_code, 200, response.content)
                self.assertIn('2 emplacement(s)', response.content.decode())
                inventory.refresh_from_db()
                self.setting.refresh_from_db()
                self.assertEqual((inventory.status, self.setting.status), ('EN REALISATION', 'LANCEE'))
                # Libère le compte : un seul inventaire en cours à la fois
                Inventory.objects.filter(id=inventory.id).update(status='CLOTURE')

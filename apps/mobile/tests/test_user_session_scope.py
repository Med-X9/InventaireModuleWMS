"""PDA : emplacements limités aux magasins de la session, stocks aux emplacements de ses jobs."""
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.inventory.models import Assigment, Counting, Inventory, Job, JobDetail, Setting
from apps.masterdata.models import (
    Account, Location, LocationType, SousZone, Stock, Warehouse, Zone, ZoneType,
)
from apps.mobile.repositories.user_repository import UserRepository
from apps.mobile.services.user_service import UserService


class UserSessionScopeTestCase(TestCase):
    def setUp(self):
        self.account = Account.objects.create(account_name="ANM", account_statuts="ACTIVE")
        self.inventory = Inventory.objects.create(
            reference="INV-1", label="inv", date=date.today(),
            inventory_type="MAGASIN", status="EN REALISATION",
        )
        self.counting = Counting.objects.create(
            reference="CNT-1", inventory=self.inventory, order=1, count_mode="par article",
        )
        zone_type = ZoneType.objects.create(type_name="Stockage", status="ACTIVE")
        location_type = LocationType.objects.create(name="Général")
        self.jobs = {}
        for n, name in enumerate(("Rabat", "Agadir")):
            warehouse = Warehouse.objects.create(
                warehouse_name=name, warehouse_type="CENTRAL", status="ACTIVE")
            Setting.objects.create(
                reference=f"SET-{n}", inventory=self.inventory, warehouse=warehouse, account=self.account)
            zone = Zone.objects.create(
                zone_name=name, warehouse=warehouse, zone_type=zone_type, zone_status="ACTIVE")
            sous_zone = SousZone.objects.create(
                sous_zone_name=name, zone=zone, sous_zone_status="ACTIVE")
            self.jobs[name] = Job.objects.create(
                reference="JOB-0001", status="TRANSFERT", warehouse=warehouse, inventory=self.inventory)
            # Même code dans les deux magasins
            for i in range(3):
                location = Location.objects.create(
                    location_reference=f"1011010{i}", sous_zone=sous_zone, location_type=location_type)
                Stock.objects.create(
                    reference=f"{name}-{i}", location=location, inventory=self.inventory, warehouse=warehouse)
                if i < 2:  # le 3e emplacement n'est dans aucun job
                    JobDetail.objects.create(
                        reference=f"JD-{n}-{i}", location=location, job=self.jobs[name], counting=self.counting)
        self.user = get_user_model().objects.create_user(
            username="equipe-1025", password="x", type="Mobile", compte=self.account)
        self.repository = UserRepository()

    def assign(self, name):
        Assigment.objects.create(
            reference=f"ASS-{name}", status="TRANSFERT", job=self.jobs[name],
            counting=self.counting, session=self.user)

    def warehouses(self, rows):
        return {loc.sous_zone.zone.warehouse.warehouse_name for loc in rows}

    def test_only_warehouse_of_session(self):
        self.assign("Rabat")
        locations = self.repository.get_locations_by_user_account(self.user.id)
        stocks = self.repository.get_stocks_by_user_account(self.user.id)
        self.assertEqual((len(locations), self.warehouses(locations)), (3, {"Rabat"}))
        self.assertEqual(
            (len(stocks), {s.warehouse.warehouse_name for s in stocks}), (2, {"Rabat"}))

    def test_session_on_two_warehouses(self):
        self.assign("Rabat")
        self.assign("Agadir")
        self.assertEqual(len(self.repository.get_locations_by_user_account(self.user.id)), 6)
        self.assertEqual(len(self.repository.get_stocks_by_user_account(self.user.id)), 4)

    def test_without_assignment(self):
        self.assertEqual(len(self.repository.get_locations_by_user_account(self.user.id)), 6)
        self.assertEqual(self.repository.get_stocks_by_user_account(self.user.id), [])

    def test_finished_inventory_ignored(self):
        self.assign("Rabat")
        Inventory.objects.filter(id=self.inventory.id).update(status="TERMINE")
        self.assertEqual(self.repository.get_stocks_by_user_account(self.user.id), [])

    def test_query_count_does_not_grow_with_rows(self):
        self.assign("Rabat")
        service = UserService()
        with self.assertNumQueries(4):
            self.assertEqual(len(service.get_user_stocks(self.user.id)["data"]["stocks"]), 2)
        with self.assertNumQueries(5):
            self.assertEqual(len(service.get_user_locations(self.user.id)["data"]["locations"]), 3)

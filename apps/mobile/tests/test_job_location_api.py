"""Tests : ajout d'un emplacement à un job depuis le mobile."""
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.inventory.models import Assigment, Counting, Inventory, Job, JobDetail
from apps.masterdata.models import (
    Account, Location, LocationType, RegroupementEmplacement, SousZone, Warehouse, Zone, ZoneType,
)
from apps.users.models import UserApp


class JobLocationApiTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        operateur = Group.objects.get_or_create(name='operateur')[0]
        cls.user = UserApp.objects.create_user(username='pda1', type='Mobile', password='x')
        cls.user2 = UserApp.objects.create_user(username='pda2', type='Mobile', password='x')
        cls.user.groups.add(operateur)
        cls.user2.groups.add(operateur)
        account = Account.objects.create(reference='ACC-T', account_name='Compte', account_statuts='ACTIVE')
        cls.zone_type = ZoneType.objects.create(reference='ZT-T', type_name='Type', status='ACTIVE')
        cls.location_type = LocationType.objects.create(reference='LT-T', name='Type')
        cls.warehouse, cls.sous_zone = cls._warehouse('1')
        cls.other_warehouse, cls.other_sous_zone = cls._warehouse('2')
        cls.regroupement = RegroupementEmplacement.objects.create(
            account=account, warehouse=cls.warehouse, nom='R1')
        cls.inventory = cls._inventory('INV-1')
        cls.countings = [cls._counting(cls.inventory, order) for order in (1, 2)]
        cls.job = cls._job(cls.inventory, 'JOB-0001')
        cls.other_job = cls._job(cls.inventory, 'JOB-0002')
        cls.assignment, cls.assignment2 = [
            Assigment.objects.create(
                reference=f'ASS-{c.order}', job=cls.job, counting=c, session=user, status='ENTAME')
            for c, user in zip(cls.countings, (cls.user, cls.user2))
        ]
        cls.location = cls._location('A-01')
        cls._detail(cls.job, cls.location, cls.countings[0])
        cls._detail(cls.job, cls.location, cls.countings[1])

    @classmethod
    def _warehouse(cls, suffix):
        warehouse = Warehouse.objects.create(
            reference=f'WH-{suffix}', warehouse_name=f'W{suffix}', warehouse_type='CENTRAL', status='ACTIVE')
        zone = Zone.objects.create(
            reference=f'Z-{suffix}', warehouse=warehouse, zone_name='Z',
            zone_type=cls.zone_type, zone_status='ACTIVE')
        return warehouse, SousZone.objects.create(
            reference=f'SZ-{suffix}', sous_zone_name='SZ', zone=zone, sous_zone_status='ACTIVE')

    @classmethod
    def _location(cls, name, sous_zone=None, **kwargs):
        return Location.objects.create(
            location_reference=name, sous_zone=sous_zone or cls.sous_zone,
            location_type=cls.location_type, regroupement=cls.regroupement, **kwargs)

    @staticmethod
    def _inventory(reference):
        return Inventory.objects.create(
            reference=reference, label=reference, date=timezone.now(),
            status='EN REALISATION', inventory_type='GENERAL')

    @staticmethod
    def _counting(inventory, order):
        return Counting.objects.create(
            reference=f'CNT-{inventory.id}-{order}', inventory=inventory, order=order,
            count_mode='en vrac', entry_quantity=True)

    @classmethod
    def _job(cls, inventory, reference):
        return Job.objects.create(
            reference=reference, inventory=inventory, warehouse=cls.warehouse, status='ENTAME')

    @staticmethod
    def _detail(job, location, counting):
        return JobDetail.objects.create(
            reference=JobDetail().generate_reference('JBD'), job=job, location=location,
            counting=counting, status='EN ATTENTE')

    def _post(self, reference, assignment=None, user=None, job_id=None):
        client = APIClient()
        client.force_authenticate(user or self.user)
        return client.post(
            reverse('mobile:mobile_job_add_location', args=[job_id or self.job.id]),
            {'location_reference': reference, 'assignment_id': (assignment or self.assignment).id},
            format='json',
        )

    def _orders(self, name):
        return list(
            JobDetail.objects.filter(job=self.job, location__location_reference=name)
            .order_by('counting__order').values_list('counting__order', flat=True))

    def _assert_error(self, response, status_code, error_type):
        self.assertEqual(response.status_code, status_code, response.data)
        self.assertEqual(response.data['error_type'], error_type)

    def test_unknown_location_is_created_and_added_to_both_countings(self):
        response = self._post('  NEW-01 ')
        self.assertEqual(response.status_code, 201, response.data)
        data = response.data['data']
        location = Location.objects.get(location_reference='NEW-01')
        self.assertTrue(data['location_created'])
        self.assertEqual(data['location_web_id'], location.id)
        self.assertEqual(data['counting_web_id'], self.countings[0].id)
        self.assertEqual(data['status'], 'EN ATTENTE')
        self.assertEqual(location.sous_zone, self.sous_zone)
        self.assertEqual(location.regroupement, self.regroupement)
        self.assertEqual(self._orders('NEW-01'), [1, 2])

    def test_existing_unassigned_location_is_reused(self):
        location = self._location('B-01', is_active=False)
        response = self._post('b-01')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data['data']['location_created'])
        self.assertEqual(response.data['data']['location_web_id'], location.id)
        self.assertEqual(response.data['data']['location_reference'], 'B-01')
        location.refresh_from_db()
        self.assertTrue(location.is_active)

    def test_location_of_another_job_is_refused(self):
        self._detail(self.other_job, self._location('C-01'), self.countings[0])
        response = self._post('C-01')
        self._assert_error(response, 409, 'LOCATION_ALREADY_ASSIGNED')
        self.assertEqual(response.data['job_reference'], 'JOB-0002')
        self.assertEqual(self._orders('C-01'), [])

    def test_location_used_in_another_inventory_is_accepted(self):
        inventory = self._inventory('INV-2')
        self._detail(self._job(inventory, 'JOB-0001'), self._location('D-01'), self._counting(inventory, 1))
        self.assertEqual(self._post('D-01').status_code, 201)

    def test_same_reference_in_another_warehouse_is_not_reused(self):
        foreign = self._location('E-01', sous_zone=self.other_sous_zone)
        response = self._post('E-01')
        self.assertTrue(response.data['data']['location_created'])
        self.assertNotEqual(response.data['data']['location_web_id'], foreign.id)

    def test_repeated_call_is_idempotent(self):
        first, second = self._post('NEW-02'), self._post('NEW-02')
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.data['data']['web_id'], second.data['data']['web_id'])
        self.assertFalse(second.data['data']['added'])
        self.assertEqual(self._orders('NEW-02'), [1, 2])

    def test_terminated_counting_does_not_receive_the_location(self):
        Assigment.objects.filter(pk=self.assignment.pk).update(status='TERMINE')
        response = self._post('NEW-03', assignment=self.assignment2, user=self.user2)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self._orders('NEW-03'), [2])

    def test_refusals(self):
        self._assert_error(self._post('X', job_id=999999), 404, 'JOB_NOT_FOUND')
        self._assert_error(self._post('X', job_id=self.other_job.id), 404, 'ASSIGNMENT_NOT_FOUND')
        self._assert_error(self._post('X', assignment=self.assignment2), 403, 'USER_NOT_ASSIGNED')
        self._assert_error(self._post('   '), 400, 'VALIDATION_ERROR')
        self._assert_error(self._post('X' * 31), 400, 'VALIDATION_ERROR')
        Assigment.objects.filter(pk=self.assignment.pk).update(status='TERMINE')
        self._assert_error(self._post('X'), 409, 'JOB_LOCATION_NOT_ALLOWED')
        Assigment.objects.filter(pk=self.assignment.pk).update(status='ENTAME')
        Inventory.objects.filter(pk=self.inventory.pk).update(status='TERMINE')
        self._assert_error(self._post('X'), 409, 'JOB_LOCATION_NOT_ALLOWED')
        self.assertFalse(Location.objects.filter(location_reference='X').exists())

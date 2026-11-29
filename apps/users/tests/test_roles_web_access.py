"""Rôles admin / superviseur / direction / operateur : politiques, jeton de connexion, middleware."""
import base64
import json

from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.users.models import UserApp
from apps.users.roles import get_primary_role, get_user_roles
from apps.users.web_access.dispatcher import WebAccessPolicyDispatcher

D = WebAccessPolicyDispatcher()


class WebAccessPolicyTests(SimpleTestCase):

    def test_admin_tout(self):
        p = D.get_policy('admin')
        self.assertTrue(p.allows('DELETE', 'inventory-delete', '/web/api/inventory/1/delete/'))

    def test_sans_role_acces_complet(self):
        self.assertIsNone(D.get_policy(None))

    def test_direction_monitoring_et_kpis_en_lecture(self):
        p = D.get_policy('direction')
        self.assertTrue(p.allows('GET', 'kpi-nombre-jobs-total', '/web/api/x/'))
        self.assertTrue(p.allows('GET', 'inv-kpi-taux-jobs-termines-1er-comptage', '/web/api/x/'))
        self.assertTrue(p.allows('GET', 'inventory-warehouse-monitoring', '/web/api/x/'))
        self.assertTrue(p.allows('GET', 'inventory-list', '/web/api/inventory/'))
        self.assertTrue(p.allows('GET', None, '/masterdata/api/warehouses/'))
        self.assertFalse(p.allows('POST', 'kpi-nombre-jobs-total', '/web/api/x/'))
        self.assertFalse(p.allows('GET', 'inventory-warehouse-results', '/web/api/x/'))
        self.assertFalse(p.allows('GET', 'job-launch-counting', '/web/api/x/'))
        self.assertFalse(p.allows('POST', None, '/masterdata/api/warehouses/'))

    def test_direction_aucune_ecriture(self):
        p = D.get_policy('direction')
        for method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            for name, path in (
                ('inventory-detail', '/web/api/inventory/1/detail/'),
                ('kpi-nombre-jobs-total', '/web/api/x/'),
                ('inventory-warehouse-monitoring', '/web/api/x/'),
                ('inventory-create', '/web/api/inventory/create/'),
                (None, '/masterdata/api/warehouses/'),
            ):
                self.assertFalse(p.allows(method, name, path), (method, name))

    def test_superviseur_terrain_sans_administration(self):
        p = D.get_policy('superviseur')
        self.assertTrue(p.allows('POST', 'job-launch-counting', '/web/api/x/'))
        self.assertTrue(p.allows('GET', 'inventory-warehouse-results', '/web/api/x/'))
        self.assertTrue(p.allows('GET', None, '/masterdata/api/warehouses/'))
        for name in ('inventory-create', 'inventory-delete', 'stock-import', 'inventory-close', 'users-import'):
            self.assertFalse(p.allows('POST', name, '/web/api/x/'), name)
        self.assertFalse(p.allows('POST', None, '/masterdata/api/warehouses/'))

    def test_operateur_mobile_seulement(self):
        p = D.get_policy('operateur')
        self.assertTrue(p.allows('PATCH', 'ecart-comptage-update-final-result', '/web/api/x/'))
        self.assertFalse(p.allows('GET', 'inventory-list', '/web/api/inventory/'))


def _jwt_payload(token: str) -> dict:
    part = token.split('.')[1]
    return json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))


class RolesIntegrationTests(TestCase):

    def _user(self, username, *roles, superuser=False):
        user = UserApp.objects.create_user(username=username, type='Web', password='Passw0rd!x')
        if superuser:
            user.is_superuser = True
            user.is_staff = True
            user.save()
        for role in roles:
            user.groups.add(Group.objects.get_or_create(name=role)[0])
        return user

    def _login(self, username):
        return self.client.post(
            reverse('users:token_obtain_pair'),
            {'username': username, 'password': 'Passw0rd!x'},
            content_type='application/json',
        )

    def _auth(self, username):
        return {'HTTP_AUTHORIZATION': f"Bearer {self._login(username).json()['access']}"}

    def test_groupes_crees_par_migration(self):
        names = set(Group.objects.values_list('name', flat=True))
        self.assertTrue({'admin', 'superviseur', 'direction', 'operateur'} <= names)

    def test_roles_et_priorite(self):
        self.assertEqual(get_user_roles(self._user('multi', 'direction', 'superviseur')), ['superviseur', 'direction'])
        self.assertEqual(get_primary_role(self._user('root', superuser=True)), 'admin')
        self.assertIsNone(get_primary_role(self._user('legacy')))

    def test_jeton_contient_les_roles(self):
        self._user('dir1', 'direction')
        response = self._login('dir1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['roles'], ['direction'])
        self.assertEqual(_jwt_payload(response.json()['access'])['roles'], ['direction'])

    def test_operateur_refuse_au_web(self):
        self._user('op1', 'operateur')
        self.assertEqual(self._login('op1').status_code, 403)

    def test_direction_refusee_sur_les_resultats(self):
        self._user('dir2', 'direction')
        url = reverse('inventory-warehouse-results', kwargs={'inventory_id': 1, 'warehouse_id': 1})
        self.assertEqual(self.client.get(url, **self._auth('dir2')).status_code, 403)

    def test_direction_autorisee_sur_liste_et_kpi(self):
        self._user('dir3', 'direction')
        auth = self._auth('dir3')
        self.assertNotEqual(self.client.get(reverse('inventory-list'), **auth).status_code, 403)
        kpi = reverse('kpi-nombre-jobs-total', kwargs={'inventory_id': 1, 'warehouse_id': 1})
        self.assertNotEqual(self.client.get(kpi, **auth).status_code, 403)
        # le rafraîchissement du jeton reste possible
        self.assertNotEqual(self.client.post(reverse('users:token_refresh'), {}, content_type='application/json', **auth).status_code, 403)

    def test_utilisateur_sans_role_inchange(self):
        self._user('legacy2')
        url = reverse('inventory-warehouse-results', kwargs={'inventory_id': 1, 'warehouse_id': 1})
        self.assertNotEqual(self.client.get(url, **self._auth('legacy2')).status_code, 403)

    def test_superviseur_refuse_creation_inventaire(self):
        self._user('sup1', 'superviseur')
        response = self.client.post(reverse('inventory-create'), {}, content_type='application/json', **self._auth('sup1'))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json().get('role'), 'superviseur')

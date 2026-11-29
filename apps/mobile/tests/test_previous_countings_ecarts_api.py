"""
API mobile : CountingDetail du 1er et du 2e comptage en écart, pour les jobs de la session
au N-ième comptage.
"""
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.inventory.models import Assigment, JobDetail
from apps.mobile.tests.test_general_sync_nth_counting import GeneralCountingFixture
from apps.mobile.usecases.previous_counting_ecart_strategies import (
    EnVracPreviousCountingEcartStrategy,
    GeneralPreviousCountingEcartStrategy,
)
from apps.users.models import UserApp


def _detail(id_, order, location_id, product_id, qty):
    return SimpleNamespace(
        id=id_, reference=f'CD-{id_}', counting=SimpleNamespace(order=order), quantity_inventoried=qty,
        location_id=location_id, location=SimpleNamespace(location_reference=f'L{location_id}'),
        product_id=product_id,
        product=SimpleNamespace(reference=f'P{product_id}', Barcode=None, Internal_Product_Code=f'P{product_id}',
                                Short_Description=None) if product_id else None,
        dlc=None, n_lot=None,
    )


class StrategyTests(SimpleTestCase):

    def test_general_article_emplacement(self):
        first = [_detail(1, 1, 10, 100, 7), _detail(2, 1, 10, 200, 5)]
        second = [_detail(3, 2, 10, 100, 7), _detail(4, 2, 10, 200, 3), _detail(5, 2, 10, 300, 2)]
        lines = GeneralPreviousCountingEcartStrategy().build_lines(first, second)
        by_product = {line['product_id']: line for line in lines}
        self.assertEqual(set(by_product), {200, 300})  # 100 : 7 = 7 -> pas d'écart
        self.assertEqual((by_product[200]['quantity_1'], by_product[200]['quantity_2']), (5, 3))
        self.assertEqual(by_product[300]['quantity_1'], 0)  # absent du 1er -> 0
        self.assertEqual([d['id'] for d in by_product[200]['counting_details_1']], [2])

    def test_en_vrac_par_emplacement(self):
        first = [_detail(1, 1, 10, 100, 4), _detail(2, 1, 10, 200, 3), _detail(3, 1, 11, 100, 5)]
        second = [_detail(4, 2, 10, None, 7), _detail(5, 2, 11, None, 6)]
        lines = EnVracPreviousCountingEcartStrategy().build_lines(first, second)
        self.assertEqual([line['location_id'] for line in lines], [11])  # L10 : 7 = 7
        self.assertEqual((lines[0]['quantity_1'], lines[0]['quantity_2']), (5, 6))


@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class PreviousCountingsApiTests(GeneralCountingFixture):

    def setUp(self):
        super().setUp()
        self.user.groups.add(Group.objects.get_or_create(name='operateur')[0])
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def _url(self, inventory_id=None):
        return reverse('mobile:mobile_previous_countings_ecarts',
                       kwargs={'inventory_id': inventory_id or self.inventory.id})

    def _prepare_third(self):
        # A : 7 / 7 (pas d'écart) ; B : 5 / 3 (écart) -> 3e comptage lancé pour la session
        self._run(1, [(self.a, 7), (self.b, 5)])
        self._run(2, [(self.a, 7), (self.b, 3)])
        self._start(3)

    def test_lignes_en_ecart_du_job_de_la_session(self, _pdf):
        self._prepare_third()
        response = self.api.get(self._url())
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()['data']
        self.assertEqual(data['ecart_mode'], 'article_emplacement')
        self.assertEqual(data['count'], 1)
        job = data['jobs'][0]
        self.assertEqual((job['job_id'], job['counting_order']), (self.job.id, 3))
        self.assertEqual([line['product_id'] for line in job['lines']], [self.b.id])
        line = job['lines'][0]
        self.assertEqual((line['quantity_1'], line['quantity_2'], line['ecart']), (5, 3, -2))
        self.assertEqual(line['counting_details_1'][0]['quantity_inventoried'], 5)
        self.assertEqual(line['counting_details_2'][0]['counting_order'], 2)

    def test_jobs_d_une_autre_session_exclus(self, _pdf):
        self._prepare_third()
        other = UserApp.objects.create_user(username='autre_pda', type='Mobile', password='x')
        Assigment.objects.filter(job=self.job, counting__order=3).update(session=other)
        self.assertEqual(self.api.get(self._url()).json()['data']['count'], 0)

    def test_emplacement_non_recompte_exclu(self, _pdf):
        self._prepare_third()
        JobDetail.objects.filter(job=self.job, counting=self.countings[3]).delete()
        job = self.api.get(self._url()).json()['data']['jobs'][0]
        self.assertEqual(job['lines'], [])

    def test_filtre_counting_order(self, _pdf):
        self._prepare_third()
        self.assertEqual(self.api.get(self._url(), {'counting_order': 4}).json()['data']['count'], 0)
        self.assertEqual(self.api.get(self._url(), {'counting_order': 3}).json()['data']['count'], 1)
        self.assertEqual(self.api.get(self._url(), {'counting_order': 2}).status_code, 400)

    def test_inventaire_inexistant(self, _pdf):
        self.assertEqual(self.api.get(self._url(inventory_id=999999)).status_code, 404)

    def test_sans_groupe_mobile_refuse(self, _pdf):
        self.user.groups.clear()
        self.assertEqual(self.api.get(self._url()).status_code, 403)

"""
GENERAL : synchronisation à la clôture d'un assignment.

- 1er / 2e : les lignes absentes d'un comptage sont créées à 0.
- 3e, 4e, ... N-ième : même logique, comparé aux comptages précédents.
- Le résultat final se calcule dans l'ordre des comptages, pas dans l'ordre de création
  des séquences (un 0 créé après coup pour un comptage précédent n'est pas la « dernière »
  quantité).
"""
from unittest.mock import patch

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.inventory.models import (
    Assigment, ComptageSequence, Counting, CountingDetail, EcartComptage, Inventory, Job, JobDetail,
    Personne,
)
from apps.masterdata.models import (
    Account, Family, Location, LocationType, Product, SousZone, Warehouse, Zone, ZoneType,
)
from apps.mobile.services.assignment_service import AssignmentService
from apps.mobile.services.counting_detail_service import CountingDetailService
from apps.mobile.usecases.counting_sync_dispatcher import CountingSyncDispatcher
from apps.users.models import UserApp


class GeneralCountingFixture(TestCase):
    """Inventaire GENERAL, un emplacement, deux articles : lancement / saisie / clôture des comptages."""

    @classmethod
    def setUpTestData(cls):
        cls.user = UserApp.objects.create_user(username='pda_sync', type='Mobile', password='x')
        account = Account.objects.create(reference='ACC-S', account_name='Compte', account_statuts='ACTIVE')
        cls.warehouse = Warehouse.objects.create(
            reference='WH-S', warehouse_name='Magasin S', warehouse_type='MAGASIN', status='ACTIVE')
        zone_type = ZoneType.objects.create(reference='ZT-S', type_name='Zone type', status='ACTIVE')
        zone = Zone.objects.create(
            reference='ZN-S', warehouse=cls.warehouse, zone_name='Zone', zone_type=zone_type, zone_status='ACTIVE')
        sous_zone = SousZone.objects.create(
            reference='SZ-S', sous_zone_name='Sous zone', zone=zone, sous_zone_status='ACTIVE')
        location_type = LocationType.objects.create(reference='LT-S', name='Type')
        cls.location = Location.objects.create(
            reference='LOC-S', location_reference='AAA001001', sous_zone=sous_zone, location_type=location_type)
        family = Family.objects.create(
            reference='FAM-S', family_name='Famille', compte=account, family_status='ACTIVE')
        cls.a = Product.objects.create(
            reference='PRD-A', Internal_Product_Code='WITT-0903511A01T', Stock_Unit='U', Product_Family=family)
        cls.b = Product.objects.create(
            reference='PRD-B', Internal_Product_Code='TBA380T3', Stock_Unit='U', Product_Family=family)
        cls.personne = Personne.objects.create(reference='PER-S', full_name='Agent', numero='0600000000')

    def setUp(self):
        self.inventory = Inventory.objects.create(
            label='T', date=timezone.now(), status='EN REALISATION',
            inventory_type='GENERAL', reference='INV-GEN-S')
        self.countings = {}
        for order in range(1, 6):
            counting = Counting(
                inventory=self.inventory, order=order, count_mode='par article', entry_quantity=True)
            counting.reference = counting.generate_reference(Counting.REFERENCE_PREFIX)
            counting.save()
            self.countings[order] = counting
        self.job = Job.objects.create(
            status='ENTAME', warehouse=self.warehouse, inventory=self.inventory, reference='JOB-S')
        self.assignments = {}

    # ------------------------------------------------------------------ helpers
    def _start(self, order):
        """Lance le comptage `order` sur le job (JobDetail + assignment)."""
        jd = JobDetail(location=self.location, job=self.job, counting=self.countings[order], status='EN ATTENTE')
        jd.reference = jd.generate_reference(JobDetail.REFERENCE_PREFIX)
        jd.save()
        asg = Assigment(job=self.job, counting=self.countings[order], session=self.user, status='ENTAME')
        asg.reference = asg.generate_reference(Assigment.REFERENCE_PREFIX)
        asg.save()
        self.assignments[order] = asg

    def _count(self, order, lines):
        """Saisie mobile : lines = [(produit, quantité)]."""
        data = [
            dict(counting_id=self.countings[order].id, location_id=self.location.id,
                 assignment_id=self.assignments[order].id, quantity_inventoried=qty, product_id=p.id)
            for p, qty in lines
        ]
        if data:
            result = CountingDetailService().create_counting_details_batch(data, self.job.id)
            self.assertFalse(result.get('errors'), result.get('errors'))

    def _close(self, order):
        JobDetail.objects.filter(job=self.job, counting=self.countings[order]).update(status='TERMINE')
        return AssignmentService().close_job(
            self.job.id, self.assignments[order].id, personnes_ids=[self.personne.id], user_id=self.user.id)

    def _run(self, order, lines):
        self._start(order)
        self._count(order, lines)
        return self._close(order)

    def _ecart(self, product):
        ecarts = list(EcartComptage.objects.filter(
            inventory=self.inventory,
            counting_sequences__counting_detail__product=product,
        ).distinct())
        self.assertEqual(len(ecarts), 1, f'un seul écart attendu pour {product}, trouvé {len(ecarts)}')
        return ecarts[0]

    def _quantities_by_order(self, product):
        return list(
            ComptageSequence.objects.filter(ecart_comptage=self._ecart(product))
            .order_by('counting_detail__counting__order')
            .values_list('counting_detail__counting__order', 'quantity')
        )

    def _qty(self, order, product):
        return CountingDetail.objects.get(
            job=self.job, counting=self.countings[order], product=product).quantity_inventoried



@patch('apps.inventory.services.pdf_task_service.enqueue_job_assignment_pdf_task',
       side_effect=Exception('pdf désactivé en test'))
class GeneralNthCountingSyncTests(GeneralCountingFixture):

    # ------------------------------------------------------------------ 1er / 2e
    def test_1er_2e_cree_les_lignes_manquantes_a_zero(self, _pdf):
        self._run(1, [(self.a, 9)])
        self._run(2, [(self.b, 4)])
        self.assertEqual(self._qty(2, self.a), 0)
        self.assertEqual(self._qty(1, self.b), 0)
        self.assertIsNone(self._ecart(self.a).final_result)
        self.assertIsNone(self._ecart(self.b).final_result)

    def test_1er_2e_egaux_donnent_le_resultat(self, _pdf):
        self._run(1, [(self.a, 7)])
        self._run(2, [(self.a, 7)])
        self.assertEqual(self._ecart(self.a).final_result, 7)

    # ------------------------------------------------------------------ N-ième
    def test_3e_article_deja_compte_absent_au_3e_vaut_zero(self, _pdf):
        self._run(1, [(self.a, 9)])
        self._run(2, [(self.a, 0)])
        self._run(3, [])
        self.assertEqual(self._qty(3, self.a), 0)
        self.assertEqual(self._ecart(self.a).final_result, 0)

    def test_3e_article_nouveau_reste_sans_resultat(self, _pdf):
        # 1er = 2e = 7 pour A ; B trouvé seulement au 3e (42)
        self._run(1, [(self.a, 7)])
        self._run(2, [(self.a, 7)])
        self._run(3, [(self.b, 42)])
        self.assertEqual(self._qty(1, self.b), 0)
        self.assertEqual(self._qty(2, self.b), 0)
        self.assertEqual(self._quantities_by_order(self.b), [(1, 0), (2, 0), (3, 42)])
        # 0, 0, 42 : pas de consensus -> 4e comptage (avant la correction : 0)
        self.assertIsNone(self._ecart(self.b).final_result)

    def _b_found_at_third(self):
        self._run(1, [(self.a, 7)])
        self._run(2, [(self.a, 7)])
        self._run(3, [(self.b, 42)])

    def test_4e_egal_au_3e_donne_le_resultat(self, _pdf):
        self._b_found_at_third()
        self._run(4, [(self.b, 42)])
        self.assertEqual(self._ecart(self.b).final_result, 42)

    def test_4e_different_du_3e_passe_au_5e(self, _pdf):
        self._b_found_at_third()
        self._run(4, [(self.b, 7)])
        self.assertIsNone(self._ecart(self.b).final_result)
        self._run(5, [(self.b, 7)])
        self.assertEqual(self._ecart(self.b).final_result, 7)

    def test_4e_non_compte_donne_zero(self, _pdf):
        self._b_found_at_third()
        self._run(4, [])
        self.assertEqual(self._qty(4, self.b), 0)
        self.assertEqual(self._ecart(self.b).final_result, 0)

    # ------------------------------------------------------------------ dispatcher
    def test_dispatcher_choisit_la_strategie_selon_le_comptage(self, _pdf):
        dispatcher = CountingSyncDispatcher()
        self.assertEqual(dispatcher.get_strategy(self.inventory, 1).strategy_key(), 'first_second')
        self.assertEqual(dispatcher.get_strategy(self.inventory, 2).strategy_key(), 'first_second')
        self.assertEqual(dispatcher.get_strategy(self.inventory, 3).strategy_key(), 'nth')
        self.assertEqual(dispatcher.get_strategy(self.inventory, 5).strategy_key(), 'nth')

    def test_strategie_retournee_dans_le_resultat_de_cloture(self, _pdf):
        self._run(1, [(self.a, 7)])
        result = self._run(2, [(self.a, 7)])
        self.assertEqual(result['counting_detail_sync']['strategy'], 'first_second')
        result = self._run(3, [(self.a, 7)])
        self.assertEqual(result['counting_detail_sync']['strategy'], 'nth')

    # ------------------------------------------------------------------ numéros de séquence
    def test_numeros_de_sequence_uniques_par_ecart(self, _pdf):
        self._b_found_at_third()
        self._run(4, [(self.b, 7)])
        for product in (self.a, self.b):
            numbers = list(
                ComptageSequence.objects.filter(ecart_comptage=self._ecart(product))
                .values_list('sequence_number', flat=True)
            )
            self.assertEqual(sorted(numbers), list(range(1, len(numbers) + 1)), product)
            ecart = self._ecart(product)
            self.assertEqual(ecart.total_sequences, len(numbers))
            self.assertEqual(ecart.stopped_sequence, max(numbers))

    # ------------------------------------------------------------------ performance
    def _queries_for_second_close(self, n_articles):
        """Nombre de requêtes de la clôture du 2e comptage pour un job de n articles."""
        self.job = Job.objects.create(
            status='ENTAME', warehouse=self.warehouse, inventory=self.inventory, reference=f'JOB-Q{n_articles}')
        self.assignments = {}
        products = [
            Product.objects.create(
                reference=f'PRD-Q{n_articles}-{i}', Internal_Product_Code=f'Q{n_articles}-{i}',
                Stock_Unit='U', Product_Family=self.a.Product_Family)
            for i in range(n_articles)
        ]
        self._run(1, [(p, 5) for p in products])
        self._start(2)
        # la moitié des articles absente du 2e -> lignes à 0 à créer
        self._count(2, [(p, 6) for p in products[: n_articles // 2]])
        JobDetail.objects.filter(job=self.job, counting=self.countings[2]).update(status='TERMINE')
        with CaptureQueriesContext(connection) as ctx:
            AssignmentService().close_job(
                self.job.id, self.assignments[2].id, personnes_ids=[self.personne.id], user_id=self.user.id)
        return len(ctx)

    def test_nombre_de_requetes_ne_croit_pas_avec_le_nombre_d_articles(self, _pdf):
        small = self._queries_for_second_close(4)
        large = self._queries_for_second_close(40)
        print(f'\n[perf] clôture 2e comptage : 4 articles = {small} requêtes, 40 articles = {large} requêtes')
        self.assertLess(large - small, 15)

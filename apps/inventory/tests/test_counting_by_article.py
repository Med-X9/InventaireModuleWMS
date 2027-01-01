from django.test import TestCase

from apps.inventory.models import Inventory
from apps.inventory.usecases.counting_by_article import CountingByArticle


class CountingByArticleGuideTest(TestCase):
    """L'option « Guide article » (show_product) du web doit arriver jusqu'au PDA."""

    def test_show_product_est_enregistre(self):
        inventory = Inventory.objects.create(
            reference='INV-TEST', label='Test', date='2027-01-01T00:00:00Z',
            status='EN PREPARATION', inventory_type='GENERAL',
        )
        for order, guide in ((1, True), (2, False)):
            counting = CountingByArticle().create_counting({
                'inventory_id': inventory.id, 'order': order,
                'count_mode': 'par article', 'show_product': guide,
            })
            counting.refresh_from_db()
            self.assertEqual(counting.show_product, guide)

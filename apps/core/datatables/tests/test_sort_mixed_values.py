"""Tri d'une liste dont une colonne mélange nombres, textes et valeurs vides."""
from django.test import SimpleTestCase

from apps.core.datatables.engines import SortEngine
from apps.core.datatables.models import SortModelItem


class SortMixedValuesTest(SimpleTestCase):
    def _sort(self, values, direction):
        engine = SortEngine({'emplacement': 'location'})
        sort_model = [SortModelItem.from_dict({'colId': 'emplacement', 'sort': direction})]
        rows = engine.apply_sorting([{'location': v} for v in values], sort_model)
        return [row['location'] for row in rows]

    def test_numeric_and_text_codes_asc(self):
        self.assertEqual(
            self._sort(['RECEPTION', '1012', None, '101-1-2', '9'], 'asc'),
            [None, '9', '1012', '101-1-2', 'RECEPTION'],
        )

    def test_numeric_and_text_codes_desc(self):
        self.assertEqual(
            self._sort(['9', None, 'RECEPTION', '1012'], 'desc'),
            [None, 'RECEPTION', '1012', '9'],
        )

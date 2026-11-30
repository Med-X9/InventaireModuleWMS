"""Suivi par équipe : temps passé par job entre l'entame et la fin du comptage."""
from datetime import datetime, timedelta, timezone as dt_tz
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.inventory.services.team_tracking_service import job_duration

T0 = datetime(2026, 11, 30, 8, 0, tzinfo=dt_tz.utc)


def _a(status, entame=None, termine=None, manuel=None):
    return SimpleNamespace(status=status, entame_date=entame, termine_date=termine, termine_manuelle_date=manuel)


class JobDurationTests(SimpleTestCase):

    def test_termine(self):
        self.assertEqual(job_duration(_a('TERMINE', T0, T0 + timedelta(minutes=58, seconds=13))), (3493, False))

    def test_termine_manuellement(self):
        self.assertEqual(job_duration(_a('TERMINE', T0, None, T0 + timedelta(hours=2))), (7200, False))

    def test_entame_en_cours(self):
        now = T0 + timedelta(minutes=30)
        self.assertEqual(job_duration(_a('ENTAME', T0), now), (1800, True))

    def test_non_entame(self):
        self.assertEqual(job_duration(_a('EN ATTENTE')), (None, False))

    def test_termine_sans_date_de_fin(self):
        self.assertEqual(job_duration(_a('TERMINE', T0)), (None, False))

    def test_jamais_negatif(self):
        self.assertEqual(job_duration(_a('TERMINE', T0, T0 - timedelta(seconds=5))), (0, False))

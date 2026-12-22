"""Unit tests for centralized UTC normalization and asset online threshold."""

from datetime import datetime, timedelta, timezone
import unittest

from core.time_utils import AGENT_ONLINE_SECONDS, is_agent_online, naive_utc, utc_timestamp


class TimeUtilsTestCase(unittest.TestCase):
    def test_online_threshold_constant(self) -> None:
        self.assertEqual(AGENT_ONLINE_SECONDS, 90)

    def test_is_agent_online_variants(self) -> None:
        now = datetime(2026, 12, 7, 12, 0, 0)
        self.assertFalse(is_agent_online(None, now))
        self.assertTrue(is_agent_online(now - timedelta(seconds=90), now))
        self.assertFalse(is_agent_online(now - timedelta(seconds=91), now))

        aware_recent = (now - timedelta(seconds=30)).replace(tzinfo=timezone.utc)
        self.assertTrue(is_agent_online(aware_recent, now))

        wita = timezone(timedelta(hours=8))
        aware_wita = (now - timedelta(seconds=45)).replace(tzinfo=timezone.utc).astimezone(wita)
        self.assertTrue(is_agent_online(aware_wita, now))
        self.assertIsNone(naive_utc(None))

    def test_utc_timestamp_naive_vs_aware(self) -> None:
        dt_naive = datetime(2026, 12, 22, 9, 0, 0)
        dt_aware = datetime(2026, 12, 22, 9, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(utc_timestamp(dt_naive), dt_aware.timestamp())
        self.assertEqual(utc_timestamp(dt_aware), dt_aware.timestamp())
        self.assertIsNone(utc_timestamp(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)

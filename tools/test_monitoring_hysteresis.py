"""Unit tests for multi-packet ICMP parsing, gateway caching, and monitoring hysteresis."""

import asyncio
from datetime import datetime
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from services import probe_service, snmp_service


class ProbeHysteresisTestCase(unittest.TestCase):
    def setUp(self) -> None:
        probe_service._DEGRADED_STREAKS.clear()
        snmp_service._ND_STREAKS.clear()
        snmp_service._GW_CACHE.clear()
        snmp_service._GW_LOCKS.clear()

    def test_parse_ping_avg_ms(self) -> None:
        sample = (
            "PING 8.8.8.8 (8.8.8.8) 56(84) bytes of data.\n"
            "64 bytes from 8.8.8.8: icmp_seq=1 ttl=118 time=36.8 ms\n"
            "64 bytes from 8.8.8.8: icmp_seq=3 ttl=118 time=40.2 ms\n"
            "\n--- 8.8.8.8 ping statistics ---\n"
            "3 packets transmitted, 2 received, 33.3333% packet loss, time 402ms\n"
            "rtt min/avg/max/mdev = 36.800/38.500/40.200/1.700 ms\n"
        )
        self.assertAlmostEqual(probe_service._parse_ping_avg_ms(sample), 38.5)
        self.assertIsNone(probe_service._parse_ping_avg_ms("100% packet loss"))

    def test_nd_streak_active_requires_three_consecutive_samples(self) -> None:
        self.assertFalse(snmp_service._streak_active(10, "nd_gateway_down", True))
        self.assertFalse(snmp_service._streak_active(10, "nd_gateway_down", True))
        self.assertTrue(snmp_service._streak_active(10, "nd_gateway_down", True))

        # Single healthy sample resets streak
        self.assertFalse(snmp_service._streak_active(10, "nd_gateway_down", False))
        self.assertFalse(snmp_service._streak_active(10, "nd_gateway_down", True))

    def test_gateway_icmp_deduplicates_concurrent_checks(self) -> None:
        mock_probe = AsyncMock(
            return_value=probe_service.ProbeResult(status="up", latency_ms=22.4)
        )

        async def _run() -> list[tuple[str, float | None]]:
            with patch.object(snmp_service, "execute_probe", mock_probe):
                return await asyncio.gather(
                    snmp_service._check_gateway_icmp("8.8.8.8"),
                    snmp_service._check_gateway_icmp("8.8.8.8"),
                    snmp_service._check_gateway_icmp("8.8.8.8"),
                    snmp_service._check_gateway_icmp("8.8.8.8"),
                    snmp_service._check_gateway_icmp("8.8.8.8"),
                )

        results = asyncio.run(_run())
        self.assertEqual(mock_probe.await_count, 1)
        self.assertEqual(results, [("up", 22.4)] * 5)

    def test_probe_degraded_requires_consecutive_threshold(self) -> None:
        probe = MagicMock()
        probe.id = 99
        probe.name = "Portal Test"
        probe.target = "https://example.test"
        probe.environment = "production_core"
        probe.server_id = None
        probe.status = "up"
        probe.consecutive_threshold = 2
        probe.consecutive_failures = 0
        probe.consecutive_successes = 0
        probe.latency_threshold_ms = 1000
        probe.uptime_24h = 100.0

        added_objects: list[object] = []

        def _query_side_effect(model):
            q = MagicMock()
            name = getattr(model, "__name__", "")
            if name == "ProbeTarget":
                q.filter.return_value.first.return_value = probe
            elif name == "ServerProblem":
                q.filter.return_value.first.return_value = None
                q.filter.return_value.all.return_value = []
            else:
                q.filter.return_value.all.return_value = [("up",)]
            return q

        db = MagicMock()
        db.query.side_effect = _query_side_effect
        db.add.side_effect = added_objects.append

        now = datetime(2026, 12, 15, 11, 0, 0)
        degraded_res = probe_service.ProbeResult(status="degraded", latency_ms=1150.0, status_code=200)

        # 1st spike: should NOT mark degraded or open ServerProblem
        probe_service.record_probe_execution(db, 99, degraded_res, now)
        self.assertEqual(probe.status, "up")
        self.assertFalse(any(type(o).__name__ == "ServerProblem" for o in added_objects))

        # 2nd consecutive spike: SHOULD mark degraded and open ServerProblem
        probe_service.record_probe_execution(db, 99, degraded_res, now)
        self.assertEqual(probe.status, "degraded")
        self.assertTrue(any(type(o).__name__ == "ServerProblem" for o in added_objects))

        # Recovery: resets streak
        up_res = probe_service.ProbeResult(status="up", latency_ms=120.0, status_code=200)
        probe_service.record_probe_execution(db, 99, up_res, now)
        self.assertEqual(probe.status, "up")
        self.assertNotIn(99, probe_service._DEGRADED_STREAKS)


if __name__ == "__main__":
    unittest.main(verbosity=2)

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agent.self_healing_agent import parse_ping_output


class TestTelemetryParsing(unittest.TestCase):
    def test_healthy_ping_output(self):
        sample = (
            "5 packets transmitted, 5 received, 0% packet loss, time 804ms\n"
            "rtt min/avg/max/mdev = 0.120/0.250/0.410/0.090 ms"
        )
        loss, avg_rtt = parse_ping_output(sample)
        self.assertEqual(loss, 0.0)
        self.assertAlmostEqual(avg_rtt, 0.25)

    def test_high_latency_and_partial_loss(self):
        sample = (
            "5 packets transmitted, 4 received, 20% packet loss, time 1200ms\n"
            "rtt min/avg/max/mdev = 138.4/152.6/169.1/11.2 ms"
        )
        loss, avg_rtt = parse_ping_output(sample)
        self.assertEqual(loss, 20.0)
        self.assertAlmostEqual(avg_rtt, 152.6)

    def test_total_packet_loss(self):
        sample = "5 packets transmitted, 0 received, 100% packet loss, time 4050ms\n"
        loss, avg_rtt = parse_ping_output(sample)
        self.assertEqual(loss, 100.0)
        self.assertEqual(avg_rtt, 9999.0)


if __name__ == "__main__":
    unittest.main()
"""Fixed-window parsing of iperf 2.1 per-second CSV reports (fixtures captured from iperf 2.1.9)."""

import unittest

from experiment_metrics import parse_iperf_csv_window


# TCP at 8 Mbps into a 5 Mbps HTB, -t 4 -i 1: both summaries stretch to 5.9 s while the queue drains.
TCP_CLIENT = """\
20261210093834,10.9.0.1,37234,10.9.0.2,5001,1,0.0-1.0,1053244,8425952
20261210093835,10.9.0.1,37234,10.9.0.2,5001,1,1.0-2.0,1044900,8359200
20261210093836,10.9.0.1,37234,10.9.0.2,5001,1,2.0-3.0,1053000,8424000
20261210093837,10.9.0.1,37234,10.9.0.2,5001,1,3.0-4.0,1044900,8359200
20261210093837,10.9.0.1,37234,10.9.0.2,5001,1,4.0-5.9,8100,33915
20261210093838,10.9.0.1,37234,10.9.0.2,5001,1,0.0-5.9,4204144,5690292
"""
TCP_SERVER = """\
20261210093834,10.9.0.1,37234,10.9.0.2,5001,1,0.0-1.0,624340,4994720
20261210093835,10.9.0.1,37234,10.9.0.2,5001,1,1.0-2.0,1246820,9974560
20261210093836,10.9.0.1,37234,10.9.0.2,5001,1,2.0-3.0,577752,4622016
20261210093837,10.9.0.1,37234,10.9.0.2,5001,1,3.0-4.0,586440,4691520
20261210093838,10.9.0.1,37234,10.9.0.2,5001,1,4.0-5.0,586440,4691520
20261210093838,10.9.0.1,37234,10.9.0.2,5001,1,5.0-5.9,582352,5164480
20261210093838,10.9.0.1,37234,10.9.0.2,5001,1,0.0-5.9,4204144,5698517
"""
UDP_CLIENT = """\
20261210093852,10.9.0.1,59352,10.9.0.2,5001,1,0.0-1.0,743820,5950560,0.000,0,506,0.000,0
20261210093853,10.9.0.1,59352,10.9.0.2,5001,1,1.0-2.0,574770,4598160,0.000,0,391,0.000,0
20261210093854,10.9.0.1,59352,10.9.0.2,5001,1,2.0-3.0,643860,5150880,0.000,0,438,0.000,0
20261210093855,10.9.0.1,59352,10.9.0.2,5001,1,3.0-4.0,552720,4421760,0.000,0,376,0.000,0
20261210093854,10.9.0.1,59352,10.9.0.2,5001,1,0.0-4.0,2518110,5007620,-nan,0,-1,-0.000,0
"""
# Edited capture: 1.0-2.0 now reports 10 lost datagrams and 2.0-3.0 is empty, to cover loss and starvation.
UDP_SERVER = """\
20261210093852,10.9.0.1,59352,10.9.0.2,5001,1,0.0-1.0,610050,4880400,8.681,0,415,0.000,0
20261210093853,10.9.0.1,59352,10.9.0.2,5001,1,1.0-2.0,607110,4856880,3.887,10,413,2.421,0
20261210093854,10.9.0.1,59352,10.9.0.2,5001,1,2.0-3.0,0,0,0.000,0,0,0.000,0
20261210093855,10.9.0.1,59352,10.9.0.2,5001,1,3.0-4.0,607110,4856880,3.066,0,413,0.000,0
20261210093854,10.9.0.1,59352,10.9.0.2,5001,1,0.0-4.1,2518110,4866407,3.872,0,1713,0.000,0
"""
ENDPOINTS = dict(expected_addresses=("10.9.0.1", "10.9.0.2"),
                 expected_server_address="10.9.0.2", expected_server_port=5001)


class IperfWindowTests(unittest.TestCase):
    def test_tcp_sender_and_receiver_share_the_window(self):
        sender = parse_iperf_csv_window(TCP_CLIENT, 4, role="sender", **ENDPOINTS)
        receiver = parse_iperf_csv_window(TCP_SERVER, 4, **ENDPOINTS)
        self.assertEqual(4196044, sender.transferred_bytes)  # drain report excluded
        self.assertEqual(3035352, receiver.transferred_bytes)  # 4.0-5.9 excluded
        self.assertEqual((0.0, 4.0), (receiver.interval_start_s, receiver.interval_end_s))
        self.assertAlmostEqual(3035352 * 8 / 4 / 1e6, receiver.throughput_mbps)

    def test_udp_receiver_sums_loss_and_keeps_empty_seconds(self):
        value = parse_iperf_csv_window(UDP_SERVER, 4, protocol="udp", **ENDPOINTS)
        self.assertEqual(1824270, value.transferred_bytes)
        self.assertEqual((10, 1241), (value.lost_datagrams, value.total_datagrams))
        self.assertAlmostEqual(100 * 10 / 1241, value.loss_pct)
        self.assertAlmostEqual((8.681 + 3.887 + 3.066) / 3, value.jitter_ms)

    def test_udp_sender_ignores_nan_summary_and_has_no_loss_fields(self):
        value = parse_iperf_csv_window(UDP_CLIENT, 4, protocol="udp", role="sender", **ENDPOINTS)
        self.assertEqual(2515170, value.transferred_bytes)
        self.assertIsNone(value.jitter_ms)

    def test_rejects_reports_that_do_not_cover_the_window(self):
        with self.assertRaisesRegex(ValueError, "do not cover"):
            parse_iperf_csv_window(TCP_SERVER, 10)
        gap = "".join(line + "\n" for line in TCP_SERVER.splitlines() if ",1.0-2.0," not in line)
        with self.assertRaisesRegex(ValueError, "do not cover"):
            parse_iperf_csv_window(gap, 4)
        legacy_summary_only = TCP_SERVER.splitlines()[-1]
        with self.assertRaisesRegex(ValueError, "do not cover"):
            parse_iperf_csv_window(legacy_summary_only, 4)

    def test_rejects_mixed_connections_and_wrong_endpoints(self):
        mixed = TCP_SERVER.replace("37234,10.9.0.2,5001,1,1.0-2.0", "40000,10.9.0.2,5001,1,1.0-2.0")
        with self.assertRaisesRegex(ValueError, "more than one connection"):
            parse_iperf_csv_window(mixed, 4)
        with self.assertRaisesRegex(ValueError, "receiver endpoint"):
            parse_iperf_csv_window(TCP_SERVER, 4, expected_server_address="10.9.0.2",
                                   expected_server_port=5002)

    def test_udp_receiver_without_datagrams_is_unavailable(self):
        empty = "".join(
            "20261210093852,10.9.0.1,59352,10.9.0.2,5001,1,{}-{}.0,0,0,0.000,0,0,0.000,0\n".format(
                f"{second}.0", second + 1)
            for second in range(4)
        )
        with self.assertRaisesRegex(ValueError, "No UDP datagrams"):
            parse_iperf_csv_window(empty, 4, protocol="udp")


if __name__ == "__main__":
    unittest.main()

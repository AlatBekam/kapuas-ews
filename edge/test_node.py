"""Uji unit node edge (tanpa broker/DB). Jalankan dari folder edge: python -m unittest -v"""
import tempfile
import unittest
from pathlib import Path

import node


class AlertLevelTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(node.alert_level_for(399.9), 0)
        self.assertEqual(node.alert_level_for(400.0), 1)
        self.assertEqual(node.alert_level_for(449.9), 1)
        self.assertEqual(node.alert_level_for(450.0), 2)
        self.assertEqual(node.alert_level_for(500.0), 3)


class MessageContractTest(unittest.TestCase):
    def test_fields_and_types(self):
        msg = node.make_message("node01", 123, 412.54, 87.2, 1)
        self.assertEqual(set(msg), {"msg_id", "node_id", "seq", "ts_utc", "type",
                                    "water_level_cm", "battery_pct", "alert_level", "simulated"})
        self.assertEqual(msg["type"], "alarm")
        self.assertEqual(msg["water_level_cm"], 412.5)
        self.assertTrue(msg["simulated"])
        self.assertTrue(msg["ts_utc"].endswith("Z"))

    def test_msg_id_unique_between_telemetry_and_alarm(self):
        safe = node.make_message("node01", 7, 350.0, 90.0, 0)
        alarm = node.make_message("node01", 7, 410.0, 90.0, 1)
        self.assertEqual(safe["type"], "telemetry")
        self.assertEqual(safe["msg_id"], "node01-000007")
        self.assertEqual(alarm["msg_id"], "node01-000007-alarm")
        self.assertNotEqual(safe["msg_id"], alarm["msg_id"])


class BufferTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "buf.sqlite"

    def tearDown(self):
        self._tmp.cleanup()

    def _enqueue(self, buf, seq, level):
        buf.enqueue(node.make_message("node01", seq, 200.0 + level, 90.0, level))

    def test_priority_alarm_then_newest(self):
        buf = node.Buffer(self.path)
        self._enqueue(buf, 1, 0)   # telemetry lama
        self._enqueue(buf, 2, 0)   # telemetry baru
        self._enqueue(buf, 3, 2)   # alarm
        order = []
        while (row := buf.next_pending()) is not None:
            order.append((row[1], row[0]))
            buf.ack(row[0])
        buf.close()
        self.assertEqual([k for k, _ in order], ["alarm", "telemetry", "telemetry"])
        self.assertEqual([m for _, m in order], ["node01-000003-alarm", "node01-000002", "node01-000001"])

    def test_capacity_drops_oldest_telemetry_keeps_alarm(self):
        buf = node.Buffer(self.path, max_buffer=3)
        self._enqueue(buf, 1, 2)         # alarm tertua
        for seq in range(2, 8):          # banjir telemetry
            self._enqueue(buf, seq, 0)
        self.assertLessEqual(buf.pending_count(), 3)
        self.assertEqual(buf.next_pending()[1], "alarm")
        buf.close()

    def test_seq_persists_across_reopen(self):
        buf = node.Buffer(self.path)
        first = buf.next_seq()
        self._enqueue(buf, first, 0)
        buf.close()
        buf2 = node.Buffer(self.path)
        self.assertEqual(buf2.next_seq(), first + 1)
        buf2.close()


if __name__ == "__main__":
    unittest.main()

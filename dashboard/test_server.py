"""Uji validasi parameter API tanpa DB. Jalankan: python -m unittest discover -s dashboard"""
import unittest

from server import RADIUS, ZONE, int_param


class IntParamTest(unittest.TestCase):
    def test_default_when_missing(self):
        self.assertEqual(int_param("", RADIUS), 1000)
        self.assertEqual(int_param("radius=500", ZONE), 5000)   # parameter lain diabaikan

    def test_valid_value(self):
        self.assertEqual(int_param("radius=2500", RADIUS), 2500)
        self.assertEqual(int_param("zone=10000", ZONE), 10000)

    def test_rejects_out_of_range_and_non_numbers(self):
        for qs in ["radius=50", "radius=99999", "radius=abc", "radius=1000;DROP TABLE facilities"]:
            with self.assertRaises(ValueError, msg=qs):
                int_param(qs, RADIUS)
        with self.assertRaises(ValueError):
            int_param("zone=500", ZONE)


if __name__ == "__main__":
    unittest.main()

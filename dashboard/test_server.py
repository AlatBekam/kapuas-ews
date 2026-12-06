"""Uji validasi parameter API tanpa DB. Jalankan: python -m unittest discover -s dashboard"""
import unittest

from server import RADIUS_DEFAULT, parse_radius


class RadiusTest(unittest.TestCase):
    def test_default_when_missing(self):
        self.assertEqual(parse_radius(""), RADIUS_DEFAULT)

    def test_valid_value(self):
        self.assertEqual(parse_radius("radius=2500"), 2500)

    def test_rejects_out_of_range_and_non_numbers(self):
        for qs in ["radius=50", "radius=99999", "radius=abc", "radius=1000;DROP TABLE facilities"]:
            with self.assertRaises(ValueError, msg=qs):
                parse_radius(qs)


if __name__ == "__main__":
    unittest.main()

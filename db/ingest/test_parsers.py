"""Uji parser tanpa jaringan dan tanpa DB. Jalankan: python -m unittest discover -s db/ingest"""
import datetime as dt
import unittest

from big_villages import parse_villages
from bmkg_forecast import ADM4_RE, parse_bmkg
from open_meteo_flood import parse_flood
from osm_facilities import parse_facilities
from osm_flood_zone_sim import river_multiline

# Bentuk respons disalin dari permintaan nyata 6 Des 2026 (array dipotong).
FLOOD = {"latitude": 0.825, "longitude": 112.925,
         "daily": {"time": ["2026-12-05", "2026-12-06", "2026-12-07"], "river_discharge": [923.7, 930.1, None]}}

BMKG = {"lokasi": {"adm4": "31.71.03.1001"},
        "data": [{"lokasi": {}, "cuaca": [
            [{"utc_datetime": "2026-12-06 07:00:00", "t": 32, "hu": 58, "tp": 0.5, "weather_desc": "Cerah"}],
            [{"utc_datetime": "2026-12-07 00:00:00", "t": 25, "hu": 90, "tp": 3.2, "weather_desc": "Hujan Ringan"},
             {"t": 26}],  # entri tanpa waktu harus dilewati
        ]}]}


class ParserTest(unittest.TestCase):
    def test_flood_marks_today_and_later_as_forecast(self):
        rows = parse_flood(FLOOD, dt.date(2026, 12, 6))
        self.assertEqual([r[2] for r in rows], [False, True, True])
        self.assertIsNone(rows[2][1])  # nilai kosong tetap NULL, tidak diisi karangan

    def test_flood_api_error_raises(self):
        with self.assertRaises(ValueError):
            parse_flood({"error": True, "reason": "invalid"}, dt.date(2026, 12, 6))

    def test_bmkg_flattens_nested_lists_in_utc(self):
        rows = parse_bmkg(BMKG, "31.71.03.1001")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][1], dt.datetime(2026, 12, 6, 7, tzinfo=dt.timezone.utc))
        self.assertEqual(rows[1][4], 3.2)

    def test_river_multiline_keeps_only_named_river_in_lon_lat(self):
        payload = {"elements": [
            {"tags": {"name": "Sungai Kapuas"}, "geometry": [{"lat": 0.86, "lon": 112.90}, {"lat": 0.87, "lon": 112.91}]},
            {"tags": {"name": "Sungai Sibau"}, "geometry": [{"lat": 0.9, "lon": 112.9}, {"lat": 0.91, "lon": 112.92}]},
            {"tags": {"name": "Sungai Kapuas"}, "geometry": [{"lat": 0.88, "lon": 112.93}]},  # 1 titik: bukan garis
        ]}
        geo = river_multiline(payload, "Sungai Kapuas")
        self.assertEqual(geo["coordinates"], [[[112.90, 0.86], [112.91, 0.87]]])
        with self.assertRaises(ValueError):
            river_multiline({"elements": []}, "Sungai Kapuas")

    def test_facilities_node_and_way_center(self):
        payload = {"elements": [
            {"type": "node", "id": 1, "lat": 0.87, "lon": 112.93, "tags": {"amenity": "hospital", "name": "RSUD"}},
            {"type": "way", "id": 2, "center": {"lat": 0.86, "lon": 112.92}, "tags": {"amenity": "school"}},
            {"type": "way", "id": 3, "tags": {"amenity": "school"}},           # tanpa center: dilewati
            {"type": "node", "id": 4, "lat": 0.8, "lon": 112.9, "tags": {"amenity": "cafe"}},  # bukan kategori
        ]}
        self.assertEqual(parse_facilities(payload), [
            ("node/1", "RSUD", "hospital", 112.93, 0.87),
            ("way/2", None, "school", 112.92, 0.86),
        ])

    def test_villages_use_kdepum_and_reject_bad_codes(self):
        poly = {"type": "Polygon", "coordinates": [[[112.9, 0.8], [113.0, 0.8], [113.0, 0.9], [112.9, 0.8]]]}
        ok = {"features": [{"properties": {"KDEPUM": "61.06.01.2013", "WADMKD": "Banua Tanga", "WADMKC": "Putussibau Utara"}, "geometry": poly}]}
        rows = parse_villages(ok)
        self.assertEqual(rows[0][:3], ("61.06.01.2013", "Banua Tanga", "Putussibau Utara"))
        bad = {"features": [{"properties": {"KDEPUM": "61.06.01"}, "geometry": poly}]}
        with self.assertRaises(ValueError):
            parse_villages(bad)
        with self.assertRaises(ValueError):
            parse_villages({"exceededTransferLimit": True, "features": []})

    def test_adm4_validation(self):
        self.assertTrue(ADM4_RE.match("61.06.01.2001"))
        for bad in ["61.06.01", "61.06.01.2001; DROP TABLE x", "6106012001"]:
            self.assertFalse(ADM4_RE.match(bad))


if __name__ == "__main__":
    unittest.main()

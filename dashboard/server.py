"""API kecil + penyaji file statis untuk dashboard Command Center (Peran 3).

Hanya membaca dari DB sendiri (db-cloud); browser tidak pernah memanggil Open API langsung (brief R4).
Pakai http.server bawaan Python supaya tidak menambah dependensi.

Jalankan (dari folder kapuas-ews): python dashboard/server.py   lalu buka http://localhost:8080
Endpoint:
  GET /api/overview            status sumber, pembacaan node terakhir, prediksi terakhir, debit
  GET /api/map                 layer peta (GeoJSON): titik sungai, node, zona genangan, fasilitas
  GET /api/priority?radius=m   fasilitas dalam radius meter dari zona genangan (kueri 2 di db/queries.sql)
  GET /api/villages?zone=m     desa di zona waspada (kueri 3) dan desa beririsan genangan (kueri 1), plus hujan 24 jam BMKG
  GET /api/rain                prakiraan hujan BMKG 24 jam ke depan untuk seluruh desa (peta pewarnaan)
"""
import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "db" / "ingest"))
from common import connect  # noqa: E402  (koneksi DB yang sama dengan worker ingest)

HOST = "127.0.0.1"   # hanya bisa diakses dari laptop ini
PORT = int(os.environ.get("DASHBOARD_PORT", "8080"))   # 8000 sering dipakai svchost di Windows
RADIUS = ("radius", 1000, 100, 5000)     # (nama, default, min, maks) jarak fasilitas ke genangan, meter
ZONE = ("zone", 5000, 1000, 20000)        # radius zona waspada dari titik pantau, meter
# Ambang debit persentil ke-90 data latih GloFAS 1997-2026 (Peran 1, docs/temuan-peran1.md); statistik, bukan ambang resmi.
# ponytail: konstanta di sini karena skema belum punya kolom ambang debit; pindah ke DB bila Peran 1 mengubah ambang.
DISCHARGE_THRESHOLD_M3S = 1098.01

OVERVIEW_SQL = """
SELECT json_build_object(
  'generated_utc', now(),
  'sources', (SELECT coalesce(json_agg(s ORDER BY s.source), '[]') FROM source_status s),
  'nodes', (SELECT coalesce(json_agg(json_build_object(
              'node_id', n.node_id, 'name', n.name, 'simulated', n.simulated,
              'ts_utc', r.ts_utc, 'water_level_cm', r.water_level_cm,
              'battery_pct', r.battery_pct, 'alert_level', r.alert_level) ORDER BY n.node_id), '[]')
            FROM nodes n
            LEFT JOIN LATERAL (SELECT * FROM readings x WHERE x.node_id = n.node_id
                               ORDER BY x.ts_utc DESC LIMIT 1) r ON true),
  'predictions', (SELECT coalesce(json_agg(p), '[]') FROM (
                    SELECT DISTINCT ON (point_id, model_name) point_id, model_name, issued_day,
                           horizon_days, prob, threshold, alert_level, created_utc
                    FROM predictions ORDER BY point_id, model_name, issued_day DESC) p),
  -- Riwayat peluang 60 hari terakhir + kejadian nyata: apakah debit terukur GloFAS (bukan prakiraan)
  -- benar melewati ambang dalam horizon. NULL bila hari-hari horizon belum lengkap teramati.
  'prediction_history', (SELECT coalesce(json_agg(h ORDER BY h.issued_day), '[]') FROM (
                    SELECT p.issued_day, p.prob, p.threshold, p.alert_level, p.model_name,
                           CASE WHEN o.n = p.horizon_days THEN o.mx > %(thr)s END AS happened
                    FROM predictions p
                    LEFT JOIN LATERAL (SELECT count(*) AS n, max(d.discharge_m3s) AS mx FROM discharge_daily d
                                       WHERE d.point_id = p.point_id AND NOT d.is_forecast
                                         AND d.day > p.issued_day AND d.day <= p.issued_day + p.horizon_days) o ON true
                    WHERE p.point_id = 'kapuas_putussibau'
                      AND p.issued_day > (SELECT max(issued_day) FROM predictions) - 60) h),
  'discharge', (SELECT coalesce(json_agg(json_build_object(
                  'day', day, 'q', discharge_m3s, 'forecast', is_forecast) ORDER BY day), '[]')
                FROM discharge_daily WHERE point_id = 'kapuas_putussibau'
                  AND day >= current_date - 30)   -- tabel juga berisi historis 1997+ dari Peran 1; dashboard cukup 30 hari + prakiraan
)
"""

FEATURES = "json_build_object('type', 'FeatureCollection', 'features', coalesce(json_agg(json_build_object(" \
           "'type', 'Feature', 'geometry', ST_AsGeoJSON(geom)::json, 'properties', {props})), '[]'))"

MAP_SQL = f"""
SELECT json_build_object(
  'river_points', (SELECT {FEATURES.format(props="json_build_object('point_id', point_id, 'name', name)")} FROM river_points),
  'nodes', (SELECT {FEATURES.format(props="json_build_object('node_id', node_id, 'name', name, 'simulated', simulated)")} FROM nodes),
  'flood_zones', (SELECT {FEATURES.format(props="json_build_object('name', name, 'source', source, 'simulated', simulated)")} FROM flood_zones),
  'facilities', (SELECT {FEATURES.format(props="json_build_object('osm_id', osm_id, 'name', name, 'category', category)")} FROM facilities)
)
"""

# Sama dengan kueri 2 (ST_DWithin) di db/queries.sql, dengan radius sebagai parameter.
PRIORITY_SQL = """
SELECT coalesce(json_agg(t), '[]') FROM (
  SELECT f.osm_id, f.name, f.category,
         round(min(ST_Distance(f.geom::geography, z.geom::geography)))::int AS jarak_m,
         bool_or(z.simulated) AS dari_zona_simulasi
  FROM facilities f
  JOIN flood_zones z ON ST_DWithin(f.geom::geography, z.geom::geography, %(radius)s)
  GROUP BY f.osm_id, f.name, f.category
  ORDER BY CASE f.category WHEN 'hospital' THEN 1 WHEN 'clinic' THEN 2 WHEN 'doctors' THEN 3
                           WHEN 'townhall' THEN 4 ELSE 5 END, jarak_m
) t
"""


# Kueri 3 (ST_Buffer) + kueri 1 (ST_Intersects) di db/queries.sql, digabung dengan hujan 24 jam BMKG per desa.
# Geometri disederhanakan (~30 m) supaya ringan dikirim ke browser; perhitungan luas memakai geometri asli.
VILLAGES_SQL = """
WITH zw AS (
  SELECT geom AS titik, ST_Buffer(geom::geography, %(zone)s)::geometry AS geom
  FROM river_points WHERE point_id = 'kapuas_putussibau'
), flood AS (
  SELECT v.village_id,
         round((100 * sum(ST_Area(ST_Intersection(v.geom, z.geom)::geography)) / ST_Area(v.geom::geography))::numeric, 1) AS pct,
         bool_or(z.simulated) AS sim
  FROM villages v JOIN flood_zones z ON ST_Intersects(v.geom, z.geom)
  GROUP BY v.village_id, v.geom
), rain AS (
  SELECT adm4, round(sum(rain_mm)::numeric, 1) AS mm, count(*) AS n, max(fetched_utc) AS fetched
  FROM weather_forecast
  WHERE valid_utc >= now() AND valid_utc < now() + interval '24 hours'
  GROUP BY adm4
), sel AS (
  SELECT v.village_id, v.name, v.district, v.geom,
         ST_Intersects(v.geom, zw.geom) AS in_zone,
         round(ST_Distance(v.geom::geography, zw.titik::geography))::int AS dist_m,
         f.pct, f.sim, r.mm, r.n, r.fetched
  FROM villages v CROSS JOIN zw
  LEFT JOIN flood f ON f.village_id = v.village_id
  LEFT JOIN rain r ON r.adm4 = v.village_id
  WHERE ST_Intersects(v.geom, zw.geom) OR f.village_id IS NOT NULL
)
SELECT json_build_object(
  'zone_m', %(zone)s,
  'total_villages', (SELECT count(*) FROM villages),
  'zone', (SELECT json_build_object('type', 'Feature', 'geometry', ST_AsGeoJSON(geom, 5)::json,
                                    'properties', json_build_object('zone_m', %(zone)s)) FROM zw),
  'villages', json_build_object('type', 'FeatureCollection', 'features', coalesce((
    SELECT json_agg(json_build_object(
      'type', 'Feature',
      'geometry', ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.0003), 5)::json,
      'properties', json_build_object(
        'village_id', village_id, 'name', name, 'district', district, 'in_zone', in_zone, 'dist_m', dist_m,
        'flood_pct', pct, 'flood_simulated', sim, 'rain_24h_mm', mm, 'rain_slots', n, 'rain_fetched_utc', fetched))
      ORDER BY pct DESC NULLS LAST, dist_m)
    FROM sel), '[]'::json))
)
"""


# Prakiraan hujan BMKG 24 jam ke depan untuk SELURUH desa Kapuas Hulu (peta pewarnaan).
# Toleransi 0,001 derajat (~100 m) membuat 282 poligon sekitar 230 kB; cukup untuk skala kabupaten.
RAIN_SQL = """
WITH rain AS (
  SELECT adm4, round(sum(rain_mm)::numeric, 1) AS mm, count(*) AS n, max(valid_utc) AS until_utc
  FROM weather_forecast
  WHERE valid_utc >= now() AND valid_utc < now() + interval '24 hours'
  GROUP BY adm4
)
SELECT json_build_object(
  'fetched_utc', (SELECT max(fetched_utc) FROM weather_forecast),
  'type', 'FeatureCollection',
  'features', coalesce(json_agg(json_build_object(
    'type', 'Feature',
    'geometry', ST_AsGeoJSON(ST_SimplifyPreserveTopology(v.geom, 0.001), 4)::json,
    'properties', json_build_object('village_id', v.village_id, 'name', v.name, 'district', v.district,
                                    'rain_24h_mm', r.mm, 'rain_slots', r.n, 'until_utc', r.until_utc))), '[]'))
FROM villages v LEFT JOIN rain r ON r.adm4 = v.village_id
"""


def int_param(query_string, spec):
    """Bilangan bulat dari query string sesuai spec (nama, default, min, maks); di luar batas ditolak (ValueError)."""
    name, default, lo, hi = spec
    values = parse_qs(query_string).get(name)
    if not values:
        return default
    message = f"{name} harus bilangan bulat {lo}-{hi} m"
    try:
        value = int(values[0])
    except ValueError:
        raise ValueError(message) from None
    if not lo <= value <= hi:
        raise ValueError(message)
    return value


def query_json(sql, params=None):
    with connect() as conn:
        return conn.execute(sql, params).fetchone()[0]


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        routes = {
            "/api/overview": lambda: {**query_json(OVERVIEW_SQL, {"thr": DISCHARGE_THRESHOLD_M3S}),
                                      "discharge_threshold_m3s": DISCHARGE_THRESHOLD_M3S},
            "/api/map": lambda: query_json(MAP_SQL),
            "/api/rain": lambda: query_json(RAIN_SQL),
            "/api/priority": lambda: query_json(PRIORITY_SQL, {"radius": int_param(url.query, RADIUS)}),
            "/api/villages": lambda: query_json(VILLAGES_SQL, {"zone": int_param(url.query, ZONE)}),
        }
        if url.path not in routes:
            return super().do_GET()   # file statis dari dashboard/static (aman dari path traversal)
        try:
            self.send_json(200, routes[url.path]())
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
        except Exception as exc:  # DB mati: dashboard tetap menampilkan data terakhir dan banner peringatan
            self.log_error("API %s gagal: %r", url.path, exc)
            self.send_json(503, {"error": "Basis data tidak terjangkau"})

    def send_json(self, status, payload):
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    handler = partial(Handler, directory=str(ROOT / "static"))
    with ThreadingHTTPServer((HOST, PORT), handler) as server:
        print(f"Dashboard: http://localhost:{PORT}  (Ctrl+C untuk berhenti)")
        server.serve_forever()


if __name__ == "__main__":
    main()

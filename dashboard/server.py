"""API kecil + penyaji file statis untuk dashboard Command Center (Peran 3).

Hanya membaca dari DB sendiri (db-cloud); browser tidak pernah memanggil Open API langsung (brief R4).
Pakai http.server bawaan Python supaya tidak menambah dependensi.

Jalankan (dari folder kapuas-ews): python dashboard/server.py   lalu buka http://localhost:8080
Endpoint:
  GET /api/overview            status sumber, pembacaan node terakhir, prediksi terakhir, debit
  GET /api/map                 layer peta (GeoJSON): titik sungai, node, zona genangan, fasilitas
  GET /api/priority?radius=m   fasilitas dalam radius meter dari zona genangan (kueri 2 di db/queries.sql)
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
RADIUS_DEFAULT, RADIUS_MIN, RADIUS_MAX = 1000, 100, 5000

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
  'discharge', (SELECT coalesce(json_agg(json_build_object(
                  'day', day, 'q', discharge_m3s, 'forecast', is_forecast) ORDER BY day), '[]')
                FROM discharge_daily WHERE point_id = 'kapuas_putussibau')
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


def parse_radius(query_string):
    """Radius meter dari query string; nilai di luar batas atau bukan angka ditolak (ValueError)."""
    values = parse_qs(query_string).get("radius")
    if not values:
        return RADIUS_DEFAULT
    message = f"radius harus bilangan bulat {RADIUS_MIN}-{RADIUS_MAX} m"
    try:
        radius = int(values[0])
    except ValueError:
        raise ValueError(message) from None
    if not RADIUS_MIN <= radius <= RADIUS_MAX:
        raise ValueError(message)
    return radius


def query_json(sql, params=None):
    with connect() as conn:
        return conn.execute(sql, params).fetchone()[0]


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        routes = {
            "/api/overview": lambda: query_json(OVERVIEW_SQL),
            "/api/map": lambda: query_json(MAP_SQL),
            "/api/priority": lambda: query_json(PRIORITY_SQL, {"radius": parse_radius(url.query)}),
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

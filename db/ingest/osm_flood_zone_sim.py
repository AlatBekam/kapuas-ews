"""Buat zona genangan SIMULASI dari garis Sungai Kapuas (OpenStreetMap) ke tabel flood_zones.

Ini BUKAN data genangan nyata: tidak ada poligon genangan observasi untuk Kapuas Hulu, jadi zona dibuat
dari buffer BUFFER_M meter di kiri-kanan garis sungai, dipotong radius RADIUS_M dari titik river_points.
Baris diberi simulated = true dan wajib berlabel SIMULASI di dashboard dan laporan.
Data sungai: (c) OpenStreetMap contributors, lisensi ODbL.

Jalankan: python db/ingest/osm_flood_zone_sim.py   (aman diulang: zona lama dengan nama sama diganti)
"""
import json
import sys

from common import connect, get_json

URL = "https://overpass-api.de/api/interpreter"
RIVER_NAME = "Sungai Kapuas"
POINT_ID = "kapuas_putussibau"
RADIUS_M = 10_000   # cakupan zona di sekitar Putussibau
BUFFER_M = 500      # asumsi lebar genangan dari garis sungai; bukan hasil pengukuran
ZONE_NAME = f"Zona genangan SIMULASI: {RIVER_NAME} ±{BUFFER_M} m, radius {RADIUS_M // 1000} km dari Putussibau"
SOURCE = f"SIMULASI: buffer {BUFFER_M} m dari garis {RIVER_NAME} OSM (c) OpenStreetMap contributors, ODbL"


def river_multiline(payload, name):
    """Gabungkan way Overpass bernama `name` menjadi GeoJSON MultiLineString (koordinat lon, lat)."""
    lines = [[[p["lon"], p["lat"]] for p in e["geometry"]]
             for e in payload.get("elements", [])
             if e.get("tags", {}).get("name") == name and len(e.get("geometry", [])) >= 2]
    if not lines:
        raise ValueError(f"Tidak ada garis '{name}' di respons Overpass")
    return {"type": "MultiLineString", "coordinates": lines}


def main():
    with connect() as conn:
        row = conn.execute("SELECT ST_Y(geom), ST_X(geom) FROM river_points WHERE point_id = %s", (POINT_ID,)).fetchone()
        if not row:
            sys.exit(f"river_points '{POINT_ID}' belum ada: jalankan db/seed_points.sql dulu.")
        lat, lon = row

        query = f'[out:json][timeout:60];way["waterway"="river"]["name"="{RIVER_NAME}"](around:{RADIUS_M},{lat},{lon});out tags geom;'
        river = river_multiline(get_json(URL, {"data": query}, timeout=90), RIVER_NAME)

        conn.execute("DELETE FROM flood_zones WHERE simulated AND name = %s", (ZONE_NAME,))
        conn.execute(
            """
            INSERT INTO flood_zones (name, source, simulated, geom)
            SELECT %(name)s, %(source)s, true,
                   ST_Multi(ST_CollectionExtract(ST_Intersection(
                       ST_Buffer(ST_SetSRID(ST_GeomFromGeoJSON(%(river)s), 4326)::geography, %(buf)s)::geometry,
                       ST_Buffer(geom::geography, %(radius)s)::geometry), 3))
            FROM river_points WHERE point_id = %(pid)s
            """,
            {"name": ZONE_NAME, "source": SOURCE, "river": json.dumps(river),
             "buf": BUFFER_M, "radius": RADIUS_M, "pid": POINT_ID},
        )
        area_km2, valid = conn.execute(
            "SELECT round((ST_Area(geom::geography) / 1e6)::numeric, 2), ST_IsValid(geom) FROM flood_zones WHERE name = %s",
            (ZONE_NAME,),
        ).fetchone()
        conn.commit()
    print(f"{ZONE_NAME}\n  {len(river['coordinates'])} segmen sungai, luas {area_km2} km2, valid={valid}")


if __name__ == "__main__":
    main()

"""Impor fasilitas penting di Kabupaten Kapuas Hulu dari OpenStreetMap (Overpass) ke tabel facilities.

Kategori = tag amenity OSM: school, hospital, clinic, doctors, townhall (kantor pemerintahan/desa).
Way/relation (gedung berupa area) disimpan sebagai titik pusatnya (center).
Data: (c) OpenStreetMap contributors, lisensi ODbL (atribusi wajib di dashboard).
Kelengkapan OSM di Kapuas Hulu terbatas: tidak semua fasilitas nyata terpetakan (catat di Bab 2).

Jalankan: python db/ingest/osm_facilities.py   (aman diulang: data dengan osm_id sama diperbarui)
"""
from common import connect, get_json

URL = "https://overpass-api.de/api/interpreter"
AREA_NAME = "Kapuas Hulu"
CATEGORIES = ("school", "hospital", "clinic", "doctors", "townhall")
QUERY = (
    f'[out:json][timeout:90];area["boundary"="administrative"]["admin_level"="5"]["name"="{AREA_NAME}"]->.a;'
    f'nwr["amenity"~"^({"|".join(CATEGORIES)})$"](area.a);out tags center;'
)


def parse_facilities(payload):
    """Ubah elemen Overpass menjadi (osm_id, name, category, lon, lat). Elemen tanpa koordinat dilewati."""
    rows = []
    for e in payload.get("elements", []):
        point = e if "lat" in e else e.get("center")
        category = e.get("tags", {}).get("amenity")
        if not point or category not in CATEGORIES:
            continue
        rows.append((f"{e['type']}/{e['id']}", e["tags"].get("name"), category, point["lon"], point["lat"]))
    return rows


def main():
    rows = parse_facilities(get_json(URL, {"data": QUERY}, timeout=120))
    if not rows:
        raise SystemExit("Overpass tidak mengembalikan fasilitas; cek nama area atau coba lagi nanti.")
    # ponytail: fasilitas yang dihapus dari OSM tidak ikut terhapus di DB; cukup untuk prototipe satu kali impor.
    with connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO facilities (osm_id, name, category, geom)
                VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                ON CONFLICT (osm_id) DO UPDATE SET
                    name = EXCLUDED.name, category = EXCLUDED.category, geom = EXCLUDED.geom
                """,
                rows,
            )
        conn.commit()
    counts = {c: sum(1 for r in rows if r[2] == c) for c in CATEGORIES}
    print(f"{len(rows)} fasilitas {AREA_NAME}: {counts}")


if __name__ == "__main__":
    main()

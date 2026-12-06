"""Impor batas desa/kelurahan Kabupaten Kapuas Hulu dari layanan publik BIG ke tabel villages.

Sumber: Badan Informasi Geospasial (BIG), layanan ArcGIS REST "Batas_Wilayah_Kelurahan_Desa"
(Administrasi_AR_KelDesa_10K, metadata TASWIL1000020230928). Atribusi wajib: "Sumber: BIG".
village_id = KDEPUM (kode desa Kemendagri, format 61.06.01.2013), sama dengan kode adm4 API BMKG.
Server BIG lambat (~3 menit untuk 282 desa, ~4,7 MB).

Jalankan: python db/ingest/big_villages.py   (aman diulang: desa dengan kode sama diperbarui)
"""
import json
import re

from common import connect, get_json

URL = ("https://geoservices.big.go.id/rbi/rest/services/BATASWILAYAH/"
       "Administrasi_AR_KelDesa_10K/MapServer/0/query")
KABUPATEN = "Kapuas Hulu"
ADM4_RE = re.compile(r"^\d{2}\.\d{2}\.\d{2}\.\d{4}$")


def parse_villages(payload):
    """Ubah GeoJSON BIG menjadi (village_id, name, district, geometry_json). Kode desa wajib sesuai format adm4."""
    if payload.get("error"):
        raise ValueError(f"BIG menolak permintaan: {payload['error']}")
    if payload.get("exceededTransferLimit") or payload.get("properties", {}).get("exceededTransferLimit"):
        raise ValueError("Respons BIG terpotong (exceededTransferLimit); perlu paginasi")
    rows = []
    for f in payload.get("features", []):
        p, geom = f.get("properties", {}), f.get("geometry")
        code = str(p.get("KDEPUM") or "")
        if not ADM4_RE.match(code):
            raise ValueError(f"Kode desa tidak valid dari BIG: {code!r} ({p.get('NAMOBJ')})")
        if not geom:
            continue
        rows.append((code, p.get("WADMKD") or p.get("NAMOBJ"), p.get("WADMKC"), json.dumps(geom)))
    return rows


def main():
    payload = get_json(URL, {
        "where": f"WADMKK='{KABUPATEN}'",
        "outFields": "NAMOBJ,KDEPUM,WADMKC,WADMKD",
        "outSR": 4326,
        "f": "geojson",
    }, timeout=300)
    rows = parse_villages(payload)
    if not rows:
        raise SystemExit(f"BIG tidak mengembalikan desa untuk {KABUPATEN}.")
    with connect() as conn:
        with conn.cursor() as cur:
            # BIG mengirim koordinat 3D (Z): Force2D agar cocok dengan kolom 2D. ST_MakeValid: poligon BIG bisa
            # tidak valid menurut GEOS; CollectionExtract(3) menyisakan poligon saja.
            cur.executemany(
                """
                INSERT INTO villages (village_id, name, district, geom)
                VALUES (%s, %s, %s, ST_Multi(ST_CollectionExtract(ST_MakeValid(
                        ST_Force2D(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))), 3)))
                ON CONFLICT (village_id) DO UPDATE SET
                    name = EXCLUDED.name, district = EXCLUDED.district, geom = EXCLUDED.geom
                """,
                rows,
            )
        n, invalid = conn.execute("SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid(geom)) FROM villages").fetchone()
        conn.commit()
    print(f"{len(rows)} desa {KABUPATEN} diimpor; total villages {n}, geometri tidak valid {invalid}")


if __name__ == "__main__":
    main()

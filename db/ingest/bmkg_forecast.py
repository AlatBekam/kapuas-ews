"""Ingest prakiraan cuaca BMKG per desa (3 hari, per 3 jam) ke tabel weather_forecast.

Kode desa (adm4, format 61.06.01.2001) diambil dari tabel villages, atau diberikan lewat argumen.
Batas akses BMKG: 60 permintaan/menit/IP, jadi diberi jeda 1,1 detik per desa.
Atribusi wajib: BMKG (Badan Meteorologi, Klimatologi, dan Geofisika) dicantumkan sebagai sumber di dashboard.

Jalankan: python db/ingest/bmkg_forecast.py              (semua desa di tabel villages)
          python db/ingest/bmkg_forecast.py 61.06.01.2001 (desa tertentu, untuk uji)
"""
import datetime as dt
import re
import sys
import time

from common import connect, get_json, record_status

URL = "https://api.bmkg.go.id/publik/prakiraan-cuaca"
SOURCE = "bmkg_forecast"
ADM4_RE = re.compile(r"^\d{2}\.\d{2}\.\d{2}\.\d{4}$")
DELAY_S = 1.1


def parse_bmkg(payload, adm4):
    """Ratakan data[*].cuaca (list di dalam list) menjadi baris tabel weather_forecast."""
    rows = []
    for block in payload.get("data", []):
        for day in block.get("cuaca", []):
            for item in day:
                if not item.get("utc_datetime"):
                    continue
                valid = dt.datetime.strptime(item["utc_datetime"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
                # tp tidak didefinisikan di halaman data.bmkg.go.id; dianggap curah hujan (mm) mengikuti repo infoBMKG.
                rows.append((adm4, valid, item.get("t"), item.get("hu"), item.get("tp"), item.get("weather_desc")))
    return rows


def main(argv):
    bad = [code for code in argv if not ADM4_RE.match(code)]
    if bad:
        sys.exit(f"Kode adm4 tidak valid: {bad} (contoh format: 61.06.01.2001)")

    errors = []
    with connect() as conn:
        codes = argv or [r[0] for r in conn.execute("SELECT village_id FROM villages ORDER BY village_id")
                         if ADM4_RE.match(r[0])]
        if not codes:
            record_status(conn, SOURCE, "tidak ada kode adm4 di tabel villages")
            sys.exit("Tidak ada kode adm4: impor villages dulu, atau beri kode lewat argumen.")

        print(f"{len(codes)} desa, perkiraan {len(codes) * DELAY_S / 60:.1f} menit")
        for i, adm4 in enumerate(codes):
            if i:
                time.sleep(DELAY_S)
            try:
                rows = parse_bmkg(get_json(URL, {"adm4": adm4}), adm4)
            except Exception as exc:  # satu desa gagal tidak boleh menghentikan desa lain
                errors.append(f"{adm4}: {exc}")
                continue
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO weather_forecast (adm4, valid_utc, temp_c, humidity_pct, rain_mm, weather_desc, fetched_utc)
                    VALUES (%s, %s, %s, %s, %s, %s, now())
                    ON CONFLICT (adm4, valid_utc) DO UPDATE SET
                        temp_c       = EXCLUDED.temp_c,
                        humidity_pct = EXCLUDED.humidity_pct,
                        rain_mm      = EXCLUDED.rain_mm,
                        weather_desc = EXCLUDED.weather_desc,
                        fetched_utc  = EXCLUDED.fetched_utc
                    """,
                    rows,
                )
            conn.commit()
            print(f"{adm4}: {len(rows)} prakiraan")

        record_status(conn, SOURCE, "; ".join(errors[:5]) or None)

    if errors:
        sys.exit(f"{len(errors)} desa gagal, contoh:\n" + "\n".join(errors[:5]))


if __name__ == "__main__":
    main(sys.argv[1:])

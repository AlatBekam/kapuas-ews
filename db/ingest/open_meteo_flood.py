"""Ingest debit sungai harian dari Open-Meteo Flood API (GloFAS v4, resolusi ~5 km) ke tabel discharge_daily.

Titik diambil dari tabel river_points, jadi tidak ada koordinat yang ditulis di kode.
Batas gratis non-komersial: 600 panggilan/menit, 10.000/hari. Lisensi data CC BY 4.0
(atribusi wajib di dashboard: "Weather data by Open-Meteo.com" + tautan https://open-meteo.com/).

Jalankan: python db/ingest/open_meteo_flood.py
"""
import datetime as dt
import sys
import time

from common import connect, get_json, record_status

URL = "https://flood-api.open-meteo.com/v1/flood"
SOURCE = "open_meteo_flood"
PAST_DAYS = 30      # tren 30 hari terakhir untuk grafik dashboard; data historis panjang diambil Peran 1
FORECAST_DAYS = 7   # horizon model 3 hari + cadangan


def parse_flood(payload, today):
    """Ubah respons API menjadi daftar (day, discharge_m3s, is_forecast). Hari ini dan setelahnya = prakiraan."""
    if payload.get("error"):
        raise ValueError(f"Open-Meteo menolak permintaan: {payload.get('reason')}")
    daily = payload["daily"]
    rows = []
    for day_str, value in zip(daily["time"], daily["river_discharge"]):
        day = dt.date.fromisoformat(day_str)
        rows.append((day, value, day >= today))
    return rows


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    errors = []
    with connect() as conn:
        points = conn.execute("SELECT point_id, ST_Y(geom), ST_X(geom) FROM river_points").fetchall()
        if not points:
            record_status(conn, SOURCE, "tabel river_points kosong")
            sys.exit("river_points kosong: jalankan db/seed_points.sql dulu.")

        for point_id, lat, lon in points:
            try:
                payload = get_json(URL, {
                    "latitude": lat, "longitude": lon,
                    "daily": "river_discharge",
                    "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS,
                    "timezone": "GMT",
                })
                rows = parse_flood(payload, today)
            except Exception as exc:  # satu titik gagal tidak boleh menghentikan titik lain
                errors.append(f"{point_id}: {exc}")
                continue

            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO discharge_daily (point_id, day, discharge_m3s, is_forecast, fetched_utc)
                    VALUES (%s, %s, %s, %s, now())
                    ON CONFLICT (point_id, day) DO UPDATE SET
                        discharge_m3s = EXCLUDED.discharge_m3s,
                        is_forecast   = EXCLUDED.is_forecast,
                        fetched_utc   = EXCLUDED.fetched_utc
                    """,
                    [(point_id, day, q, fc) for day, q, fc in rows],
                )
            conn.commit()
            # Sel grid GloFAS bisa beberapa km dari titik yang diminta: catat untuk Bab 2 (catatan jujur).
            print(f"{point_id}: {len(rows)} hari, sel grid {payload['latitude']:.3f},{payload['longitude']:.3f}")
            time.sleep(0.2)

        record_status(conn, SOURCE, "; ".join(errors) or None)

    if errors:
        sys.exit("Sebagian gagal:\n" + "\n".join(errors))


if __name__ == "__main__":
    main()

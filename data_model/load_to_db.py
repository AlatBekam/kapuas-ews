"""Muat luaran Peran 1 (CSV dari notebook) ke tabel predictions dan discharge_daily.

Jalankan dari laptop yang menjalankan Docker (bukan dari Colab), setelah:
  docker compose up -d
  db/seed_points.sql sudah dijalankan (river_points harus berisi kapuas_putussibau)

Contoh (dari folder akar repo):
  python data_model/load_to_db.py --dry-run     # cek saja, tidak menulis
  python data_model/load_to_db.py               # tulis ke db-cloud (port CLOUD_DB_PORT, default 5433)

Idempoten: predictions di-upsert (kunci point_id, issued_day, model_name);
discharge_daily memakai DO NOTHING agar baris dari worker Open-Meteo (termasuk is_forecast) tidak tertimpa.
Kredensial dibaca dari .env (POSTGRES_PASSWORD), tidak ditulis di kode.
"""
import argparse
import os
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PRED_COLS = ["point_id", "issued_day", "horizon_days", "model_name", "prob", "threshold", "alert_level"]
DISCH_COLS = ["point_id", "day", "discharge_m3s", "is_forecast", "source"]


def check_predictions(df):
    missing = set(PRED_COLS) - set(df.columns)
    if missing:
        sys.exit(f"Kolom predictions kurang: {sorted(missing)}")
    if not df["alert_level"].between(0, 3).all():
        sys.exit("alert_level harus 0-3.")
    if not df["prob"].dropna().between(0, 1).all():
        sys.exit("prob harus 0-1.")
    if df.duplicated(["point_id", "issued_day", "model_name"]).any():
        sys.exit("Ada kunci ganda (point_id, issued_day, model_name) di CSV predictions.")


def check_discharge(df):
    missing = set(DISCH_COLS) - set(df.columns)
    if missing:
        sys.exit(f"Kolom discharge_daily kurang: {sorted(missing)}")
    if df.duplicated(["point_id", "day"]).any():
        sys.exit("Ada kunci ganda (point_id, day) di CSV discharge.")


def connect(args):
    import psycopg
    from dotenv import load_dotenv

    load_dotenv(HERE.parent / ".env")
    load_dotenv()
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        sys.exit("POSTGRES_PASSWORD kosong: salin .env.example menjadi .env lalu isi.")
    port = args.port or int(os.environ.get("INGEST_DB_PORT", os.environ.get("CLOUD_DB_PORT", "5433")))
    return psycopg.connect(
        host=args.host, port=port,
        dbname=os.environ.get("POSTGRES_DB", "kapuas"),
        user=os.environ.get("POSTGRES_USER", "kapuas"),
        password=password,
    ), port


def none_if_nan(v):
    return None if pd.isna(v) else v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pred", default=str(HERE / "outputs" / "predictions_for_db.csv"))
    ap.add_argument("--discharge", default=str(HERE / "outputs" / "discharge_daily_for_db.csv"))
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=None, help="default: CLOUD_DB_PORT (5433, db-cloud)")
    ap.add_argument("--dry-run", action="store_true", help="validasi CSV dan cek DB, tanpa menulis")
    args = ap.parse_args()

    pred = pd.read_csv(args.pred)
    check_predictions(pred)
    disch = pd.read_csv(args.discharge)
    check_discharge(disch)
    print(f"CSV valid: predictions {len(pred)} baris, discharge_daily {len(disch)} baris")

    conn, port = connect(args)
    with conn:
        have = {r[0] for r in conn.execute("SELECT point_id FROM river_points").fetchall()}
        need = set(pred.point_id) | set(disch.point_id)
        if need - have:
            sys.exit(f"point_id belum ada di river_points: {sorted(need - have)}. Jalankan db/seed_points.sql dulu.")
        n_pred0 = conn.execute("SELECT count(*) FROM predictions").fetchone()[0]
        n_dis0 = conn.execute("SELECT count(*) FROM discharge_daily").fetchone()[0]
        print(f"DB port {port}: predictions {n_pred0} baris, discharge_daily {n_dis0} baris (sebelum)")
        if args.dry_run:
            print("Dry run: tidak ada yang ditulis.")
            return

        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO predictions (point_id, issued_day, horizon_days, model_name, prob, threshold, alert_level)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (point_id, issued_day, model_name) DO UPDATE SET
                    horizon_days = EXCLUDED.horizon_days, prob = EXCLUDED.prob,
                    threshold = EXCLUDED.threshold, alert_level = EXCLUDED.alert_level,
                    created_utc = now()
                """,
                [(r.point_id, r.issued_day, int(r.horizon_days), r.model_name,
                  none_if_nan(r.prob), none_if_nan(r.threshold), int(r.alert_level))
                 for r in pred.itertuples()],
            )
            cur.executemany(
                """
                INSERT INTO discharge_daily (point_id, day, discharge_m3s, is_forecast, source)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (point_id, day) DO NOTHING
                """,
                [(r.point_id, r.day, none_if_nan(r.discharge_m3s), bool(r.is_forecast), r.source)
                 for r in disch.itertuples()],
            )
        n_pred1 = conn.execute("SELECT count(*) FROM predictions").fetchone()[0]
        n_dis1 = conn.execute("SELECT count(*) FROM discharge_daily").fetchone()[0]
    print(f"Selesai. predictions {n_pred0} -> {n_pred1}; discharge_daily {n_dis0} -> {n_dis1}")


if __name__ == "__main__":
    main()

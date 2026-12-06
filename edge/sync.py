"""Sinkron db-fog -> db-cloud (Peran 2). Idempoten: hanya menyalin msg_id yang belum ada.

received_utc dipertahankan supaya selisih (received_utc - ts_utc) tetap jadi bukti data dari buffer.

Jalankan (dari folder kapuas-ews, venv aktif):
    python edge/sync.py            # sekali jalan
    python edge/sync.py --loop     # tiap --interval detik
"""
from __future__ import annotations

import argparse
import time

from db import connect

COLUMNS = ("msg_id, node_id, seq, ts_utc, type, water_level_cm, battery_pct,"
           " alert_level, simulated, received_utc")
SELECT = f"SELECT {COLUMNS} FROM readings"
INSERT = (
    "INSERT INTO readings" f" ({COLUMNS})"
    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
    " ON CONFLICT (msg_id) DO NOTHING"
)


def count(conn) -> int:
    return conn.execute("SELECT count(*) FROM readings").fetchone()[0]


def sync_once() -> tuple[int, int, int]:
    """Kembalikan (fog_rows, cloud_sebelum, cloud_sesudah)."""
    fog, cloud = connect(), connect(cloud=True)
    try:
        rows = fog.execute(SELECT).fetchall()
        before = count(cloud)
        with cloud.transaction():
            cloud.cursor().executemany(INSERT, rows)
        after = count(cloud)
        return len(rows), before, after
    finally:
        fog.close()
        cloud.close()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Sinkron readings db-fog -> db-cloud")
    p.add_argument("--loop", action="store_true")
    p.add_argument("--interval", type=float, default=10.0)
    args = p.parse_args(argv)
    while True:
        rows, before, after = sync_once()
        print(f"fog={rows} cloud={before}->{after} (baru {after - before})")
        if not args.loop:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())

"""Verifikasi uji gangguan (Peran 2): buffer node vs db-fog vs db-cloud, cek msg_id ganda.

Jalankan (dari folder kapuas-ews, venv aktif):
    python edge/verify.py                 # bandingkan fog & cloud
    python edge/verify.py --db edge/node_buffer.sqlite   # sekaligus isi buffer node
Kode keluar !=0 jika fog != cloud atau ada msg_id ganda (cocok untuk skrip demo).
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from db import connect


def buffer_pending(path: str | None) -> int | None:
    if not path or not Path(path).exists():
        return None
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT count(*) FROM outbox").fetchone()[0]
    finally:
        conn.close()


def ids_and_counts(conn) -> tuple[set[str], int, int]:
    """(msg_id unik, jumlah baris, jumlah msg_id ganda). msg_id = PK, jadi ganda harus 0."""
    rows = conn.execute("SELECT msg_id FROM readings").fetchall()
    ids = [r[0] for r in rows]
    return set(ids), len(ids), len(ids) - len(set(ids))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Verifikasi readings node vs fog vs cloud")
    p.add_argument("--db", default=None, help="path buffer SQLite node (opsional)")
    args = p.parse_args(argv)

    fog, cloud = connect(), connect(cloud=True)
    try:
        fog_ids, fog_rows, fog_dup = ids_and_counts(fog)
        cloud_ids, cloud_rows, cloud_dup = ids_and_counts(cloud)
    finally:
        fog.close()
        cloud.close()

    pending = buffer_pending(args.db)
    missing = fog_ids - cloud_ids
    extra = cloud_ids - fog_ids

    print(f"buffer node menunggu : {pending if pending is not None else 'tidak dicek'}")
    print(f"db-fog  : {fog_rows} baris, {fog_dup} msg_id ganda")
    print(f"db-cloud: {cloud_rows} baris, {cloud_dup} msg_id ganda")
    print(f"di fog tapi belum di cloud: {len(missing)}")
    print(f"di cloud tapi tidak di fog: {len(extra)}")

    ok = fog_rows == cloud_rows and fog_dup == 0 and cloud_dup == 0 and not missing and not extra
    print("HASIL:", "OK" if ok else "TIDAK COCOK")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

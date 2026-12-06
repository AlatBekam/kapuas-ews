"""Node sensor muka air SIMULASI (Peran 2).

Alur offline-first:
- tiap interval, node "membaca" muka air (random walk + surge) dan mengevaluasi ambang lokal
- hasil masuk buffer SQLite persisten (bukan list memori); alarm lokal tetap jalan walau broker mati
- pesan dikirim MQTT QoS 1 saat terhubung, urutan prioritas alarm -> data terbaru -> riwayat
- baris buffer dihapus HANYA setelah PUBACK (on_publish), jadi putus jaringan tidak menghilangkan data

Jalankan (dari folder kapuas-ews):
    python edge/node.py                      # 1 pembacaan/menit ke broker lokal
    python edge/node.py --interval 1 --surge-after 5 --rise 20   # demo cepat
    python edge/node.py --no-broker          # offline: buffer + alarm lokal saja
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

NODE_ID = "node01"
DEFAULT_INTERVAL = 60            # detik, sesuai brief: 1 pembacaan/menit
MAX_BUFFER = 5000                # ~72 jam pada 1 pesan/menit (4320) + margin
# ponytail: ambang ini ASUMSI prototipe (SIMULASI), ganti setelah kesepakatan lapangan.
THRESHOLDS = ((1, 400.0), (2, 450.0), (3, 500.0))   # (level, muka air minimal cm)
TOPIC_TMPL = "kapuas/{node_id}/{kind}"
DEFAULT_BUFFER = Path(__file__).with_name("node_buffer.sqlite")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def alert_level_for(water_level_cm: float) -> int:
    """Level tertinggi yang terlampaui (0 aman .. 3 awas)."""
    level = 0
    for lvl, minimum in THRESHOLDS:
        if water_level_cm >= minimum:
            level = lvl
    return level


def make_message(node_id: str, seq: int, water_level_cm: float, battery_pct: float,
                 alert_level: int, ts_utc: str | None = None) -> dict:
    """Format sesuai Kontrak Bersama. Alarm diberi akhiran -alarm agar msg_id tetap unik."""
    kind = "alarm" if alert_level > 0 else "telemetry"
    msg_id = f"{node_id}-{seq:06d}" + ("-alarm" if kind == "alarm" else "")
    return {
        "msg_id": msg_id,
        "node_id": node_id,
        "seq": seq,
        "ts_utc": ts_utc or utc_now_iso(),
        "type": kind,
        "water_level_cm": round(float(water_level_cm), 1),
        "battery_pct": round(float(battery_pct), 1),
        "alert_level": alert_level,
        "simulated": True,
    }


class Buffer:
    """Antrean keluar persisten di SQLite. Prioritas: alarm dulu, lalu seq terbaru."""

    def __init__(self, path: str | Path = DEFAULT_BUFFER, max_buffer: int = MAX_BUFFER):
        self.max_buffer = max_buffer
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        # ponytail: WAL cukup untuk satu penulis; naik ke server DB hanya jika multi-node.
        self._conn.execute("PRAGMA journal_mode=WAL")
        with self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS outbox ("
                " msg_id TEXT PRIMARY KEY, kind TEXT NOT NULL,"
                " seq INTEGER NOT NULL, payload TEXT NOT NULL)"
            )
            self._conn.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)")

    def next_seq(self) -> int:
        with self._lock, self._conn:
            row = self._conn.execute("SELECT v FROM meta WHERE k='last_seq'").fetchone()
            seq = (int(row[0]) if row else 0) + 1
            self._conn.execute(
                "INSERT INTO meta (k, v) VALUES ('last_seq', ?) "
                "ON CONFLICT (k) DO UPDATE SET v=excluded.v", (str(seq),))
            return seq

    def enqueue(self, msg: dict) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO outbox (msg_id, kind, seq, payload) VALUES (?, ?, ?, ?)",
                (msg["msg_id"], msg["type"], msg["seq"], json.dumps(msg)))
            self._trim()

    def _trim(self) -> None:
        count = self._conn.execute("SELECT count(*) FROM outbox").fetchone()[0]
        over = count - self.max_buffer
        if over <= 0:
            return
        # Buang telemetri terlama dulu; alarm tidak pernah dibuang.
        rows = self._conn.execute(
            "SELECT msg_id FROM outbox WHERE kind='telemetry' ORDER BY seq ASC LIMIT ?",
            (over,)).fetchall()
        self._conn.executemany("DELETE FROM outbox WHERE msg_id=?", rows)

    def next_pending(self) -> tuple[str, str, str] | None:
        with self._lock:
            return self._conn.execute(
                "SELECT msg_id, kind, payload FROM outbox "
                "ORDER BY (kind='alarm') DESC, seq DESC LIMIT 1").fetchone()

    def ack(self, msg_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM outbox WHERE msg_id=?", (msg_id,))

    def pending_count(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT count(*) FROM outbox").fetchone()[0]

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def simulate_step(level: float, rng: random.Random, args: argparse.Namespace, step: int) -> float:
    """Random walk + surge setelah --surge-after pembacaan (mensimulasikan banjir naik)."""
    level += rng.uniform(-args.noise, args.noise)
    if 0 <= args.surge_after <= step:
        level += args.rise
    return max(0.0, min(level, 700.0))


class Publisher:
    """Kirim dari buffer hanya saat terhubung, satu pesan in-flight agar prioritas terjaga."""

    def __init__(self, buffer: Buffer, host: str, port: int, node_id: str = NODE_ID):
        self.buffer = buffer
        self.host = host
        self.port = port
        self.node_id = node_id
        self._lock = threading.RLock()
        self._connected = False
        self._inflight: tuple[int, str] | None = None
        self._client = None

    def start(self) -> None:
        import paho.mqtt.client as mqtt
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{self.node_id}-edge")
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_publish = self._on_publish
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)   # exponential backoff
        self._client.connect_async(self.host, self.port)
        self._client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        value = getattr(reason_code, "value", reason_code)
        with self._lock:
            self._connected = value == 0
        if self._connected:
            print("terhubung ke broker")
            self.flush()

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        with self._lock:
            self._connected = False
            self._inflight = None   # pesan belum di-ACK tetap di buffer, kirim ulang saat reconnect
        print("terputus dari broker; buffer tetap tumbuh")

    def _on_publish(self, client, userdata, mid, reason_code, properties):
        # PUBACK: baru sekarang baris buffer boleh dihapus.
        with self._lock:
            if self._inflight and self._inflight[0] == mid:
                self.buffer.ack(self._inflight[1])
                self._inflight = None
        self.flush()

    def flush(self) -> None:
        with self._lock:
            if not self._connected or self._inflight is not None:
                return
            row = self.buffer.next_pending()
            if row is None:
                return
            msg_id, kind, payload = row
            info = self._client.publish(
                TOPIC_TMPL.format(node_id=self.node_id, kind=kind), payload, qos=1, retain=False)
            self._inflight = (info.mid, msg_id)

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Node muka air SIMULASI (Peran 2)")
    p.add_argument("--db", default=str(DEFAULT_BUFFER), help="path buffer SQLite")
    p.add_argument("--interval", type=float, default=DEFAULT_INTERVAL, help="detik antar pembacaan")
    p.add_argument("--max-buffer", type=int, default=MAX_BUFFER)
    p.add_argument("--start-cm", type=float, default=350.0)
    p.add_argument("--noise", type=float, default=5.0)
    p.add_argument("--surge-after", type=int, default=-1, help="pembacaan ke-N mulai naik (default mati)")
    p.add_argument("--rise", type=float, default=15.0, help="kenaikan cm per pembacaan saat surge")
    p.add_argument("--battery-start", type=float, default=100.0)
    p.add_argument("--battery-drop", type=float, default=0.2, help="penurunan baterai %/pembacaan")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--mqtt-host", default="localhost")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--no-broker", action="store_true", help="offline: hanya buffer + alarm lokal")
    p.add_argument("--once", action="store_true", help="satu pembacaan lalu keluar")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    buffer = Buffer(args.db, max_buffer=args.max_buffer)
    publisher = None if args.no_broker else Publisher(buffer, args.mqtt_host, args.mqtt_port)
    rng = random.Random(args.seed)
    level, step = args.start_cm, 0
    try:
        if publisher:
            publisher.start()
        while True:
            seq = buffer.next_seq()
            level = simulate_step(level, rng, args, step)
            alert = alert_level_for(level)
            battery = max(5.0, args.battery_start - step * args.battery_drop)
            msg = make_message(NODE_ID, seq, level, battery, alert)
            buffer.enqueue(msg)
            if alert > 0:
                print(f"[ALARM lokal] {msg['ts_utc']} level {alert} {level:.1f} cm")
            if publisher:
                publisher.flush()
            step += 1
            if args.once:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print(f"\nberhenti; {buffer.pending_count()} pesan menunggu di buffer")
    finally:
        if publisher:
            publisher.stop()
        buffer.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

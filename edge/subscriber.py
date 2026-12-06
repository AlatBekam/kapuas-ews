"""Subscriber MQTT -> db-fog (Peran 2). Idempoten: INSERT ... ON CONFLICT (msg_id) DO NOTHING.

Jalankan (dari folder kapuas-ews, venv aktif):
    python edge/subscriber.py
"""
from __future__ import annotations

import json
import sys

from db import connect

TOPICS = [("kapuas/+/telemetry", 1), ("kapuas/+/alarm", 1)]
INSERT = (
    "INSERT INTO readings (msg_id, node_id, seq, ts_utc, type, water_level_cm,"
    " battery_pct, alert_level, simulated)"
    " VALUES (%(msg_id)s, %(node_id)s, %(seq)s, %(ts_utc)s, %(type)s, %(water_level_cm)s,"
    " %(battery_pct)s, %(alert_level)s, %(simulated)s)"
    " ON CONFLICT (msg_id) DO NOTHING"
)
REQUIRED = ("msg_id", "node_id", "seq", "ts_utc", "type", "alert_level")


def valid(msg: dict) -> bool:
    """Validasi di batas kepercayaan: tolak pesan cacat sebelum menyentuh DB."""
    if not all(k in msg for k in REQUIRED):
        return False
    if msg["type"] not in ("telemetry", "alarm"):
        return False
    try:
        return 0 <= int(msg["alert_level"]) <= 3
    except (TypeError, ValueError):
        return False


class Subscriber:
    def __init__(self):
        self._conn = connect()

    def _reconnect(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass
        self._conn = connect()

    def on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        # Langganan ulang setiap reconnect: session paho tidak otomatis memulihkan subscribe.
        client.subscribe(TOPICS)
        print("subscriber terhubung, langganan dipulihkan")

    def on_message(self, client, userdata, mqtt_msg) -> None:
        try:
            msg = json.loads(mqtt_msg.payload)
        except (ValueError, UnicodeDecodeError):
            print(f"tolak payload bukan JSON di {mqtt_msg.topic}", file=sys.stderr)
            return
        if not isinstance(msg, dict) or not valid(msg):
            print(f"tolak pesan tidak valid di {mqtt_msg.topic}: {msg!r}", file=sys.stderr)
            return
        try:
            with self._conn.transaction():
                cur = self._conn.execute(INSERT, msg)
            if cur.rowcount:
                print(f"simpan {msg['msg_id']} ({msg['type']}, level {msg['alert_level']})")
        except Exception as exc:   # koneksi putus: sambung ulang, pesan tetap di broker (QoS1)
            print(f"gagal simpan {msg['msg_id']}: {exc}; menyambung ulang", file=sys.stderr)
            self._reconnect()

    def run(self) -> None:
        import paho.mqtt.client as mqtt
        # clean_session=False + client_id tetap: broker menyimpan langganan & mengantre QoS1
        # selama subscriber sempat putus (cegah pesan hilang saat broker baru hidup).
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id="fog-subscriber", clean_session=False)
        client.on_connect = self.on_connect
        client.on_message = self.on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.connect("localhost", 1883)
        print("subscriber siap: kapuas/+/telemetry dan kapuas/+/alarm -> db-fog")
        try:
            client.loop_forever()
        finally:
            client.disconnect()
            self._conn.close()


if __name__ == "__main__":
    Subscriber().run()

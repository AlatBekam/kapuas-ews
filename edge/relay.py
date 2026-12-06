#!/usr/bin/env python3
"""Relay Opsi B: broker publik -> mosquitto lokal.

Berlangganan <PREFIX>/# di broker publik (mis. test.mosquitto.org), lalu
meneruskan pesan ke <kapuas/#> di mosquitto lokal. Kontrak pesan tidak diubah;
hanya awalan topik yang dibuang sehingga subscriber.py/sync.py/dashboard tetap.

Jalankan (di host yang bisa menjangkau mosquitto lokal, mis. WSL):
    PREFIX=kapuas-demo-7f3a python3 edge/relay.py
Uji logika tanpa broker/paho:
    python3 edge/relay.py --selftest
"""
import os
import sys
import threading

PREFIX = os.environ.get("PREFIX", "kapuas-demo-7f3a")
PUBLIC_HOST = os.environ.get("PUBLIC_HOST", "test.mosquitto.org")
PUBLIC_PORT = int(os.environ.get("PUBLIC_PORT", "1883"))
LOCAL_HOST = os.environ.get("LOCAL_HOST", "127.0.0.1")
LOCAL_PORT = int(os.environ.get("LOCAL_PORT", "1883"))


def remap(prefix, topic):
    """kapuas-demo-x/node01/telemetry -> kapuas/node01/telemetry"""
    if topic == prefix:
        return "kapuas/"
    if topic.startswith(prefix + "/"):
        return "kapuas/" + topic[len(prefix) + 1:]
    return None


def main():
    import paho.mqtt.client as mqtt

    local = mqtt.Client(client_id="kapuas-bridge-out", clean_session=True)
    pub = mqtt.Client(client_id="kapuas-bridge-in", clean_session=False)

    def on_pub_connect(c, userdata, flags, rc):
        if rc == 0:
            c.subscribe(PREFIX + "/#", qos=1)
            print("[bridge] publik tersambung; langganan %s/#" % PREFIX, flush=True)

    def on_pub_message(c, userdata, msg):
        new = remap(PREFIX, msg.topic)
        if new is None:
            return
        local.publish(new, msg.payload, qos=1)

    pub.on_connect = on_pub_connect
    pub.on_message = on_pub_message
    pub.reconnect_delay_set(min_delay=1, max_delay=30)
    local.reconnect_delay_set(min_delay=1, max_delay=30)

    pub.connect_async(PUBLIC_HOST, PUBLIC_PORT, keepalive=30)
    local.connect_async(LOCAL_HOST, LOCAL_PORT, keepalive=30)
    threading.Thread(target=pub.loop_forever, daemon=True).start()
    print("[bridge] %s:%d -> %s:%d" % (PUBLIC_HOST, PUBLIC_PORT, LOCAL_HOST, LOCAL_PORT), flush=True)
    local.loop_forever()


def selftest():
    assert remap("kapuas-demo-7f3a", "kapuas-demo-7f3a/node01/telemetry") == "kapuas/node01/telemetry"
    assert remap("kapuas-demo-7f3a", "kapuas-demo-7f3a/node01/alarm") == "kapuas/node01/alarm"
    assert remap("kapuas-demo-7f3a", "other/node01/telemetry") is None
    assert remap("p", "p/x") == "kapuas/x"
    assert remap("p", "p") == "kapuas/"
    print("relay selftest: OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main()

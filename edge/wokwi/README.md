# Node fisik simulasi (ESP32) di Wokwi

Bentuk fisik demo untuk Peran 2. Firmware ini **menggantikan `node.py` sebagai
produsen pesan**: kontrak JSON & topik sama, jadi `subscriber.py`, `sync.py`,
`verify.py`, dan dashboard **tidak berubah**.

## Alur
```
Wokwi ESP32 --(WiFi virtual, internet)--> broker publik
   --(bridge di edge/mosquitto/mosquitto.conf: buang prefix, teruskan)--> mosquitto lokal
   --> subscriber.py --> db-fog --> sync.py --> db-cloud --> dashboard
```

## Berkas
- `sketch.ino` — firmware (baca sensor → buffer LittleFS → QoS1 + hapus setelah PUBACK → alarm lokal).
- `diagram.json` — rangkaian: potensiometer (muka air), tombol (surge), LED + buzzer (alarm).
- `libraries.txt` — AsyncMqttClient, AsyncTCP, ArduinoJson.
- `wokwi.toml` — hanya untuk ekstensi VS Code.

## Langkah menjalankan
1. Buka https://wokwi.com → project **ESP32** (atau VS Code + ekstensi Wokwi).
2. Tempel isi `sketch.ino` dan `diagram.json`. Tambahkan library dari `libraries.txt`.
3. Ganti `TOPIC_ROOT` di `sketch.ino` menjadi prefix unik Anda, mis. `kapuas-demo-abc123`.
   Topik publik anonim — prefix acak menghindari tabrakan dengan orang lain.
4. Start simulator. Firmware masuk mode `Wokwi-GUEST`; potensiometer mengatur muka air,
   tombol menambah +40 cm ("surge"), LED/buzzer menyala saat level > 0.
5. Bridge native sudah ada di `edge/mosquitto/mosquitto.conf`
   (`topic # in 1 kapuas/ <prefix>/`). Pastikan prefix di config **sama** dengan
   `TOPIC_ROOT` firmware, lalu restart broker: `docker compose restart mosquitto`.
   Alternatif tanpa mengubah broker: jalankan `PREFIX=<prefix> python3 edge/relay.py`
   (bridge sebagai proses terpisah, bukan di mosquitto).
6. Jalankan `subscriber.py` (ke db-fog) lalu `sync.py` seperti biasa; dashboard
   menampilkan `readings` node01 dari ESP.

## Ganti broker / prefix
Semua lewat env (relay) dan konstanta (firmware):
- Broker lain (mis. HiveMQ Cloud, auth+TLS): ubah `MQTT_HOST`/`MQTT_PORT` di `sketch.ino`
  dan `PUBLIC_HOST`/`PUBLIC_PORT` di relay (HiveMQ butuh TLS 8883 + username/password).
- For quick demo, `PERIOD_MS` di `sketch.ino` bisa dikecilkan (mis. 3000).

## Batasan (jujur)
- **Simulasi**, bukan hardware asli. Yang "nyata": firmware, logika buffer/QoS, aliran MQTT —
  bisa di-flash ke ESP32 sungguhan.
- ESP tidak menjalankan SQLite; buffer = file JSONL di LittleFS (ditulis ulang tiap perubahan).
- **Semantik offline-first berbeda dari `node.py`:** PUBACK datang dari broker **publik**,
  bukan fog. Jika fog mati tapi internet hidup, buffer bisa terkuras ke publik sebelum
  sampai `db-fog`. Relay saat ini meneruskan best-effort (jika relay/lokal mati, pesan
  yang sudah di-ACK publik bisa hilang). Untuk uji putus yang bermakna, matikan juga
  jaringan simulator atau akhiri sesi Wokwi.
- Topik publik anonim: siapa pun bisa membaca/menyuntik. Hanya untuk data SIMULASI.

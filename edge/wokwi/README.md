# Node fisik simulasi (ESP32) di Wokwi

Bentuk fisik demo untuk Peran 2. Firmware ini **menggantikan `node.py` sebagai
produsen pesan**: kontrak JSON & topik sama, jadi `subscriber.py`, `sync.py`,
`verify.py`, dan dashboard **tidak berubah**.

## Alur
```
Wokwi ESP32 --(WiFi virtual, internet)--> broker publik (broker.hivemq.com:1883)
   --(bridge di edge/mosquitto/mosquitto.conf: buang prefix, teruskan)--> mosquitto lokal
   --> subscriber.py --> db-fog --> sync.py --> db-cloud --> dashboard
```

## Berkas
- `sketch.ino` — firmware (baca sensor → buffer LittleFS → QoS1 + hapus setelah PUBACK → alarm lokal).
- `diagram.json` — rangkaian: potensiometer (muka air), tombol (surge), LED + buzzer (alarm).
- `libraries.txt` — AsyncMqttClient, **Async TCP** (ESP32Async), ArduinoJson.
  `AsyncTCP` lama (me-no-dev) crash (`assert failed`) di ESP32 core 3.x begitu WiFi tersambung.
- `wokwi.toml` — hanya untuk ekstensi VS Code.

## Langkah menjalankan
1. Buka https://wokwi.com → project **ESP32** (atau VS Code + ekstensi Wokwi).
2. Tempel isi `sketch.ino` dan `diagram.json`. Tambahkan library dari `libraries.txt`.
   Jika Library Manager menampilkan "Error loading library index", buat file `libraries.txt`
   lewat panah ▾ di sebelah tab → **New file...** dan salin isinya; kompilasi tetap membacanya.
3. Ganti `TOPIC_ROOT` di `sketch.ino` menjadi prefix unik Anda, mis. `kapuas-demo-abc123`.
   Topik publik anonim — prefix acak menghindari tabrakan dengan orang lain.
4. Start simulator. Firmware masuk `Wokwi-GUEST` (kanal 6); potensiometer mengatur muka air
   200–550 cm, tombol menyalakan/mematikan surge +60 cm. Alarm lokal dievaluasi tiap 200 ms:
   LED menyala mulai Waspada (≥400), buzzer berbunyi putus-putus mulai Siaga (≥450), lebih cepat saat Awas.
   Pesan dikirim tiap 5 dtk (**demo dipercepat**, kontrak 1/menit) sebagai **`node01`** (node_id yang sama dengan `node.py`).
   Pembacaan baru dicatat setelah jam NTP sinkron (tanpa RTC, `ts_utc` sebelum itu salah).
   NTP disinkron ulang tiap 15 dtk karena jam simulasi Wokwi tertinggal dari jam asli.
   Log Serial yang benar: `[wifi] 10.10.0.x` → `[mqtt] tersambung ke broker.hivemq.com` → `[mqtt] ACK node01-...`.
5. Bridge native sudah ada di `edge/mosquitto/mosquitto.conf`
   (`topic # in 1 kapuas/ <prefix>/`). Pastikan prefix di config **sama** dengan
   `TOPIC_ROOT` firmware, lalu restart broker: `docker compose restart mosquitto`.
   Alternatif tanpa mengubah broker: jalankan `PREFIX=<prefix> python3 edge/relay.py`
   (bridge sebagai proses terpisah, bukan di mosquitto).
6. Jalankan `subscriber.py` (ke db-fog) lalu `sync.py` seperti biasa; dashboard
   menampilkan `readings` node01 dari ESP (refresh otomatis tiap 60 dtk, atau tekan F5).

## Pemecahan masalah (ditemukan saat uji 10 Des 2026)
| Gejala | Penyebab | Solusi |
|---|---|---|
| Tidak ada baris `[wifi]` di Serial, hanya `waktu belum sinkron NTP` | WiFi virtual Wokwi kadang tidak tersambung | Stop lalu Start ulang, atau reload halaman (Ctrl+F5) |
| `assert failed` setelah `[wifi]` | Library `AsyncTCP` lama terpasang | Pakai `Async TCP` (ESP32Async) sesuai `libraries.txt` |
| ESP dapat `ACK`, tapi data tidak masuk DB | `seq` ESP mulai dari 1 tiap run; `msg_id` yang sudah ada dibuang `ON CONFLICT` | Kosongkan `readings` node01 di **db-fog lalu db-cloud** sebelum run |
| Bridge di log Mosquitto terus `next backoff` | Broker publik menolak koneksi atau handshake bridge gagal | Uji: publish `kapuas-demo-7f3a/selftest/ping` ke broker publik, harus muncul sebagai `kapuas/selftest/ping` di lokal. Bridge HiveMQ butuh `try_private false` + `bridge_protocol_version mqttv311` |
| Waktu data di dashboard tertinggal dari jam asli | Jam simulasi Wokwi tertinggal | Sudah ditangani sinkron NTP tiap 15 dtk; `ts_utc` bisa melompat maju saat koreksi |

## Ganti broker / prefix
Semua lewat env (relay) dan konstanta (firmware):
- Default: `broker.hivemq.com:1883` (publik, anonim). Sebelumnya `test.mosquitto.org`, dipindah
  pada 10 Des 2026 karena broker itu menolak semua koneksi.
- Broker lain (mis. HiveMQ Cloud, auth+TLS): ubah `MQTT_HOST`/`MQTT_PORT` di `sketch.ino`,
  `address` di `mosquitto.conf`, dan `PUBLIC_HOST`/`PUBLIC_PORT` di relay
  (HiveMQ Cloud butuh TLS 8883 + username/password).
- Interval kirim: `PERIOD_MS` di `sketch.ino` (default demo 5000; kontrak 60000).
- ESP dan `node.py` sama-sama `node01`; jangan jalankan bersamaan. seq ESP mulai dari 1 tiap run,
  jadi kosongkan dulu `readings` node01 di kedua DB; `msg_id` yang sudah ada dibuang `ON CONFLICT`.

## Batasan (jujur)
- **Simulasi**, bukan hardware asli. Yang "nyata": firmware, logika buffer/QoS, aliran MQTT —
  bisa di-flash ke ESP32 sungguhan.
- ESP tidak menjalankan SQLite; buffer = file JSONL di LittleFS (ditulis ulang tiap perubahan).
  **Di Wokwi web partisi `spiffs` tidak ada**, LittleFS gagal mount dan buffer hanya di RAM
  (hilang saat reset). Uji "buffer tahan restart" didemokan dengan `node.py`, bukan Wokwi.
- **Semantik offline-first berbeda dari `node.py`:** PUBACK datang dari broker **publik**,
  bukan fog. Jika fog mati tapi internet hidup, buffer bisa terkuras ke publik sebelum
  sampai `db-fog`. Relay saat ini meneruskan best-effort (jika relay/lokal mati, pesan
  yang sudah di-ACK publik bisa hilang). Untuk uji putus yang bermakna, matikan juga
  jaringan simulator atau akhiri sesi Wokwi.
- Topik publik anonim: siapa pun bisa membaca/menyuntik. Hanya untuk data SIMULASI.

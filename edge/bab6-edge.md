# Draf Bab 6 — Edge & Komunikasi (Peran 2)

Bahan laporan akhir. Bukti lengkap: [`../docs/temuan-peran2.md`](../docs/temuan-peran2.md). Angka uji gangguan: `B5-log.md` (B5); ukuran buffer: `B2-buffer-size.md` (B2). Uraian alur offline-first untuk Bab 4: `bab4-offline-first.md`.
Penomoran `6.x` menyesuaikan saat dirakit; semua nilai muka air di bab ini **SIMULASI**.

## 6.1 Lingkup dan tujuan
Bab ini menjawab **R3 (alur offline-first)** dan **R5 (kesiapan gangguan)** pada lapisan edge: node sensor, komunikasi MQTT, ingest ke `db-fog`, dan sinkron ke `db-cloud`.
Batas pengujian: satu node (`node01`) dan satu subscriber. Bentuk fisik (ESP32/Wokwi) bersifat nilai lebih, bukan syarat.

## 6.2 Arsitektur node edge
Node membaca muka air tiap menit, menyimpannya ke buffer lokal, lalu mengirim lewat MQTT QoS 1 ke broker; subscriber menulis ke `db-fog`, dan skrip sinkron menyalin ke `db-cloud`.

| Komponen | Peran | Berkas |
|---|---|---|
| Node sensor | Baca + evaluasi ambang + alarm lokal | `node.py` |
| Buffer | Antrean persisten (SQLite + WAL) | `node.py` |
| Publisher | Kirim QoS 1, backoff, hapus saat PUBACK | `node.py` |
| Broker | Perantara MQTT | `mosquitto/mosquitto.conf` |
| Subscriber | MQTT → `db-fog` (idempoten) | `subscriber.py` |
| Sinkron | `db-fog` → `db-cloud` (idempoten) | `sync.py` |
| Verifikator | Bandingkan jumlah & cek duplikat | `verify.py` |

Kontrak pesan: `{msg_id, node_id, seq, ts_utc, type, water_level_cm, battery_pct, alert_level, simulated}` dengan `msg_id = node01-{seq:06d}` (alarm `-alarm`); topik `kapuas/<node_id>/telemetry` dan `kapuas/<node_id>/alarm`. Semua waktu UTC — kontrak sama dengan Peran 1/3, sehingga dashboard tidak perlu diubah.

## 6.3 Alur offline-first (ringkas)
- **Normal:** baca → tulis buffer → kirim QoS 1 → hapus saat PUBACK.
- **Putus:** node tetap membaca, mengevaluasi ambang, mencetak alarm lokal, dan menambah buffer.
- **Pulih:** backoff eksponensial mengirim ulang backlog; ingest dan sinkron idempoten sehingga aman dari duplikat.

Detail alur dan alasannya ada di **Bab 4** (disusun Peran 4); bab ini fokus pada implementasi dan bukti.

## 6.4 Buffer persisten dan kebijakan prioritas
- Buffer di **SQLite ber-WAL** (bukan list memori); `seq` disimpan di tabel `meta` agar tidak mundur saat proses restart.
- Urutan kirim: **alarm → data terbaru → riwayat**.
- Saat penuh: telemetri terlama dibuang lebih dulu; **alarm yang belum terkirim tidak pernah dibuang**.

## 6.5 Jaminan tanpa data hilang dan tanpa duplikat
- Baris buffer dihapus **hanya setelah PUBACK** (`on_publish`), jadi "terkirim" berarti broker sudah menerima.
- Ingest (`subscriber.py`) dan sinkron (`sync.py`) idempoten (`INSERT ... ON CONFLICT (msg_id) DO NOTHING`); `received_utc` dipertahankan.
- Subscriber memakai **sesi persisten** (`clean_session=false`) dan **langganan ulang saat reconnect** agar broker mengantre QoS 1 ketika subscriber sempat putus.
- Tiga bug reconnect yang ditemukan saat gladi (resubscribe, reset in-flight, urutan start) sudah diperbaiki — lihat `B5-log.md`.

## 6.6 Uji gangguan (R5) — hasil B5
| # | Langkah | Buffer pending | fog | cloud |
|---|---|---|---|---|
| 1 | Baseline online | 0 | 6 | 5 |
| 2 | Putus broker (`cut.sh stop`) | 6 | 6 | 6 |
| 3 | Restart node paksa | 6→8 | 6 | 6 |
| 4 | Nyalakan broker (`cut.sh start`) | 0 | 23 | 23 |
| 5 | Verifikasi (`verify.py`) | 0 | 23 | 23 |

Kunci: `seq` 1–23 tanpa lubang, **0 `msg_id` ganda**, **8 alarm lokal** saat broker mati, dan ±13–14 baris berjarak `received_utc − ts_utc` > 3 s (sampai ±33 s) — bukti data tertahan di edge lalu terkirim ulang. Reproduksi: `bash edge/drill.sh`.

## 6.7 Ukuran buffer 72 jam (B2)
4.320 pesan (72 jam × 60 menit) memakai **≈1,14 MiB** (1.191.936 B; **±276 B/pesan** termasuk overhead SQLite). Payload telemetri 198 B dan alarm 200 B. Angka ini menutup pertanyaan "cukup atau tidak buffer 72 jam" di Tabel B2.

## 6.8 Bentuk fisik opsional (Wokwi + bridge)
Firmware ESP32 di Wokwi mengirim sebagai `node01` dengan **kontrak yang sama** (QoS 1 via `AsyncMqttClient`, hapus dari buffer setelah PUBACK, reconnect backoff 1–30 s, alarm LED/buzzer tiap 200 ms, waktu NTP). Broker lokal memakai **bridge inbound** ke `broker.hivemq.com`, sehingga pesan node fisik masuk sebagai `kapuas/...` tanpa mengubah subscriber. Data lokal tidak dikirim keluar (inbound saja).

Uji e2e 10 Des 2026: ESP Wokwi → HiveMQ → bridge → `db-fog` → `db-cloud` → dashboard; seq 1–8 lengkap, fog = cloud, selisih `received_utc − ts_utc` 0,7–6,1 s, dan pesan alarm Awas (550 cm) tampil di dashboard. Ini nilai tambah demonstrasi; keterbatasannya dicatat di 6.9.

## 6.9 Keterbatasan
- Semua muka air **SIMULASI**; ambang 400/450/500 cm adalah asumsi prototipe, bukan SOP BPBD.
- Uji memakai **1 node + 1 subscriber**; gladi singkat (±23 pesan, jeda ±33 s), bukan 72 jam penuh.
- PUBACK menjamin broker menerima, bukan DB sudah menulis (dimitigasi idempotensi).
- Bridge publik anonim: hanya untuk SIMULASI; data nyata perlu broker ber-auth/TLS.
- ESP/Wokwi tanpa SQLite (JSONL) dan belum diuji dengan hardware asli. Di Wokwi web LittleFS tidak tersedia, jadi buffer ESP hanya di RAM; demo buffer tahan restart memakai `node.py`.
- Wokwi mengirim tiap 5 s (demo dipercepat; kontrak 1/menit). Jam simulasi tertinggal sehingga perlu sinkron NTP tiap 15 s, dan `ts_utc` bisa melompat maju saat koreksi.
- Demo Wokwi bergantung pada WiFi virtual Wokwi dan broker publik pihak ketiga; keduanya pernah gagal saat uji (10 Des).

## 6.10 Ringkasan
Node edge bekerja saat jaringan putus, mengirim ulang tanpa hilang dan tanpa duplikat, dengan alarm lokal mandiri dan buffer yang terukur; batas utamanya adalah data simulasi dan skala uji satu node.

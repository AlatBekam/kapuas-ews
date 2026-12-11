# Catatan Temuan Peran 2 (Edge & Komunikasi)

Log temuan selama pengerjaan, untuk bahan laporan dan persiapan tanya jawab. Diisi Peran 2, dibaca Peran 4 saat merakit laporan.

- **Kelebihan**: hal yang bisa ditonjolkan di laporan dan showcase.
- **Keterbatasan**: wajib ditulis jujur (brief: "menyebut batas data, batas model, dan angka yang tidak bagus").
- **Keputusan desain**: pilihan yang perlu alasan (Bab 5 meminta tiga keputusan desain beserta alasannya).
- Status: **Terbuka** = belum selesai / belum diputuskan, **Selesai** = sudah ada bukti.
- ID berawalan `2` (mis. `K2-01`) hanya unik di dokumen ini, untuk menghindari bentrok dengan `docs/temuan-peran3.md`.

Terakhir diperbarui: 10 Desember 2026 (uji e2e Wokwi → dashboard, pindah broker publik ke HiveMQ).

---

## 0. Yang sudah dikerjakan

| Berkas | Isi | Status |
|---|---|---|
| `edge/node.py` | Node muka air SIMULASI + **buffer SQLite persisten** + alarm lokal + publisher QoS 1 (backoff, 1 in-flight, hapus saat PUBACK) | Selesai |
| `edge/subscriber.py` | MQTT → `db-fog` idempoten (`ON CONFLICT`), validasi payload, langganan ulang saat reconnect | Selesai |
| `edge/sync.py` | `db-fog` → `db-cloud` idempoten, `received_utc` dipertahankan, `--loop` | Selesai |
| `edge/verify.py` | Jumlah baris node vs fog vs cloud, cek `msg_id` ganda, keluar non-zero bila beda | Selesai |
| `edge/db.py` | Koneksi DB (fog/cloud), `autocommit=True`, dukungan `KAPUAS_ENV` | Selesai |
| `edge/cut.sh` | "Tombol putus" broker (stop/start/restart/status) | Selesai |
| `edge/drill.sh` | Gladi uji gangguan 5 langkah, reproducible (`--reset`, trap cleanup, `KAPUAS_ENV`/`KAPUAS_PYTHON`) | Selesai |
| `edge/test_node.py` | 6 unit test tanpa broker/DB | Selesai (6/6) |
| `edge/B5-log.md` | Log B5 (uji gangguan) + hasil | Selesai (tautan rekaman belum diisi) |
| `edge/B2-buffer-size.md` | Ukuran buffer 72 jam (bahan Tabel B2 Peran 4) | Selesai |
| `edge/bab4-offline-first.md` | Draf uraian alur offline-first untuk Bab 4 | Selesai |
| `edge/mosquitto/mosquitto.conf` | Konfigurasi broker + **bridge inbound** ke `broker.hivemq.com` (sebelumnya `test.mosquitto.org`, lihat 4.6) | Selesai |
| `edge/wokwi/` | Bentuk fisik demo: firmware ESP32 (Wokwi) + diagram + README, sebagai `node01` | Selesai (e2e Wokwi → dashboard, 10 Des) |
| `edge/relay.py` | Alternatif bridge publik→lokal sebagai proses (paho) + `--selftest` | Selesai |

### Pemetaan ke brief

| Butir brief Peran 2 / Tabel | Terpenuhi oleh | Bab |
|---|---|---|
| R3 alur offline-first (kerja saat putus, kirim ulang tanpa hilang/duplikat) | `node.py`, `subscriber.py`, `sync.py`, B5 | 4, 6 |
| R5 kesiapan gangguan + uji 5 langkah | `drill.sh`, `B5-log.md` | Lampiran B5, 6 |
| Buffer persisten, alarm lokal, prioritas, QoS 1, ACK, buffer penuh | `node.py` | 6 |
| Data nyata Peran 2 → `readings` untuk Peran 3 | `subscriber.py`/`sync.py`, dashboard | 5, 6 |
| Tabel B2 ukuran buffer 72 jam (untuk Peran 4) | `B2-buffer-size.md` | Lampiran B2 |
| Masukan Bab 4 (alur offline-first) | `bab4-offline-first.md` + temuan di bawah | 4 |

---

## 1. Kelebihan

| ID | Temuan | Bukti | Bab |
|---|---|---|---|
| K2-01 | **Offline-first terbukti**: broker dimatikan, node tetap membaca & mencatat; setelah broker hidup, backlog terkirim dan `fog = cloud = 23` baris. | Uji 6 Des 2026 (`drill.sh`): buffer 6 → 8 saat putus, lalu 0; fog 23, cloud 23. | 4, 6 |
| K2-02 | **Tanpa data hilang & tanpa duplikat**: `seq` 1–23 tanpa lubang, 0 `msg_id` ganda. Hapus buffer hanya pada PUBACK + ingest idempoten `ON CONFLICT (msg_id) DO NOTHING`. | `verify.py` → `HASIL: OK`; fog/cloud sama. | 4, 6 |
| K2-03 | **Bukti pesan benar-benar tertahan di edge**: ±13–14 baris punya selisih `received_utc − ts_utc` > 3 s (sampai ±33 s). | Tabel B5 langkah 5; reproduksi `bash edge/drill.sh`. | 6, B5 |
| K2-04 | **Alarm lokal mandiri**: 8 baris `ALARM lokal` tercetak selama broker mati — tidak bergantung broker/cloud (R3). | B5 langkah 2. | 2, 6 |
| K2-05 | **Persistensi buffer**: node dipaksa mati lalu dijalankan lagi; isi buffer tidak hilang dan `seq` lanjut (6 → 8). Buffer SQLite + WAL, bukan list memori. | B5 langkah 3. | 6 |
| K2-06 | **Prioritas antrean** alarm → terbaru → riwayat; telemetri terlama dibuang saat buffer penuh, **alarm belum terkirim tidak pernah dibuang**. | Urutan `seq` alarm (7–12) lalu telemetri (13–16) setelah broker hidup; `node.py` `Buffer`. | 6 |
| K2-07 | **Dapat diuji ulang**: gladi 5 langkah otomatis, `--reset` untuk mulai bersih, membersihkan proses sendiri. | `bash edge/drill.sh [--reset]`. | B5, Lampiran |
| K2-08 | **Logika inti diuji tanpa broker/DB**. | `edge/test_node.py`: 6 unit test lolos. | Lampiran |
| K2-09 | **Ukuran buffer 72 jam terukur (bukan taksiran)**: ≈1,14 MiB untuk 4.320 pesan (±276 B/pesan, termasuk overhead SQLite). | `B2-buffer-size.md`; payload telemetri 198 B, alarm 200 B. | B2, 6 |
| K2-10 | **Kontrak dipatuhi** (`msg_id`, topik `kapuas/<node>/telemetry|alarm`, waktu UTC, `simulated`). Subscriber/sync/verify/dashboard tidak perlu diubah. | `msg_id`=`node01-{seq:06d}` (alarm `-alarm`); dashboard menampilkan `readings` node01. | 4, 6 |
| K2-11 | **Integrasi Peran 2 → 3 terverifikasi**: dashboard Command Center menampilkan muka air + level alert `node01` dari `db-cloud`. | Tangkapan layar pengguna, 6 Des 2026. | 5, 6 |
| K2-12 | **Nilai lebih bentuk fisik IoT, terbukti e2e**: ESP32 di Wokwi → HiveMQ → bridge → subscriber → `db-fog` → sync → `db-cloud` → dashboard. Potensiometer dinaikkan ke 550 cm → ESP mengirim `node01-000008-alarm` (Awas) dan dashboard menampilkannya. | Uji 10 Des 2026: seq 1–8 lengkap, fog = cloud = 8, selisih `received_utc − ts_utc` 0,7–6,1 s; `/api/overview` node01 = 550 cm, level 3. Lihat 4.6. | 4, 6 |
| K2-15 | **Buffer + backoff ESP bekerja saat koneksi tersendat**: MQTT dari Wokwi putus beberapa kali, pesan tetap di buffer, reconnect 1 s, lalu terkirim; `seq` tanpa lubang. | Log Serial Wokwi 10 Des (`[mqtt] terputus` → `tersambung, buffer=1` → `ACK`); `seq` 1–20 lengkap di DB. | 6 |
| K2-13 | **Bug reconnect ditemukan & diperbaiki saat gladi** (lihat bagian 4) — bukan disembunyikan. | `B5-log.md` bagian "Perbaikan". | 6 |
| K2-14 | **Keamanan dasar**: DB & broker hanya di `127.0.0.1`; rahasia di `.env` (tidak di Git); bridge publik **inbound saja** sehingga data lokal tidak dikirim keluar. | `docker-compose.yml`, `mosquitto.conf`, `.gitignore`. | 4 |

## 2. Keterbatasan

| ID | Temuan | Dampak | Bab | Status |
|---|---|---|---|---|
| T2-01 | **Semua data node SIMULASI**: muka air = random walk + surge, bukan sensor/hidrologi nyata. Ambang lokal Waspada ≥ 400 / Siaga ≥ 450 / Awas ≥ 500 cm adalah **asumsi prototipe**, bukan SOP BPBD. | Setiap angka/grafik wajib berlabel SIMULASI; tidak untuk keputusan nyata. | 2 | Selesai (dilabeli) |
| T2-02 | Ambang & bentuk gelombang tidak dikalibrasi ke data sungai nyata. | Level alert bisa tidak realistis. | 2 | Terbuka: kalibrasi bila ada data muka air |
| T2-03 | **Bridge publik anonim** (`broker.hivemq.com`): siapa pun bisa membaca/menyuntik topik `<prefix>/#`. | Injeksi data palsu mungkin; hanya untuk SIMULASI. | 4 | Terbuka: pindah ke broker ber-auth/TLS (mis. HiveMQ Cloud) |
| T2-04 | **Semantik offline via bridge berbeda**: PUBACK datang dari broker **publik**, bukan fog. Jika fog mati tapi internet hidup, buffer bisa terkuras ke publik sebelum sampai `db-fog`. | Uji "putus" pada bridge tidak identik dengan `node.py`. | 4 | Selesai (tercatat) |
| T2-05 | PUBACK menjamin **broker** menerima, bukan DB sudah menulis. | Ada jendela broker → `db-fog`; dimitigasi dengan ingest idempoten. | 4 | Selesai (mitigasi) |
| T2-06 | **ESP/Wokwi tidak menjalankan SQLite**: buffer = file JSONL di LittleFS. **Di Wokwi web partisi `spiffs` tidak ada**, LittleFS gagal mount (`partition "spiffs" could not be found`), jadi buffer ESP hanya di RAM dan hilang saat reset. | "Buffer tahan restart" hanya bisa didemokan dengan `node.py` (K2-05), bukan Wokwi. | 6 | Diterima untuk prototipe |
| T2-07 | Uji memakai **1 node + 1 subscriber**; skenario banyak node dan skala belum diuji. | Klaim kualitas hanya untuk skala demo. | 6, 7 | Terbuka |
| T2-08 | Gladi singkat (23 pesan, jeda ±33 s), bukan uji 72 jam penuh atau putus berhari-hari. | Ketahanan jangka panjang belum terbukti; buffer 72 jam hanya dihitung ukurannya. | 6, B5 | Terbuka |
| T2-09 | "Tombol putus" memutus **broker**, bukan seluruh jaringan node; energi/baterai belum diuji (masuk B3 Peran 4). | Uji gangguan belum mencakup semua mode kegagalan. | 4 | Terbuka |
| T2-10 | Bridge butuh internet & port 1883 keluar; jika jaringan kampus memblokir, perlu 8883/TLS. Broker publik juga bisa tiba-tiba menolak koneksi (`test.mosquitto.org`, 10 Des). | Demo bentuk fisik bergantung jaringan dan layanan pihak ketiga. | 4 | Terbuka: siapkan TLS / broker cadangan |
| T2-11 | **WiFi Wokwi (`Wokwi-GUEST`) kadang tidak tersambung sama sekali**; tanpa WiFi, NTP tidak sinkron dan ESP tidak mencatat pesan (hanya alarm lokal). | Demo Wokwi bisa gagal di luar kendali kode; solusi: Stop/Start ulang atau reload halaman. | 6 | Diterima (cadangan: `node.py`) |
| T2-12 | **Jam simulasi Wokwi tertinggal** dari jam asli, makin jauh tiap MQTT tersendat (selisih 60 → 150 s). Diperbaiki dengan sinkron NTP tiap 15 s; efek sampingnya `ts_utc` bisa melompat maju saat koreksi (mis. 14.10.52 → 14.11.50). | Latensi dari Wokwi hanya sahih setelah perbaikan; urutan tetap benar karena `seq`. | 6 | Selesai (mitigasi) |
| T2-13 | **ESP dan `node.py` sama-sama `node01`**, sedangkan `seq` ESP mulai dari 1 tiap run Wokwi (NVS tidak persisten di Wokwi web). `msg_id` yang sudah ada dibuang diam-diam oleh `ON CONFLICT`. | Sebelum tiap demo Wokwi, kosongkan `readings` node01; jangan jalankan `node.py` bersamaan. | 6 | Diterima untuk demo |
| T2-14 | Wokwi mengirim tiap **5 s** (`PERIOD_MS`, demo dipercepat), kontrak 1 pesan/menit. Dashboard refresh tiap 60 s (`REFRESH_MS`, Peran 3), jadi perubahan baru terlihat setelah F5 atau ≤ 60 s. | Wajib disebut saat demo/laporan. | 6 | Diterima untuk demo |

## 3. Keputusan desain

| ID | Keputusan | Alasan | Bab | Status |
|---|---|---|---|---|
| D2-01 | Buffer memakai **SQLite persisten** (bukan list memori). | Syarat brief; terbukti tahan restart (K2-05). | 5, 6 | Selesai |
| D2-02 | Baris buffer dihapus **hanya setelah PUBACK** (`on_publish`), bukan saat publish. | "Terkirim" berarti broker sudah menerima → tidak ada pesan hilang (K2-02). | 5, 6 | Selesai |
| D2-03 | Urutan kirim **alarm → terbaru → riwayat**; saat penuh buang telemetri tertua, **jangan buang alarm belum terkirim**. | Peringatan bahaya lebih penting daripada data lama (K2-06). | 5 | Selesai |
| D2-04 | Publish **hanya saat terhubung, satu pesan in-flight**. | Mencegah antrean memori paho mengacaukan urutan prioritas. | 5, 6 | Selesai |
| D2-05 | Subscriber memakai **sesi persisten + langganan ulang saat reconnect**. | Broker mengantre QoS 1 selama subscriber sempat putus → tidak ada pesan hilang (K2-13). | 4, 5 | Selesai |
| D2-06 | Ingest & sinkron **idempoten** (`ON CONFLICT`), `received_utc` dipertahankan. | Pengiriman ulang aman; jumlah fog = cloud (K2-02). | 4, 5 | Selesai |
| D2-07 | Ambang lokal 400/450/500 cm dinyatakan **eksplisit sebagai asumsi prototipe**. | Kejujuran data; mudah diganti bila ada acuan (T2-01/T2-02). | 2, 5 | Selesai |
| D2-08 | Simpan `seq` di tabel `meta` SQLite (satu transaksi dengan buffer). | `seq` tidak mundur walau proses restart. | 6 | Selesai |
| D2-09 | Bentuk fisik memakai **Wokwi ESP32 + bridge inbound** (bukan relay proses). | Menunjukkan node IoT tanpa hardware; inbound-only agar data lokal tidak bocor ke publik. | 4, 5 | Selesai |
| D2-10 | Firmware ESP: callback MQTT hanya menyetel flag, semua proses di `loop()`; reconnect **exponential backoff 1 → 30 s**; alarm lokal dievaluasi tiap 200 ms, terpisah dari jadwal kirim. | Callback `AsyncMqttClient` jalan di task lain (hindari race pada buffer); alarm tidak menunggu siklus kirim. | 5, 6 | Selesai |
| D2-11 | Satu node saja di dashboard: ESP Wokwi memakai **`node01`** (node02 dihapus dari seed). | Permintaan tim agar demo tidak menampilkan dua node; konsekuensi di T2-13. | 5 | Selesai |

**Usulan tiga keputusan untuk Bab 5:** D2-01 (SQLite buffer), D2-02 (hapus hanya setelah PUBACK), D2-05 (sesi persisten + resubscribe).

## 4. Bukti untuk Bab

### 4.1 B5 — uji gangguan 5 langkah (`edge/B5-log.md`)
| # | Langkah | Buffer pending | fog | cloud |
|---|---|---|---|---|
| 1 | Baseline online | 0 | 6 | 5 |
| 2 | Putus broker (`cut.sh stop`) | 6 | 6 | 6 |
| 3 | Restart node paksa | 6→8 | 6 | 6 |
| 4 | Nyalakan broker (`cut.sh start`) | 0 | 23 | 23 |
| 5 | Verifikasi (`verify.py`) | 0 | 23 | 23 |

Kunci: `seq` 1–23 tanpa lubang, **0 `msg_id` ganda**, ±13–14 baris gap `received_utc − ts_utc` > 3 s (sampai ±33 s), **8 baris alarm lokal** saat broker mati. Reproduksi: `bash edge/drill.sh` (reset: `--reset`).

### 4.2 B2 — ukuran buffer 72 jam (`edge/B2-buffer-size.md`)
- Payload telemetri **198 B**, alarm **200 B**.
- 4.320 pesan → file SQLite **1.191.936 B = 1.164,0 KiB ≈ 1,14 MiB**; **±276 B/pesan** (termasuk overhead SQLite). Payload saja ±844 KiB.
- Metode: `node.Buffer(max_buffer=4320)`, isi 4.320 pesan, `wal_checkpoint(TRUNCATE)`, `os.path.getsize`.

### 4.3 Bridge broker publik (nilai lebih bentuk fisik)
Uji live: publish ke broker publik topik `kapuas-demo-7f3a/selftest/ping` → muncul di lokal sebagai `kapuas/selftest/ping` (`ping-ok`). Diuji dengan `test.mosquitto.org` (6 Des) dan `broker.hivemq.com` (10 Des). Konfigurasi saat ini (inbound saja):
```
connection kapuas-public
address broker.hivemq.com:1883
remote_clientid kapuas-fog-bridge-7f3a
cleansession false
notifications false
try_private false
bridge_protocol_version mqttv311
topic # in 1 kapuas/ kapuas-demo-7f3a/
```
Remap benar: remote `kapuas-demo-7f3a/node01/telemetry` → lokal `kapuas/node01/telemetry` (subscriber tidak diubah).

### 4.4 Bug reconnect yang ditemukan saat gladi (`B5-log.md`)
1. Subscriber harus **langganan ulang tiap reconnect** + **sesi persisten** (`clean_session=False`).
2. Publisher harus **membuang in-flight** saat disconnect (pesan belum ACK tetap di buffer & dikirim ulang).
3. Subscriber harus aktif & tersubscribe **sebelum** node mulai.

### 4.5 Kontrak & perintah verifikasi
- Pesan: `{msg_id, node_id, seq, ts_utc, type, water_level_cm, battery_pct, alert_level, simulated}`; `msg_id`=`node01-{seq:06d}` (alarm `-alarm`).
- Unit test: `cd edge && python -m unittest -v` (6/6).
- Verifikasi: `python edge/verify.py --db edge/node_buffer.sqlite` → `HASIL: OK`.
- Gladi: `bash edge/drill.sh` (tanpa `.env`: set `KAPUAS_ENV`, `KAPUAS_PYTHON`).

### 4.6 Uji e2e Wokwi → dashboard (10 Des 2026)
Masalah yang ditemukan dan perbaikannya, berurutan:

| # | Gejala | Penyebab | Perbaikan |
|---|---|---|---|
| 1 | Tombol, LED, buzzer tampak tersambung ke satu jalur di diagram | Nama pin di `diagram.json` salah | Pin `D34` (pot), `D4` (tombol), `D2` (LED), `D15` (buzzer) |
| 2 | ESP crash `assert failed` begitu WiFi tersambung | Library `AsyncTCP` lama (me-no-dev) tidak cocok dengan ESP32 core 3.x | `libraries.txt`: `Async TCP` (ESP32Async) |
| 3 | Library Manager Wokwi: "Error loading library index" | Gangguan index Wokwi | Tulis `libraries.txt` manual (New file…); kompilasi tetap membaca file itu |
| 4 | WiFi tidak tersambung / timestamp 1970 | NTP dipanggil sebelum WiFi siap | `WiFi.begin(..., 6)` non-blok, `configTime` setelah WiFi tersambung, catat hanya bila jam valid |
| 5 | Bridge putus terus, broker lokal tidak menerima apa pun | `test.mosquitto.org` menolak **semua** klien MQTT (juga klien Python acak via IPv4) | Pindah ke `broker.hivemq.com` (sketch, bridge, default `relay.py`) |
| 6 | Bridge ke HiveMQ tidak pernah dapat CONNACK, padahal `mosquitto_sub` dari container yang sama berhasil | Handshake bridge Mosquitto | `try_private false` + `bridge_protocol_version mqttv311` |
| 7 | ESP dapat ACK tapi data tidak muncul di DB | `msg_id` ESP (`seq` dari 1) sama dengan baris lama → dibuang `ON CONFLICT` (perilaku idempoten yang benar) | Kosongkan `readings` node sebelum demo (T2-13) |
| 8 | Waktu data di dashboard "macet", selisih tiba 60 → 150 s | Jam simulasi Wokwi tertinggal (T2-12) | `sntp_set_sync_interval(15000)` sebelum `configTime` → selisih 0,7–6,1 s |

Hasil akhir: seq 1–8 `node01` lengkap di fog dan cloud, termasuk satu pesan `alarm` level 3 (550 cm) yang tampil di dashboard. Cek ulang: `docker exec kapuas-ews-db-fog-1 psql -U kapuas -d kapuas -c "select msg_id, water_level_cm, alert_level, received_utc - ts_utc from readings order by seq"`.

**Catatan data:** data `readings` lama (node01 hasil gladi B5 6 Des, 42 baris, dan data uji node02) sudah dihapus dari DB lokal pada 10 Des agar demo Wokwi bersih. Angka B5 di 4.1 tetap sahih (tercatat di `B5-log.md`), tetapi barisnya tidak lagi ada di DB; ulangi dengan `bash edge/drill.sh --reset` bila perlu bukti ulang.

## 5. Tindak lanjut terbuka

- [x] Isi **nama pelaku** di `edge/B5-log.md` (Muhammad Hisyam Faturrahman) dan rekaman terminal uji ulang 5 menit (`edge/rekaman/`, 10 Des 2026). Video demo Wokwi → dashboard direkam 11 Des 2026; sisa: tempel tautannya di `edge/B5-log.md`.
- [ ] Tetapkan prefix publik final; pindah ke broker **ber-auth/TLS** sebelum memakai data nyata (T2-03).
- [ ] Aktifkan bridge di stack tim (merge branch → `docker compose restart mosquitto`) dan ulangi uji `selftest/ping`.
- [ ] Setelah merge: anggota lain jalankan ulang `db/seed_points.sql` dan hapus baris `node02` bila sempat dibuat (`DELETE FROM nodes WHERE node_id='node02'`, setelah `readings` node02 dihapus).
- [ ] Usulan ke Peran 3: KPI "Muka air" memakai `nodes[0]` dan banner status ikut pembacaan basi; pertimbangkan `REFRESH_MS` lebih pendek saat demo (T2-14).- [ ] Rekaman layar cadangan 3–5 menit (bila belum).
- [ ] Serahkan `B2-buffer-size.md` ke Peran 4 untuk Tabel B2.
- [ ] Rapikan `bab4-offline-first.md` sesuai format laporan Bab 4.
- [ ] Integrasi dashboard: pastikan status/alert dari `readings` tampil (menutup T-14 di `docs/temuan-peran3.md`).
- [ ] Opsional nilai lebih: uji dengan hardware ESP32 asli atau kalibrasi ambang bila ada data muka air.

# Kapuas EWS: Prototipe Peringatan Dini Banjir DAS Kapuas

Proyek Akhir Kelompok **SK3104 IT in Disaster Management**, Jalur A (Banjir DAS Kapuas).

> **Prototipe pembelajaran, bukan sistem resmi.** Tidak boleh dipakai sebagai dasar keputusan nyata.
> Semua perangkat (node sensor, link, baterai) **disimulasikan**. Setiap angka, grafik, atau data dari simulasi wajib berlabel **SIMULASI**.

Pertanyaan yang dijawab sistem: **apakah debit sungai akan melewati ambang siaga dalam 3 hari ke depan, dan desa serta fasilitas mana yang perlu disiapkan lebih dulu?**

---

## Daftar isi

1. [Keputusan rapat kontrak](#1-keputusan-rapat-kontrak-isi-saat-rapat)
2. [Gambaran arsitektur](#2-gambaran-arsitektur)
3. [Struktur repo](#3-struktur-repo)
4. [Cara menjalankan](#4-cara-menjalankan)
5. [Peran dan tanggung jawab](#5-peran-dan-tanggung-jawab)
6. [Kontrak Bersama](#6-kontrak-bersama)
7. [Alur kerja Git](#7-alur-kerja-git)
8. [Jadwal sprint dan titik integrasi](#8-jadwal-sprint-dan-titik-integrasi)
9. [Aturan main](#9-aturan-main)
10. [Daftar periksa pengumpulan](#10-daftar-periksa-pengumpulan-lampiran-c)
11. [Sumber data dan atribusi](#11-sumber-data-dan-atribusi)

---

## 1. Keputusan rapat kontrak (isi saat rapat)

| Keputusan | Isi |
|---|---|
| Kabupaten | Kapuas Hulu |
| Titik sungai (`point_id`, lat, lon) | `kapuas_putussibau`, 0.856053, 112.925850 (Sungai Kapuas, Putussibau) |
| Node simulasi (`node_id`, lat, lon) | `node01`, 0.857276, 112.928511 (SIMULASI, ~330 m dari titik sungai) |
| Ambang debit | persentil ke-__ dari data latih (alasan ditulis Peran 1) |
| Dashboard | Leaflet + API kecil (Python, GeoJSON dari PostGIS) |
| Laptop demo | milik Peran 3 |
| Tanggal sprint | 06 Desember 2026 |
| Jam pengumpulan & jadwal showcase | 11 Desember 2026 (konfirmasi ke dosen) |

Tingkat alert sudah disepakati: **0 = Normal, 1 = Waspada, 2 = Siaga, 3 = Awas**.

Titik sungai dan node dimasukkan ke DB lewat [`db/seed_points.sql`](db/seed_points.sql). **Peran 1:** unduh data historis GloFAS dengan koordinat titik sungai yang sama. Open-Meteo memetakannya ke sel grid GloFAS 0.875, 112.925 (~2 km ke utara titik); selisih ini masuk catatan jujur Bab 2.

---

## 2. Gambaran arsitektur

```
 EDGE (SIMULASI)                FOG (posko, laptop demo)                  CLOUD (proses terpisah)
┌──────────────────┐  MQTT    ┌───────────┐   ┌────────────┐  sinkron   ┌──────────────┐
│ node sensor      │  QoS 1   │ Mosquitto │──▶│ subscriber │──────────▶ │ db-cloud     │
│ + buffer SQLite  │────────▶ │           │   │  ▼         │ idempoten  │ (PostGIS)    │
│ + alarm lokal    │          └───────────┘   │ db-fog     │            └──────┬───────┘
└──────────────────┘                          │ (PostGIS)  │                   │
   alarm lokal tidak                          └────────────┘                   ▼
   bergantung cloud        Open API (Open-Meteo Flood, BMKG) ──▶ ingest ──▶ DB ──▶ dashboard
```

Opsional (bentuk fisik): node ESP32 di Wokwi → broker publik `broker.hivemq.com` → **bridge inbound** ke Mosquitto fog → subscriber yang sama. Lihat [`edge/wokwi/README.md`](edge/wokwi/README.md).

Diagram resmi satu halaman (edge/fog/cloud, buffer, sinkron, backup, failover) dibuat Peran 4 di `docs/`.

---

## 3. Struktur repo

```
data_model/   Peran 1: unduh data, fitur, model, evaluasi, tulis predictions
edge/         Peran 2: node simulasi, buffer, MQTT, subscriber, sinkron, skrip uji
db/           Peran 3: schema.sql (Kontrak Bersama), queries.sql, impor & ingest
dashboard/    Peran 3: dashboard Command Center
docs/         Peran 4: diagram, Tabel B1–B6, laporan, slide
docker-compose.yml   lingkungan bersama (2× PostGIS, Mosquitto, Grafana opsional)
.env.example         templat variabel lingkungan (tanpa nilai rahasia)
requirements.txt     dependensi Python bersama
```

---

## 4. Cara menjalankan

**Prasyarat:** Docker (Docker Desktop, atau Docker Engine di WSL2), Python 3.11+, Git. Langkah khusus WSL ada di [4a](#4a-docker-dan-python-di-wsl2).

```bash
# 1. Siapkan variabel lingkungan (isi POSTGRES_PASSWORD)
cp .env.example .env

# 2. Jalankan DB fog, DB cloud, dan broker
docker compose up -d
#    tambah Grafana jika dipakai:  docker compose --profile grafana up -d

# 3. Lingkungan Python
python -m venv venv             # venv selalu di dalam folder proyek (diabaikan Git)
venv\Scripts\activate           # Windows  (Linux/macOS/WSL: source venv/bin/activate)
pip install -r requirements.txt

# 4. Cek DB
docker compose exec db-fog psql -U kapuas -d kapuas -c "\dt"
```

| Layanan | Alamat dari laptop |
|---|---|
| db-fog | `localhost:5432` |
| db-cloud | `localhost:5433` |
| Mosquitto | `localhost:1883` |
| Grafana (opsional) | `http://localhost:3000` |

Catatan:
- `schema.sql` hanya dijalankan saat volume DB **pertama kali** dibuat. Jika schema berubah: `docker compose down -v` lalu `up -d` lagi (**menghapus isi DB lokal**).
- "Tombol putus" untuk uji gangguan: `docker compose stop mosquitto`, lalu `docker compose start mosquitto`.
- Langkah menjalankan tiap bagian (node, subscriber, ingest, model, dashboard) ditambahkan pemilik peran ke bagian ini.
- **Peran 3 (sudah tersedia):** urutan ingest di [`db/README.md`](db/README.md) (seed titik → Open-Meteo → zona genangan → fasilitas OSM → batas desa BIG → BMKG), dashboard di [`dashboard/README.md`](dashboard/README.md) (`venv/bin/python dashboard/server.py`, buka http://localhost:8080).
- **Sebelum gladi/demo:** `bash db/gladi_refresh.sh` (terminal WSL, ~6 menit) menyegarkan semua data Peran 1-3 dan melaporkan apa yang belum siap. Rincian di [`db/README.md`](db/README.md).
- Port 8000 sering sudah dipakai layanan Windows (`svchost`). API dashboard memakai port lain, misalnya 8080.

### 4a. Docker dan Python di WSL2

Untuk anggota yang menjalankan Docker Engine di Ubuntu WSL2 (bukan Docker Desktop). Semua perintah dijalankan **di terminal Ubuntu**.

```bash
# Sekali saja: memori WSL minimal 4 GB. Di Windows, isi C:\Users\<nama>\.wslconfig:
#   [wsl2]
#   memory=4GB
# lalu jalankan `wsl --shutdown` dari PowerShell (mematikan semua distro WSL).

cd "/mnt/c/<path ke repo>/kapuas-ews"     # tanda kutip wajib jika path mengandung spasi
cp .env.example .env                         # isi POSTGRES_PASSWORD
docker compose up -d

# Titik sungai + node ke kedua DB
docker compose exec -T db-fog   psql -U kapuas -d kapuas < db/seed_points.sql
docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/seed_points.sql

# Venv di dalam folder proyek
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

- Port container tetap bisa diakses dari Windows lewat `localhost` (misalnya DBeaver/pgAdmin ke `localhost:5433`).
- Di VS Code, buka folder lewat ekstensi **WSL** lalu pilih interpreter `venv/bin/python`.
- Satu folder `venv/` hanya bisa dipakai satu sistem: venv buatan WSL (`venv/bin/`) tidak bisa dipakai Python Windows (`venv\Scripts\`), begitu juga sebaliknya.
- Jangan menjalankan `wsl ... docker compose` dari Git Bash: path `/mnt/c/...` diubah otomatis oleh Git Bash. Pakai terminal Ubuntu atau PowerShell.
- **Clone di Windows lalu jalan di WSL:** `.gitattributes` memaksa akhir baris LF. Bila clone dibuat sebelum aturan ini, skrip bash dan `.env` bisa rusak (`$'\r': command not found`). Perbaiki dengan checkout ulang setelah commit/stash: `git rm -rq --cached . && git reset -q --hard`.

---

## 5. Peran dan tanggung jawab

| Peran | Penanggung jawab | Komponen brief | Folder | Bagian laporan |
|---|---|---|---|---|
| 1. Data & Model | Gibran | R2 | `data_model/` | Bab 2, Bab 3, Lampiran B1 |
| 2. Edge & Komunikasi | Reimon | R3 (alur offline-first), R5 | `edge/` | Bab 6, Lampiran B5, masukan Bab 4 |
| 3. Basis Data & Dashboard | Fatur | R4 | `db/`, `dashboard/` | Bab 5 |
| 4. Arsitektur, Resiliensi & Koordinator | Reza | R1, R3 (hitungan & diagram) | `docs/` | Bab 1, 4, 7, 8, Lampiran B2–B4, B6 |

Di tanya jawab, **setiap anggota harus bisa menjelaskan kode dan angka di bagiannya sendiri** dan memahami garis besar bagian anggota lain.

### Peran 1: Data & Model (R2)

**Tujuan:** model yang memprediksi "debit melewati ambang dalam 3 hari ke depan", dievaluasi dengan jujur dan bisa dijalankan ulang.

- [x] Unduh debit harian historis Open-Meteo Flood (GloFAS) untuk titik yang disepakati, rentang selama mungkin. Simpan CSV mentah, catat tanggal unduh dan atribusi.
- [x] Unduh hujan historis harian (misalnya Open-Meteo Historical / ERA5) untuk lokasi yang sama.
- [x] Bersihkan data, catat data hilang. Data sintetis (jika ada) diberi label dan tidak jadi satu-satunya dasar klaim performa.
- [x] Target: `y(t) = 1` jika debit maksimum hari t+1..t+3 melewati ambang. **Ambang dihitung hanya dari data latih**, alasan persentil ditulis.
- [x] Fitur lag & rolling (lag 1/2/3/7, rata-rata & maksimum 3/7 hari, hujan kumulatif 1/3/7). **Fitur hari t hanya memakai data sampai hari t.**
- [x] Split kronologis dengan **jeda 3 hari**; imputer & scaler di dalam `Pipeline`; seed tetap.
- [x] Baseline persistensi + satu model pembanding (Random Forest `class_weight="balanced"` atau Logistic Regression).
- [x] Tabel B1: TP/FP/FN/TN, precision, recall, F1 untuk ambang 0,5 / 0,3 / 0,1 + baseline. Tetapkan cFP dan cFN beserta alasan, pilih ambang dengan biaya total terkecil.
- [x] Jelaskan jebakan akurasi dengan angka sendiri ("model yang selalu menjawab aman mendapat akurasi X%").
- [x] Tulis luaran ke tabel `predictions` (termasuk pemetaan probabilitas → `alert_level` 0–3).

**Status (11 Des 2026):** semua butir selesai; bukti dan angka di `docs/temuan-peran1.md` (10.926 hari tanpa nilai hilang, split 80:20 dengan jeda 3 hari, Tabel B1, recall 0,965 / precision 0,422 pada ambang 0,1, 31 prediksi dimuat ke `predictions`).

**Output:** skrip/notebook di `data_model/`, CSV contoh kecil, Tabel B1, confusion matrix.
**Bergantung pada:** titik sungai dari rapat. **Dibutuhkan oleh:** Peran 3 (`predictions`), Peran 4 (angka ukuran sukses Bab 1).
**Catatan jujur wajib:** debit GloFAS adalah keluaran model (resolusi ±5 km) sebagai pengganti data muka air lokal yang terbatas; titiknya bisa meleset dari lokasi sungai nyata. Jika model tidak lebih baik dari baseline, laporkan apa adanya.

### Peran 2: Edge & Komunikasi (R3 alur offline-first, R5)

**Tujuan:** node simulasi yang tetap bekerja saat jaringan putus, lalu mengirim ulang tanpa data hilang dan tanpa duplikat. Bagian yang paling menentukan nilai.

**Status (10 Des 2026):** inti offline-first selesai dan lulus gladi B5 (6 Des). Nilai lebih: node fisik ESP32 di Wokwi (sebagai `node01`) terbukti e2e sampai dashboard lewat bridge `broker.hivemq.com` (10 Des). Sisa: tautan rekaman B5. Log temuan: [`docs/temuan-peran2.md`](docs/temuan-peran2.md).

- [x] Skrip node muka air (**SIMULASI**): 1 pembacaan/menit, `msg_id` unik, waktu UTC, format sesuai [Kontrak Bersama](#6-kontrak-bersama). Interval boleh dipercepat saat demo asal dicatat.
- [x] **Buffer persisten SQLite** di node (bukan list di memori).
- [x] Evaluasi ambang lokal → **alarm lokal** yang tetap jalan walau broker dan cloud mati.
- [x] Antrean keluar berprioritas: **alarm → data terbaru → riwayat**.
- [x] Kirim MQTT **QoS 1** dengan exponential backoff. **Hapus dari buffer hanya setelah ACK** (`on_publish`). Publish dari buffer hanya saat terhubung, supaya antrean memori paho tidak mengacaukan urutan prioritas.
- [x] Aturan buffer penuh: buang telemetri terlama dulu, **jangan pernah buang alarm yang belum terkirim**.
- [x] Subscriber fog → `db-fog` secara idempoten: `INSERT ... ON CONFLICT (msg_id) DO NOTHING`.
- [x] Sinkron `db-fog` → `db-cloud`, juga idempoten.
- [x] Skrip uji: "tombol putus" dan skrip verifikasi (jumlah baris node vs fog vs cloud, cek `msg_id` ganda).
- [x] Pimpin gladi uji gangguan 5 langkah, isi log B5, buat rekaman cadangan. (Gladi + log B5 7 Des; uji ulang 5 menit 10 Des terekam di `edge/rekaman/` dan bisa diulang dengan `OUTAGE_S=300 DRAIN_S=60 bash edge/drill.sh`. Demo Wokwi → dashboard 11 Des juga direkam video; tautan di `edge/B5-log.md`.)
- [x] Opsional nilai lebih: node fisik ESP32 di Wokwi (`edge/wokwi/`) dengan kontrak yang sama, lewat bridge broker publik → Mosquitto lokal.
- [x] Opsional nilai lebih: matikan proses node lalu nyalakan lagi, tunjukkan isi buffer tetap ada.

**Output:** `edge/`, konfigurasi Mosquitto, log B5, rekaman cadangan, uraian alur offline-first untuk Bab 4.
**Dibutuhkan oleh:** Peran 3 (data di `readings`), Peran 4 (ukuran pesan nyata dalam byte untuk Tabel B2).

### Peran 3: Basis Data & Dashboard (R4)

**Tujuan:** dashboard Command Center yang membaca dari DB sendiri, menjawab keputusan dalam 5 detik, dan tidak menampilkan peta kosong saat sumber gagal.

**Status (10 Des 2026):** bagian teknis selesai; **integrasi Peran 1, 2, dan 3 berhasil**: data node (Peran 2) dan prediksi model (Peran 1) tampil di dashboard, status dan alert berjenjang berjalan. Sisa: uji 5 detik, tangkapan layar dan Bab 5. Log temuan: [`docs/temuan-peran3.md`](docs/temuan-peran3.md).

- [x] `db/schema.sql` sudah tersedia (Kontrak Bersama). Isi `river_points` dan `nodes` dulu lewat `db/seed_points.sql`.
- [x] Impor data spasial: batas desa (282 desa, layanan publik BIG), poligon genangan (**SIMULASI**: buffer 500 m garis Sungai Kapuas OSM, karena tidak ada data genangan nyata), fasilitas OSM (86), titik sungai.
- [x] Worker ingest **minimal 2 Open API**: Open-Meteo Flood dan BMKG (282 desa). Simpan ke DB (cache), catat `source_status`, patuhi batas permintaan. **Browser tidak memanggil API langsung.**
- [x] Tiga kueri PostGIS di `db/queries.sql`, masing-masing menjawab satu keputusan (ketiganya terbukti memakai indeks):
  - `ST_Intersects`: desa yang beririsan dengan genangan → daftar desa prioritas.
  - `ST_DWithin` (geography, meter): fasilitas dalam X m dari genangan → fasilitas disiapkan/dievakuasi.
  - `ST_Buffer`: zona waspada X km dari sungai/titik pantau → desa di dalamnya.
  - Tunjukkan indeks dipakai dengan `EXPLAIN`.
- [x] Dashboard: status & kesegaran data di atas, 4–6 KPI, peta ≥ separuh layar, alert urut prioritas, detail di bawah. Luaran model tampil di peta/KPI (`readings` Peran 2 tampil sejak 9 Des 2026; `predictions` Peran 1 dimuat 10 Des 2026 lewat `data_model/load_to_db.py`).
- [x] Peta hujan prakiraan BMKG untuk seluruh 282 desa (kelas intensitas BMKG, bisa dimatikan, tombol "Seluruh Kapuas Hulu") dan panel model Peran 1: riwayat peluang vs kejadian nyata, data masukan, kinerja uji (recall 96,5%, precision 42,2%), dan batasan (prediksi satu titik sungai, bukan per desa). Selesai 10 Des 2026 (temuan K-24, D-13).
- [x] Aksesibilitas & kejujuran: kontras ≥ 4,5:1, status tidak hanya lewat warna (ikon/label), alert 3 tingkat teragregasi dengan **format 5 hal selaras CAP** (apa, di mana, seberapa pasti, tindakan, berlaku sampai), banner **"data terakhir"** saat sumber gagal, label SIMULASI, catatan "prototipe pembelajaran", atribusi BMKG / Open-Meteo / OSM / BIG.
- [x] Uji 5 detik pada 2 orang di luar kelompok (6 pertanyaan review UI, Lampiran D brief), catat hasilnya.

**Output:** `db/queries.sql`, skrip impor & ingest, `dashboard/`, tangkapan layar.
**Bergantung pada:** Peran 2 (`readings`), Peran 1 (`predictions`). Sebelum siap, pakai data dummy berlabel SIMULASI.

### Peran 4: Arsitektur, Resiliensi & Koordinator (R1, R3)

**Tujuan:** rancangan sistem bisa dipertanggungjawabkan dengan angka, dan laporan akhir utuh serta konsisten.

- [x] R1: pengguna, keputusan, horizon 3 hari, ukuran sukses terukur. Format alert 5 hal (apa, di mana, seberapa pasti, tindakan, berlaku sampai kapan) selaras field CAP + satu contoh alert.
- [x] Diagram arsitektur satu halaman (`docs/arsitektur-sistem.svg` + `.png`, dibuat sebagai SVG, bukan diagrams.net): sumber → ingestion → penyimpanan → API → presentasi; edge/fog/cloud, buffer, sinkron, backup, failover. Alarm lokal terlihat tidak bergantung cloud.
- [x] Tabel B2 ukuran buffer 72 jam (ukuran pesan nyata dari Peran 2).
- [x] Tabel B3 power budget (nilai datasheet bersumber atau asumsi eksplisit, derating, duty cycle, harga deteksi lebih lambat).
- [x] Tabel B4 availability serial & paralel + syarat independensi.
- [x] Minimal 3 SPOF + mitigasi; RPO/RTO untuk fungsi alarm dan arsip; jawaban checklist 8 pertanyaan (Lampiran D brief).
- [ ] Backup 3-2-1 (`pg_dump` di laptop, salinan offline di disk eksternal, salinan cloud) + **satu kali uji restore** tercatat (waktu, langkah, jumlah baris sebelum/sesudah). (Uji restore LULUS 10 Des, `docs/log-backup-restore.md`; salinan ke-2 offline dan ke-3 Drive belum.)
- [x] Koordinator: kumpulkan bab, rakit laporan (≤ 15 halaman di luar lampiran), daftar pustaka (termasuk penggunaan AI), Tabel B6, cek Lampiran C, alur showcase 8 menit. (Laporan dirakit di Google Docs tab "TUGAS UAS"; 10–11 Des Bab 1, 4, 5, 6, 7, 8 disesuaikan dengan sistem dan dipadatkan menuju batas 15 halaman.)

**Status (11 Des 2026):** R1, diagram, B2–B4, SPOF, RPO/RTO, dan jawaban 8 pertanyaan selesai (draf `docs/draf-peran4-B3-B4-SPOF.md`, sudah masuk Bab 1, 4, dan Subbab 8.6 laporan). Sisa: salinan backup ke-2 dan ke-3, perakitan akhir laporan, slide.

**Output:** diagram (PNG/PDF), Tabel B2–B4, catatan uji restore, laporan PDF, slide showcase.

---

## 6. Kontrak Bersama

Disepakati di rapat pertama, **tidak diubah sepihak**. Perubahan diumumkan di grup dulu.

### Topik MQTT

| Topik | Isi |
|---|---|
| `kapuas/<node_id>/telemetry` | pembacaan rutin |
| `kapuas/<node_id>/alarm` | alarm (prioritas tertinggi) |
| `kapuas/<node_id>/status` | baterai dan isi buffer (opsional) |

### Format pesan (JSON)

```json
{
  "msg_id": "node01-000123",
  "node_id": "node01",
  "seq": 123,
  "ts_utc": "2026-12-08T03:15:00Z",
  "type": "telemetry",
  "water_level_cm": 412.5,
  "battery_pct": 87.2,
  "alert_level": 0,
  "simulated": true
}
```

- `msg_id` wajib unik = kunci anti-duplikat di DB.
- `type` diisi `telemetry` atau `alarm`.
- Waktu selalu UTC.

### Tabel database

Definisi lengkap ada di [`db/schema.sql`](db/schema.sql). Ringkasnya:

| Tabel | Isi | Pengisi |
|---|---|---|
| `river_points` | titik sungai/pantau GloFAS | Peran 3 |
| `nodes` | node sensor simulasi + lokasi | Peran 2 & 3 |
| `readings` | pembacaan node, `msg_id` PRIMARY KEY | Peran 2 |
| `discharge_daily` | debit harian GloFAS per titik | Peran 1 & 3 |
| `weather_forecast` | prakiraan BMKG per desa (kode adm4) | Peran 3 |
| `predictions` | probabilitas & tingkat alert dari model | Peran 1 |
| `villages`, `flood_zones`, `facilities` | batas desa, poligon genangan, fasilitas OSM | Peran 3 |
| `source_status` | waktu sukses terakhir & error tiap sumber API | Peran 3 |

> `river_points` adalah **tambahan** dari dokumen pembagian kerja, supaya `discharge_daily`, `nodes`, dan `predictions` merujuk titik yang sama. Konfirmasi di rapat.

**Aturan teknis:** geometri SRID 4326, waktu `timestamptz` (UTC) dan ditampilkan WIB, data simulasi berkolom `simulated`.

---

## 7. Alur kerja Git

- Repo **privat**; keempat anggota sebagai kolaborator.
- Setiap peran bekerja di branch sendiri: `peran1-model`, `peran2-edge`, `peran3-dashboard`, `peran4-docs`.
- Merge ke `main` di **titik integrasi** (lihat bagian 8). Laptop demo selalu menjalankan `main`.
- Setiap peran hanya mengubah foldernya sendiri. **Berkas bersama** (`db/schema.sql`, `docker-compose.yml`, `.env.example`, `requirements.txt`) diubah satu orang yang ditunjuk: ______, setelah diumumkan di grup.
- Sebelum commit, cek `git status`: `.env`, buffer `*.sqlite`, dan data mentah **tidak boleh** ikut.
- Data mentah besar disimpan di Drive kelompok: ______ (tautan).

---

## 8. Jadwal sprint dan titik integrasi

**Malam sebelum sprint (wajib):** isi tabel di bagian 1, semua anggota berhasil `docker compose up -d`, data spasial sudah diunduh, 2 penguji uji 5 detik sudah dijadwalkan.

| Waktu | Peran 1 | Peran 2 | Peran 3 | Peran 4 |
|---|---|---|---|---|
| 08–09 | Semua: `docker compose up`, cek koneksi DB & broker | | | |
| 09–13 | Unduh data, target, fitur, split | Node + buffer SQLite + alarm lokal + publish | Impor spasial + 3 kueri + `EXPLAIN` | R1, draf diagram, B3, B4 |
| **13.00** | **Integrasi 1:** `readings` masuk DB (Peran 2 + 3). ✅ Tercapai 9 Des 2026 | | | |
| 14–17 | Baseline + model, Tabel B1, tulis `predictions` | Antrean prioritas, ACK, backoff, sinkron, skrip verifikasi | Ingest 2 API + dashboard | B2, SPOF, RPO/RTO, backup + uji restore |
| **17.00** | **Integrasi 2:** prediksi tampil di dashboard + uji gangguan pertama. ✅ Prediksi tampil 10 Des 2026; uji gangguan lulus (B5 Peran 2) | | | |
| 18–21 | Perbaikan, uji 5 detik, gladi R5, log B5, rekaman cadangan | | | |
| Hari berikutnya | Tulis bab masing-masing → serahkan ke Peran 4 → sesi saling menjelaskan (30 menit/peran) | | | |

Jika ada bagian macet lebih dari 1 jam saat sprint, langsung kabari grup supaya bisa dibantu atau lingkupnya dikurangi.

---

## 9. Aturan main

- **Label SIMULASI** pada setiap angka, grafik, atau data dari simulasi. Menyajikan data karangan sebagai data nyata = pelanggaran integritas akademik.
- **Tidak ada API key/password** di repo, laporan, atau layar yang dibagikan. Gunakan `.env`.
- **Cantumkan semua rujukan**, kode contoh, dan penggunaan alat bantu (termasuk AI) di laporan.
- **Hasil kurang bagus dilaporkan apa adanya.** Yang dilarang adalah mengarang atau menyembunyikan hasil.
- **Atribusi & lisensi:** BMKG wajib dicantumkan; PetaBencana CC BY-NC (nonkomersial); patuhi batas permintaan API; **jangan scraping** SiPongi+ atau InaRISK.
- **Catat kontribusi sendiri** (commit, file, bab) untuk Tabel B6.
- Masalah pembagian kerja disampaikan sejak awal: ke grup dulu, lalu ke dosen jika perlu.

---

## 10. Daftar periksa pengumpulan (Lampiran C)

- [x] Prototipe berjalan dari data sampai dashboard; bagian simulasi berlabel "SIMULASI". (node SIMULASI → MQTT → db-fog → db-cloud → dashboard, 9 Des 2026; prediksi Peran 1 tampil 10 Des 2026)
- [x] Minimal satu sumber data nyata dan minimal dua Open API nyata, lengkap dengan atribusi (Open-Meteo Flood + BMKG, ditampilkan di dashboard).
- [x] Split kronologis dengan jeda; baseline; P/R/F1 pada minimal tiga ambang beserta alasan biaya. (Peran 1: split 80:20 jeda 3 hari, baseline persistensi, Tabel B1 di `data_model/outputs/`, cFP=1/cFN=10; rinci di `docs/temuan-peran1.md`)
- [x] Tiga kueri PostGIS (`ST_DWithin`, `ST_Intersects`, `ST_Buffer`) berjalan dan menjawab keputusan.
- [x] Diagram arsitektur satu halaman, minimal tiga SPOF dan mitigasinya. (`docs/arsitektur-sistem.png`: edge/fog/cloud, buffer, sinkron, backup, failover, SPOF S1-S6 bernomor + kotak mitigasi; rinci di `docs/draf-peran4-B3-B4-SPOF.md`. Ditinjau Peran 4)
- [x] Tabel buffer, power budget, dan availability terisi, dengan asumsi dan sumber. (B2 dari angka terukur Peran 2; B3 memakai ESP32 Series Datasheet v5.3, sisa asumsi ditulis eksplisit; B4 asumsi eksplisit + dasar. `docs/draf-peran4-B3-B4-SPOF.md`)
- [x] Uji gangguan lima langkah terlog dan siap didemokan langsung. (Peran 2: `edge/B5-log.md`, 5/5 lulus, 190 baris fog = cloud, 0 duplikat; uji 5 menit dapat diulang dengan `OUTAGE_S=300 DRAIN_S=60 bash edge/drill.sh`; uji ulang 10 Des LULUS 215 = 215 baris dan terekam di `edge/rekaman/`)
- [x] Uji restore backup dilakukan satu kali dan dicatat. (10 Des 2026, LULUS db-cloud + db-fog, `docs/log-backup-restore.md`; salinan 3-2-1 ke-2 dan ke-3 masih manual)
- [x] Uji 5 detik pada dua orang di luar kelompok dicatat.
- [x] Kode dapat dijalankan ulang (README ini); tidak ada kunci API di dalamnya. (Uji clone bersih 10 Des 2026 LULUS setelah perbaikan akhir baris `.gitattributes` `eol=lf`, `docs/log-uji-clone-bersih.md`; kunci API bersih.)
- [x] Catatan kontribusi anggota terisi; semua anggota siap menjawab pertanyaan.

---

## 11. Sumber data dan atribusi

| Sumber | Dipakai untuk | Lisensi / catatan |
|---|---|---|
| Open-Meteo Flood API (GloFAS v4, Copernicus) | debit historis & prakiraan | CC BY 4.0; tautan "Weather data by Open-Meteo.com" wajib di dekat data; gratis non-komersial ≤ 10.000 panggilan/hari |
| Open-Meteo Historical (ERA5) | hujan historis | cek syarat atribusi di situs Open-Meteo |
| BMKG | prakiraan cuaca per desa (282 desa) | **wajib mencantumkan BMKG sebagai sumber**; 60 permintaan/menit/IP |
| OpenStreetMap (Overpass API) | fasilitas, garis Sungai Kapuas (dasar zona genangan SIMULASI), peta dasar | © OpenStreetMap contributors, ODbL |
| Zona genangan | poligon genangan | **SIMULASI** (buffer 500 m garis sungai OSM); PetaBencana/QGIS Minggu 9 tidak dipakai karena tidak ada data Kapuas Hulu |
| Badan Informasi Geospasial (BIG) | batas desa/kelurahan (`KDEPUM` = kode adm4 BMKG) | layanan ArcGIS REST publik, data 2023; lisensi tidak dinyatakan, atribusi "Sumber: BIG" tetap dicantumkan |

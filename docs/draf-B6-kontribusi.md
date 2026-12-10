# DRAF Tabel B6: Catatan Kontribusi Anggota

> **Status: draf dari riwayat Git** (semua branch, tanpa commit merge), diambil 10 Des 2026. Kolom **Nama, NIM, dan %** diisi kelompok. Pemetaan akun Git ke orang **wajib dikonfirmasi**: satu akun bisa meng-commit pekerjaan orang lain, dan pekerjaan di luar repo (laporan, rekaman, uji 5 detik) tidak tercatat di Git.

## Tabel B6 (format brief)

| Nama | NIM | Tugas utama | Bukti | % |
|---|---|---|---|---|
| ______ | ______ | **Peran 1: Data & Model** (R2): unduh GloFAS 1997-2026 + ERA5, fitur lag/rolling, split kronologis + jeda 3 hari, Random Forest + Logistic Regression, Tabel B1, prediksi ke DB | `data_model/` (notebook, `features.py`, `load_to_db.py`, `outputs/` Tabel B1 + 6 gambar + CSV); `docs/temuan-peran1.md`. Git: akun `gibranbr70-dot`, 21 commit (8-9 Des) | __ |
| ______ | ______ | **Peran 2: Edge & Komunikasi** (R3 offline-first, R5): node simulasi + buffer SQLite, MQTT QoS 1, subscriber/sync idempoten, uji gangguan 5 langkah, ESP32 Wokwi + bridge HiveMQ | `edge/` (node, subscriber, sync, verify, drill, Wokwi), `edge/B5-log.md` (5/5 lulus), `edge/B2-buffer-size.md`, `docs/temuan-peran2.md`. Git: lihat catatan pemetaan di bawah | __ |
| ______ | ______ | **Peran 3: Basis Data & Dashboard** (R4): PostGIS + schema, ingest Open-Meteo/BMKG/BIG/OSM, 3 kueri PostGIS, dashboard Leaflet + API, format alert 5 hal, skrip gladi + backup/uji restore, integrasi Peran 1-3 | `db/`, `dashboard/`, `docs/temuan-peran3.md`, `docs/log-backup-restore.md`. Git: akun `AlatBekam`, commit `feat(db...)`, `feat(dashboard...)`, `fix(dashboard...)` (6-10 Des) | __ |
| ______ | ______ | **Peran 4: Arsitektur, Resiliensi & Koordinator** (R1, R3 hitungan): Bab 1, diagram, Tabel B2-B4, SPOF, RPO/RTO, backup 3-2-1, perakitan laporan, slide | Laporan PDF, slide showcase (di luar repo). Bahan di repo: `docs/arsitektur-sistem.png`, `docs/draf-peran4-B3-B4-SPOF.md` (disusun bersama Peran 3). Git: **0 commit** | __ |

## Ringkasan bukti Git per akun

| Akun Git | Commit | Folder yang disentuh (jumlah file-commit) | Periode | Dugaan peran (konfirmasi) |
|---|---|---|---|---|
| `gibranbr70-dot` | 21 | `data_model` 62, `docs` 1 | 8-9 Des | Peran 1 |
| `AlatBekam` (pemilik repo) | 39 | `edge` 49, `docs` 36, `dashboard` 33, `db` 25, `README.md` 14, konfigurasi bersama 5 | 6-10 Des | Peran 3, **dan** commit Peran 2 (`feat(edge)`, `fix(wokwi)`, bridge MQTT) |
| `ReimonAzwar` | 3 | `edge` 3 (isi B5-log, pin Wokwi, cek integrasi dashboard) | 7-10 Des | Peran 2 (?) |
| `Orca` | 10 | `edge` 8, `docs` 1, `db` 1 | 9-10 Des | **Bukan anggota**: checkpoint otomatis alat bantu AI (worktree Peran 2) |

### Catatan pemetaan (wajib dikonfirmasi)

- Akun `AlatBekam` berisi commit **dua peran** (Peran 3 dan sebagian besar kode Peran 2). Kemungkinan: pemilik repo meng-commit pekerjaan anggota lain, atau satu orang mengerjakan dua bagian. Tulis siapa yang sebenarnya mengerjakan di kolom Nama/Bukti.
- `edge/B5-log.md` mencatat **pelaku uji gangguan: "Kaiden"**, yang tidak muncul sebagai penulis commit. Bila Kaiden memakai akun `ReimonAzwar` atau akun lain, cantumkan.
- Peran 4 tidak punya commit; buktinya berupa laporan, slide, dan peninjauan draf. Ini wajar, bukan berarti kontribusi kecil.

## Kenapa jumlah commit/baris bukan ukuran %

- Akun `gibranbr70-dot` tercatat +31.148/-15.466 baris karena mengunggah notebook dan CSV lewat web GitHub berulang kali (hapus lalu unggah ulang), bukan karena menulis 31 ribu baris kode.
- Sebagian commit dibuat dengan bantuan alat AI (Claude Code untuk `db/`, `dashboard/`, dan draf dokumen; Orca untuk `edge/`), sehingga satu commit bisa berisi banyak berkas.
- Usulan dasar %: bagi rata per peran (masing-masing 25%) lalu sesuaikan bila ada beban berbeda yang disepakati bersama, dengan alasan singkat.

## Wajib dicantumkan di laporan (aturan main brief: integritas)

"Semua rujukan, kode contoh, dan alat bantu (termasuk alat bantu AI) dicantumkan di laporan." Dari riwayat Git terlihat penggunaan:

- **Claude Code** (Anthropic): kode dan dokumentasi Peran 3 (`db/`, `dashboard/`), draf B2-B4/SPOF/RPO-RTO/Lampiran D, diagram arsitektur.
- **Orca**: checkpoint otomatis di worktree Peran 2 (`edge/`).
- Peran 1 dan 4: tanyakan ke anggota apakah memakai alat bantu AI, lalu cantumkan.

Setiap anggota tetap harus bisa menjelaskan kode dan angka di bagiannya sendiri saat tanya jawab.

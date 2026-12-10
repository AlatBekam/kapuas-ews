# Log uji "kode dapat dijalankan ulang" (Lampiran C)

Tujuan: membuktikan repo bisa dijalankan dari nol oleh anggota lain hanya dengan mengikuti README.

## Cara uji (10 Des 2026)

1. Semua service asli dimatikan (proses edge + dashboard dihentikan, container di-*stop*; volume data asli tidak dihapus).
2. `git clone https://github.com/AlatBekam/kapuas-ews.git` (commit `3525ef5`) ke folder sementara, dari Git for Windows (`core.autocrlf=true`, kondisi umum laptop anggota).
3. Ikuti README 4a apa adanya di WSL: `cp .env.example .env` + isi password → `docker compose up -d` → `python3 -m venv venv` + `pip install -r requirements.txt` → unit test → `bash db/gladi_refresh.sh` → node/subscriber/sync + `edge/verify.py` → `dashboard/server.py`.
4. Stack uji memakai nama proyek Docker terpisah (`COMPOSE_PROJECT_NAME=kapuas-cleantest`) sehingga volume baru kosong; setelah uji, stack uji dan folder clone dihapus, stack asli dinyalakan kembali.

## Percobaan 1 (15.05 WIB): GAGAL

| Langkah | Hasil |
|---|---|
| Akhir baris | Semua file teks ter-*checkout* sebagai **CRLF** (`* text=auto` + `core.autocrlf=true`) |
| `.env` | `POSTGRES_PASSWORD=\r`: password tidak terisi |
| `docker compose up` | **Gagal**: `required variable POSTGRES_PASSWORD is missing a value` |
| `db/gladi_refresh.sh` | **Gagal**: `$'\r': command not found`, `set: pipefail: invalid option name` |
| Langkah lain | Ikut gagal (tanpa DB) |

**Akar masalah:** repo di GitHub sudah LF, tetapi `.gitattributes` hanya `* text=auto`, sehingga Git for Windows mengubah working tree menjadi CRLF. Skrip bash dan `.env` rusak saat dijalankan di WSL. Folder kerja penulis tidak terkena karena berkasnya dibuat langsung ber-LF, sehingga masalah ini tidak terlihat sebelumnya. Di folder kerja yang sama, 37 berkas lain (termasuk `edge/drill.sh`, `edge/cut.sh`, semua skrip Peran 1 dan 2) ternyata sudah CRLF.

**Perbaikan:** `.gitattributes` menjadi `* text=auto eol=lf` (working tree selalu LF di semua OS; berkas biner tetap dideteksi otomatis).

## Percobaan 2 (15.13 WIB, setelah perbaikan): LULUS

Perbaikan disimulasikan pada clone yang sama (`.gitattributes` baru lalu checkout ulang semua berkas), setara dengan clone setelah perbaikan di-push.

| Langkah | Hasil |
|---|---|
| Akhir baris skrip dan `.env.example` | LF |
| `.env` + `docker compose up -d` | OK, 3 container (volume baru kosong) |
| venv + `pip install -r requirements.txt` | OK (Python 3.12.3) |
| Unit test `db/ingest`, `dashboard`, `edge` | OK semua |
| Seed + batas desa BIG dari nol | OK, 282 desa, 0 geometri tidak valid |
| Fasilitas OSM | Gagal pada percobaan pertama: **Overpass API 502** (layanan publik). Diulang 15.22 WIB: **OK, 86 fasilitas** (sama dengan data asli) |
| Zona genangan SIMULASI | OK, 33,94 km² |
| Open-Meteo + BMKG | OK, 37 hari debit; 282 desa |
| Prediksi Peran 1 (`load_to_db.py`) | OK, 31 prediksi + 10.926 debit historis |
| Alur Peran 2 (subscriber + sync + `node.py`) | OK, `verify.py`: fog 50 = cloud 50, 0 duplikat, `HASIL: OK` |
| Dashboard dari clone | OK, `/api/overview`, `/api/map`, `/api/priority`, `/api/villages`, `/` semua HTTP 200; level tertinggi Siaga |

Waktu total dari clone sampai dashboard berisi data: ±9 menit (pip ±0,5 menit, BIG ±1 menit, BMKG ±6 menit).

## Tindak lanjut

- [ ] **Commit dan push `.gitattributes`** (berkas bersama; umumkan ke kelompok).
- [ ] Setiap anggota yang sudah meng-clone di Windows: setelah `git pull`, checkout ulang agar berkas menjadi LF. Simpan/commit perubahan dulu, lalu: `git rm -rq --cached . && git reset -q --hard`.
- [ ] Worktree Peran 2 (`eelpout`) masih CRLF sampai langkah di atas dilakukan di sana (`bash edge/drill.sh` dari worktree itu akan gagal).
- [ ] Overpass API publik kadang 502; bila `gladi_refresh.sh` melaporkan "GAGAL: fasilitas OSM", jalankan ulang `venv/bin/python db/ingest/osm_facilities.py`.

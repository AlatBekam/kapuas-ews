# db: Peran 3 (Basis Data, R4)

Tugas lengkap: [README utama, Peran 3](../README.md#peran-3-basis-data--dashboard-r4).

Isi yang diharapkan:
- `schema.sql`: **Kontrak Bersama**, dijalankan otomatis oleh docker-compose. Ubah hanya setelah disepakati grup.
- `queries.sql`: tiga kueri PostGIS (`ST_Intersects`, `ST_DWithin` geography, `ST_Buffer`) + hasil `EXPLAIN`
- skrip impor data spasial (desa, genangan, fasilitas OSM, titik sungai)
- worker ingest Open-Meteo Flood dan BMKG (cache ke DB, isi `source_status`)

## Gladi sebelum demo: segarkan semua data dengan satu perintah

```bash
bash db/gladi_refresh.sh        # terminal WSL, dari folder mana saja; ~6 menit (BMKG 282 desa)
```

Urutan: layanan Docker → seed titik sungai/node (fog + cloud) → data spasial (hanya bila tabel kosong, jadi aman di laptop baru) → Open-Meteo + BMKG → prediksi Peran 1 (`data_model/load_to_db.py`) → cek proses edge Peran 2 → laporan kesegaran (segar/BASI/LAMA) dan cek dashboard (berjalan? dari checkout ini? `/api/overview` 200?).

- Aman diulang (semua penulisan idempoten); satu langkah gagal tidak menghentikan yang lain, ringkasan akhir menyebut yang gagal (exit 1).
- **Tidak menyalakan** `edge/subscriber.py`/`sync.py`: subscriber memakai `client_id` tetap, salinan kedua akan saling memutus di broker. Skrip hanya memberi peringatan bila keduanya tidak berjalan.
- **Prediksi Peran 1 tidak dibuat ulang** di sini (model ada di notebook Colab). Bila laporan menulis `LAMA`, jalankan notebook, salin CSV ke `data_model/outputs/`, lalu jalankan skrip ini lagi.

## Worker ingest (`ingest/`)

Kedua worker menulis ke **db-cloud** secara default (dashboard membaca dari sana). Untuk menulis ke DB lain, set `INGEST_DB_PORT` di `.env`.

```bash
# dari folder kapuas-ews, setelah docker compose up -d
docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/seed_points.sql   # titik sungai + node01 (usulan)

python db/ingest/open_meteo_flood.py              # debit 30 hari lalu + 7 hari prakiraan per titik river_points
python db/ingest/bmkg_forecast.py                 # prakiraan semua desa di tabel villages (~1,1 detik/desa)
python db/ingest/bmkg_forecast.py 61.06.01.2001   # atau desa tertentu (format adm4)

python db/ingest/osm_flood_zone_sim.py            # zona genangan SIMULASI (buffer 500 m Sungai Kapuas OSM)
python db/ingest/osm_facilities.py                # fasilitas Kapuas Hulu dari OSM (sekolah, RS, klinik, dokter, kantor)
python db/ingest/big_villages.py                  # 282 batas desa Kapuas Hulu dari layanan BIG (~3 menit); jalankan SEBELUM bmkg_forecast.py

python -m unittest discover -s db/ingest          # uji parser, tanpa jaringan dan DB
```

| Sumber | Batas | Pembaruan data | Atribusi wajib di dashboard |
|---|---|---|---|
| Open-Meteo Flood (GloFAS v4, ~5 km) | 600/menit, 10.000/hari | harian | "Weather data by Open-Meteo.com" + tautan, lisensi CC BY 4.0 |
| BMKG prakiraan per desa | 60/menit/IP | 2× sehari | BMKG sebagai sumber data |
| BIG batas desa/kelurahan (ArcGIS REST publik) | tidak dinyatakan; server lambat | data 2023 | "Sumber: Badan Informasi Geospasial (BIG)" |

**Zona genangan adalah SIMULASI**, bukan data genangan nyata: tidak ada poligon genangan observasi untuk Kapuas Hulu, jadi zona dibuat dari buffer 500 m garis Sungai Kapuas (OSM, ODbL), dipotong radius 10 km dari titik sungai. Lebar 500 m adalah asumsi. Di dashboard dan laporan wajib berlabel SIMULASI. Kalau nanti ada poligon nyata (misalnya digitasi citra Sentinel), impor dengan `simulated = false` dan sumbernya.

Jalankan ulang worker secara manual (atau lewat Task Scheduler) sesuai jadwal pembaruan di atas. Setiap percobaan tercatat di `source_status`, dan kolom itu yang dipakai banner "data terakhir".

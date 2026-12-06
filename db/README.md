# db: Peran 3 (Basis Data, R4)

Tugas lengkap: [README utama, Peran 3](../README.md#peran-3-basis-data--dashboard-r4).

Isi yang diharapkan:
- `schema.sql`: **Kontrak Bersama**, dijalankan otomatis oleh docker-compose. Ubah hanya setelah disepakati grup.
- `queries.sql`: tiga kueri PostGIS (`ST_Intersects`, `ST_DWithin` geography, `ST_Buffer`) + hasil `EXPLAIN`
- skrip impor data spasial (desa, genangan, fasilitas OSM, titik sungai)
- worker ingest Open-Meteo Flood dan BMKG (cache ke DB, isi `source_status`)

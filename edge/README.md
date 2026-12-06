# edge: Peran 2 (Edge & Komunikasi, R3 offline-first, R5)

Tugas lengkap: [README utama, Peran 2](../README.md#peran-2-edge--komunikasi-r3-alur-offline-first-r5).

Isi yang diharapkan:
- node sensor muka air (SIMULASI) dengan buffer SQLite, alarm lokal, antrean prioritas, QoS 1 + backoff
- subscriber fog → `db-fog` (idempoten) dan sinkron `db-fog` → `db-cloud`
- skrip "tombol putus" dan skrip verifikasi (jumlah baris, `msg_id` ganda)
- `mosquitto/mosquitto.conf`: konfigurasi broker (dipakai docker-compose)
- log uji gangguan B5 (diserahkan juga ke `docs/`)

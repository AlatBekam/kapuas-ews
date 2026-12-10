# B5 — Log Uji Gangguan Offline-First (Peran 2)

Gladi dijalankan pada stack lokal (db-fog PostGIS 5432, db-cloud 5433, Mosquitto 1883).
Ambang lokal (SIMULASI): Waspada ≥ 400 cm, Siaga ≥ 450 cm, Awas ≥ 500 cm.

| # | Langkah | Perintah | Yang harus terlihat | Buffer pending | fog | cloud | Catatan |
|---|---|---|---|---|---|---|---|
| 1 | Baseline online | `python edge/node.py` + `subscriber.py` + `sync.py --loop` | pesan masuk fog lalu cloud | 0 | 6 | 5 | sync mengejar (lag sesaat) |
| 2 | Putus broker | `bash edge/cut.sh stop` | node tetap mencatat, buffer naik, **alarm lokal tetap tercetak** | 6 | 6 | 6 | 8 baris `ALARM lokal` tercetak saat broker mati |
| 3 | Restart node (paksa) | `kill` lalu `python edge/node.py` (buffer sama) | buffer **tidak hilang**, `seq` lanjut | 6→8 | 6 | 6 | persistensi SQLite terbukti |
| 4 | Nyalakan broker | `bash edge/cut.sh start` | backlog terkirim berurutan (alarm dulu), buffer → 0 | 0 | 23 | 23 | semua pesan buffered terkirim, tanpa hilang |
| 5 | Verifikasi | `python edge/verify.py --db edge/node_buffer.sqlite` | `HASIL: OK`, fog == cloud, 0 `msg_id` ganda | 0 | 23 | 23 | 13–14 baris gap `received_utc-ts_utc` > 3s |

## Bukti kunci
- **Tidak ada data hilang/duplikat:** `readings` fog = cloud = 23 baris, `seq` 1–23 tanpa lubang, 0 `msg_id` ganda.
- **Data dari buffer:** ±13–14 baris punya selisih `received_utc - ts_utc` > 3 detik (sampai ±33 s), membuktikan pesan tertahan di node saat jaringan putus lalu terkirim setelah pulih. Reproduksi: `bash edge/drill.sh`.
- **Alarm lokal mandiri:** 8 baris alarm tercetak selama broker mati (tidak bergantung cloud).
- **Prioritas:** setelah broker hidup, backlog alarm lebih dulu, lalu telemetri (lihat urutan `seq` alarm 7–12 lalu 13–16 pada log).

## Perbaikan yang ditemukan saat gladi
- Subscriber harus **langganan ulang** tiap reconnect dan memakai **sesi persisten** (`clean_session=False`) agar broker mengantre QoS 1 selama subscriber sempat putus.
- Publisher harus **membuang in-flight** saat disconnect (pesan yang belum di-ACK tetap di buffer dan dikirim ulang), bukan menunggu mid lama.
- Subscriber harus aktif & tersubscribe **sebelum** node mulai, agar pesan pertama tidak hilang.

## Hasil
- Tanggal: 6 Des 2026
- Pelaku: — (isi nama)
- Rekaman layar (tautan): **sudah direkam** — tempel tautan di sini: `<ISI TAUTAN>`
- Integrasi Peran 2→3: dashboard Command Center menampilkan `readings` node01 (muka air + level alert) dari `db-cloud` — terverifikasi.
- Temuan/anomali: gladi otomatis lulus (`HASIL: OK`); tidak ada data hilang/duplikat.
- Catatan 10 Des 2026: baris `readings` hasil gladi ini sudah dihapus dari DB lokal (fog/cloud) agar demo Wokwi bersih. Angka di tabel tetap sahih; untuk bukti DB ulang jalankan `bash edge/drill.sh --reset` lalu `bash edge/drill.sh`.

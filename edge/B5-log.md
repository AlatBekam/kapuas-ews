# B5 — Log Uji Gangguan Offline-First (Peran 2)

Uji dijalankan pada stack lokal (db-fog PostGIS 5432, db-cloud 5433, Mosquitto 1883, bridge publik dinonaktifkan).
Ambang lokal (SIMULASI): Waspada ≥ 400 cm, Siaga ≥ 450 cm, Awas ≥ 500 cm.
Skenario: `bash edge/drill_long.sh` (salinan `drill.sh` dengan outage 300 detik dan pengurasan 60 detik).

| # | Waktu (UTC) | Langkah | Perintah | Yang harus terlihat | Buffer pending | fog | cloud | Hasil |
|---|---|---|---|---|---|---|---|---|
| 1 | 19:16:32 | Baseline online | `node.py` + `subscriber.py` + `sync.py --loop` | pesan masuk fog lalu cloud | 0 | 6 | 5 | Lulus (cloud menyusul lewat sync) |
| 2 | 19:16:42–19:21:44 | Putus broker 5 menit 2 detik | `bash edge/cut.sh stop` | node tetap mencatat, buffer naik, alarm lokal tetap tercetak | 150 | 6 | 6 | Lulus: fog tidak bertambah, 152 alarm lokal tercetak |
| 3 | 19:21:44–19:21:52 | Matikan node paksa, nyalakan lagi | kill lalu `node.py` (buffer sama) | buffer tidak hilang setelah mati | 150 → 153 | 6 | 6 | Lulus: persistensi SQLite terbukti |
| 4 | 19:21:52–19:22:57 | Nyalakan broker | `bash edge/cut.sh start` | backlog terkirim, buffer menjadi 0 | 0 | 190 | 190 | Lulus: cloud menyusul fog setelah sinkron akhir |
| 5 | 19:22:57 | Verifikasi | `verify.py --db edge/node_buffer.sqlite` | `HASIL: OK`, fog == cloud, 0 msg_id ganda | 0 | 190 | 190 | Lulus: `HASIL: OK` |

## Bukti kunci
- **Tidak ada data hilang atau duplikat:** `readings` fog = cloud = 190 baris, `HASIL: OK`, 0 `msg_id` ganda.
- **Data dari buffer:** 158 baris punya selisih `received_utc - ts_utc` > 3 detik, membuktikan pesan tertahan di node saat jaringan putus lalu terkirim setelah pulih.
- **Alarm lokal mandiri:** 152 alarm lokal tercetak selama broker mati (tidak bergantung broker/cloud).
- **Persistensi:** node dimatikan paksa saat offline, 150 pesan di buffer tetap ada setelah dinyalakan lagi.
- **Catatan:** urutan prioritas alarm sebelum telemetri belum didemonstrasikan secara eksplisit di log uji ini.

## Perbaikan yang ditemukan saat gladi
- Subscriber harus langganan ulang tiap reconnect dan memakai sesi persisten (`clean_session=False`) agar broker mengantre QoS 1 selama subscriber sempat putus.
- Publisher harus membuang in-flight saat disconnect (pesan belum di-ACK tetap di buffer dan dikirim ulang).
- Subscriber harus aktif dan tersubscribe sebelum node mulai, agar pesan pertama tidak hilang.

## Hasil
- Tanggal: 7 Des 2026
- Pelaku: Kaiden
- Rekaman layar (tautan): `<ISI TAUTAN>`
- Integrasi Peran 2→3: pesan dari simulasi ESP32 (Wokwi, SIMULASI) lewat broker publik dan bridge terbukti masuk ke `readings` db-fog dan db-cloud (7 Des 2026, contoh `node01-000002-alarm` sampai `node01-000004-alarm`). Tampilan dashboard Command Center dicek 9 Des 2026: perubahan nilai potensiometer Wokwi muncul di dashboard setelah halaman dimuat ulang (refresh otomatis dashboard tiap 60 detik).
- Temuan/anomali: tidak ada data hilang atau duplikat; satu uji lanjutan: urutan prioritas alarm.
- Catatan 10 Des 2026: tabel `readings` di DB lokal laptop Peran 2 sudah dikosongkan agar demo Wokwi (`node01`) bersih. Angka di tabel tetap sahih; untuk bukti DB ulang jalankan gladi lagi (`bash edge/drill.sh --reset` lalu `bash edge/drill.sh`).

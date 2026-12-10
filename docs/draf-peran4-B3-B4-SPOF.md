# DRAF untuk Peran 4: Tabel B2, B3, B4, SPOF, RPO/RTO, Lampiran D

> **Status: draf siap tinjau** (revisi 10 Des 2026: B2 ditambahkan, arus B3 diganti nilai datasheet bersumber, dasar asumsi B4 ditulis; lihat "Catatan perbaikan" di akhir). Peran 4 meninjau lalu memindahkannya ke Bab 4 laporan.
> Semua angka dihitung dengan rumus Lampiran B brief. Rumus B3 sudah dicek terhadap contoh brief (10.000 mAh, 80%, 100 mA, 0,5 mA, D 10% → 10,45 mA, 765,6 jam).

---

## B2. Ukuran buffer untuk putus jaringan 72 jam

Rumus brief: **total (byte) = jumlah sensor × ukuran pesan × pesan per menit × 60 × lama putus (jam)**. Sumber angka: `edge/B2-buffer-size.md` (Peran 2, diukur dari buffer SQLite asli).

| Sensor | Ukuran pesan (B) | Pesan per menit | Putus (jam) | Total |
|---|---|---|---|---|
| 1 (node01) | 200 (payload JSON alarm; telemetri 198) | 1 | 72 | 864.000 B ≈ **0,86 MB** |
| 1 (node01), termasuk overhead SQLite | 276 (rata-rata terukur) | 1 | 72 | 1.192.320 B ≈ **1,19 MB** |
| Terukur langsung (4.320 pesan di buffer SQLite) | | | | 1.191.936 B ≈ **1,14 MiB** |

Hasil rumus dengan 276 B/pesan hampir sama dengan file SQLite terukur (selisih 384 B), jadi rumus brief valid untuk sistem ini. Batas buffer di node: `MAX_BUFFER = 5.000` pesan (±83 jam pada 1 pesan/menit), aturan buffer penuh membuang telemetri terlama dan tidak pernah membuang alarm.

---

## B3. Power budget node sensor muka air

Rumus: **I rata-rata = I aktif × D + I tidur × (1 − D)**; **kapasitas efektif = kapasitas × derating**; **umur = kapasitas efektif ÷ I rata-rata**.

### Nilai dan sumbernya

Sumber datasheet: **Espressif, *ESP32 Series Datasheet* v5.3**, https://documentation.espressif.com/esp32_datasheet_en.pdf (diakses 10 Des 2026). Tabel 4-2 *Power Consumption by Power Modes* dan Tabel 5-4 *Current Consumption Depending on RF Modes* (diukur pada 3,3 V, 25 °C).

| Besaran | Nilai | Dasar | Status |
|---|---|---|---|
| ESP32 Wi-Fi TX | **240 mA** | Tabel 5-4: *Transmit 802.11b, DSSS 1 Mbps, POUT = +19,5 dBm*, typ. 240 mA (802.11g 190 mA, 802.11n 180 mA, RX 95-100 mA) | **Datasheet** |
| Sensor muka air ultrasonik saat mengukur | 20 mA | Datasheet sensor (mis. JSN-SR04T) tidak berhasil didapat | **Asumsi eksplisit** |
| **I aktif** | **260 mA** | 240 + 20. Kasus terburuk: seluruh jendela aktif dihitung seperti TX daya maksimum (nyatanya sebagian waktu RX 95-100 mA), sehingga umur baterai tidak terlalu optimis | Datasheet + asumsi |
| ESP32 Deep-sleep | **10 µA** | Tabel 4-2: *Deep-sleep, RTC timer + RTC memory*, 10 µA (halaman depan datasheet juga menyebut 10 µA) | **Datasheet** |
| Arus diam papan (regulator low-Iq, sensor diputus dayanya) | 0,05 mA | Bergantung rancangan papan; papan pengembangan biasa bisa jauh lebih boros | **Asumsi eksplisit** |
| **I tidur** | **0,06 mA** | 0,01 + 0,05 | Datasheet + asumsi |
| Baterai | 6.600 mAh | 2 sel Li-ion 18650 3.300 mAh paralel | **Asumsi** perangkat |
| Derating | 80% | Sama dengan contoh brief; menampung penuaan sel, suhu tropis, efisiensi regulator | **Asumsi** |
| Waktu aktif per siklus | 3 detik | Bangun, ukur, sambung Wi-Fi, kirim MQTT QoS 1, tunggu PUBACK | **Asumsi**; bisa diukur dari log node Peran 2 |
| Interval kirim | 1 menit | Kontrak Bersama (node Peran 2 mengirim 1 bacaan/menit) | Sesuai sistem |

### Tabel B3

| Skenario | Kapasitas (mAh) | Derating | Efektif (mAh) | I aktif (mA) | I tidur (mA) | Duty (D) | I rata-rata (mA) | Umur |
|---|---|---|---|---|---|---|---|---|
| A. 1 bacaan/menit (kontrak) | 6.600 | 80% | 5.280 | 260 | 0,06 | 5% | 13,06 | 404,4 jam ≈ **16,8 hari** |
| B. 1 bacaan/5 menit | 6.600 | 80% | 5.280 | 260 | 0,06 | 1% | 2,66 | 1.985,4 jam ≈ **82,7 hari** |
| C. Tanpa duty cycle (selalu aktif) | 6.600 | 80% | 5.280 | 260 | 0,06 | 100% | 260 | 20,3 jam ≈ **0,8 hari** |

### Harga yang dibayar (wajib ditulis menurut brief)

- **Skenario A → B** memperpanjang umur baterai ±4,9 kali, tetapi **deteksi kenaikan muka air bisa terlambat sampai 5 menit** dan data yang tersimpan per jam berkurang 5 kali.
- **Skenario C** (seperti simulasi `node.py` yang tidak tidur) hanya bertahan kurang dari 1 hari saat PLN padam, jadi duty cycle wajib untuk node lapangan.
- Pada skenario A, **arus tidur hanya menyumbang ±0,4%** dari arus rata-rata; yang menentukan umur adalah lama jendela aktif Wi-Fi. Memendekkan waktu aktif (mis. 3 → 1,5 detik) hampir menggandakan umur.
- Usulan kompromi: interval 5 menit saat **Normal**, dipercepat ke 1 menit saat ambang lokal **Waspada** terlampaui (alarm lokal tetap dievaluasi di setiap bangun). Ini rancangan, belum diimplementasikan di node Peran 2.
- Jawaban checklist Lampiran D no. 2 ("Listrik PLN padam: berapa jam node bertahan?"): **±404 jam (±17 hari) pada skenario A**, dengan nilai di atas.

---

## B4. Availability

Rumus: **serial A = A1 × A2 × …**; **paralel A = 1 − (1 − A1)(1 − A2)…** (paralel hanya sah bila kegagalan komponen benar-benar independen).

### Asumsi availability komponen (wajib ditinjau)

Tidak ada datasheet untuk availability komponen sistem ini, jadi nilainya **asumsi eksplisit** (diizinkan brief: "asumsi yang ditulis eksplisit"). Dasar tiap angka ditulis sebagai setara waktu mati per tahun supaya bisa dinilai masuk akal atau tidak.

| Komponen | Availability | Setara mati per tahun | Dasar asumsi |
|---|---|---|---|
| Node sensor (ESP32 + sensor + baterai) | 99,0% | ±3,7 hari | Ganti baterai, perawatan, gangguan sensor di lapangan (B3 skenario A: baterai ±17 hari) |
| Link node → fog (Wi-Fi/seluler) | 98,0% | ±7,3 hari | Link tunggal di daerah hulu; sinyal seluler dan listrik BTS sering terganggu saat cuaca buruk |
| Laptop fog (Mosquitto + subscriber + db-fog) | 99,0% | ±3,7 hari | Satu mesin tanpa UPS: pemadaman PLN, pembaruan OS, restart |
| Link fog → cloud (internet) | 98,0% | ±7,3 hari | Sama dengan link node → fog |
| Cloud (db-cloud + dashboard) | 99,5% | ±1,8 hari | Server terkelola lebih stabil daripada perangkat lapangan, tetapi masih satu instans |

### Tabel B4

| Fungsi / susunan | Komponen | Susunan | Hasil | Setara mati per tahun |
|---|---|---|---|---|
| **Alarm lokal** | node saja | tunggal | **99,00%** | ±88 jam |
| **Data node sampai dashboard** | node × link × fog × link × cloud | serial | **93,66%** | ±556 jam |
| Link node → fog ganda (WiFi + seluler) | 98% dan 98% | paralel | **99,96%** | ±3,5 jam |
| Data node sampai dashboard, dengan link ganda | node × (link ganda) × fog × link × cloud | serial + paralel | **95,53%** | ±391 jam |

### Pembahasan untuk laporan

- **Alarm lokal (99,00%) jauh lebih tinggi daripada jalur ke dashboard (93,66%)** karena alarm lokal hanya bergantung pada node. Ini bukti kuantitatif prinsip brief "alarm lokal tidak boleh bergantung pada cloud".
- Rantai serial selalu lebih rendah dari komponen terlemahnya; menambah komponen serial menurunkan availability.
- **Syarat independensi:** paralel 99,96% hanya berlaku bila WiFi dan seluler tidak gagal bersamaan. Banjir yang memadamkan listrik BTS dan router sekaligus adalah *common cause failure*, sehingga angka nyata lebih rendah.
- **Catatan jujur prototipe:** fog dan cloud berjalan di **satu laptop** (dua proses PostGIS terpisah). Keduanya **tidak independen**: laptop mati berarti fog dan cloud mati bersamaan. Pemisahan fog/cloud di prototipe menguji logika sinkron, bukan ketahanan perangkat keras.

---

## SPOF dan mitigasi

Kategori mengikuti brief (daya, link, broker, basis data, DNS atau akun, orang), dipetakan ke sistem yang sebenarnya berjalan.

| # | SPOF | Kategori | Dampak bila gagal | Mitigasi yang sudah ada (bukti) | Mitigasi lanjutan |
|---|---|---|---|---|---|
| 1 | **Laptop demo tunggal** (fog, cloud, dashboard, broker dalam satu mesin) | Daya / perangkat | Seluruh rantai data dan dashboard berhenti | Backup 3-2-1 (rancangan Peran 4); skrip `db/gladi_refresh.sh` menyiapkan ulang semua data di laptop lain dalam ±6 menit; rekaman cadangan demo | UPS/powerbank laptop; cloud di mesin atau layanan terpisah |
| 2 | **Broker Mosquitto tunggal** | Broker | Data node tidak sampai ke fog | Buffer SQLite persisten di node (±72 jam, `edge/B2-buffer-size.md`), QoS 1, `persistence true`, kirim ulang tanpa duplikat (B5 lulus); alarm lokal tetap jalan; `restart: unless-stopped` | Broker kedua (bridge) di mesin lain |
| 3 | **Link node → fog** (WiFi; demo Wokwi lewat internet) | Link | Data tertahan di node | Buffer + kirim ulang terbukti (B5: putus 5 menit, 0 hilang, 0 duplikat) | Link ganda WiFi + seluler (lihat B4) |
| 4 | **Broker publik HiveMQ** untuk demo Wokwi (pihak ketiga, tanpa autentikasi) | Link / akun | Demo bentuk fisik gagal; risiko injeksi data palsu | Node simulasi `edge/node.py` langsung ke broker lokal sebagai cadangan; data berlabel SIMULASI | HiveMQ Cloud ber-auth/TLS (catatan Peran 2, T2-03) |
| 5 | **Open API eksternal** (Open-Meteo, BMKG, BIG, Overpass) | Link / layanan pihak ketiga | Data debit/cuaca/spasial tidak diperbarui | Cache di DB + `source_status`; dashboard menampilkan **data terakhir** dan menandai sumber basi (diuji: DB mati → banner, pulih otomatis) | Penjadwalan ingest otomatis; sumber cadangan |
| 6 | **db-cloud tunggal** | Basis data | Dashboard tanpa data baru | db-fog tetap menampung `readings` dan disinkron ulang idempoten; dashboard menampilkan data terakhir | Backup `pg_dump` db-cloud **dan** db-fog + uji restore (Peran 4); replika |
| 7 | **Model prediksi hanya di Colab** (akun Google satu anggota; file model tidak di repo) | Akun | Prediksi tidak bisa diperbarui bila akun/notebook tidak tersedia | CSV prediksi terakhir tetap bisa dimuat (`load_to_db.py`) | Simpan model (`joblib`) dan notebook di repo/Drive kelompok; skrip prediksi lokal |
| 8 | **Orang**: tiap bagian dipahami terutama oleh satu anggota | Orang | Gangguan saat demo/tanya jawab tidak bisa ditangani | README per peran, log temuan per peran, skrip satu perintah (`drill.sh`, `gladi_refresh.sh`) | Sesi saling menjelaskan 30 menit/peran (jadwal README) |

Minimal 3 SPOF yang diminta brief: **1, 2, dan 3** paling kuat karena mitigasinya sudah diuji. SPOF 4-8 memperkaya pembahasan. **SPOF 1-6 juga ditandai bernomor di diagram** `docs/arsitektur-sistem.png` (lingkaran merah "S1"-"S6") beserta kotak ringkasan mitigasi.

---

## RPO dan RTO awal

**RPO** (*Recovery Point Objective*): berapa banyak data boleh hilang. **RTO** (*Recovery Time Objective*): berapa lama fungsi boleh mati. Kolom "Terukur" diambil dari uji yang sudah ada; kolom "Target" adalah usulan yang perlu disepakati.

| Fungsi | RPO target | RPO terukur / dasar | RTO target | RTO terukur / dasar |
|---|---|---|---|---|
| **Alarm lokal di node** | **0 alarm hilang**; paling banyak 1 pembacaan (1 menit) bila node mati tepat sebelum menulis ke buffer | Alarm dievaluasi di node dan ditulis ke buffer SQLite persisten sebelum dikirim; alarm tidak pernah dibuang saat buffer penuh (`edge/node.py`) | **≤ 1 menit** (satu siklus pembacaan) | B5 langkah 3: node dimatikan paksa lalu menyala lagi dalam **8 detik**, 150 pesan di buffer tetap ada |
| **Alarm/data node sampai pusat (dashboard)** | **0 data hilang** selama putus link < 72 jam | Buffer 5.000 pesan (±83 jam pada 1 pesan/menit, ±1,14 MiB untuk 72 jam, `edge/B2-buffer-size.md`); B5: putus 5 menit, 0 hilang, 0 duplikat | **≤ 5 menit** setelah link pulih | B5 langkah 4: 150 pesan backlog terkirim dan cloud menyusul fog dalam **65 detik**; sinkron fog→cloud tiap 10 detik; dashboard memperbarui tiap 60 detik |
| **Arsip (db-cloud + db-fog: readings, prediksi, data API, data spasial)** | **≤ 24 jam** (usulan `pg_dump` harian) | `readings` juga ada di db-fog sampai tersinkron; data Open API dan spasial bisa diambil ulang dari sumbernya (Open-Meteo menyimpan 30 hari ke belakang, BIG/OSM dapat diimpor ulang) | **≤ 2 jam** | **Terukur 10 Des 2026** (`docs/log-backup-restore.md`): `pg_restore` db-cloud 1,3 s dan db-fog 1,5 s ke DB sementara, semua 10 tabel cocok jumlah barisnya. Menyiapkan ulang data dari sumber dengan `db/gladi_refresh.sh` ±6 menit. Belum termasuk waktu menyalin backup dari flashdisk/Drive dan memasang ulang Docker di laptop lain |

Prinsip yang terlihat: **alarm punya RPO/RTO paling ketat dan dipenuhi di edge**, tanpa bergantung pada fog maupun cloud; arsip boleh lebih longgar karena tidak menentukan keselamatan saat kejadian.

---

## Jawaban checklist 8 pertanyaan review arsitektur (Lampiran D)

Jawaban: ya / tidak / sebagian, dengan bukti. Rujukan diagram: `docs/arsitektur-sistem.png`.

| # | Pertanyaan | Jawaban | Bukti / penjelasan |
|---|---|---|---|
| 1 | Internet putus 72 jam: fungsi apa yang tetap hidup? | **Sebagian** | **Tetap hidup:** alarm lokal di node; node terus mengukur dan menyimpan ke buffer (±83 jam); broker, db-fog, db-cloud, dan dashboard di laptop posko tetap jalan untuk node yang tersambung lewat jaringan lokal (`edge/node.py`); dashboard menampilkan **data terakhir** dan menandai sumber basi. **Tidak hidup:** pembaruan Open-Meteo, BMKG, peta dasar OSM, prediksi baru (Colab), dan jalur demo Wokwi (lewat broker publik di internet). |
| 2 | Listrik PLN padam: berapa jam node bertahan? | **Ya** (dengan asumsi) | ±404 jam ≈ **17 hari** pada 1 bacaan/menit dengan duty cycle; ±0,8 hari tanpa duty cycle (Tabel B3, arus ESP32 dari datasheet v5.3). Laptop posko hanya sebatas baterai laptop (belum dihitung; usulan UPS). |
| 3 | Di mana SPOF: daya, link, broker, DNS, akun cloud, orang? | **Ya** | 8 SPOF teridentifikasi beserta mitigasi (tabel SPOF): laptop tunggal, broker, link node→fog, broker publik HiveMQ, Open API, db-cloud, akun Colab (model), orang. |
| 4 | Data apa boleh hilang, dan berapa lama (RPO awal)? | **Ya** | Alarm: 0 alarm hilang. Data node: 0 selama putus < 72 jam. Arsip: ≤ 24 jam (tabel RPO/RTO). |
| 5 | Berapa lama layanan boleh mati (RTO awal)? | **Ya** | Alarm lokal ≤ 1 menit (terukur 8 detik); data ke pusat ≤ 5 menit setelah link pulih (terukur 65 detik); arsip ≤ 2 jam (restore DB terukur ±1,5 detik, 10 Des 2026). |
| 6 | Apakah backup memenuhi 3-2-1 dan ada salinan offline? | **Sebagian** | `db/backup_restore.sh` membuat salinan 1 di laptop (`backups/<waktu>/`, `pg_dump` db-cloud + db-fog, SHA-256). Salinan 2 (flashdisk offline) dan 3 (Drive kelompok) dilakukan manual; centang di `docs/log-backup-restore.md` setelah dilakukan, lalu ubah jawaban ini menjadi **Ya**. |
| 7 | Bagaimana kegagalan terdeteksi dan siapa atau apa yang mengambil alih? | **Sebagian** | **Deteksi otomatis:** `source_status` + panel "Kesegaran data" (sumber basi), banner "Tidak terhubung ke basis data sejak …", log alarm lokal di node, `edge/verify.py` (jumlah baris dan duplikat), laporan `db/gladi_refresh.sh`. **Pengambil alih otomatis:** buffer + kirim ulang (node), sinkron ulang idempoten (fog→cloud), dashboard menampilkan data terakhir. **Manual:** operator menjalankan ulang layanan/skrip. Belum ada failover otomatis ke dashboard atau server cadangan. |
| 8 | Kapan terakhir restore dan failover diuji? | **Ya** | **Uji restore: 10 Des 2026 14.52 WIB**, LULUS untuk db-cloud dan db-fog (`docs/log-backup-restore.md`). Uji gangguan link: 7 Des 2026 (B5 5/5 lulus). DB cloud mati → dashboard data terakhir → pulih: 6 Des 2026. Siap ulang seluruh data: 10 Des 2026 (`gladi_refresh.sh`). |

---

## Yang masih perlu dikerjakan Peran 4

- [x] Arus ESP32 di B3 diganti nilai **datasheet bersumber** (v5.3). Sisa asumsi eksplisit: arus sensor, arus diam papan, baterai, derating, waktu aktif.
- [x] Dasar tiap asumsi availability B4 ditulis (setara waktu mati per tahun).
- [x] Tabel B2 dalam format brief (dari angka terukur Peran 2).
- [x] SPOF ditandai di diagram arsitektur.
- [x] Draf RPO/RTO awal untuk fungsi alarm dan fungsi arsip (di atas). Sepakati target; RTO arsip diukur saat uji restore.
- [x] Draf jawaban checklist 8 pertanyaan Lampiran D (di atas). Perbarui no. 6 dan no. 8 setelah backup dan uji restore dilakukan.
- [ ] Tabel B2 dari `edge/B2-buffer-size.md` (Peran 2).
- [x] Uji restore tercatat (10 Des 2026, LULUS, `docs/log-backup-restore.md`).
- [ ] Salinan 2 (offline) dan 3 (Drive) dari folder `backups/<waktu>/`, lalu centang di log.

---

## Catatan perbaikan

| Tanggal | Bagian | Sebelum | Sesudah | Alasan |
|---|---|---|---|---|
| 10 Des 2026 | B2 | Tidak ada di draf (hanya di `edge/B2-buffer-size.md`) | Tabel format brief: 0,86 MB (payload) / 1,19 MB (dengan overhead), cocok dengan 1,14 MiB terukur | Lampiran C meminta tabel buffer terisi |
| 10 Des 2026 | B3 I aktif | 180 mA, asumsi | **260 mA** = ESP32 TX 240 mA (datasheet v5.3 Tabel 5-4, kasus terburuk) + sensor 20 mA (asumsi) | Brief meminta nilai datasheet bersumber |
| 10 Des 2026 | B3 I tidur | 0,15 mA, asumsi | **0,06 mA** = ESP32 Deep-sleep 10 µA (datasheet v5.3 Tabel 4-2) + papan 0,05 mA (asumsi) | Idem |
| 10 Des 2026 | B3 umur skenario A | 577,5 jam (24,1 hari) | **404,4 jam (16,8 hari)** | Akibat I aktif lebih besar (kasus terburuk) |
| 10 Des 2026 | B3 skenario B / C | 112,9 hari / 1,2 hari | **82,7 hari / 0,8 hari** | Idem |
| 10 Des 2026 | Lampiran D no. 2 | ±577 jam | **±404 jam** | Mengikuti B3 |
| 10 Des 2026 | B4 | Asumsi tanpa dasar | Asumsi + setara waktu mati per tahun + dasar | Brief: asumsi harus eksplisit |
| 10 Des 2026 | Diagram | SPOF hanya di dokumen | SPOF 1-6 ditandai bernomor di `docs/arsitektur-sistem.png` + kotak mitigasi | Lampiran C: "Diagram arsitektur satu halaman, minimal tiga SPOF dan mitigasinya" |

Belum bersumber dan tetap asumsi: arus sensor (datasheet JSN-SR04T tidak berhasil didapat dari web), arus diam papan, kapasitas baterai, derating, waktu aktif per siklus, dan semua nilai availability B4.

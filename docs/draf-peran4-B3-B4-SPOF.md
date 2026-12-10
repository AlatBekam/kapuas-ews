# DRAF untuk Peran 4: Tabel B3, Tabel B4, dan SPOF

> **Status: draf**, disusun 10 Des 2026 dari sistem yang sudah berjalan (Peran 1-3). Peran 4 meninjau, mengganti asumsi dengan nilai bersumber bila ada, lalu memindahkannya ke Bab 4 laporan.
> Semua angka dihitung dengan rumus Lampiran B brief. Rumus B3 sudah dicek terhadap contoh brief (10.000 mAh, 80%, 100 mA, 0,5 mA, D 10% → 10,45 mA, 765,6 jam).

---

## B3. Power budget node sensor muka air

Rumus: **I rata-rata = I aktif × D + I tidur × (1 − D)**; **kapasitas efektif = kapasitas × derating**; **umur = kapasitas efektif ÷ I rata-rata**.

### Asumsi (wajib ditinjau)

| Besaran | Nilai | Dasar | Status |
|---|---|---|---|
| Baterai | 6.600 mAh | 2 sel Li-ion 18650 3.300 mAh paralel | **Asumsi** perangkat |
| Derating | 80% | Sama dengan contoh brief; menampung penuaan sel, suhu tropis, efisiensi regulator | **Asumsi** |
| I aktif | 180 mA | ESP32 saat WiFi aktif (TX/RX) + sensor muka air ultrasonik saat mengukur | **Asumsi; Peran 4 perlu cek datasheet** ESP32 (Espressif) dan sensor yang dipilih, lalu tulis sumbernya |
| I tidur | 0,15 mA | ESP32 deep sleep (orde puluhan µA) + arus diam regulator dan sensor | **Asumsi; cek datasheet** |
| Waktu aktif per siklus | 3 detik | Bangun, ukur, sambung WiFi, kirim MQTT QoS 1, tunggu PUBACK | **Asumsi**; bisa diukur dari log node Peran 2 |
| Interval kirim | 1 menit | Kontrak Bersama (node Peran 2 mengirim 1 bacaan/menit) | Sesuai sistem |

### Tabel B3

| Skenario | Kapasitas (mAh) | Derating | Efektif (mAh) | I aktif (mA) | I tidur (mA) | Duty (D) | I rata-rata (mA) | Umur |
|---|---|---|---|---|---|---|---|---|
| A. 1 bacaan/menit (kontrak) | 6.600 | 80% | 5.280 | 180 | 0,15 | 5% | 9,14 | 577,5 jam ≈ **24,1 hari** |
| B. 1 bacaan/5 menit | 6.600 | 80% | 5.280 | 180 | 0,15 | 1% | 1,95 | 2.709,8 jam ≈ **112,9 hari** |
| C. Tanpa duty cycle (selalu aktif) | 6.600 | 80% | 5.280 | 180 | 0,15 | 100% | 180 | 29,3 jam ≈ **1,2 hari** |

### Harga yang dibayar (wajib ditulis menurut brief)

- **Skenario A → B** memperpanjang umur baterai ±4,7 kali, tetapi **deteksi kenaikan muka air bisa terlambat sampai 5 menit** dan data yang tersimpan per jam berkurang 5 kali.
- **Skenario C** (seperti simulasi `node.py` yang tidak tidur) hanya bertahan ±1 hari saat PLN padam, jadi duty cycle wajib untuk node lapangan.
- Usulan kompromi: interval 5 menit saat **Normal**, dipercepat ke 1 menit saat ambang lokal **Waspada** terlampaui (alarm lokal tetap dievaluasi di setiap bangun). Ini rancangan, belum diimplementasikan di node Peran 2.
- Jawaban checklist Lampiran D no. 2 ("Listrik PLN padam: berapa jam node bertahan?"): **±577 jam (24 hari) pada skenario A**, dengan asumsi di atas.

---

## B4. Availability

Rumus: **serial A = A1 × A2 × …**; **paralel A = 1 − (1 − A1)(1 − A2)…** (paralel hanya sah bila kegagalan komponen benar-benar independen).

### Asumsi availability komponen (wajib ditinjau)

| Komponen | Availability | Dasar |
|---|---|---|
| Node sensor (ESP32 + sensor + baterai) | 99,0% | **Asumsi** perangkat lapangan sederhana |
| Link node → fog (WiFi/seluler) | 98,0% | **Asumsi** link tunggal di daerah hulu |
| Laptop fog (Mosquitto + subscriber + db-fog) | 99,0% | **Asumsi** satu mesin, tanpa UPS |
| Link fog → cloud (internet) | 98,0% | **Asumsi** |
| Cloud (db-cloud + dashboard) | 99,5% | **Asumsi** |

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

Minimal 3 SPOF yang diminta brief: **1, 2, dan 3** paling kuat karena mitigasinya sudah diuji. SPOF 4-8 memperkaya pembahasan.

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
| 2 | Listrik PLN padam: berapa jam node bertahan? | **Ya** (dengan asumsi) | ±577 jam ≈ **24 hari** pada 1 bacaan/menit dengan duty cycle; ±1,2 hari tanpa duty cycle (Tabel B3). Laptop posko hanya sebatas baterai laptop (belum dihitung; usulan UPS). |
| 3 | Di mana SPOF: daya, link, broker, DNS, akun cloud, orang? | **Ya** | 8 SPOF teridentifikasi beserta mitigasi (tabel SPOF): laptop tunggal, broker, link node→fog, broker publik HiveMQ, Open API, db-cloud, akun Colab (model), orang. |
| 4 | Data apa boleh hilang, dan berapa lama (RPO awal)? | **Ya** | Alarm: 0 alarm hilang. Data node: 0 selama putus < 72 jam. Arsip: ≤ 24 jam (tabel RPO/RTO). |
| 5 | Berapa lama layanan boleh mati (RTO awal)? | **Ya** | Alarm lokal ≤ 1 menit (terukur 8 detik); data ke pusat ≤ 5 menit setelah link pulih (terukur 65 detik); arsip ≤ 2 jam (restore DB terukur ±1,5 detik, 10 Des 2026). |
| 6 | Apakah backup memenuhi 3-2-1 dan ada salinan offline? | **Sebagian** | `db/backup_restore.sh` membuat salinan 1 di laptop (`backups/<waktu>/`, `pg_dump` db-cloud + db-fog, SHA-256). Salinan 2 (flashdisk offline) dan 3 (Drive kelompok) dilakukan manual; centang di `docs/log-backup-restore.md` setelah dilakukan, lalu ubah jawaban ini menjadi **Ya**. |
| 7 | Bagaimana kegagalan terdeteksi dan siapa atau apa yang mengambil alih? | **Sebagian** | **Deteksi otomatis:** `source_status` + panel "Kesegaran data" (sumber basi), banner "Tidak terhubung ke basis data sejak …", log alarm lokal di node, `edge/verify.py` (jumlah baris dan duplikat), laporan `db/gladi_refresh.sh`. **Pengambil alih otomatis:** buffer + kirim ulang (node), sinkron ulang idempoten (fog→cloud), dashboard menampilkan data terakhir. **Manual:** operator menjalankan ulang layanan/skrip. Belum ada failover otomatis ke dashboard atau server cadangan. |
| 8 | Kapan terakhir restore dan failover diuji? | **Ya** | **Uji restore: 10 Des 2026 14.52 WIB**, LULUS untuk db-cloud dan db-fog (`docs/log-backup-restore.md`). Uji gangguan link: 7 Des 2026 (B5 5/5 lulus). DB cloud mati → dashboard data terakhir → pulih: 6 Des 2026. Siap ulang seluruh data: 10 Des 2026 (`gladi_refresh.sh`). |

---

## Yang masih perlu dikerjakan Peran 4

- [ ] Ganti nilai **asumsi** B3 (I aktif, I tidur, waktu aktif) dengan nilai **datasheet bersumber**, atau pertahankan sebagai asumsi eksplisit.
- [ ] Tinjau angka availability B4; boleh tetap asumsi asal tertulis.
- [x] Draf RPO/RTO awal untuk fungsi alarm dan fungsi arsip (di atas). Sepakati target; RTO arsip diukur saat uji restore.
- [x] Draf jawaban checklist 8 pertanyaan Lampiran D (di atas). Perbarui no. 6 dan no. 8 setelah backup dan uji restore dilakukan.
- [ ] Tabel B2 dari `edge/B2-buffer-size.md` (Peran 2).
- [x] Uji restore tercatat (10 Des 2026, LULUS, `docs/log-backup-restore.md`).
- [ ] Salinan 2 (offline) dan 3 (Drive) dari folder `backups/<waktu>/`, lalu centang di log.

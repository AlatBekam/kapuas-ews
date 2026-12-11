# Catatan Temuan Peran 3 (Basis Data & Dashboard)

Log temuan selama pengerjaan, untuk bahan laporan dan persiapan tanya jawab. Diisi Peran 3, dibaca Peran 4 saat merakit laporan.

- **Kelebihan**: hal yang bisa ditonjolkan di laporan dan showcase.
- **Keterbatasan**: wajib ditulis jujur (brief: "menyebut batas data, batas model, dan angka yang tidak bagus").
- **Keputusan desain**: pilihan yang perlu alasan (Bab 5 meminta tiga keputusan desain beserta alasannya).
- Status: **Terbuka** = belum selesai / belum diputuskan, **Selesai** = sudah ada bukti.

Terakhir diperbarui: 9 Desember 2026 (integrasi Peran 2 + 3).

---

## 1. Kelebihan

| ID | Temuan | Bukti | Bab |
|---|---|---|---|
| K-01 | Ingest idempoten: menjalankan ulang tidak menggandakan data (`ON CONFLICT`). | Open-Meteo dijalankan 2×: tetap 37 baris. Fasilitas OSM 2×: tetap 86 baris, 86 `osm_id` unik. | 4, 5 |
| K-02 | Setiap percobaan ingest tercatat di `source_status` (waktu sukses terakhir, error). Dasar banner "data terakhir" saat sumber gagal. | Baris `open_meteo_flood` tercatat, `last_error` kosong. | 5 |
| K-03 | Dashboard membaca dari DB sendiri, bukan memanggil API dari browser. Gangguan API tidak membuat peta kosong. | Overpass sempat 502 saat impor ulang; data di DB tetap utuh karena skrip berhenti tanpa menulis. | 4, 5 |
| K-04 | Indeks spasial terbukti dipakai pada **ketiga** kueri PostGIS. | `EXPLAIN ANALYZE`: `ST_Intersects` dan `ST_Buffer` memakai `villages_geom_idx` (14,6 ms, 13,3 ms); `ST_DWithin` memakai `facilities_geog_idx` (19,5 ms). Lihat bagian 4. | 5 |
| K-05 | HTTP dengan exponential backoff untuk 429/5xx dan gangguan jaringan; satu titik/desa gagal tidak menghentikan yang lain. | `db/ingest/common.py` (`get_json`), loop per titik/desa di worker. | 4 |
| K-06 | Koordinat tidak ditulis di kode: worker membaca titik dari `river_points`, desa dari `villages`. | `open_meteo_flood.py`, `bmkg_forecast.py`, `osm_flood_zone_sim.py`. | 5 |
| K-07 | Parser diuji tanpa jaringan dan tanpa DB. | 7 unit test `db/ingest` + 3 unit test `dashboard` lolos. | Lampiran |
| K-08 | Keamanan dasar: password DB acak di `.env` (tidak masuk Git), port DB dan broker hanya terbuka ke `127.0.0.1`, kode adm4 divalidasi regex sebelum dipakai. | `.gitignore`, `docker-compose.yml`, `ADM4_RE` di `bmkg_forecast.py`. | 4 |
| K-09 | Atribusi dan batas tiap sumber tercatat. | `db/README.md`: Open-Meteo (CC BY 4.0, 600/menit), BMKG (60/menit/IP, wajib atribusi), OSM (ODbL). | 2, 5 |
| K-10 | Dashboard tetap menampilkan data terakhir saat DB mati, memberi banner peringatan, dan pulih sendiri saat DB kembali (brief R4: bukan peta kosong). | Uji 6 Des 2026 15.15 WIB: `docker compose stop db-cloud` → banner "Tidak terhubung ke basis data sejak 15.15 WIB", peta 89 elemen, tabel 35 baris, KPI debit tetap tampil; `start db-cloud` → banner hilang. | 5, 6 |
| K-11 | Leaflet disimpan lokal di repo, tidak dari CDN, sehingga peta tetap bisa digambar saat internet putus. Keaslian file dicek. | Hash SHA-256 `leaflet.js` dan `leaflet.css` 1.9.4 identik di unpkg, jsDelivr, dan cdnjs. | 4, 5 |
| K-12 | Aksesibilitas terukur: kontras semua pasangan warna 6,2:1 sampai 15,6:1 (syarat 4,5:1); status selalu warna + bentuk + label; semua kontrol bisa dicapai keyboard dengan fokus 3 px; target sentuh 44 px; tidak ada luapan horizontal di lebar 500 px. | Alat cek kontras WCAG; pemeriksaan di browser (fokus, ukuran target, `scrollWidth`). | 5 |
| K-14 | **Dua Open API nyata terbukti berjalan ke DB**: Open-Meteo Flood (37 hari debit) dan BMKG (5.358 prakiraan untuk 282 desa, tidak ada desa terlewat). Syarat brief R4 terpenuhi. | `source_status`: `open_meteo_flood` dan `bmkg_forecast` sukses tanpa error, 6 Des 2026. | 2, 5 |
| K-15 | Batas desa resmi BIG diambil otomatis dari layanan publik (tanpa unduh manual); kode desa `KDEPUM` langsung menjadi kunci penghubung ke BMKG. 282 desa, 23 kecamatan, semua geometri valid. Kueri `ST_Buffer` memakai data yang seluruhnya nyata. | `db/ingest/big_villages.py`; verifikasi `ST_IsValid` di DB. | 2, 5 |
| K-16 | **Integrasi Peran 2 + 3 berhasil (titik integrasi 1):** data node SIMULASI mengalir node → MQTT → db-fog → sinkron → db-cloud → dashboard. Status tertinggi naik otomatis ke **Awas**, alert berjenjang teragregasi muncul (muka air node01 dan node02, 35 fasilitas, 13 desa), dan data basi ditandai sebagai alert operasional. | 9 Des 2026: `readings` 45 baris identik di db-fog dan db-cloud (terakhir 16.00 WIB); tangkapan layar dashboard 16.04 WIB: status Awas, node01 510,2 cm, node02 530 cm. | 5, 6 |
| K-17 | **Integrasi Peran 1 + 3 berhasil (titik integrasi 2):** `data_model/load_to_db.py` memuat 31 prediksi dan 10.926 baris debit historis GloFAS ke db-cloud. Dashboard: KPI "Peluang lewat ambang" 48% (Random Forest, dibuat 9 Des), status **Siaga** dengan dasar model, 3 alert Siaga teragregasi. Rantai lengkap Peran 1, 2, 3 kini tampil di satu layar. | 10 Des 2026: dry-run lalu muat; `predictions` 0 → 31, `discharge_daily` 37 → 10.938 (25 hari tumpang tindih dibiarkan milik worker Open-Meteo, `DO NOTHING`); diverifikasi di browser, console bersih. | 3, 5 |
| K-18 | **Ambang debit Peran 1 tampil di dashboard:** garis jingga utuh 1.098 m³/s pada grafik debit (bukan putus-putus, karena data nyata), keterangan "ambang statistik, bukan ambang siaga resmi", dan KPI debit menyebut posisi terhadap ambang (mis. "90% dari ambang p90"). Label grafik untuk pembaca layar menyebut jumlah hari di atas ambang. | 10 Des 2026, diverifikasi di browser: 4 hari di atas ambang pada 10 Nov-12 Des; kontras label 7,82:1 (putih) dan 6,69:1 (pita prakiraan); console bersih. | 5 |
| K-19 | **Skrip gladi satu perintah** `db/gladi_refresh.sh`: menyalakan layanan, seed, data spasial (bila kosong), Open-Meteo + BMKG, prediksi Peran 1, cek proses edge Peran 2, laporan kesegaran (segar/BASI/LAMA), dan cek dashboard (berjalan, dari checkout yang benar, kode tidak basi, `/api/overview` 200). Idempoten; langkah gagal tidak menghentikan langkah lain. | 10 Des 2026 14.29-14.35 WIB: semua langkah OK, exit 0; GloFAS 14.29, BMKG 14.35 (282 desa), prediksi 9 Des, node01 14.31, semua "segar". | 4, 6 |
| K-20 | **Format alert 5 hal (brief R1), selaras field CAP:** setiap alert bahaya memuat apa (`event`), di mana (`areaDesc`), seberapa pasti (`certainty`: sensor = Observed, prediksi ≥ 50% = Likely, < 50% = Possible), tindakan (`instruction`), dan berlaku sampai (`expires`: pembacaan node + 5 menit; prediksi = hari terbit + horizon 3 hari). Masa berlaku yang sudah lewat ditandai. Alert turunan (fasilitas, desa) mewarisi kepastian dan masa berlaku dari sumber status tertinggi. | 10 Des 2026, browser: 3 alert Siaga lengkap 5 unsur (prediksi 48% → Possible, berlaku sampai 12 Des 23.59 WIB); fungsi alert node dan prediksi 72% diuji langsung; console bersih. | 1, 5 |
| K-21 | **Backup + uji restore otomatis** `db/backup_restore.sh`: `pg_dump` db-cloud + db-fog (SHA-256), restore ke DB sementara, bandingkan jumlah baris 10 tabel, catat ke `docs/log-backup-restore.md`. Data asli tidak disentuh. | 10 Des 2026 14.52 WIB: LULUS kedua DB, semua tabel cocok; pg_restore 1,3 s (cloud, 1,6 MB) dan 1,5 s (fog). | 4 |
| K-22 | **Bahan R3 Peran 4 dilengkapi:** B2 format brief (0,86 MB payload / 1,19 MB dengan overhead, cocok dengan 1,14 MiB terukur Peran 2); B3 memakai **ESP32 Series Datasheet v5.3** (TX 240 mA, Deep-sleep 10 µA), umur baterai skenario A 404 jam (16,8 hari, kasus terburuk); dasar tiap asumsi B4 ditulis; SPOF S1-S6 ditandai bernomor di diagram + kotak mitigasi. Riwayat angka sebelum/sesudah di bagian "Catatan perbaikan" draf. | `docs/draf-peran4-B3-B4-SPOF.md`, `docs/arsitektur-sistem.png` (10 Des 2026). Sisa asumsi: arus sensor (datasheet JSN-SR04T tidak didapat), arus diam papan, baterai, derating, waktu aktif, availability. | 4 |
| K-24 | **Peta hujan BMKG seluruh desa + panel model Peran 1** (masukan Peran 3: peta kurang informatif, data BMKG 282 desa dan model Peran 1 tidak terlihat). (1) Layer pewarnaan hujan 24 jam untuk 282 desa, kelas intensitas BMKG, bisa dimatikan; tombol "Sekitar Putussibau / Seluruh Kapuas Hulu"; ringkasan satu kalimat di atas peta. (2) Panel model: grafik peluang harian vs kejadian nyata (debit terukur > ambang dalam 3 hari), penjelasan target, masukan, cara membaca, kinerja uji (recall 96,5%, precision 42,2%), dan batasan. (3) Label tetap di titik pantau: "Prediksi model: 48% (Siaga)". | 10 Des 2026, browser 1440/1920/500 px: 282 desa terwarnai (212 sangat ringan, 70 ringan, tertinggi 8,4 mm Ujung Said); 30 hari uji teramati: 14 peringatan palsu, 0 tepat, 0 terlewat (debit tidak pernah > ambang 29 Okt–1 Des); console bersih, tanpa luapan horizontal; 3 unit test lolos. | 3, 5 |
| K-25 | **Bahasa dashboard untuk masyarakat awam** (permintaan Peran 3): istilah teknis diganti bahasa sehari-hari di semua teks yang terlihat: debit → "aliran sungai (debit)", ambang p90 → "batas aliran tinggi" (dijelaskan: terlampaui ±1 dari 10 hari dalam data sejarah), zona/beririsan genangan → "perkiraan area genangan / desa yang mungkin tergenang", node01 → "sensor muka air 01", "CAP: Possible/Likely/Observed" → "mungkin terjadi / kemungkinan besar terjadi / teramati langsung", recall/precision → "305 dari 316 berhasil diperingatkan; 418 dari 723 peringatan tidak terjadi", "Terjadi?" → "Kenyataan". Satuan m³/s dijelaskan di bawah grafik. Lima unsur alert (apa, di mana, seberapa pasti, tindakan, berlaku sampai) tetap ada; padanan CAP tetap dijelaskan di laporan. Angka dan data tidak berubah. | 10 Des 2026, browser 1440 px: semua panel dicek, console bersih. | 5 |
| K-26 | **Uji B5 5 menit kini bisa diulang dari repo dan terekam.** `drill.sh` mendapat pilihan `OUTAGE_S`/`DRAIN_S` (bawaan tetap 12/16 detik; uji resmi `OUTAGE_S=300 DRAIN_S=60`), menggantikan `drill_long.sh` yang tidak pernah masuk repo. Uji ulang 10 Des 2026 15.06–15.13 UTC LULUS: putus 5 menit 22 detik, buffer 149 → 151 (tahan node dimatikan paksa), 151 alarm lokal, fog = cloud = 215, 0 duplikat, `HASIL: OK`. Rekaman terminal `edge/rekaman/B5-20261210T1506Z.{log,timing}` (bisa diputar dengan `scriptreplay`, sudah dicek bebas rahasia). Nama pelaku uji 7 Des dikonfirmasi: Muhammad Hisyam Faturrahman. Juga ditemukan: "33 detik" pada gladi 6 Des adalah selisih tertahan terlama, bukan lama putus (12 detik). | `edge/B5-log.md` bagian "Uji ulang terekam". Uji menambah 179 baris node01; jalankan `drill.sh --reset` sebelum demo Wokwi. | 6, B5 |
| K-23 | **Uji clone bersih LULUS** (Lampiran C "kode dapat dijalankan ulang"): clone dari GitHub + README 4a sampai dashboard berisi data dalam ±9 menit; unit test, data dari nol, prediksi Peran 1, alur Peran 2 (`verify.py` OK, 50 = 50, 0 duplikat), dan semua endpoint dashboard HTTP 200. | `docs/log-uji-clone-bersih.md` (10 Des 2026). Stack uji memakai proyek Docker terpisah; data asli tidak tersentuh. | 2, 4 |
| K-13 | Keamanan dashboard: teks dari data (nama OSM) selalu lewat `textContent` (anti-XSS); parameter `radius` divalidasi 100-5000 m; server hanya di `127.0.0.1`; tiga variasi path traversal ke `.env`/`schema.sql` ditolak (404). | `app.js`, `server.py`, 3 unit test `test_server.py`, uji `curl --path-as-is`. | 4 |

## 2. Keterbatasan

| ID | Temuan | Dampak | Bab | Status |
|---|---|---|---|---|
| T-01 | Debit GloFAS adalah keluaran model (resolusi ~5 km), pengganti data muka air lokal yang terbatas. Titik sungai 0.856053, 112.925850 dipetakan Open-Meteo ke sel grid 0.875, 112.925 (~2 km ke utara), debit ~1.150 m³/s. | Debit bisa tidak mewakili lokasi persis. Peran 1 juga wajib menulis ini. | 2 | Selesai (tercatat) |
| T-02 | **Zona genangan adalah SIMULASI**: buffer 500 m dari garis Sungai Kapuas (OSM), dipotong radius 10 km dari titik sungai, luas 33,94 km². Lebar 500 m adalah asumsi, bukan pengukuran. Tidak ada poligon genangan observasi untuk Kapuas Hulu. | Semua hasil turunan (desa terdampak, fasilitas dekat genangan) ikut SIMULASI dan wajib berlabel. | 2, 5 | Terbuka: bisa diganti digitasi citra Sentinel bila sempat |
| T-03 | Hasil `ST_DWithin` (35 fasilitas dalam 1 km) diturunkan dari zona SIMULASI. | Wajib label SIMULASI di dashboard dan Bab 5. | 5 | Selesai (kolom `dari_zona_simulasi`) |
| T-04 | OSM di Kapuas Hulu tidak lengkap: se-kabupaten hanya 1 rumah sakit, 3 klinik, 3 praktik dokter, 8 kantor pemerintahan, 71 sekolah. Banyak puskesmas kemungkinan belum terpetakan. | Daftar fasilitas prioritas bisa melewatkan fasilitas nyata. | 2 | Selesai (tercatat) |
| T-05 | Penandaan OSM tidak konsisten: "Puskesmas Pembantu Desa Nanga Sambus" bertag `doctors`, bukan `clinic`. | Kategori `doctors` di data ini juga mencakup pustu. | 2 | Selesai (tercatat) |
| T-06 | Field `tp` BMKG tidak didefinisikan di halaman resmi data.bmkg.go.id; dianggap curah hujan (mm) mengikuti repo infoBMKG. | Interpretasi hujan bisa keliru bila asumsi salah. | 2 | Terbuka: konfirmasi dari repo infoBMKG |
| T-07 | Worker BMKG perlu kode desa Kemendagri; awalnya tertahan karena tabel `villages` kosong. | Selesai: `villages` diimpor dari BIG, BMKG berjalan untuk 282 desa (lihat K-14). | 2, 5 | Selesai |
| T-08 | Fasilitas yang dihapus dari OSM tidak ikut terhapus di DB (impor hanya menambah/memperbarui). | Data bisa usang bila impor diulang lama kemudian. | 7 | Diterima untuk prototipe |
| T-09 | Gedung OSM berupa area disimpan sebagai titik pusat (centroid). | Jarak ke genangan dihitung dari pusat gedung, bukan tepinya. | 2 | Selesai (tercatat) |
| T-10 | Worker ingest dijalankan manual, belum terjadwal otomatis. | Data bisa basi bila lupa dijalankan; banner "data terakhir" yang menandainya. | 4, 7 | Diterima untuk prototipe |
| T-11 | Overpass API publik sempat 502 (Bad Gateway). | Impor OSM tidak boleh dijalankan saat demo; ketergantungan pada layanan eksternal adalah SPOF untuk impor (bukan untuk dashboard). | 4, 6 | Selesai (mitigasi: data sudah di DB) |
| T-12 | Bukti indeks diukur pada data kecil (86 fasilitas, 1 zona, 282 desa). | Setelah data desa masuk, `EXPLAIN` diulang: ketiga kueri tetap memakai indeks (K-04). | 5 | Selesai |
| T-13 | Peta dasar (tile OSM) diambil dari internet. Saat internet putus, latar peta kosong (warna kertas), tetapi layer milik sendiri (sungai, zona, fasilitas, node) tetap tampil dari API lokal. | Peta kurang konteks saat offline. Belum diuji dengan internet benar-benar dimatikan. | 4, 6 | Terbuka: uji saat gladi |
| T-14 | Status tertinggi dan alert berjenjang kini dihitung dari pembacaan node (K-16) **dan** prediksi model (K-17). Teks tindakan per level adalah rumusan prototipe, bukan SOP resmi BPBD. | Teks tindakan perlu ditinjau. | 1, 5 | Selesai untuk integrasi; teks tindakan masih perlu ditinjau |
| T-15 | Server dashboard memakai `http.server` bawaan Python: satu proses, tanpa autentikasi dan TLS, hanya bisa diakses dari laptop yang sama. | Cukup untuk prototipe di satu laptop demo; bukan untuk penggunaan jaringan. | 4, 7 | Diterima untuk prototipe |
| T-17 | Batas desa BIG adalah data 2023 (metadata `TASWIL1000020230928`) dan dikirim dalam koordinat 3D (Z) sehingga harus dipaksa 2D (`ST_Force2D`); poligon dirapikan `ST_MakeValid`. Layanan BIG tidak menyatakan lisensi; atribusi "Sumber: BIG" tetap dicantumkan. Di peta, batas desa disederhanakan ~30 m supaya ringan; perhitungan luas memakai geometri asli. | Batas desa bisa berbeda dari kondisi terbaru; tampilan batas di peta sedikit kurang presisi. | 2 | Selesai (tercatat) |
| T-18 | Persentase desa tergenang (kueri 1) dan daftar desa beririsan genangan diturunkan dari zona SIMULASI. Prakiraan hujan dihitung dengan menjumlah `tp` BMKG 24 jam ke depan (bergantung asumsi T-06). | Wajib label SIMULASI; angka hujan perlu disebut sebagai asumsi. | 3, 5 | Selesai (tercatat) |
| T-16 | Uji tampilan HP dilakukan di lebar 500 px (batas minimum jendela browser saat pengujian), bukan 390 px. | Lebar HP sangat kecil belum terbukti. | 5 | Terbuka (prioritas rendah: target utama proyektor) |
| T-19 | **Bug tampilan:** ikon bentuk level Awas (segi delapan) diisi warna merah yang sama dengan latar status/alert Awas, sehingga bentuknya tidak terlihat (hanya garis tepi). Melanggar prinsip "status tidak hanya lewat warna" untuk level tertinggi. | Penguji uji 5 detik bisa tidak membedakan bentuk level Awas; kontras grafis < 3:1. | 5 | Selesai 9 Des 2026: isi bentuk putih di latar Awas (kontras 6,54:1), diverifikasi di browser. Catatan: pada ukuran 24 px segi delapan masih mirip lingkaran; label teks level tetap jadi pembeda utama |
| T-20 | KPI "Debit hari ini" dan "Debit maks. 3 hari" memakai baris `discharge_daily` untuk tanggal hari ini, yang bisa berupa **prakiraan lama** bila ingest basi (9 Des menampilkan prakiraan buatan 6 Des: 1.025 m³/s) tanpa keterangan di KPI. Panel kesegaran data memang menandai GloFAS basi. | Operator bisa mengira angka itu data terbaru. | 5 | Selesai 9 Des 2026: KPI debit menyebut "prakiraan GloFAS diambil <waktu WIB>" dan berwarna peringatan + "perlu diperbarui" bila > 26 jam |
| T-21 | KPI "Muka air" hanya menampilkan node pertama (node01); node02 hanya muncul di alert dan panel kesegaran. | Nilai node lain tidak terlihat di KPI. | 5 | Terbuka (prioritas rendah) |
| T-22 | Draf diagram arsitektur awal tidak sesuai implementasi: ingest dan dashboard digambar di db-fog (nyatanya db-cloud, D-05), sinkron keluar dari subscriber (nyatanya `sync.py`), backup hanya dari db-fog (padahal data API dan spasial hanya ada di db-cloud), dan ada "dashboard cadangan" yang belum dibuat. | Bab 4 bisa menggambarkan sistem yang berbeda dari yang didemokan; backup db-fog saja kehilangan data API/spasial. | 4 | Selesai: `docs/arsitektur-sistem.png` dibuat sesuai implementasi; Peran 4 perlu meninjau dan memastikan backup mencakup db-cloud |
| T-23 | Setelah debit historis 1997-2026 dari Peran 1 masuk, kueri `/api/overview` mengambil seluruh tabel (10.938 baris) untuk grafik 30 hari. Diperbaiki: kueri dibatasi `day >= current_date - 30` (33 baris, respons 2 KB). | Tanpa perbaikan, grafik menggambar 30 tahun dan respons membengkak. | 5 | Selesai 10 Des 2026 |
| T-24 | Prediksi Peran 1 adalah **snapshot manual** (notebook Colab, terakhir dibuat 9 Des 2026); file model tidak ada di repo sehingga prediksi baru hanya bisa dibuat dengan menjalankan ulang notebook lalu `load_to_db.py`. Prediksi juga belum masuk panel kesegaran data. | Saat demo, status "Siaga" bisa berasal dari prediksi berumur beberapa hari. | 3, 5 | Terbuka: jalankan ulang notebook + `load_to_db.py` sebelum demo; opsional tampilkan umur prediksi di panel kesegaran |
| T-25 | Dua temuan saat uji skrip gladi: (1) `docker compose up -d` me-*recreate* ketiga container karena konfigurasinya berubah sejak dibuat (data aman di volume, subscriber tersambung lagi sendiri), berbahaya bila dijalankan saat demo; (2) server dashboard yang berjalan dari folder benar bisa tetap memakai `server.py` lama (proses mulai 13.50, kode diubah 14.24). | Restart layanan tak terduga saat demo; fitur baru tidak tampil. | 4, 6 | Selesai: `--no-recreate` dan peringatan bila `server.py` lebih baru dari proses (waktu mulai dari `ps -o lstart`) |
| T-26 | Setelah format alert 5 hal (K-20), panel alert lebih tinggi dari peta sehingga ada ruang kosong di bawah peta. | Tata letak kurang rapi. | 5 | Selesai 10 Des 2026: daftar alert maks. 480 px (360 px di layar kecil) dengan scroll, bisa difokus keyboard (`tabindex=0`, garis fokus 3 px); panel peta dan alert sama tinggi (540 px). Alert operasional berada paling bawah dan perlu di-scroll bila banyak alert bahaya |
| T-27 | **Clone di Windows menjadi CRLF** (`.gitattributes` hanya `* text=auto` + `core.autocrlf=true`), sehingga `.env` (`POSTGRES_PASSWORD=\r`) dan semua skrip bash rusak di WSL; `docker compose up` dan `gladi_refresh.sh` gagal. Folder kerja sendiri juga punya 37 berkas CRLF (mis. `edge/drill.sh`). Tidak terlihat sebelumnya karena berkas Peran 3 dibuat langsung ber-LF. | Anggota yang meng-clone di Windows tidak bisa menjalankan sistem. | 2, 7 | Selesai di repo: `.gitattributes` `* text=auto eol=lf`, folder kerja di-checkout ulang (0 CRLF). **Wajib di-push**; clone lama perlu checkout ulang |
| T-28 | Overpass API publik 502 lagi saat uji clone bersih (sebelumnya T-11); `get_json` hanya mencoba ulang ±7 detik. | Impor fasilitas bisa gagal di laptop baru; `gladi_refresh.sh` melaporkannya dan langkah lain tetap jalan. | 2, 4 | Diterima: jalankan ulang `osm_facilities.py` (berhasil 1 menit kemudian) |
| T-29 | **Data Wokwi tidak masuk dashboard setelah uji B5** (11 Des 2026). ESP32 Wokwi menerima ACK dari HiveMQ, tetapi dashboard tetap menampilkan 700 cm dari uji B5. Dua sebab, keduanya terbukti: (1) `subscriber.py` dan `sync.py` tidak berjalan karena `drill.sh` mematikannya saat selesai; (2) `msg_id` ESP mulai lagi dari `node01-000001`, sedangkan `readings` sudah berisi `node01` sampai seq 188 dari uji Wokwi 10 Des dan uji B5, sehingga pesan dibuang diam-diam oleh `ON CONFLICT` (T2-13). | Demo Wokwi terlihat "tidak jalan" padahal ESP dan broker sehat. | 6 | Selesai 11 Des 2026 (dikerjakan Peran 3): `readings` dikosongkan, `subscriber.py` + `sync.py --loop` dinyalakan, data ESP32 Wokwi tampil di dashboard dan demo direkam video. Langkah ini dicatat di `edge/README.md` agar tidak terulang |

## 3. Keputusan desain

| ID | Keputusan | Alasan | Bab | Status |
|---|---|---|---|---|
| D-01 | Dashboard memakai Leaflet + API kecil Python, bukan Grafana. | Poligon genangan dan batas desa dari DB bisa langsung digambar (`ST_AsGeoJSON`); tata letak dan aksesibilitas (kontras, label selain warna) bisa dikontrol penuh. | 5 | Selesai |
| D-02 | Urutan fasilitas prioritas: rumah sakit → klinik → dokter → kantor pemerintahan → sekolah, lalu jarak terdekat. | Pasien sulit dipindah; kantor jadi posko; sekolah calon lokasi pengungsian. | 5 | Selesai |
| D-03 | Radius fasilitas dekat genangan 1.000 m. | Setara sekitar 12 menit berjalan kaki pada 5 km/jam (1 km ÷ 5 km/jam), jarak yang masih wajar ditempuh saat evakuasi. Pembanding: 500 m → 28 fasilitas, 2.000 m → 49 fasilitas. | 5 | Selesai 10 Des 2026: disetujui Peran 3, tertulis di Bab 5.3 laporan |
| D-04 | Lebar zona genangan SIMULASI 500 m dari garis sungai, radius 10 km dari Putussibau. | Asumsi untuk prototipe karena tidak ada data observasi; dinyatakan eksplisit. | 2, 5 | Selesai (lihat T-02) |
| D-05 | Ingest menulis ke db-cloud; dashboard membaca db-cloud. | Sesuai pemetaan brief: "Cloud = PostGIS kedua dan dashboard". | 4 | Selesai |
| D-06 | Waktu disimpan UTC (`timestamptz`), ditampilkan WIB. | Ketentuan brief R4; menghindari salah tafsir zona waktu antarsumber. | 5 | Selesai |
| D-07 | Gaya visual tenang, latar terang, kontras tinggi (bukan tema gelap "ruang kendali"). Dial ENERGY 1 / RHYTHM 2 / MOTION 1. | Proyektor kelas memudarkan latar gelap; brief menilai keterbacaan dalam 5 detik. Detail di `dashboard/DESIGN.md`. | 5 | Selesai |
| D-08 | Motif "tepi putus-putus = SIMULASI" dipakai konsisten (label, KPI, zona di peta, node). | Penguji membedakan data nyata dan simulasi tanpa membaca legenda; aturan label SIMULASI brief terpenuhi secara visual dan teks. | 5 | Selesai |
| D-09 | API memakai `http.server` bawaan Python, tanpa framework. | Tidak menambah dependensi ke `requirements.txt` milik bersama; tiga endpoint baca-saja cukup. | 4 | Selesai |
| D-11 | Zona waspada `ST_Buffer` 5 km dari titik pantau Putussibau. | Mencakup kota Putussibau dan desa-desa terdekat di sekitar sungai yang perlu menerima peringatan lebih dulu (13 desa). | 5 | Selesai 10 Des 2026: disetujui Peran 3, tertulis di Bab 5.3 laporan |
| D-12 | Ambang debit disimpan sebagai konstanta `DISCHARGE_THRESHOLD_M3S` di `dashboard/server.py` lalu dikirim lewat `/api/overview`, bukan ditulis di HTML/JS. | Skema DB (Kontrak Bersama) belum punya kolom ambang debit; satu sumber nilai di server. Bila Peran 1 mengubah ambang, cukup ganti satu baris (ada komentar `ponytail:`). | 5 | Selesai |
| D-13 | Model Peran 1 **tidak disebar ke desa**; hujan BMKG ditampilkan per desa sebagai data apa adanya, bukan "risiko banjir desa". | Model memprediksi satu titik sungai (sel GloFAS Putussibau); menurunkannya menjadi risiko per desa butuh model spasial (DEM, riwayat banjir desa) yang tidak kita punya. Indeks risiko indikatif (opsi B) ditunda dan harus berlabel "indikatif" bila dibuat. | 3, 5 | Selesai |
| D-10 | Font sistem (Segoe UI), tanpa Google Fonts. | Dashboard harus tetap tampil saat internet putus (uji gangguan R5). | 5 | Selesai |

## 4. Bukti untuk Bab 5

**Kueri `ST_DWithin`** (`db/queries.sql`): fasilitas dalam 1.000 m dari zona genangan, 35 baris.

```
Index Scan using facilities_geog_idx on facilities f
  Index Cond: ((geom)::geography && _st_expand((z.geom)::geography, '1000'))
  Filter: st_dwithin((geom)::geography, (z.geom)::geography, '1000', true)
Execution Time: 19.441 ms
```

**Kueri `ST_Intersects`**: desa beririsan zona genangan SIMULASI, 13 desa (terbesar Tanjung Jati 35,4%, Kedamin Hulu 30,6%, Hilir Kantor 28,3%).

```
Index Scan using villages_geom_idx on villages v
  Index Cond: (geom && z.geom)
Execution Time: 14.554 ms
```

**Kueri `ST_Buffer`**: desa di zona waspada 5 km dari titik pantau, 13 desa (terdekat Putussibau Kota, Kedamin Hilir, Tanjung Jati). Data nyata seluruhnya.

```
Index Scan using villages_geom_idx on villages v
  Index Cond: (geom && (... st_buffer(... river_points.geom ..., '5000') ...)::geometry)
Execution Time: 13.296 ms
```

## 5. Asal data debit dan prakiraan cuaca (bahan Bab 2)

Kedua data diambil otomatis oleh skrip Python dari API publik, disimpan di db-cloud, lalu dibaca dashboard dari DB. Browser tidak memanggil API langsung (brief R4).

| | Debit sungai (GloFAS) | Prakiraan cuaca (BMKG) |
|---|---|---|
| Pembuat data asli | GloFAS v4, Copernicus Emergency Management Service. Debit **keluaran model hidrologi** (~5 km), bukan pengukuran sensor | BMKG (Badan Meteorologi, Klimatologi, dan Geofisika) |
| Diambil lewat | Open-Meteo Flood API: `https://flood-api.open-meteo.com/v1/flood` | API publik BMKG: `https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4=<kode desa>` |
| Yang diminta | Titik Putussibau (0.856053, 112.925850), `river_discharge`, 30 hari ke belakang + 7 hari prakiraan | Satu permintaan per desa dengan kode Kemendagri dari tabel `villages` (BIG): 282 desa Kapuas Hulu |
| Isi | Debit harian (m³/s) | Prakiraan 3 hari, per 3 jam: suhu, kelembapan, curah hujan (`tp`, asumsi mm; T-06), deskripsi cuaca |
| Skrip | `db/ingest/open_meteo_flood.py` | `db/ingest/bmkg_forecast.py` (jeda 1,1 detik per desa) |
| Tabel | `discharge_daily` | `weather_forecast` |
| Batas akses | Gratis non-komersial: 600/menit, 10.000/hari | 60 permintaan/menit/IP |
| Pembaruan sumber | Harian | 2× sehari |
| Lisensi / atribusi | CC BY 4.0; tautan "Weather data by Open-Meteo.com" wajib di dekat data | BMKG wajib dicantumkan sebagai sumber |
| Catatan jujur | Titik dipetakan ke sel grid 0.875, 112.925 (~2 km ke utara); lihat T-01 | Arti `tp` tidak didefinisikan di halaman resmi; lihat T-06 |

Setiap percobaan ingest dicatat di `source_status`; panel "Kesegaran data" di dashboard menandai data yang basi (GloFAS > 26 jam, BMKG > 13 jam).

**Operasional:** kedua skrip tidak berjalan otomatis (T-10). Jalankan ulang sebelum demo, dari folder `kapuas-ews` di terminal WSL:

```bash
venv/bin/python db/ingest/open_meteo_flood.py
venv/bin/python db/ingest/bmkg_forecast.py      # ~5 menit untuk 282 desa
```

## 6. Tindak lanjut terbuka

- [ ] Jalankan ulang `open_meteo_flood.py` dan `bmkg_forecast.py` sebelum gladi dan showcase (data terakhir diambil 6 Des 2026).

- [x] Batas desa Kapuas Hulu dari BIG, impor ke `villages`, BMKG untuk 282 desa (T-07).
- [x] Kueri `ST_Intersects` dan `ST_Buffer` + `EXPLAIN` ketiga kueri (T-12).
- [x] Tulis alasan zona waspada 5 km (D-11). Selesai 10 Des 2026.
- [x] Tulis alasan radius 1.000 m (D-03). Selesai 10 Des 2026.
- [ ] Konfirmasi arti field `tp` BMKG (T-06).
- [ ] Opsional: ganti zona SIMULASI dengan digitasi citra banjir nyata (T-02).
- [ ] Uji 5 detik dashboard pada 2 orang di luar kelompok (6 pertanyaan review UI, Lampiran D brief), catat hasilnya.
- [ ] Tangkapan layar dashboard untuk Bab 5: status Awas dan alert berjenjang sudah bisa diambil (K-16); ambil ulang setelah T-19 diperbaiki, ingest dijalankan ulang (T-20), dan `predictions` Peran 1 masuk.
- [x] Perbaiki ikon level Awas yang tidak terlihat (T-19).
- [x] Tambah keterangan umur prakiraan pada KPI debit (T-20).
- [ ] Uji peta saat internet benar-benar putus (T-13).
- [ ] Pilih tiga keputusan desain untuk Bab 5. Usulan: D-01 (Leaflet), D-07 (gaya terang untuk proyektor), D-08 (motif SIMULASI).

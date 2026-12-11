# DRAF Bab 5: Dashboard dan Kueri PostGIS

> **Catatan 11 Des 2026:** draf ini sudah tidak dipakai. Versi final Bab 5 ada di laporan Google Docs (tab "TUGAS UAS"): lebih ringkas, bahasa awam, memuat peta hujan 282 desa dan panel model, dan format alert merujuk ke Tabel 1.3. Alasan radius sudah final (D-03, D-11).

> **Status: draf** dari Peran 3 untuk dirakit Peran 4 (target 2-3 halaman). Isi brief Lampiran A: tangkapan layar, tiga kueri beserta keputusan yang dijawab, tiga keputusan desain, hasil uji 5 detik. Bagian bertanda **[ISI]** dilengkapi sebelum laporan final. Sumber: `docs/temuan-peran3.md`, `db/queries.sql`, `dashboard/DESIGN.md`.

---

## 5.1 Gambaran dashboard

Dashboard Command Center dibuat sebagai halaman web (Leaflet 1.9.4 disimpan lokal) dengan API kecil Python (`dashboard/server.py`) yang **hanya membaca basis data sendiri** (PostGIS db-cloud). Browser tidak pernah memanggil Open API secara langsung; data Open-Meteo Flood, BMKG, BIG, dan OpenStreetMap diambil oleh worker ingest, disimpan sebagai cache, dan dicatat di tabel `source_status`. Basis data memakai SRID 4326, indeks GiST, dan waktu `timestamptz` (UTC) yang ditampilkan dalam WIB.

![Gambar 5.1](bab5-dashboard.png)

**Gambar 5.1.** Dashboard Command Center, 10 Desember 2026 pukul 15.01 WIB. Status tertinggi **Siaga** berasal dari prediksi model Random Forest Peran 1 (peluang 48% debit melewati ambang 1.098 m³/s dalam 3 hari); muka air node01 (SIMULASI) 349,1 cm (Normal). Bagian bertepi putus-putus adalah data SIMULASI.

Tata letak mengikuti brief R4:

| Bagian layar | Isi |
|---|---|
| Atas | Status tertinggi (teks terbesar, warna + bentuk + label) dan panel kesegaran data per sumber |
| KPI (6) | Muka air node, debit hari ini, debit maksimum 3 hari, peluang lewat ambang (luaran model), desa beririsan genangan, fasilitas dekat genangan |
| Tengah | Peta (titik sungai, node, zona genangan, zona waspada, batas desa, fasilitas) dan daftar alert urut prioritas |
| Bawah | Tabel fasilitas prioritas, grafik debit 30 hari + prakiraan 7 hari dengan garis ambang, tabel desa prioritas + hujan 24 jam BMKG |

Setiap alert bahaya memuat **lima unsur brief R1 yang selaras field CAP**: apa (*event*), di mana (*areaDesc*), seberapa pasti (*certainty*: pengukuran sensor = *Observed*, prediksi ≥ 50% = *Likely*, < 50% = *Possible*), tindakan (*instruction*), dan berlaku sampai (*expires*). Contoh pada Gambar 5.1: "Siaga: debit diperkirakan melewati ambang 1.098 m³/s dalam 3 hari; di mana: Sungai Kapuas, titik pantau Putussibau; seberapa pasti: Mungkin (Possible), peluang 48%; berlaku sampai 12 Des 2026 23.59 WIB".

---

## 5.2 Tiga kueri PostGIS dan keputusan yang dijawab

Ketiga kueri ada di `db/queries.sql`. Bukti indeks diambil dengan `EXPLAIN (ANALYZE)` pada data penuh (282 desa, 86 fasilitas) tanggal 10 Desember 2026.

### Kueri 1: `ST_Intersects`, desa prioritas

**Keputusan:** desa mana yang diprioritaskan karena wilayahnya beririsan dengan area genangan?

```sql
SELECT v.name, v.district,
       100 * sum(ST_Area(ST_Intersection(v.geom, z.geom)::geography)) / ST_Area(v.geom::geography) AS persen_desa
FROM villages v JOIN flood_zones z ON ST_Intersects(v.geom, z.geom)
GROUP BY v.village_id, v.name, v.district, v.geom
ORDER BY persen_desa DESC;
```

**Hasil:** 13 desa; terbesar Tanjung Jati (35,4% wilayah tergenang), Kedamin Hulu (30,6%), Hilir Kantor (28,3%).
**Indeks:** `Index Scan using villages_geom_idx`, `Index Cond: (geom && z.geom)`, 14,6 ms.
**Catatan jujur:** zona genangan adalah **SIMULASI** (buffer 500 m garis Sungai Kapuas dari OSM), sehingga daftar ini berlabel SIMULASI.

### Kueri 2: `ST_DWithin` (geography, meter), fasilitas yang disiapkan

**Keputusan:** fasilitas mana yang disiapkan atau dievakuasi lebih dulu karena berada dalam 1.000 m dari area genangan?

```sql
SELECT f.name, f.category, min(ST_Distance(f.geom::geography, z.geom::geography)) AS jarak_m
FROM facilities f JOIN flood_zones z ON ST_DWithin(f.geom::geography, z.geom::geography, 1000)
GROUP BY f.osm_id, f.name, f.category
ORDER BY <rumah sakit, klinik, dokter, kantor, sekolah>, jarak_m;
```

**Hasil:** 35 fasilitas (1 rumah sakit, 1 puskesmas pembantu, 33 sekolah), dimulai dari RSUD Dr. Achmad Diponegoro (866 m). Operator dapat mengganti jarak: 500 m → 28 fasilitas, 2.000 m → 49.
**Indeks:** `Index Scan using facilities_geog_idx` (indeks ekspresi `GIST ((geom::geography))`), `Index Cond: (geom::geography && _st_expand(z.geom::geography, 1000))`, 19,5 ms.
**Alasan radius 1.000 m (D-03):** setara sekitar 12 menit berjalan kaki pada 5 km/jam, jarak yang masih wajar ditempuh saat evakuasi.

### Kueri 3: `ST_Buffer`, zona waspada

**Keputusan:** desa mana yang masuk zona waspada 5 km dari titik pantau Sungai Kapuas di Putussibau, sehingga perlu diberi peringatan dini lebih dulu saat status naik?

```sql
WITH zona_waspada AS (
  SELECT geom AS titik, ST_Buffer(geom::geography, 5000)::geometry AS geom
  FROM river_points WHERE point_id = 'kapuas_putussibau')
SELECT v.name, v.district, ST_Distance(v.geom::geography, zw.titik::geography) AS jarak_m
FROM villages v JOIN zona_waspada zw ON ST_Intersects(v.geom, zw.geom)
ORDER BY jarak_m;
```

**Hasil:** 13 desa; terdekat Putussibau Kota (titik pantau di dalam desa), Kedamin Hilir (9 m), Tanjung Jati (97 m). Kueri ini memakai **data nyata seluruhnya** (titik sungai dan batas desa BIG).
**Indeks:** `Index Scan using villages_geom_idx`, 13,3 ms.
**Alasan radius 5 km (D-11):** mencakup kota Putussibau dan desa-desa terdekat di sekitar sungai yang perlu menerima peringatan lebih dulu.

---

## 5.3 Tiga keputusan desain

| # | Keputusan | Alasan |
|---|---|---|
| 1 | **Web Leaflet + API kecil Python**, bukan Grafana | Poligon genangan dan batas desa dari basis data dapat langsung digambar (`ST_AsGeoJSON`); tata letak, format alert 5 hal, dan aksesibilitas (kontras, label selain warna) dapat dikontrol penuh. API memakai `http.server` bawaan Python sehingga tidak menambah dependensi. |
| 2 | **Tampilan terang, tenang, kontras tinggi** (bukan tema gelap "ruang kendali"); dial ENERGY 1 / RHYTHM 2 / MOTION 1, tanpa animasi | Proyektor kelas memudarkan latar gelap, dan dashboard dinilai dari keterbacaan dalam 5 detik. Semua pasangan warna teks diukur 6,2:1 sampai 15,6:1 (syarat 4,5:1). Font sistem dipakai agar tetap tampil saat internet putus. |
| 3 | **Motif "tepi putus-putus = SIMULASI"** dipakai konsisten di label, KPI, zona genangan, dan node di peta | Pembaca dapat membedakan data nyata dan data simulasi tanpa membaca legenda; aturan brief "setiap data simulasi wajib diberi label" terpenuhi secara visual dan tekstual. Karena itu garis ambang debit (data nyata) sengaja digambar utuh. |

Keputusan pendukung: status selalu ditampilkan sebagai **warna + bentuk + label** (lingkaran Normal, segitiga Waspada, belah ketupat Siaga, segi delapan Awas) agar informasi tidak hanya lewat warna.

---

## 5.4 Perilaku saat sumber gagal

Brief meminta sumber yang gagal menampilkan "data terakhir", bukan peta kosong. Diuji 6 Desember 2026: saat container db-cloud dimatikan, dashboard tetap menampilkan seluruh data terakhir (peta, tabel, KPI) disertai banner "Tidak terhubung ke basis data sejak … WIB", lalu pulih sendiri saat basis data kembali. Sumber yang basi (GloFAS > 26 jam, BMKG > 13 jam, node > 5 menit) ditandai di panel kesegaran data dan muncul sebagai alert operasional; KPI debit menyebut kapan prakiraan GloFAS diambil.

---

## 5.5 Hasil uji 5 detik

Diuji pada dua orang di luar kelompok dengan 6 pertanyaan review UI (Lampiran D brief), prosedur di `docs/uji-5-detik.md`.

| Pertanyaan | Responden A | Responden B |
|---|---|---|
| 1. Dalam 5 detik, apa status tertingginya? | **[ISI]** | **[ISI]** |
| 2. Tindakan apa yang disarankan? | **[ISI]** | **[ISI]** |
| 3. Adakah informasi yang hanya lewat warna? | **[ISI]** | **[ISI]** |
| 4. Kapan data diperbarui, dan dari mana? | **[ISI]** | **[ISI]** |
| 5. Apakah alert yang berbunyi cukup selektif? | **[ISI]** | **[ISI]** |
| 6. Apakah terbaca di proyektor? | **[ISI]** | **[ISI]** |

**[ISI]** Ringkasan: pertanyaan 1 dijawab benar oleh __ dari 2 responden; temuan dan perbaikan setelah uji.

---

## 5.6 Keterbatasan

- **Zona genangan adalah SIMULASI** (tidak ada poligon genangan observasi untuk Kapuas Hulu), sehingga kueri 1 dan 2 serta alert turunannya berlabel SIMULASI.
- **Data OSM Kapuas Hulu tidak lengkap** (se-kabupaten hanya 1 rumah sakit dan 3 klinik terpetakan; puskesmas pembantu bertag `doctors`), sehingga daftar fasilitas prioritas bisa melewatkan fasilitas nyata.
- **Prediksi model adalah snapshot manual** dari notebook Colab; status "Siaga" pada Gambar 5.1 berasal dari prediksi tanggal 9 Desember 2026.
- **Peta dasar OSM membutuhkan internet**; saat internet putus, layer milik sendiri tetap tampil di atas latar kosong.
- Teks tindakan per tingkat alert adalah rumusan prototipe, **bukan SOP resmi BPBD**.

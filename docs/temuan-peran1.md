# Catatan Temuan Peran 1 — Data dan Model Prediksi Banjir DAS Kapuas

**Peran:** Peran 1 — Data & Model (R2)  
**Titik pantau:** `kapuas_putussibau`, Kabupaten Kapuas Hulu  
**Tanggal snapshot hasil:** 9 Desember 2026  
**Notebook utama:** [`../data_model/Peran1_Data_Model_Kapuas.ipynb`](../data_model/Peran1_Data_Model_Kapuas.ipynb)

## 1. Ringkasan temuan

Peran 1 telah menyiapkan alur pengolahan data historis debit dan hujan, membentuk target prediksi debit yang melampaui ambang dalam tiga hari ke depan, melatih model Random Forest dan Logistic Regression, mengevaluasi hasil dengan beberapa ambang probabilitas, serta menghasilkan CSV yang mengikuti struktur tabel `predictions` dan `discharge_daily`.

Temuan utama dari snapshot ini:

1. Data historis yang berhasil digabungkan mencakup **1 Januari 1997–30 November 2026**, sebanyak **10.926 hari**, tanpa nilai hilang, tanggal bolong, atau nilai negatif pada kolom debit dan hujan.
2. Ambang debit persentil ke-90 dari data latih adalah **1.098,01 m³/s**. Ambang ini merupakan ambang statistik untuk eksperimen model, **bukan ambang siaga banjir resmi**.
3. Dengan target tiga hari dan split kronologis, Random Forest pada ambang probabilitas 0,1 menghasilkan **recall 0,965**, tetapi precision hanya **0,422**. Model menangkap sebagian besar kejadian positif, dengan konsekuensi banyak *false alarm*.
4. Berdasarkan biaya relatif yang dipakai notebook (`cFP=1`, `cFN=10`), biaya Random Forest terendah adalah **528**, lebih rendah daripada baseline persistensi (**782**). Namun Logistic Regression pada ambang 0,3 menghasilkan biaya **508**, sehingga perbandingan model dan ambang perlu ditinjau bersama.
5. Pemilihan ambang terbaik saat ini dilakukan dari hasil pada data uji. Untuk evaluasi akhir yang lebih kuat, pemilihan ambang harus dipindahkan ke data validasi kronologis dan data uji digunakan sekali pada evaluasi final.
6. Hasil prediksi tanggal **9 Desember 2026** pada snapshot menunjukkan probabilitas **0,481** dan `alert_level=2` (Siaga) menurut pemetaan level yang digunakan proyek. Ini adalah keluaran model pada tanggal tersebut, bukan status banjir resmi atau pembaruan real-time setelah tanggal snapshot.

## 2. Sumber data dan lokasi

| Komponen | Sumber/konfigurasi | Temuan dan batasan |
|---|---|---|
| Debit sungai | Open-Meteo Flood API, variabel `river_discharge` dari GloFAS (Copernicus/ECMWF) | Data keluaran model, bukan pengukuran muka air langsung di sungai. Resolusi sumber sekitar 5 km. |
| Curah hujan historis | Open-Meteo Historical Weather API, `precipitation_sum` dari reanalisis ERA5 | Data reanalisis, bukan pengukuran hujan di node lokal. |
| Titik yang diminta | `kapuas_putussibau`: 0,856053; 112,925850 | Titik berada di Kabupaten Kapuas Hulu dan menjadi `point_id` pada database. |
| Sel grid GloFAS yang dikembalikan | 0,8750038; 112,92502 | Berjarak sekitar **2,1 km** dari koordinat titik yang diminta. Perbedaan lokasi grid perlu dijelaskan sebagai keterbatasan spasial. |
| Periode | 1997-01-01 sampai 2026-11-30 | Rentang dimulai 1997 karena debit GloFAS untuk titik ini kosong pada periode 1984–1996. |

Pengunduhan dalam notebook dilakukan per blok lima tahun. Catatan sumber menyebut data diunduh pada **9 Desember 2026 pukul 14:43 UTC**. Seluruh data historis yang dipakai di notebook dinyatakan sebagai data nyata dari GloFAS dan ERA5, bukan data simulasi.

Rujukan berkas: [`SOURCES.md`](../data_model/SOURCES.md), [`config.py`](../data_model/config.py), dan Sel 2b–4 pada notebook utama.

## 3. Pembersihan dan eksplorasi data

Data debit dan hujan digabungkan berdasarkan tanggal, diurutkan, dan duplikasi tanggal dihapus. Notebook kemudian memeriksa nilai kosong, nilai negatif, dan tanggal yang hilang. Hasil pemeriksaan pada snapshot:

- Jumlah baris setelah penggabungan: **10.926**.
- Rentang tanggal: **1997-01-01 sampai 2026-11-30**.
- Nilai hilang debit: **0**; nilai hilang hujan: **0**.
- Nilai negatif debit: **0**; nilai negatif hujan: **0**.
- Tanggal bolong: **0**.
- Sisa nilai kosong setelah prosedur interpolasi celah pendek: **0**.

Statistik deskriptif utama:

| Statistik | Debit (m³/s) | Hujan (mm/hari) |
|---|---:|---:|
| Rata-rata | 705,84 | 11,45 |
| Median | 694,02 | 8,00 |
| Minimum | 57,48 | 0,00 |
| Maksimum | 2.408,91 | 278,30 |

Karena tidak ditemukan tanggal bolong atau nilai hilang pada hasil penggabungan ini, interpolasi yang disediakan notebook tidak mengubah nilai pada snapshot tersebut. Pemeriksaan ini tetap perlu dijalankan ulang jika rentang data diperbarui.

Grafik eksplorasi tersedia pada [`fig_eksplorasi.png`](../data_model/outputs/fig_eksplorasi.png).

## 4. Definisi target, ambang debit, dan fitur

### 4.1 Target prediksi

Target dibentuk sebagai klasifikasi biner:

\[
y(t)=1 \quad \text{jika} \quad \max(Q_{t+1},Q_{t+2},Q_{t+3}) > T
\]

`y(t)=0` apabila debit maksimum pada tiga hari berikutnya tidak melampaui ambang `T`. Dengan demikian, model menggunakan informasi sampai hari `t` untuk memperkirakan apakah debit akan melampaui ambang pada salah satu dari tiga hari berikutnya.

### 4.2 Penentuan ambang debit

Ambang dihitung dari **data latih saja**, menggunakan persentil ke-90:

**T = 1.098,01 m³/s.**

Notebook juga membandingkan persentil lain:

| Persentil | Ambang debit (m³/s) | Positif data latih | Positif data uji |
|---:|---:|---:|---:|
| 85 | 1.005,01 | 1.591 | 437 |
| 90 | 1.098,01 | 1.086 | 316 |
| 95 | 1.237,80 | 574 | 194 |

Persentil ke-90 dipakai pada model yang tersimpan di snapshot. Nilai ini adalah batas statistik berdasarkan distribusi data latih, sehingga tidak boleh disebut sebagai ambang resmi status banjir atau ambang evakuasi.

### 4.3 Fitur masukan

Notebook membentuk 17 fitur dari data masa kini dan masa lalu:

- Debit: `q_t`, lag 1/2/3/7 hari, rata-rata bergerak 3/7 hari, maksimum bergerak 3/7 hari, perubahan satu hari (`q_diff1`), dan rasio terhadap ambang (`q_ratio_thr`).
- Hujan: akumulasi 1/3/7/14 hari (`rain_cum1`, `rain_cum3`, `rain_cum7`, `rain_cum14`).
- Waktu: representasi siklus tahunan `sin_doy` dan `cos_doy`.

Perhitungan fitur hanya menggunakan data sampai hari prediksi. Pergeseran negatif digunakan untuk membentuk target masa depan, bukan sebagai fitur.

## 5. Pembagian data

Notebook menerapkan split kronologis dengan porsi sekitar 80:20 dan jeda tiga hari untuk menjaga agar label data latih tidak menggunakan periode masa depan yang masuk ke data uji.

| Bagian | Periode | Jumlah berlabel |
|---|---|---:|
| Latih | 1997-01-01 – 2020-12-02 | 8.737 |
| Jeda | 2020-12-03 – 2020-12-05 | 3 hari |
| Uji | 2020-12-06 – 2026-11-30 | 2.183 |

Distribusi target setelah baris yang labelnya belum lengkap dibuang:

- Data latih: **1.086 positif dari 8.737 (12,4%)**.
- Data uji: **316 positif dari 2.183 (14,5%)**.

Jeda tiga hari diterapkan untuk mengurangi kebocoran antara label tiga hari ke depan pada data latih dan periode uji. Pembagian kronologis juga lebih sesuai untuk menguji prediksi pada periode waktu yang lebih baru daripada data pelatihan.

## 6. Model dan evaluasi

### 6.1 Konfigurasi model

Dua model yang dilatih adalah:

- **Random Forest:** 300 pohon, `min_samples_leaf=3`, `class_weight="balanced"`, `random_state=42`.
- **Logistic Regression:** `class_weight="balanced"`, `max_iter=1000`, `random_state=42`.

Keduanya memakai `Pipeline` dengan imputasi median dan `StandardScaler`. Parameter model tidak disetel dengan menggunakan data uji. Baseline yang dipakai adalah persistensi: jika debit hari ini sudah di atas ambang debit, maka tiga hari berikutnya diprediksi positif.

### 6.2 Hasil Random Forest

Biaya dihitung dengan rumus `FP × cFP + FN × cFN`, menggunakan bobot relatif `cFP=1` dan `cFN=10`. Bobot tersebut merepresentasikan asumsi bahwa kejadian yang terlewat lebih merugikan daripada peringatan palsu; bobot ini belum merupakan perhitungan biaya operasional atau ekonomi yang terukur.

| Ambang probabilitas | TP | FP | FN | TN | Precision | Recall | F1 | Biaya total |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0,5 | 255 | 49 | 61 | 1.818 | 0,839 | 0,807 | 0,823 | 659 |
| 0,3 | 275 | 131 | 41 | 1.736 | 0,677 | 0,870 | 0,762 | 541 |
| 0,1 | 305 | 418 | 11 | 1.449 | 0,422 | 0,965 | 0,587 | 528 |
| Baseline persistensi | 240 | 22 | 76 | 1.845 | 0,916 | 0,759 | 0,830 | 782 |

Pada ambang probabilitas 0,1, Random Forest memperoleh recall tertinggi (**0,965**) dan FN paling sedikit (**11**), tetapi menghasilkan **418 false positive** dan precision **0,422**. Biaya 528 lebih rendah daripada biaya baseline 782 berdasarkan bobot yang ditetapkan.

### 6.3 Model pembanding Logistic Regression

| Ambang probabilitas | TP | FP | FN | TN | Precision | Recall | F1 | Biaya total |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0,5 | 285 | 206 | 31 | 1.661 | 0,580 | 0,902 | 0,706 | 516 |
| 0,3 | 299 | 338 | 17 | 1.529 | 0,469 | 0,946 | 0,627 | 508 |
| 0,1 | 307 | 563 | 9 | 1.304 | 0,353 | 0,972 | 0,518 | 653 |
| Baseline persistensi | 240 | 22 | 76 | 1.845 | 0,916 | 0,759 | 0,830 | 782 |

Pada tabel yang sama, Logistic Regression dengan ambang 0,3 memiliki biaya **508**, lebih rendah daripada biaya minimum Random Forest sebesar 528. Karena itu, belum tepat menyimpulkan Random Forest adalah pilihan terbaik jika kriteria utamanya hanya biaya total. Perlu evaluasi final yang membandingkan setiap kombinasi model dan ambang dengan prosedur pemilihan yang sama.

### 6.4 Temuan tentang akurasi dan deteksi onset

Notebook menunjukkan bahwa model yang selalu menjawab aman memperoleh akurasi **85,5%**, tetapi recall **0%**. Random Forest pada ambang 0,1 memperoleh akurasi **80,3%**, lebih rendah daripada strategi selalu aman, tetapi recall jauh lebih tinggi. Temuan ini menunjukkan akurasi saja tidak cukup untuk menilai sistem peringatan dini.

Pada 1.921 hari uji ketika debit hari ini belum melewati ambang, terdapat 76 kejadian positif pada tiga hari berikutnya. Recall deteksi onset Random Forest tercatat **0,86**, sedangkan baseline persistensi **0,00** pada kasus onset tersebut. Angka ini menunjukkan nilai tambah model untuk mendeteksi kenaikan yang belum terlihat dari status debit hari ini, tetapi jumlah dan definisi kejadian tetap harus dijelaskan pada laporan.

Grafik dan keluaran evaluasi:

- [`fig_confusion.png`](../data_model/outputs/fig_confusion.png) — confusion matrix Random Forest pada ambang 0,1.
- [`fig_pr.png`](../data_model/outputs/fig_pr.png) — kurva precision-recall.
- [`fig_biaya.png`](../data_model/outputs/fig_biaya.png) — biaya terhadap ambang probabilitas.
- [`table_B1.csv`](../data_model/outputs/table_B1.csv) — Tabel B1 Random Forest.
- [`table_B1_logreg.csv`](../data_model/outputs/table_B1_logreg.csv) — tabel pembanding Logistic Regression.

## 7. Kontribusi fitur

Grafik *feature importance* Random Forest menempatkan fitur debit saat ini (`q_t`) dan rasio debit terhadap ambang (`q_ratio_thr`) sebagai dua fitur dengan kontribusi terbesar. Berikutnya adalah fitur maksimum dan rata-rata debit bergerak, seperti `q_max3`, `q_mean3`, dan `q_max7`. Fitur hujan juga berkontribusi, tetapi pada grafik snapshot berada di bawah fitur debit teratas.

Hasil ini menunjukkan model banyak memanfaatkan kondisi debit saat ini dan pola debit beberapa hari terakhir. *Feature importance* hanya menunjukkan kontribusi relatif fitur dalam model, bukan bukti hubungan sebab-akibat dan bukan ukuran pengaruh kausal curah hujan terhadap banjir.

Grafik: [`fig_importance.png`](../data_model/outputs/fig_importance.png).

## 8. Contoh keluaran prediksi dan integrasi database

### 8.1 Prediksi terakhir dalam snapshot

| Tanggal prediksi | Debit saat ini | Ambang debit p90 | Probabilitas | `alert_level` |
|---|---:|---:|---:|---:|
| 2026-12-09 | 1.115,86 m³/s | 1.098,01 m³/s | 0,481 | 2 — Siaga |

Pemetaan level pada `features.py` adalah: probabilitas di bawah 0,1 → level 0; 0,1 sampai di bawah 0,3 → level 1; 0,3 sampai di bawah 0,5 → level 2; dan 0,5 ke atas → level 3. Definisi nama level proyek adalah 0 Normal, 1 Waspada, 2 Siaga, dan 3 Awas.

Contoh ini berasal dari hasil notebook tanggal 9 Desember 2026. Data hujan untuk prediksi terkini diambil dari Open-Meteo Forecast, bukan ERA5 seperti data pelatihan. Pergantian sumber tersebut menjadi salah satu keterbatasan dan harus dicantumkan ketika menjelaskan prediksi terbaru.

### 8.2 Berkas luaran

| Berkas | Isi pada snapshot |
|---|---|
| [`discharge_daily_for_db.csv`](../data_model/outputs/discharge_daily_for_db.csv) | 10.926 baris debit historis, 1997-01-01–2026-11-30. |
| [`predictions_test_all.csv`](../data_model/outputs/predictions_test_all.csv) | 2.183 prediksi periode uji, 2020-12-06–2026-11-27. |
| [`predictions_for_db.csv`](../data_model/outputs/predictions_for_db.csv) | 31 baris: 30 prediksi periode uji terakhir dan 1 prediksi terbaru tanggal 2026-12-09. |
| [`prediction_latest.csv`](../data_model/outputs/prediction_latest.csv) | Satu baris ringkasan prediksi terbaru, termasuk debit saat ini dan ambang debit. |
| `model.joblib` | Notebook menuliskan proses penyimpanan model, tetapi berkas ini tidak terdapat pada snapshot repositori yang diperiksa. |

Skrip [`load_to_db.py`](../data_model/load_to_db.py) memvalidasi kolom dan rentang nilai, lalu memuat data ke tabel `predictions` dan `discharge_daily`. Prediksi menggunakan mekanisme *upsert* berdasarkan `point_id`, `issued_day`, dan `model_name`; debit historis menggunakan `ON CONFLICT DO NOTHING` agar tidak menimpa data yang sudah ada.

**Status integrasi:** CSV luaran dan skrip pemuatan sudah tersedia. Namun, berdasarkan status repositori pada README utama tanggal 9 Desember 2026, integrasi hasil `predictions` Peran 1 ke dashboard Peran 3 masih menunggu. Dokumen ini tidak menyatakan bahwa data prediksi sudah berhasil dimuat dan tampil di dashboard.

## 9. Keterbatasan dan pekerjaan lanjutan

1. **Ambang belum merupakan ambang resmi.** Persentil ke-90 berasal dari distribusi data latih dan perlu dijelaskan sebagai ambang statistik eksperimen.
2. **Resolusi dan posisi GloFAS.** Debit berasal dari keluaran model grid, bukan pengukuran muka air langsung pada titik sungai. Sel grid yang digunakan berbeda sekitar 2,1 km dari koordinat yang diminta.
3. **Data hujan berbeda pada pelatihan dan prediksi terbaru.** Pelatihan memakai ERA5, sedangkan prediksi terkini memakai data Open-Meteo Forecast. Perbedaan sumber dapat memengaruhi konsistensi fitur.
4. **Pemilihan ambang memakai data uji.** Notebook memilih ambang Random Forest dengan biaya terkecil dari hasil pada data uji yang sama. Hal ini dapat membuat kinerja pada ambang terpilih tampak lebih baik daripada estimasi yang benar-benar independen. Tahap berikutnya perlu menyediakan data validasi kronologis untuk pemilihan ambang, kemudian melaporkan hasil satu kali pada data uji akhir.
5. **Perbandingan model perlu diselesaikan.** Logistic Regression pada ambang 0,3 menghasilkan biaya 508, lebih rendah daripada Random Forest pada ambang terbaiknya (528). Pemilihan model akhir harus mempertimbangkan biaya, recall, precision, F1, dan beban *false alarm*.
6. **Bobot biaya masih asumsi.** `cFP=1` dan `cFN=10` merupakan bobot relatif yang dipilih untuk mengutamakan kejadian yang tidak terdeteksi; justifikasi perlu ditulis dan diuji sensitivitasnya.
7. **Sumber prediksi terkini memiliki keterbatasan waktu.** Notebook membatasi data sampai hari UTC terakhir yang tersedia. Berkas tanggal 9 Desember 2026 tidak otomatis menjadi prediksi untuk tanggal setelahnya.
8. **Artefak repositori belum lengkap.** Pada arsip repositori yang diperiksa, direktori `data/sample/` belum tersedia walaupun disebut dalam README. Berkas `model.joblib` juga tidak ada dalam snapshot, sedangkan data mentah memang dikecualikan Git dan perlu disimpan di Drive kelompok.
9. **Integrasi dashboard belum terkonfirmasi.** Perlu menjalankan `load_to_db.py` pada lingkungan Docker, memeriksa isi tabel `predictions`, lalu memastikan prediksi muncul di dashboard Peran 3.

## 10. Berkas kerja utama Peran 1

- [`Peran1_Data_Model_Kapuas.ipynb`](../data_model/Peran1_Data_Model_Kapuas.ipynb) — notebook pengunduhan, pembersihan, fitur, target, split, pelatihan, evaluasi, dan pembuatan luaran.
- [`config.py`](../data_model/config.py) — seed, horizon, persentil, rasio biaya, koordinat, dan rentang tanggal.
- [`features.py`](../data_model/features.py) — fungsi pembentukan fitur, target, dan pemetaan `alert_level`.
- [`load_to_db.py`](../data_model/load_to_db.py) — validasi dan pemuatan CSV ke database.
- [`outputs/`](../data_model/outputs/) — tabel evaluasi, grafik, dan CSV luaran.
- [`README_data_model.md`](../data_model/README_data_model.md) — catatan teknis dan cara menjalankan ulang notebook.

---

**Catatan penyusunan:** angka dalam dokumen ini diambil dari kode, keluaran sel, dan berkas `outputs/` yang terdapat pada snapshot repositori yang diperiksa. Angka hasil dapat berubah jika data atau notebook diperbarui; setiap pembaruan perlu disertai tanggal unduh dan hasil eksekusi terbaru.

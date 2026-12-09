# data_model: Peran 1 (Data & Model, R2)

Model yang memprediksi apakah debit Sungai Kapuas (titik `kapuas_putussibau`) melewati ambang dalam 3 hari ke depan.
Tugas lengkap: [README utama, Peran 1](../README.md#peran-1-data--model-r2).

Data seluruhnya nyata (GloFAS dan ERA5 via Open-Meteo). Tidak ada data simulasi di folder ini.

## Isi folder

| Berkas | Fungsi |
|---|---|
| `Peran1_Data_Model_Kapuas.ipynb` | Notebook utama (dijalankan di Google Colab): unduh, bersihkan, fitur, split, model, Tabel B1, gambar, luaran |
| `config.py`, `features.py` | Parameter (seed, persentil, biaya) dan fungsi fitur/target/`level()` |
| `load_to_db.py` | Memuat CSV luaran ke tabel `predictions` dan `discharge_daily` |
| `outputs/` | Tabel B1, gambar, CSV untuk database |
| `data/sample/` | CSV kecil contoh (masuk repo) |
| `data/raw/` | Data mentah (diabaikan Git, simpan di Drive kelompok) |

## Cara menjalankan ulang (Colab)

1. Unggah notebook ke Google Colab, lalu Runtime > Run all. Folder kerja otomatis dibuat di Drive: `MyDrive/proyek-kapuas/data_model`.
2. Seed tetap 42 (`config.py`). Angka Tabel B1 harus sama setiap dijalankan ulang.
3. Sel 3 hanya mengunduh bila berkas belum ada di `data/raw/`. Hapus berkasnya bila ingin mengunduh ulang.
4. Tidak ada API key. Open-Meteo tidak memerlukannya.

Paket yang dipakai notebook: pandas, numpy, scikit-learn, requests, matplotlib, joblib. `matplotlib` belum ada di `requirements.txt` repo; tambahkan bila notebook dijalankan di luar Colab.

## Memuat luaran ke database (di laptop yang menjalankan Docker)

```bash
docker compose up -d
docker compose exec -T db-cloud psql -U kapuas -d kapuas < db/seed_points.sql   # bila belum
python data_model/load_to_db.py --dry-run     # cek CSV dan DB, tidak menulis
python data_model/load_to_db.py               # tulis ke db-cloud (port 5433)
```

Aman diulang. `predictions` di-upsert; `discharge_daily` memakai `DO NOTHING` sehingga baris dari worker Open-Meteo tidak tertimpa.

## Keputusan dan keterbatasan (ringkas, rinci di laporan Bab 2-3)

- Ambang debit: persentil ke-90 data latih = **__ m3/s** (isi setelah Sel 7).
- Debit GloFAS kosong sebelum 1997 untuk titik ini, jadi periode analisis 1997-2026.
- GloFAS adalah keluaran model (sekitar 5 km), bukan muka air lokal. Titik dipetakan ke sel grid 0,875 / 112,925 (sekitar 2 km dari titik sungai).
- Ambang debit p90 adalah ambang statistik, bukan ambang siaga resmi.
- Prediksi terkini memakai hujan dari Open-Meteo Forecast, berbeda dari ERA5 pada data latih.

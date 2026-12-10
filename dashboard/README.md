# dashboard: Peran 3 (Dashboard Command Center, R4)

Tugas lengkap: [README utama, Peran 3](../README.md#peran-3-basis-data--dashboard-r4).

Teknologi: web **Leaflet + API kecil** (Python, mengembalikan GeoJSON dari PostGIS lewat `ST_AsGeoJSON`).
Dipilih karena poligon genangan dan batas desa dari DB bisa langsung digambar, dan tata letak serta aksesibilitas bisa dikontrol penuh.
Dashboard **membaca dari DB sendiri**, tidak memanggil Open API langsung dari browser.

Isi yang diharapkan:
- berkas dashboard (HTML/JS + Leaflet) dan API kecil Python
- tangkapan layar untuk Bab 5
- catatan hasil uji 5 detik (2 orang di luar kelompok)

## Menjalankan

```bash
# dari folder kapuas-ews, di terminal WSL, setelah docker compose up -d dan worker ingest dijalankan
venv/bin/python dashboard/server.py        # lalu buka http://localhost:8080 di browser Windows
venv/bin/python -m unittest discover -s dashboard
```

| Berkas | Isi |
|---|---|
| `DESIGN.md` | arah desain (wajib dibaca sebelum mengubah UI) |
| `server.py` | API kecil (`http.server` bawaan, tanpa dependensi baru), hanya `127.0.0.1:8080` |
| `static/index.html`, `style.css`, `app.js` | dashboard |
| `static/vendor/leaflet/` | Leaflet 1.9.4 lokal (BSD-2, lihat `LICENSE`), supaya tidak bergantung CDN saat internet putus |

Endpoint: `/api/overview` (status sumber, node, prediksi terakhir, riwayat prediksi 60 hari + kejadian nyata, debit), `/api/map` (layer GeoJSON), `/api/priority?radius=100..5000` (kueri `ST_DWithin`), `/api/villages?zone=1000..20000` (desa prioritas), `/api/rain` (prakiraan hujan BMKG 24 jam untuk seluruh 282 desa, ±310 kB, dimuat sekali saat halaman dibuka).

Perilaku saat gangguan: bila API atau DB tidak terjangkau, dashboard tetap menampilkan data terakhir dan banner "Tidak terhubung ke basis data sejak ...", lalu pulih sendiri saat DB kembali (pembaruan tiap 60 detik). Untuk uji gangguan cepat: `docker compose stop db-cloud`, ganti pilihan jarak di dashboard, lalu `docker compose start db-cloud`.

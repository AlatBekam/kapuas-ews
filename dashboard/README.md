# dashboard: Peran 3 (Dashboard Command Center, R4)

Tugas lengkap: [README utama, Peran 3](../README.md#peran-3-basis-data--dashboard-r4).

Teknologi: web **Leaflet + API kecil** (Python, mengembalikan GeoJSON dari PostGIS lewat `ST_AsGeoJSON`).
Dipilih karena poligon genangan dan batas desa dari DB bisa langsung digambar, dan tata letak serta aksesibilitas bisa dikontrol penuh.
Dashboard **membaca dari DB sendiri**, tidak memanggil Open API langsung dari browser.

Isi yang diharapkan:
- berkas dashboard (HTML/JS + Leaflet) dan API kecil Python
- tangkapan layar untuk Bab 5
- catatan hasil uji 5 detik (2 orang di luar kelompok)

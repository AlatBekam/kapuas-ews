# docs: Peran 4 (Arsitektur, Resiliensi & Koordinator, R1, R3)

Tugas lengkap: [README utama, Peran 4](../README.md#peran-4-arsitektur-resiliensi--koordinator-r1-r3).

Isi yang diharapkan:
- diagram arsitektur satu halaman (`.drawio` + ekspor PNG/PDF)
- Tabel B1–B6 (B1 dari Peran 1, B5 dari Peran 2)
- catatan uji restore backup
- laporan akhir PDF (≤ 15 halaman di luar lampiran) dan slide showcase
- `arsitektur-sistem.png` (+ sumber `arsitektur-sistem.svg`, bisa diedit sebagai teks): diagram arsitektur sesuai implementasi 9 Des 2026; ditinjau Peran 4 sebelum dipakai di Bab 4
- `draf-peran4-B3-B4-SPOF.md`: **draf siap tinjau** Tabel B2 (buffer), B3 (power budget, arus ESP32 dari datasheet v5.3), B4 (availability), 8 SPOF + mitigasi, RPO/RTO awal, jawaban 8 pertanyaan Lampiran D, dan catatan perbaikan, dihitung dari sistem yang berjalan; asumsi ditandai, ditinjau Peran 4
- `log-backup-restore.md`: log otomatis backup (pg_dump db-cloud + db-fog) dan uji restore dari `db/backup_restore.sh`
- `uji-5-detik.md`: formulir uji 5 detik (6 pertanyaan review UI) untuk 2 responden luar kelompok
- `draf-B6-kontribusi.md`: **draf** Tabel B6 dari riwayat Git (bukti per peran; nama, NIM, % diisi kelompok) + catatan penggunaan alat bantu AI untuk laporan
- `draf-bab5-dashboard.md` + `bab5-dashboard.png`: draf awal Bab 5 dari Peran 3. **Versi final ada di laporan Google Docs** (lebih ringkas, bahasa awam); tangkapan layar diperbarui 10 Des 21.16 WIB. Sisa [ISI]: hasil uji 5 detik
- `log-uji-clone-bersih.md`: uji "kode dapat dijalankan ulang" dari clone GitHub (temuan CRLF + perbaikan, hasil lulus)
- `temuan-peran3.md`: log kelebihan, keterbatasan, dan keputusan desain dari Peran 3 (bahan Bab 2, 4, 5, 7)

## Bahan dari Peran 2 (edge)
- [`temuan-peran2.md`](temuan-peran2.md) — kelebihan/keterbatasan/keputusan desain + bukti B5/B2, bridge, dan uji e2e Wokwi → dashboard 10 Des (bahan Bab 4, 6, Lampiran B5).
- [`../edge/B5-log.md`](../edge/B5-log.md) — log uji gangguan 5 langkah (B5) 7 Des + uji ulang terekam 10 Des (`../edge/rekaman/`).
- [`../edge/B2-buffer-size.md`](../edge/B2-buffer-size.md) — angka ukuran buffer 72 jam untuk Tabel B2.
- [`../edge/bab4-offline-first.md`](../edge/bab4-offline-first.md) — draf uraian alur offline-first untuk Bab 4.
- [`../edge/bab6-edge.md`](../edge/bab6-edge.md) — draf Bab 6 (Edge & Komunikasi).

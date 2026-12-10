# Shot List — Rekaman Uji Gangguan Offline-First (±4 menit)

Tujuan: satu rekaman layar 3–5 menit yang membuktikan **node tetap mencatat saat jaringan putus, tidak ada data hilang/duplikat, dan alarm lokal mandiri**. Cocok untuk lampiran Bab 4/B5.

## Persiapan (sebelum merekam)
1. Container hidup: `docker compose up -d` (db-fog, db-cloud, mosquitto).
2. (Opsional) mulai bersih: `bash edge/drill.sh --reset`.
3. Terminal: font ≥ 16pt, tinggi jendela lega. Siapkan jendela kedua berisi browser `http://localhost:8080` (dashboard Peran 3).
4. Rekaman: Windows **Xbox Game Bar** (`Win+Alt+R`, rekam jendela terminal) atau **OBS**. 1080p, mikrofon aktif.
5. Uji sekali tanpa rekam: `bash edge/drill.sh` (lihat alurnya). Lalu `bash edge/drill.sh --reset`.
6. **Hentikan simulasi Wokwi** selama merekam: ESP Wokwi juga mengirim sebagai `node01`, jadi datanya akan bercampur dengan gladi.

> Jika menjalankan dari worktree tanpa `.env`/`venv`, arahkan ke checkout utama:
> ```bash
> KAPUAS_ENV="/mnt/c/Kuliah/Semester 7/IT in Disaster Management/Tugas Akhir IT/kapuas-ews/.env" \
> KAPUAS_PYTHON="/mnt/c/Kuliah/Semester 7/IT in Disaster Management/Tugas Akhir IT/kapuas-ews/venv/bin/python" \
> bash edge/drill.sh
> ```

## Alur rekaman (rekam sambil menjalankan `bash edge/drill.sh`)
Ikuti baris `STEP…` yang muncul di terminal; narasikan mengikuti tabel ini.

| Waktu | Terminal menampilkan | Narasi / yang ditunjuk |
|---|---|---|
| 0:00–0:30 | (intro) | "Ini node sensor muka air SIMULASI. Alur: node → buffer SQLite → MQTT QoS 1 → db-fog → db-cloud. Fokus: tetap jalan saat jaringan putus." |
| 0:30–1:20 | `subscriber siap`, `STEP1 baseline`, `STEP1 hasil: pending=0 fog=… cloud=…` | "Subscriber dan sinkron aktif. Node mencatat tiap 2 detik (dipercepat untuk demo). Semua pesan langsung masuk fog lalu cloud; buffer kosong." |
| 1:20–2:10 | `STEP2 putus broker`, lalu `STEP2 offline: pending=… fog=… cloud=…`, `STEP2 alarm lokal tercetak: N` | **Tunjuk `pending` naik dan `fog/cloud` membeku.** "Broker saya matikan. Node tetap membaca, menulis ke buffer, dan mencetak **alarm lokal** — tidak bergantung cloud." |
| 2:10–2:45 | `STEP3 matikan node paksa`, `STEP3 sesudah node mati`, `STEP3 sesudah node nyala lagi` | "Node saya matikan paksa lalu nyalakan lagi. `pending` tidak hilang dan `seq` lanjut — buffer benar-benar persisten di disk." |
| 2:45–3:30 | `STEP4 nyalakan broker`, `STEP4 setelah drain: pending=0 fog=… cloud=…` | "Broker hidup lagi. Node mengirim ulang seluruh backlog berurutan — alarm dulu — sampai buffer 0. `fog` dan `cloud` sama." |
| 3:30–4:10 | `STEP5 verifikasi … HASIL: OK`, baris `(seq, type, alert_level, gap_s)` + `baris gap>3s` | "Verifikasi: jumlah fog = cloud, nol `msg_id` ganda. Baris dengan `gap` puluhan detik membuktikan data benar-benar tertahan di buffer saat putus, bukan dikarang." |
| 4:10–4:30 | Browser dashboard | "Dashboard membaca `readings` yang baru masuk: muka air terakhir dan level alert node01 tampil." |

## Kalimat penutup (opsional)
"Kesimpulan: saat jaringan putus tidak ada data hilang karena dihapus hanya setelah ACK; saat pulih, sinkron idempoten mencegah duplikat."

## Setelah rekaman
- Simpan tautan rekaman di `edge/B5-log.md` bagian **Hasil**.
- Data `readings` tetap ada untuk demo dashboard (tidak perlu di-reset).
- Jika perlu bersih lagi: `bash edge/drill.sh --reset`.

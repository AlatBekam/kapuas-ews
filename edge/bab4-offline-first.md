# Draf Bab 4 — Alur Offline-First (R3)

Bahan untuk laporan akhir. Bukti: `edge/B5-log.md`, reproduksi `edge/drill.sh`; ukuran buffer: `edge/B2-buffer-size.md`.

## 4.x Alur Offline-First Node Sensor

### Alur normal
Node sensor membaca muka air tiap menit dan mengevaluasi ambang lokal (Waspada ≥ 400, Siaga ≥ 450, Awas ≥ 500 cm — **asumsi prototipe/SIMULASI**, bukan SOP BPBD). Setiap pembacaan ditulis ke **buffer SQLite persisten** di node. Publisher MQTT mengirim dengan **QoS 1** hanya saat terhubung, satu pesan in-flight, dengan urutan prioritas **alarm → data terbaru → riwayat**. Baris buffer dihapus **hanya setelah PUBACK** (`on_publish`), sehingga "terkirim" berarti broker sudah menerima pesan.

### Saat jaringan putus
Node tetap membaca, mengevaluasi ambang, mencetak **alarm lokal**, dan menambah isi buffer — tidak bergantung pada broker maupun cloud (memenuhi R3). Karena penghapusan menunggu ACK, tidak ada pesan yang hilang. Bila buffer penuh, telemetri terlama dibuang lebih dulu, tetapi **alarm yang belum terkirim tidak pernah dibuang**. Buffer bertahan di disk (SQLite + WAL), sehingga mematikan proses node pun tidak menghapus antrean.

### Saat pulih
Publisher menyambung ulang dengan **backoff eksponensial** (1–30 s) dan mengirim ulang backlog. Subscriber menulis ke `db-fog` secara idempoten (`INSERT ... ON CONFLICT (msg_id) DO NOTHING`); skrip sinkron menyalin ke `db-cloud` juga idempoten, dengan mempertahankan `received_utc`. Subscriber memakai **sesi persisten** (`clean_session=false`) sehingga broker mengantre QoS 1 selama subscriber sempat terputus, menutup celah pesan hilang saat broker baru hidup.

### Bukti
Pada gladi uji gangguan (`edge/B5-log.md`, reproduksi `edge/drill.sh`): saat broker dimatikan, buffer naik 6 → 8 dan 8 baris alarm lokal tercetak; setelah broker hidup, buffer 0, `db-fog = db-cloud = 23` baris, **0 `msg_id` ganda**, dan **±13–14 baris** memiliki selisih `received_utc − ts_utc` > 3 s (sampai ±33 s) — bukti pesan benar-benar tertahan di edge lalu terkirim ulang tanpa duplikat. Ukuran buffer 72 jam terukur **≈1,14 MiB** (4.320 pesan, ±276 B/pesan termasuk overhead SQLite).

### Keterbatasan jujur
Nilai muka air adalah SIMULASI dan ambang level adalah asumsi prototipe. PUBACK menjamin **broker** menerima pesan, bukan bahwa DB sudah menulis; karena itu sinkron dibuat idempoten agar pengiriman ulang aman. Skenario uji memakai satu node dan satu subscriber; skala banyak node belum diuji.

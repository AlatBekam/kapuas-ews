# edge: Peran 2 (Edge & Komunikasi, R3 offline-first, R5)

Tugas lengkap: [README utama, Peran 2](../README.md#peran-2-edge--komunikasi-r3-alur-offline-first-r5).

## Alur offline-first
Node membaca muka air (SIMULASI) → evaluasi ambang lokal (alarm lokal tetap jalan walau broker/cloud mati)
→ tulis ke **buffer SQLite persisten** → kirim MQTT **QoS 1** saat terhubung, urutan **alarm → terbaru → riwayat**.
Baris buffer dihapus **hanya setelah PUBACK** (`on_publish`); buffer penuh membuang telemetri terlama, alarm tidak pernah dibuang.
Subscriber menulis ke `db-fog` idempoten (`ON CONFLICT (msg_id) DO NOTHING`), lalu `sync.py` menyalin ke `db-cloud`.

## Menjalankan (venv aktif, dari folder `kapuas-ews`)
```bash
python edge/subscriber.py                      # db-fog <- MQTT (kapuas/+/telemetry, kapuas/+/alarm)
python edge/node.py                            # 1 pembacaan/menit
python edge/sync.py --loop                     # db-fog -> db-cloud tiap 10 dtk
python edge/verify.py --db edge/node_buffer.sqlite
```
Demo cepat: `python edge/node.py --interval 1 --surge-after 5 --rise 20`
Offline penuh: `python edge/node.py --no-broker` (buffer tetap tumbuh + alarm lokal tercetak).
Putus/nyalakan broker: `bash edge/cut.sh stop|start|restart|status`.
Gladi 5 langkah otomatis (untuk rekaman/B5): `bash edge/drill.sh` (gladi singkat, putus 12 detik; reset: `--reset`). Uji B5 resmi (putus 5 menit, syarat brief 5–10 menit): `OUTAGE_S=300 DRAIN_S=60 bash edge/drill.sh`. Rekaman terminal uji ulang 10 Des: `edge/rekaman/` (putar dengan `scriptreplay`).

**Penting setelah gladi:** `drill.sh` mematikan `subscriber.py` dan `sync.py` saat selesai. Sebelum demo Wokwi, nyalakan lagi keduanya dan kosongkan `readings` (`bash edge/drill.sh --reset`), karena `msg_id` ESP mulai lagi dari `node01-000001` dan pesan bernomor sama dibuang diam-diam (T2-13).
Uji unit (tanpa broker/DB): `cd edge && python -m unittest -v`.

Tanpa `.env` lokal (mis. di worktree): set `KAPUAS_ENV=/path/ke/.env` dan `KAPUAS_PYTHON=/path/ke/venv/bin/python`.

## Berkas
- `node.py` — node simulasi + buffer SQLite + alarm lokal + publisher QoS 1/backoff
- `subscriber.py` — MQTT → `db-fog` (idempoten, validasi payload)
- `sync.py` — `db-fog` → `db-cloud` (idempoten, `received_utc` dipertahankan)
- `verify.py` — jumlah baris node vs fog vs cloud, cek `msg_id` ganda
- `db.py` — koneksi DB edge (fog/cloud)
- `cut.sh` — "tombol putus" broker
- `drill.sh` — gladi uji gangguan 5 langkah otomatis (reproducible, `--reset`, lama putus lewat `OUTAGE_S`/`DRAIN_S`)
- `rekaman/` — rekaman terminal uji B5 (`.log` + `.timing`)
- `test_node.py` — 6 unit test (tanpa broker/DB)
- `B5-log.md` — log uji gangguan 5 langkah (diserahkan juga ke `docs/`)
- `B2-buffer-size.md` — ukuran buffer 72 jam (bahan Tabel B2 Peran 4)
- `bab4-offline-first.md` — draf uraian alur offline-first untuk Bab 4
- `bab6-edge.md` — draf Bab 6 (Edge & Komunikasi) dari bahan temuan
- `mosquitto/mosquitto.conf` — konfigurasi broker + **bridge inbound** ke `broker.hivemq.com`
- `wokwi/` — node fisik ESP32 (Wokwi) + diagram + README; kirim sebagai `node01` (jangan bersamaan dengan `node.py`), pemecahan masalah di `wokwi/README.md`
- `relay.py` — alternatif bridge publik→lokal sebagai proses (`--selftest`)

Log temuan lengkap: [`docs/temuan-peran2.md`](../docs/temuan-peran2.md).

Ambang lokal (SIMULASI): Waspada ≥ 400 cm, Siaga ≥ 450 cm, Awas ≥ 500 cm. Buffer default 5000 pesan (~72 jam).

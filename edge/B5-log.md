# B5 — Log Uji Gangguan Offline-First (Peran 2)

Isi satu baris per langkah saat gladi. Ganti tanggal/pelaku. Tempel tangkapan layar atau tautan rekaman 3–5 menit di akhir.

Ambang lokal (SIMULASI): Waspada ≥ 400 cm, Siaga ≥ 450 cm, Awas ≥ 500 cm.

| # | Langkah | Perintah | Yang harus terlihat | Buffer pending | fog | cloud | Catatan |
|---|---|---|---|---|---|---|---|
| 1 | Baseline online | `python edge/node.py` + `python edge/subscriber.py` + `python edge/sync.py` | pesan masuk fog lalu cloud, buffer pending ~0 |  |  |  |  |
| 2 | Putus broker | `bash edge/cut.sh stop` | node tetap mencatat, buffer pending naik, **alarm lokal tetap tercetak** |  |  |  |  |
| 3 | Restart node (opsional, nilai lebih) | Ctrl+C lalu `python edge/node.py` | buffer pending **tidak hilang** (persisten) |  |  |  |  |
| 4 | Nyalakan broker | `bash edge/cut.sh start` | backlog terkirim berurutan (alarm dulu), buffer pending → 0 |  |  |  |  |
| 5 | Verifikasi | `python edge/verify.py --db edge/node_buffer.sqlite` | `HASIL: OK`, fog == cloud, 0 `msg_id` ganda, `received_utc - ts_utc` besar membuktikan data dari buffer |  |  |  |  |

## Hasil
- Tanggal/pelaku:
- Rekaman layar (tautan):
- Temuan/anomali:

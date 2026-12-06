# B2 — Ukuran Buffer Node 72 Jam (bahan Tabel B2)

Sumber: Peran 2. Dipakai Peran 4 untuk Tabel B2 (ukuran buffer). Angka dari buffer SQLite asli, bukan perkiraan.

## Asumsi
- Laju: 1 pesan/menit → **4.320 pesan / 72 jam** (worst case, semua tersimpan).
- Ukuran payload JSON (Kontrak Bersama): telemetri **198 B**, alarm **200 B**.

## Hasil
| Ukuran | Nilai |
|---|---|
| payload telemetri | 198 B |
| payload alarm | 200 B |
| payload saja, 4.320 pesan | 844 KiB |
| **file SQLite 72 jam (terukur, semua tersimpan)** | **1.164 KiB ≈ 1,14 MiB** |
| rata-rata per pesan (termasuk overhead SQLite) | ±276 B |

Kesimpulan: buffer 72 jam hanya **≈1,14 MiB** — muat di kartu SD/memori node mana pun. Dalam operasi normal buffer terus terkuras (bukan menahan 72 jam penuh), jadi ukuran nyata lebih kecil.

## Metode (reproducible)
```python
import os, node
N = 4320
buf = node.Buffer('/tmp/b2.sqlite', max_buffer=N)   # tanpa trim = kasus terburuk
for i in range(N):
    buf.enqueue(node.make_message('node01', i + 1, 412.5, 87.2, i % 4))
buf._conn.execute('PRAGMA wal_checkpoint(TRUNCATE)')
print(os.path.getsize('/tmp/b2.sqlite'))            # 1.191.936 byte
buf.close()
```
Hasil: `1.191.936 byte = 1.164,0 KiB`, `pending = 4320`.

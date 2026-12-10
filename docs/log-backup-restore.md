# Log backup 3-2-1 dan uji restore

Dibuat otomatis oleh `db/backup_restore.sh`. Bukti untuk Lampiran D no. 6 dan 8 serta RTO arsip.

## Uji 20261210-145225 (10 Dec 2026 14:52 WIB)

### db-cloud: **LULUS**

- Berkas: `backups/20261210-145225/db-cloud.dump` (1.6M), SHA-256 `8b4dc72a600eddd39ddcb744c6b6fd97c29000bc5634fb7a235bb8c06104973c`
- Waktu: pg_dump 1.0 s; pg_restore ke DB sementara 1.3 s (exit 0)

| Tabel | Baris asli | Baris setelah restore | Cocok |
|---|---|---|---|
| readings | 29 | 29 | ya |
| nodes | 1 | 1 | ya |
| river_points | 1 | 1 | ya |
| discharge_daily | 10942 | 10942 | ya |
| weather_forecast | 10790 | 10790 | ya |
| predictions | 31 | 31 | ya |
| villages | 282 | 282 | ya |
| flood_zones | 1 | 1 | ya |
| facilities | 86 | 86 | ya |
| source_status | 2 | 2 | ya |

### db-fog: **LULUS**

- Berkas: `backups/20261210-145225/db-fog.dump` (32K), SHA-256 `ca7fe23854a8d636fb99b11cfee9897c7e091eb97f5629b4bbe5de6019dc3eb1`
- Waktu: pg_dump 0.8 s; pg_restore ke DB sementara 1.5 s (exit 0)

| Tabel | Baris asli | Baris setelah restore | Cocok |
|---|---|---|---|
| readings | 29 | 29 | ya |
| nodes | 1 | 1 | ya |
| river_points | 1 | 1 | ya |
| discharge_daily | 0 | 0 | ya |
| weather_forecast | 0 | 0 | ya |
| predictions | 0 | 0 | ya |
| villages | 0 | 0 | ya |
| flood_zones | 0 | 0 | ya |
| facilities | 0 | 0 | ya |
| source_status | 0 | 0 | ya |

Status salinan 3-2-1:

- [x] Salinan 1: laptop demo, `backups/20261210-145225/` (otomatis)
- [ ] Salinan 2: media lain yang disimpan **offline** (flashdisk/HDD eksternal), salin folder di atas lalu cabut
- [ ] Salinan 3: **offsite/cloud** (Drive kelompok), unggah folder di atas

#!/usr/bin/env bash
# Backup 3-2-1 (salinan 1) + satu kali UJI RESTORE yang tercatat, untuk db-cloud dan db-fog.
# Pakai (terminal WSL, dari mana saja):  bash db/backup_restore.sh
# - pg_dump format custom ke backups/<waktu>/ (folder diabaikan Git) + SHA-256.
# - Uji restore ke DB sementara "kapuas_restore_test" di container yang sama, ukur waktu,
#   bandingkan jumlah baris per tabel dengan aslinya, lalu hapus DB sementara. Data asli TIDAK disentuh.
# - Hasil ditambahkan ke docs/log-backup-restore.md. Exit 1 bila ada tabel yang jumlahnya berbeda.
# Salinan 2 (media lain, offline) dan 3 (offsite/cloud) dilakukan manual: lihat petunjuk di akhir.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENVFILE="$ROOT/.env"
[ -f "$ENVFILE" ] || ENVFILE="${KAPUAS_ENV:-}"
if [ -z "$ENVFILE" ] || [ ! -f "$ENVFILE" ]; then
    echo "butuh .env: taruh di $ROOT/.env atau set KAPUAS_ENV=/path/ke/.env"; exit 1
fi
set -a; . "$ENVFILE"; set +a
U="${POSTGRES_USER:-kapuas}"; DB="${POSTGRES_DB:-kapuas}"; TEST_DB="kapuas_restore_test"
COMPOSE() { docker compose -f "$ROOT/docker-compose.yml" --project-directory "$ROOT" "$@"; }
TABLES=(readings nodes river_points discharge_daily weather_forecast predictions villages flood_zones facilities source_status)

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="$ROOT/backups/$STAMP"
LOG="$ROOT/docs/log-backup-restore.md"
mkdir -p "$OUT"
FAIL=0

counts() {   # counts <service> <database>: "tabel=jumlah" per baris
    for t in "${TABLES[@]}"; do
        printf '%s=%s\n' "$t" "$(COMPOSE exec -T "$1" psql -U "$U" -d "$2" -tAc "SELECT count(*) FROM $t" 2>/dev/null || echo ERR)"
    done
}

[ -f "$LOG" ] || printf '# Log backup 3-2-1 dan uji restore\n\nDibuat otomatis oleh `db/backup_restore.sh`. Bukti untuk Lampiran D no. 6 dan 8 serta RTO arsip.\n' > "$LOG"
{
    printf '\n## Uji %s (%s WIB)\n\n' "$STAMP" "$(TZ=Asia/Jakarta date '+%d %b %Y %H:%M')"
} >> "$LOG"

for svc in db-cloud db-fog; do
    file="$OUT/$svc.dump"
    echo "== $svc: backup"
    t0=$(date +%s.%N)
    if ! COMPOSE exec -T "$svc" pg_dump -U "$U" -d "$DB" -Fc > "$file"; then
        echo "  GAGAL pg_dump $svc"; FAIL=1; continue
    fi
    t_dump=$(echo "$(date +%s.%N) - $t0" | bc)
    size=$(du -h "$file" | cut -f1); sha=$(sha256sum "$file" | cut -d' ' -f1)
    counts "$svc" "$DB" > "$OUT/$svc.counts-asli.txt"

    echo "== $svc: uji restore ke $TEST_DB"
    COMPOSE exec -T "$svc" psql -U "$U" -d postgres -qc "DROP DATABASE IF EXISTS $TEST_DB" >/dev/null
    COMPOSE exec -T "$svc" psql -U "$U" -d postgres -qc "CREATE DATABASE $TEST_DB" >/dev/null
    t0=$(date +%s.%N)
    COMPOSE exec -T "$svc" pg_restore -U "$U" -d "$TEST_DB" --no-owner < "$file" 2> "$OUT/$svc.restore-stderr.txt"
    rc=$?
    t_restore=$(echo "$(date +%s.%N) - $t0" | bc)
    counts "$svc" "$TEST_DB" > "$OUT/$svc.counts-restore.txt"
    COMPOSE exec -T "$svc" psql -U "$U" -d postgres -qc "DROP DATABASE IF EXISTS $TEST_DB" >/dev/null

    if diff -q "$OUT/$svc.counts-asli.txt" "$OUT/$svc.counts-restore.txt" >/dev/null; then hasil="LULUS"; else hasil="GAGAL"; FAIL=1; fi
    [ "$rc" -eq 0 ] || echo "  catatan: pg_restore exit $rc (lihat $OUT/$svc.restore-stderr.txt)"
    echo "  $hasil: dump ${t_dump}s, restore ${t_restore}s, $size"

    {
        printf '### %s: **%s**\n\n' "$svc" "$hasil"
        printf -- '- Berkas: `backups/%s/%s.dump` (%s), SHA-256 `%s`\n' "$STAMP" "$svc" "$size" "$sha"
        printf -- '- Waktu: pg_dump %.1f s; pg_restore ke DB sementara %.1f s (exit %s)\n\n' "$t_dump" "$t_restore" "$rc"
        printf '| Tabel | Baris asli | Baris setelah restore | Cocok |\n|---|---|---|---|\n'
        paste -d= "$OUT/$svc.counts-asli.txt" "$OUT/$svc.counts-restore.txt" | while IFS='=' read -r t a _ r; do
            printf '| %s | %s | %s | %s |\n' "$t" "$a" "$r" "$([ "$a" = "$r" ] && echo ya || echo TIDAK)"
        done
        printf '\n'
    } >> "$LOG"
done

{
    printf 'Status salinan 3-2-1:\n\n'
    printf -- '- [x] Salinan 1: laptop demo, `backups/%s/` (otomatis)\n' "$STAMP"
    printf -- '- [ ] Salinan 2: media lain yang disimpan **offline** (flashdisk/HDD eksternal), salin folder di atas lalu cabut\n'
    printf -- '- [ ] Salinan 3: **offsite/cloud** (Drive kelompok), unggah folder di atas\n'
} >> "$LOG"

echo
echo "Log: docs/log-backup-restore.md"
echo "Salinan 2 (offline): salin $OUT ke flashdisk/HDD eksternal lalu cabut."
echo "Salinan 3 (offsite): unggah $OUT ke Drive kelompok. Lalu centang keduanya di log."
exit $FAIL

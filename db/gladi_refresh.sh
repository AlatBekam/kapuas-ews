#!/usr/bin/env bash
# Gladi: segarkan semua data sebelum demo (Peran 1, 2, 3) lalu laporkan kesiapan dashboard.
# Pakai (dari mana saja, di terminal WSL):  bash db/gladi_refresh.sh
# Aman diulang: semua penulisan idempoten. Satu langkah gagal tidak menghentikan langkah lain;
# ringkasan di akhir menunjukkan yang gagal (exit 1 bila ada).
# Proses edge Peran 2 (subscriber/sync) hanya DICEK, tidak dinyalakan: subscriber memakai
# client_id tetap "fog-subscriber", jadi menyalakan salinan kedua akan saling memutus di broker.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
# .env: pakai $ROOT/.env, atau KAPUAS_ENV menunjuk ke .env checkout lain (sama seperti edge/drill.sh).
ENVFILE="$ROOT/.env"
[ -f "$ENVFILE" ] || ENVFILE="${KAPUAS_ENV:-}"
if [ -z "$ENVFILE" ] || [ ! -f "$ENVFILE" ]; then
    echo "butuh .env: taruh di $ROOT/.env atau set KAPUAS_ENV=/path/ke/.env"; exit 1
fi
set -a; . "$ENVFILE"; set +a
PY="${KAPUAS_PYTHON:-$ROOT/venv/bin/python}"; [ -x "$PY" ] || PY="python3"
export PYTHONUNBUFFERED=1
COMPOSE() { docker compose -f "$ROOT/docker-compose.yml" --project-directory "$ROOT" "$@"; }
PSQL() { COMPOSE exec -T "$1" psql -U "${POSTGRES_USER:-kapuas}" -d "${POSTGRES_DB:-kapuas}" -v ON_ERROR_STOP=1 "${@:2}"; }
DASH_PORT="${DASHBOARD_PORT:-8080}"

FAILED=()
WARN=()
step() { printf '\n[%s] %s\n' "$(date +%H:%M:%S)" "$1"; }
run()  { local label="$1"; shift; if "$@"; then echo "  OK: $label"; else echo "  GAGAL: $label"; FAILED+=("$label"); fi; }
count() { PSQL db-cloud -tAc "SELECT count(*) FROM $1" 2>/dev/null || echo 0; }

# ---------------------------------------------------------------- 1. layanan
step "1/6 Layanan Docker (db-fog, db-cloud, mosquitto)"
# --no-recreate: hanya nyalakan yang mati; tanpa ini compose me-restart container bila konfigurasinya berubah (terjadi 10 Des).
run "docker compose up" COMPOSE up -d --no-recreate db-fog db-cloud mosquitto
for db in db-fog db-cloud; do
    for _ in $(seq 1 30); do COMPOSE exec -T "$db" pg_isready -q -U "${POSTGRES_USER:-kapuas}" && break; sleep 1; done
    run "$db siap" COMPOSE exec -T "$db" pg_isready -q -U "${POSTGRES_USER:-kapuas}"
done

# ---------------------------------------------------------------- 2. data referensi
step "2/6 Data referensi (titik sungai, node; data spasial hanya bila kosong)"
for db in db-fog db-cloud; do run "seed_points.sql -> $db" PSQL "$db" -q -f - < db/seed_points.sql; done
# Data spasial jarang berubah dan sumbernya lambat/rapuh (BIG ~3 menit, Overpass sempat 502): impor hanya bila tabel kosong.
[ "$(count villages)" -gt 0 ]    || run "batas desa BIG"        "$PY" db/ingest/big_villages.py
[ "$(count facilities)" -gt 0 ]  || run "fasilitas OSM"         "$PY" db/ingest/osm_facilities.py
[ "$(count flood_zones)" -gt 0 ] || run "zona genangan SIMULASI" "$PY" db/ingest/osm_flood_zone_sim.py
echo "  desa $(count villages), fasilitas $(count facilities), zona genangan $(count flood_zones)"

# ---------------------------------------------------------------- 3. Open API (Peran 3)
step "3/6 Open API terbaru: debit GloFAS (Open-Meteo) dan prakiraan BMKG (~5 menit)"
run "Open-Meteo Flood" "$PY" db/ingest/open_meteo_flood.py
run "BMKG per desa" bash -o pipefail -c "'$PY' db/ingest/bmkg_forecast.py | tail -n 2"   # 282 baris log diringkas

# ---------------------------------------------------------------- 4. prediksi (Peran 1)
step "4/6 Prediksi model Peran 1 (CSV terbaru di data_model/outputs)"
run "load_to_db.py" "$PY" data_model/load_to_db.py

# ---------------------------------------------------------------- 5. edge (Peran 2)
step "5/6 Edge Peran 2 (dicek, tidak dinyalakan)"
for proc in subscriber sync; do
    if pgrep -f "edge/$proc.py" >/dev/null; then
        echo "  OK: edge/$proc.py berjalan (pid $(pgrep -f "edge/$proc.py" | tr '\n' ' '))"
    else
        echo "  PERHATIAN: edge/$proc.py tidak berjalan"
        WARN+=("edge/$proc.py tidak berjalan: data node tidak akan sampai ke dashboard")
    fi
done

# ---------------------------------------------------------------- 6. laporan
step "6/6 Laporan kesegaran data di db-cloud"
PSQL db-cloud -P footer=off <<'SQL'
SELECT 'Debit GloFAS' AS sumber,
       to_char(last_success_utc AT TIME ZONE 'Asia/Jakarta', 'DD Mon HH24:MI') || ' WIB' AS terakhir,
       CASE WHEN last_error IS NOT NULL THEN 'ERROR' WHEN now() - last_success_utc > interval '26 hours' THEN 'BASI' ELSE 'segar' END AS status
FROM source_status WHERE source = 'open_meteo_flood'
UNION ALL
SELECT 'Prakiraan BMKG', to_char(last_success_utc AT TIME ZONE 'Asia/Jakarta', 'DD Mon HH24:MI') || ' WIB',
       CASE WHEN last_error IS NOT NULL THEN 'ERROR' WHEN now() - last_success_utc > interval '13 hours' THEN 'BASI' ELSE 'segar' END
FROM source_status WHERE source = 'bmkg_forecast'
UNION ALL
SELECT 'Prediksi model (Peran 1)', coalesce(to_char(max(issued_day), 'DD Mon YYYY'), '-'),
       CASE WHEN max(issued_day) IS NULL THEN 'KOSONG' WHEN max(issued_day) < (now() AT TIME ZONE 'Asia/Jakarta')::date - 1 THEN 'LAMA' ELSE 'segar' END
FROM predictions
UNION ALL
SELECT 'Node ' || n.node_id || ' (Peran 2)',
       coalesce(to_char(max(r.ts_utc) AT TIME ZONE 'Asia/Jakarta', 'DD Mon HH24:MI') || ' WIB', '-'),
       CASE WHEN max(r.ts_utc) IS NULL THEN 'KOSONG' WHEN now() - max(r.ts_utc) > interval '5 minutes' THEN 'BASI' ELSE 'segar' END
FROM nodes n LEFT JOIN readings r USING (node_id) GROUP BY n.node_id;
SQL
STALE_PRED=$(PSQL db-cloud -tAc "SELECT coalesce(max(issued_day) < (now() AT TIME ZONE 'Asia/Jakarta')::date - 1, true) FROM predictions")
[ "$STALE_PRED" = "t" ] && WARN+=("prediksi Peran 1 lebih dari 1 hari: jalankan ulang notebook Colab, salin CSV ke data_model/outputs, lalu skrip ini lagi")

# Dashboard: berjalan? dari checkout ini? (pernah terjadi server jalan dari worktree lain sehingga perubahan tidak tampil)
DASH_PID=$(ss -ltnpH "sport = :$DASH_PORT" 2>/dev/null | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
if [ -z "$DASH_PID" ]; then
    WARN+=("dashboard belum berjalan: venv/bin/python dashboard/server.py (port $DASH_PORT)")
else
    DASH_CWD=$(readlink "/proc/$DASH_PID/cwd" 2>/dev/null || echo "?")
    case "$DASH_CWD" in
        "$ROOT"|"$ROOT/dashboard")
            echo "  OK: dashboard port $DASH_PORT berjalan dari checkout ini (pid $DASH_PID)"
            # File statis dibaca ulang tiap permintaan, tetapi server.py hanya dimuat saat proses mulai.
            [ "$(stat -c %Y dashboard/server.py)" -gt "$(date -d "$(ps -o lstart= -p "$DASH_PID")" +%s)" ] &&
                WARN+=("dashboard/server.py lebih baru dari proses server (pid $DASH_PID): hentikan lalu jalankan ulang server") ;;
        *) WARN+=("dashboard port $DASH_PORT berjalan dari folder lain ($DASH_CWD): perubahan di checkout ini tidak tampil") ;;
    esac
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$DASH_PORT/api/overview" || echo 000)
    [ "$code" = "200" ] && echo "  OK: /api/overview HTTP 200" || FAILED+=("dashboard /api/overview HTTP $code")
fi

# ---------------------------------------------------------------- ringkasan
echo
echo "================ RINGKASAN GLADI ================"
[ ${#WARN[@]} -eq 0 ]   || printf '  PERHATIAN: %s\n' "${WARN[@]}"
[ ${#FAILED[@]} -eq 0 ] || printf '  GAGAL: %s\n' "${FAILED[@]}"
if [ ${#FAILED[@]} -eq 0 ]; then
    echo "  Semua langkah berhasil. Muat ulang dashboard (Ctrl+F5) sebelum demo."
else
    exit 1
fi

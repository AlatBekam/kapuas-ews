#!/usr/bin/env bash
# Gladi uji gangguan offline-first (B5) sekali jalan, untuk rekaman layar & bukti.
# Pakai:  bash edge/drill.sh            # jalankan 5 langkah (gladi singkat: putus 12 s)
#         OUTAGE_S=300 DRAIN_S=60 bash edge/drill.sh   # uji B5 resmi: putus 5 menit (syarat brief 5-10 menit)
#         bash edge/drill.sh --reset    # kosongkan readings (fog+cloud) & buffer node, lalu keluar
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
# .env: pakai $ROOT/.env, atau KAPUAS_ENV menunjuk ke .env checkout lain (mis. saat jalan di worktree).
ENVFILE="$ROOT/.env"
[ -f "$ENVFILE" ] || ENVFILE="${KAPUAS_ENV:-}"
if [ -z "$ENVFILE" ] || [ ! -f "$ENVFILE" ]; then
    echo "butuh .env: taruh di $ROOT/.env atau set KAPUAS_ENV=/path/ke/.env"; exit 1
fi
export KAPUAS_ENV="$ENVFILE"
set -a; . "$ENVFILE"; set +a
PY="${KAPUAS_PYTHON:-$ROOT/venv/bin/python}"; [ -x "$PY" ] || PY="python3"
export PYTHONUNBUFFERED=1
COMPOSE() { docker compose -f "$ROOT/docker-compose.yml" --project-directory "$ROOT" "$@"; }

status() {
    "$PY" - <<'PY'
import os, sqlite3, sys
root = os.getcwd(); sys.path.insert(0, os.path.join(root, "edge"))
import db
p = os.path.join(root, "edge", "node_buffer.sqlite")
pending = -1
if os.path.exists(p):
    c = sqlite3.connect(p); pending = c.execute("select count(*) from outbox").fetchone()[0]; c.close()
fog = db.connect().execute("select count(*) from readings").fetchone()[0]
cloud = db.connect(cloud=True).execute("select count(*) from readings").fetchone()[0]
print(f"pending={pending} fog={fog} cloud={cloud}")
PY
}
step() { printf '[%s] %s\n' "$(date -u +%H:%M:%SZ)" "$1"; }

reset() {
    "$PY" - <<'PY'
import sys; sys.path.insert(0, "edge"); import db
fog, cloud = db.connect(), db.connect(cloud=True)
for c in (fog, cloud):
    with c.transaction():
        c.execute("DELETE FROM readings")
print("readings fog/cloud:", fog.execute("select count(*) from readings").fetchone()[0],
      cloud.execute("select count(*) from readings").fetchone()[0])
PY
    rm -f edge/node_buffer.sqlite edge/node_buffer.sqlite-wal edge/node_buffer.sqlite-shm
    echo "reset: readings & buffer dikosongkan"
}

[ "${1:-}" = "--reset" ] && { reset; exit 0; }

OUTAGE_S="${OUTAGE_S:-12}"   # lama broker diputus (detik)
DRAIN_S="${DRAIN_S:-16}"     # waktu tunggu pengurasan buffer setelah broker hidup (detik)
for v in OUTAGE_S DRAIN_S; do
    [[ "${!v}" =~ ^[0-9]+$ ]] || { echo "$v harus bilangan bulat detik, bukan '${!v}'"; exit 1; }
done

NODE=(--interval 2 --start-cm 380 --surge-after 4 --rise 25 --db edge/node_buffer.sqlite)
cleanup() { for p in "${NODE_PID:-}" "${SUB_PID:-}" "${SNC_PID:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT

COMPOSE start mosquitto >/dev/null 2>&1 || true
sleep 2

# Subscriber + sinkron HARUS aktif & tersubscribe sebelum node mulai (cegah pesan pertama hilang)
"$PY" edge/subscriber.py > /tmp/drill_sub.log 2>&1 & SUB_PID=$!
"$PY" edge/sync.py --loop --interval 3 > /tmp/drill_sync.log 2>&1 & SNC_PID=$!
for _ in $(seq 1 20); do grep -q 'langganan dipulihkan' /tmp/drill_sub.log 2>/dev/null && break; sleep 0.5; done
step "subscriber siap ($(grep -c 'langganan dipulihkan' /tmp/drill_sub.log) langganan aktif)"

"$PY" edge/node.py "${NODE[@]}" > /tmp/drill_node.log 2>&1 & NODE_PID=$!
sleep 1

step "STEP1 baseline online"; sleep 9; step "STEP1 hasil: $(status)"
step "STEP2 putus broker ${OUTAGE_S} detik"; bash edge/cut.sh stop >/dev/null 2>&1; sleep "$OUTAGE_S"; step "STEP2 offline: $(status)"
step "STEP2 alarm lokal tercetak (bukti mandiri): $(grep -c 'ALARM lokal' /tmp/drill_node.log)"
step "STEP3 matikan node paksa (uji persistensi)"; kill "$NODE_PID"; wait "$NODE_PID" 2>/dev/null || true
step "STEP3 sesudah node mati: $(status)"
"$PY" edge/node.py "${NODE[@]}" > /tmp/drill_node2.log 2>&1 & NODE_PID=$!
sleep 4; step "STEP3 sesudah node nyala lagi: $(status)"
step "STEP4 nyalakan broker"; bash edge/cut.sh start >/dev/null 2>&1; sleep "$DRAIN_S"; step "STEP4 setelah drain: $(status)"
kill "$NODE_PID" 2>/dev/null || true; wait "$NODE_PID" 2>/dev/null || true
step "STEP4 sinkron akhir"; "$PY" edge/sync.py
step "STEP4 akhir: $(status)"
step "STEP5 verifikasi"; "$PY" edge/verify.py --db edge/node_buffer.sqlite
step "STEP5 bukti dari buffer (received_utc - ts_utc, detik):"
"$PY" - <<'PY'
import sys; sys.path.insert(0, "edge"); import db
rows = db.connect().execute(
    "SELECT seq, type, alert_level,"
    " extract(epoch from received_utc - ts_utc)::int AS gap_s FROM readings ORDER BY seq").fetchall()
for r in rows: print("  ", r)
print("  baris gap>3s (dari buffer):", sum(1 for r in rows if r[3] > 3))
PY
step "SELESAI"

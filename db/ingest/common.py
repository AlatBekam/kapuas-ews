"""Fungsi bersama worker ingest: koneksi DB, HTTP dengan backoff, dan pencatatan source_status."""
import os
import time

import requests

# Nama klien generik; tidak memuat identitas anggota.
USER_AGENT = "kapuas-ews-student-prototype/0.1"
RETRY_STATUS = {429, 500, 502, 503, 504}


def connect():
    """Koneksi ke DB tujuan ingest. Default db-cloud, karena dashboard membaca dari sana."""
    import psycopg
    from dotenv import load_dotenv

    load_dotenv()
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        raise SystemExit("POSTGRES_PASSWORD kosong: salin .env.example menjadi .env lalu isi.")
    return psycopg.connect(
        host=os.environ.get("INGEST_DB_HOST", "localhost"),
        port=int(os.environ.get("INGEST_DB_PORT", os.environ.get("CLOUD_DB_PORT", "5433"))),
        dbname=os.environ.get("POSTGRES_DB", "kapuas"),
        user=os.environ.get("POSTGRES_USER", "kapuas"),
        password=password,
    )


def get_json(url, params, retries=3, timeout=30):
    """GET JSON dengan exponential backoff untuk 429/5xx dan gangguan jaringan. Error 4xx lain langsung dilempar."""
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
        except (requests.ConnectionError, requests.Timeout):
            if attempt == retries:
                raise
        else:
            if resp.status_code not in RETRY_STATUS:
                resp.raise_for_status()
                return resp.json()
            if attempt == retries:
                resp.raise_for_status()
        time.sleep(2 ** attempt)


def record_status(conn, source, error=None):
    """Catat percobaan terakhir; last_success_utc hanya maju jika tidak ada error."""
    conn.execute(
        """
        INSERT INTO source_status (source, last_attempt_utc, last_success_utc, last_error)
        VALUES (%(s)s, now(), CASE WHEN %(e)s::text IS NULL THEN now() END, %(e)s)
        ON CONFLICT (source) DO UPDATE SET
            last_attempt_utc = EXCLUDED.last_attempt_utc,
            last_success_utc = COALESCE(EXCLUDED.last_success_utc, source_status.last_success_utc),
            last_error       = EXCLUDED.last_error
        """,
        {"s": source, "e": error},
    )
    conn.commit()

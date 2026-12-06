"""Koneksi DB untuk edge (subscriber + sinkron). Port eksplisit: fog 5432, cloud 5433."""
import os


def connect(cloud: bool = False):
    """Koneksi ke db-fog (default) atau db-cloud. Kredensial dari .env yang sama dengan ingest."""
    import psycopg
    from dotenv import load_dotenv

    load_dotenv()
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        raise SystemExit("POSTGRES_PASSWORD kosong: salin .env.example menjadi .env lalu isi.")
    key, default = ("CLOUD_DB_PORT", "5433") if cloud else ("FOG_DB_PORT", "5432")
    return psycopg.connect(
        host=os.environ.get("EDGE_DB_HOST", "localhost"),
        port=int(os.environ.get(key, default)),
        dbname=os.environ.get("POSTGRES_DB", "kapuas"),
        user=os.environ.get("POSTGRES_USER", "kapuas"),
        password=password,
        # autocommit: hindari transaksi implisit yang membuat commit berikutnya cuma savepoint
        # (insert sinkron sempat ter-rollback saat koneksi ditutup).
        autocommit=True,
    )

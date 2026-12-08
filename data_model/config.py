SEED = 42
HORIZON = 3                  # hari
PERCENTILE = 0.90
TRAIN_FRAC = 0.80
C_FP, C_FN = 1, 10           # biaya relatif, tulis alasannya di laporan
POINTS = {                   # sesuai README (Keputusan rapat kontrak)
    "kapuas_putussibau": {"lat": 0.856053, "lon": 112.925850},
}
# Debit GloFAS titik ini baru ada mulai 1997 (1984-1996 kosong), jadi unduh mulai 1997.
START, END = "1997-01-01", "2026-11-30"

import numpy as np, pandas as pd

def make_features(df, thr):
    """df: kolom date, discharge, rain (harian, kontinu). Fitur hari t hanya memakai data sampai t."""
    q, r = df.discharge, df.rain
    F = pd.DataFrame(index=df.index)
    F["q_t"] = q
    for k in [1, 2, 3, 7]:
        F[f"q_lag{k}"] = q.shift(k)
    for w in [3, 7]:
        F[f"q_mean{w}"] = q.rolling(w).mean()
        F[f"q_max{w}"] = q.rolling(w).max()
    F["q_diff1"] = q - q.shift(1)
    F["q_ratio_thr"] = q / thr
    for w in [1, 3, 7, 14]:
        F[f"rain_cum{w}"] = r.rolling(w).sum()
    doy = df.date.dt.dayofyear
    F["sin_doy"] = np.sin(2 * np.pi * doy / 365.25)
    F["cos_doy"] = np.cos(2 * np.pi * doy / 365.25)
    return F

def make_target(df, thr, horizon=3):
    """y(t)=1 jika max debit t+1..t+horizon > thr. NaN bila masa depan tidak lengkap."""
    fut = pd.concat([df.discharge.shift(-k) for k in range(1, horizon + 1)], axis=1)
    y = (fut.max(axis=1) > thr).astype(float)
    y[fut.isna().any(axis=1)] = np.nan
    return y

def level(p):
    """Pemetaan probabilitas ke alert_level (sepakati dengan Peran 4)."""
    return 0 if p < .1 else 1 if p < .3 else 2 if p < .5 else 3

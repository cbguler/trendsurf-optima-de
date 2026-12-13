"""Faz 1 ekran - mum grafigi icin acilis/yuksek/dusuk/kapanis (OHLC) VERISINI Yahoo chart API'sinden SECILEN enstruman icin anlik ceker.
Veritabanina YAZILMAZ (depo siniri). Ayristirma (`ayristir`) agdan bagimsizdir ve test edilir; `getir` ag cagrisidir, hata durumunda None dondurur
(ekran kapanis cizgisine geri doner)."""
import datetime as dt
import os

import numpy as np
import pandas as pd

CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
KOLONLAR = ["d", "open", "high", "low", "close", "volume"]


def ayristir(j):
    """Yahoo yanitindan DataFrame(d, open, high, low, close, volume) uretir; kapanisi bos gunler atilir; sonuc yoksa None.
    Yuksek < dusuk gibi bozuk satirlar ve tum fiyatlari 0 olan satirlar atilir."""
    res = (((j or {}).get("chart") or {}).get("result") or [None])[0]
    if not res:
        return None
    off = (res.get("meta") or {}).get("gmtoffset") or 0
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    cols = {k: (q.get(k) or []) for k in ("open", "high", "low", "close", "volume")}
    satir = []
    for i, t in enumerate(ts):
        v = {k: (c[i] if i < len(c) else None) for k, c in cols.items()}
        if v["close"] is None or v["open"] is None or v["high"] is None or v["low"] is None:
            continue
        o, h, l, c = (float(v[k]) for k in ("open", "high", "low", "close"))
        if h < l or max(o, h, l, c) <= 0:
            continue
        gun = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        satir.append((gun, o, h, l, c, v["volume"]))
    if not satir:
        return None
    df = pd.DataFrame(satir, columns=KOLONLAR).drop_duplicates("d", keep="last").sort_values("d").reset_index(drop=True)
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    return df


def tersle(df):
    """EURXXX mumlarini XXX/EUR yonune cevirir (1/x): yeni yuksek = 1/eski dusuk, yeni dusuk = 1/eski yuksek; hacim 0/bos kalir. Sifir/negatif fiyat satiri atilir."""
    if df is None or df.empty:
        return df
    d = df.copy()
    gecerli = (d[["open", "high", "low", "close"]] > 0).all(axis=1)
    d = d[gecerli].copy()
    o, h, l, c = d["open"], d["high"], d["low"], d["close"]
    d["open"], d["high"], d["low"], d["close"] = 1.0 / o, 1.0 / l, 1.0 / h, 1.0 / c
    return d.reset_index(drop=True)


def _sahte(sembol):
    """YALNIZ gelistirme (EKRAN_DEMO=1): ag olmadan deterministik sentetik mum verisi."""
    rng = np.random.default_rng(abs(hash(sembol)) % (2 ** 32))
    gunler = pd.bdate_range(end=dt.date.today(), periods=500)
    doviz = sembol.endswith("=X")                       # doviz: kur seviyesinde fiyat, dusuk oynaklik, hacim yok (Yahoo doviz mumlarinda hacim 0)
    c = (1.1 if doviz else 100) * np.exp(np.cumsum(rng.normal(0, 0.004 if doviz else 0.015, len(gunler))))
    o = c * (1 + rng.normal(0, 0.004, len(gunler)))
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.006, len(gunler))))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.006, len(gunler))))
    return pd.DataFrame({"d": [x.date() for x in gunler], "open": o, "high": h, "low": l, "close": c, "volume": np.zeros(len(gunler)) if doviz else rng.integers(1000, 90000, len(gunler)).astype(float)})


def getir(sembol, menzil="2y"):
    """Yahoo'dan gunluk OHLC; ag/ayristirma hatasinda None."""
    if os.environ.get("EKRAN_DEMO") == "1":
        return _sahte(sembol)
    try:
        import requests
        r = requests.get(CHART.format(sym=sembol), params={"range": menzil, "interval": "1d"}, headers={"User-Agent": UA}, timeout=(8, 20))
        if r.status_code != 200:
            return None
        return ayristir(r.json())
    except Exception:
        return None

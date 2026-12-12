"""Kripto mum grafigi icin gunluk OHLC verisini Bitvavo'nun halka acik REST API'sinden SECILEN enstruman icin anlik ceker (kripto_yukle.py ile ayni kaynak).
Veritabanina YAZILMAZ. `ayristir` agdan bagimsizdir ve test edilir; `getir` ag cagrisidir, hata durumunda None dondurur (ekran kapanis cizgisine geri doner).
Hacim: Bitvavo temel birim (adet) verir; veritabanindaki hacim (EUR cirosu) ile tutarli olmasi icin kapanis ile carpilir."""
import datetime as dt
import json
import os
import urllib.request

import numpy as np
import pandas as pd

TABAN = "https://api.bitvavo.com/v2"
UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptima-DE)"}
KOLONLAR = ["d", "open", "high", "low", "close", "volume"]


def pazar_adi(isin):
    """'BITVAVO:BTC-EUR' -> 'BTC-EUR'; baska bir isin ise None."""
    if isinstance(isin, str) and isin.startswith("BITVAVO:") and len(isin) > 8:
        return isin[8:]
    return None


def ayristir(liste):
    """Bitvavo [[ms, open, high, low, close, volume], ...] (yeniden eskiye) -> DataFrame(d, open, high, low, close, volume), eskiden yeniye.
    Bozuk (yuksek < dusuk, fiyat <= 0) satirlar atilir; hacim EUR cirosuna (adet x kapanis) cevrilir."""
    if not isinstance(liste, list):
        return None
    satir = []
    for m in liste:
        try:
            ms, o, h, l, c, v = int(m[0]), float(m[1]), float(m[2]), float(m[3]), float(m[4]), float(m[5])
        except (TypeError, ValueError, IndexError):
            continue
        if h < l or min(o, h, l, c) <= 0:
            continue
        satir.append((dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date(), o, h, l, c, v * c))
    if not satir:
        return None
    return pd.DataFrame(satir, columns=KOLONLAR).drop_duplicates("d", keep="last").sort_values("d").reset_index(drop=True)


def _sahte(pazar):
    rng = np.random.default_rng(abs(hash(pazar)) % (2 ** 32))
    gunler = pd.date_range(end=dt.date.today(), periods=730)
    c = 50 * np.exp(np.cumsum(rng.normal(0, 0.03, len(gunler))))
    o = c * (1 + rng.normal(0, 0.01, len(gunler)))
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.015, len(gunler))))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.015, len(gunler))))
    return pd.DataFrame({"d": [x.date() for x in gunler], "open": o, "high": h, "low": l, "close": c, "volume": rng.integers(10000, 900000, len(gunler)).astype(float)})


def getir(pazar, gun=730):
    """Bitvavo'dan gunluk mumlar (en fazla 1000); ag/ayristirma hatasinda None."""
    if os.environ.get("EKRAN_DEMO") == "1":
        return _sahte(pazar)
    try:
        istek = urllib.request.Request(f"{TABAN}/{pazar}/candles?interval=1d&limit={min(int(gun), 1000)}", headers=UA)
        with urllib.request.urlopen(istek, timeout=20) as r:
            return ayristir(json.loads(r.read()))
    except Exception:
        return None

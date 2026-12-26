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


BOSLUK_GUN = 60                 # yalniz yakin gecmisteki bosluklar doldurulur (tek ek istek; saatlik veri 3 aylik istenir)


def bos_gunler(j, bugun, geri=BOSLUK_GUN):
    """Yahoo'nun gunluk yanitinda satiri olup fiyatlari BOS gelen hafta ici gunler (bugun haric). Canli ornek: 18 ve 21.12.2026'da Xetra ETF/ETC/ETN'lerinin cogu."""
    res = (((j or {}).get("chart") or {}).get("result") or [None])[0]
    if not res:
        return []
    off = (res.get("meta") or {}).get("gmtoffset") or 0
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    s = set()
    for i, t in enumerate(res.get("timestamp") or []):
        g = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        if g < bugun and (bugun - g).days <= geri and g.weekday() < 5 and any(i >= len(q.get(k) or []) or q[k][i] is None for k in ("open", "high", "low", "close")):
            s.add(g)
    return sorted(s)


def saatlikten(j, gunler):
    """Saatlik yanittan yalniz `gunler` icin gunluk mum: ilk saatin acilisi, en yuksek, en dusuk, son saatin kapanisi, hacim toplami. Saatlik verisi de olmayan gun DOLDURULMAZ (islem gormemis olabilir)."""
    res = (((j or {}).get("chart") or {}).get("result") or [None])[0]
    if not res or not gunler:
        return None
    off, gunler = (res.get("meta") or {}).get("gmtoffset") or 0, set(gunler)
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    cols, g = {k: (q.get(k) or []) for k in ("open", "high", "low", "close", "volume")}, {}
    for i, t in sorted(enumerate(res.get("timestamp") or []), key=lambda x: x[1]):
        gun = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        v = [cols[k][i] if i < len(cols[k]) else None for k in ("open", "high", "low", "close", "volume")]
        if gun not in gunler or None in v[:4] or min(v[:4]) <= 0 or v[1] < v[2]:
            continue
        o, h, l, c = (float(x) for x in v[:4])
        m = g.get(gun)
        g[gun] = [o, h, l, c, float(v[4] or 0)] if m is None else [m[0], max(m[1], h), min(m[2], l), c, m[4] + float(v[4] or 0)]
    return pd.DataFrame([(k, *v) for k, v in sorted(g.items())], columns=KOLONLAR) if g else None


def birlestir(df, ek):
    """Gunluk mumlara saatlikten kurulan gunleri ekler; 'saatlik' sutunu hangi mumun boyle kuruldugunu gosterir. Var olan gun DEGISMEZ."""
    df = df.assign(saatlik=False)
    if ek is None or ek.empty:
        return df
    ek = ek[~ek["d"].isin(set(df["d"]))].assign(saatlik=True)
    return pd.concat([df, ek], ignore_index=True).sort_values("d").reset_index(drop=True) if len(ek) else df


DONUK_GUN = 10                  # sonda en az bu kadar gun ayni kapanis + sifir hacim: gunluk seri donmus olabilir (saatlik veride gercek islem varsa kesinlesir)


def donuk_kuyruk(df, en_az=DONUK_GUN):
    """Serinin sonunda kapanisi hic degismeyen ve hacmi 0 olan gun sayisi (`en_az`dan kisaysa 0). Hacmi olan ilk gun gercek kabul edilir ve sayilmaz.
    Canli ornek: BBZA.DE 11.07.2025'ten beri her gun 33,40 / hacim 0, saatlik seri ise gercek islemlerle 64-65."""
    n, son = 0, None
    for c, v in zip(reversed(df["close"].tolist()), reversed(df["volume"].tolist())):
        if v is None or v != v or v > 0 or (son is not None and abs(c - son) > 1e-6 * abs(son)):
            break
        n, son = n + 1, c
    return n if n >= en_az else 0


def donuk_onar(df, j_saatlik):
    """Donmus kuyrugu saatlik GERCEK islemlerden kurulan gunluk mumlarla degistirir ('saatlik' ve 'donuk' sutunlari True). Saatlik veride islem hacmi yoksa seri DEGISMEZ:
    varlik gercekten islem gormuyordur. Saatlik verisi olmayan gun cizilmez (uydurma fiyat yok)."""
    n = donuk_kuyruk(df)
    if not n:
        return df
    kuyruk = df["d"].tolist()[-n:]
    ek = saatlikten(j_saatlik, kuyruk)
    if ek is None or not (ek["volume"] > 0).any():
        return df
    d = birlestir(df.iloc[:-n].reset_index(drop=True), ek)
    return d.assign(donuk=d["saatlik"])


def kapanis_oturt(df, kayitli):
    """Saatlikten kurulan mumlarin kapanis ve hacmini veritabanindaki resmi gun sonu degeriyle degistirir ({gun: (kapanis, hacim)}): saatlik veride kapanis muzayedesi eksik kalabilir."""
    if df is None or not kayitli or "saatlik" not in df:
        return df
    df = df.copy()
    for i in df.index[df["saatlik"]]:
        c, v = kayitli.get(df.at[i, "d"], (None, None))
        if c:
            df.at[i, "close"], df.at[i, "high"], df.at[i, "low"] = float(c), max(df.at[i, "high"], float(c)), min(df.at[i, "low"], float(c))
            if v is not None:
                df.at[i, "volume"] = float(v)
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
        j = r.json()
        df = ayristir(j)
        if df is not None and donuk_kuyruk(df):            # gunluk seri donmus: 2 yillik saatlik islemlerden kurulur; istek basarisizsa seri oldugu gibi kalir
            try:
                s = requests.get(CHART.format(sym=sembol), params={"range": "2y", "interval": "1h"}, headers={"User-Agent": UA}, timeout=(8, 30))
                onarilan = donuk_onar(df, s.json()) if s.status_code == 200 else df
            except Exception:
                onarilan = df
            if "donuk" in onarilan:
                return onarilan
        bos = bos_gunler(j, dt.datetime.now(dt.timezone.utc).date()) if df is not None else []
        if not bos:
            return df
        try:                                               # ek istek basarisizsa grafik eskisi gibi, bosluklu gosterilir
            s = requests.get(CHART.format(sym=sembol), params={"range": "3mo", "interval": "1h"}, headers={"User-Agent": UA}, timeout=(8, 20))
            return birlestir(df, saatlikten(s.json(), bos) if s.status_code == 200 else None)
        except Exception:
            return df
    except Exception:
        return None

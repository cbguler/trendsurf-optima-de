# -*- coding: utf-8 -*-
"""Dengeli Sepet'in gecmisi: her risk basamagi ve varlik sayisi icin yillik getiri, en derin dusus, zararla biten 12 aylik donem orani.
Elle calistirilir (yilda bir); ciktisi de_optimizasyon.DENGELI_GECMIS'e yapistirilir. Veritabani gerekmez: python3 sepet_gecmis.py
Veri: Yahoo Finance, Xetra duzeltilmis kapanis (temettu dahil); 13.11.2009'dan (Xetra-Gold'un ilk gunu). Yilda bir dengeleme, taraf basina %0,25."""
import json
import urllib.request

import numpy as np
import pandas as pd

import de_optimizasyon as O

BAS, SON = "2009-11-13", "2026-12-30"


def fiyat(kod):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{kod}.DE?period1=1230768000&period2={int(pd.Timestamp(SON).timestamp()) + 86400}&interval=1d&events=div"
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
    x = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], index=pd.to_datetime(r["timestamp"], unit="s").normalize(), dtype=float).dropna()
    x = x[~x.index.duplicated(keep="last")]
    m = x.rolling(5, center=True, min_periods=3).median()
    return x[(x / m - 1).abs() <= .15]            # tek gunluk hatali fiyat ayiklanir


def sepet(P, w):
    f, W = P[list(w)], np.array(list(w.values()))
    ad, yil, out = W / f.iloc[0].to_numpy(), f.index[0].year, []
    for t, p in zip(f.index, f.to_numpy()):
        v = (ad * p).sum()
        if t.year != yil:
            v -= np.abs(v * W - ad * p).sum() * .0025
            ad, yil = v * W / p, t.year
        out.append(v)
    return pd.Series(out, index=f.index)


def ozet(v):
    m = v.resample("ME").last()
    a = (m / m.shift(12) - 1).dropna()
    return (round(float(v.iloc[-1] ** (365.25 / (v.index[-1] - v.index[0]).days) - 1) * 100, 1), int(round(-(v / v.cummax() - 1).min() * 100)), int(round((a < 0).mean() * 100)))


if __name__ == "__main__":
    P = pd.DataFrame({k: fiyat(k) for k in O.DENGELI_FON}).sort_index().ffill().loc[BAS:SON]
    for r in O.DENGELI_PAY:
        L = O.dengeli_adaylar(r)
        print(f'    "{r}": {{' + ", ".join(f"{k}: {ozet(sepet(P, O.dengeli_paylar(r, L[:k])))}" for k in range(2, len(L) + 1)) + "},")

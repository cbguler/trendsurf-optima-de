# -*- coding: utf-8 -*-
"""Dengeli Sepet'in gecmisi: her ay baslayan 12 aylik denemeler; risk basamagi ve varlik sayisi icin (ortalama getiri %, zararla biten %, en kotu %).
Elle calistirilir (yilda bir); ciktisi de_optimizasyon.DENGELI_GECMIS'e yapistirilir. Veritabani gerekmez: python3 sepet_gecmis.py
Kural ekrandakiyle ayni: baslangicta yalniz sinyali AL olan fonlar; grubunda AL olmayanin payi para piyasasi fonunda (o da AL degilse getirisiz nakitte) bekler, ayda bir bakilir, gruptan AL
veren ilk fon alinir; alinan fon sinyal yuzunden satilmaz. Tam adet yuvarlamasi yok; taraf basina %0,25. Sinyal bir onceki gunun kapanisindan, islem ayin ilk gununun kapanisindan.
Veri: Yahoo Finance, Xetra duzeltilmis kapanis (temettu dahil); 13.11.2009'dan (Xetra-Gold'un ilk gunu)."""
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


def sinyal_al(P):
    """skor_motoru.get_signal'in AL kosulu: 20 gunluk ortalamanin %2'den fazla altinda degil, 60 gunluk ortalamanin altinda degil, 90 takvim gunluk getiri pozitif."""
    r3 = P / P.shift(90, freq="D").reindex(P.index, method="ffill") - 1
    return ((P / P.rolling(20).mean()).round(4) >= .98) & ~(P < P.rolling(60).mean()) & (r3 > 0)


def deneme(P, A, risk, n, bas, son):
    """bas gunu kurulan sepetin son gunundeki degeri (1'den)."""
    t, aday = P.index, O.dengeli_adaylar(risk)
    gruplar = {O.DENGELI_FON[k][1] for k in aday[:n]}
    L = [k for k in aday if O.DENGELI_FON[k][1] in gruplar and A[k].iat[bas - 1]][:n]

    def hedef(i):
        w, b = O._dengeli_hedef(risk, L, gruplar)
        if b > 0:
            p = "XEON" if A["XEON"].iat[i - 1] else "NAKIT"
            w[p] = w.get(p, 0) + b
        return w, b
    w, bek = hedef(bas)
    v = 1 - sum(x for k, x in w.items() if k != "NAKIT") * .0025
    h = {k: x * v for k, x in w.items()}
    onceki = bas
    for i in [i for i in range(bas + 1, son + 1) if t[i].month != t[i - 1].month or i == son]:
        h = {k: x * (1 if k == "NAKIT" else P[k].iat[i] / P[k].iat[onceki]) for k, x in h.items()}
        onceki = i
        if i == son or bek <= 1e-9:
            continue
        yeni = [next((k for k in aday if O.DENGELI_FON[k][1] == g and A[k].iat[i - 1]), None) for g in gruplar if not any(O.DENGELI_FON[k][1] == g for k in L)]
        if any(yeni):
            L += [k for k in yeni if k]
            tv = sum(h.values())
            w, bek = hedef(i)
            tv -= sum(abs(w.get(k, 0) * tv - h.get(k, 0)) for k in set(w) | set(h) if k != "NAKIT") * .0025
            h = {k: x * tv for k, x in w.items()}
    return sum(h.values())


if __name__ == "__main__":
    P = pd.DataFrame({k: fiyat(k) for k in O.DENGELI_FON}).sort_index().ffill().loc[BAS:SON]
    A = sinyal_al(P)
    ay = [i for i in range(70, len(P)) if P.index[i].month != P.index[i - 1].month]
    print(f"# {len(ay) - 12} deneme: {P.index[ay[0]].date()} - {P.index[ay[-13]].date()} arasi baslayan, {P.index[ay[-1]].date()}'da biten")
    for r in O.DENGELI_PAY:
        o = {}
        for n in range(2, len(O.dengeli_adaylar(r)) + 1):
            g = np.array([deneme(P, A, r, n, ay[q], ay[q + 12]) - 1 for q in range(len(ay) - 12)]) * 100
            o[n] = (round(float(g.mean()), 1), int(round((g < 0).mean() * 100)), int(round(-g.min())))
        print(f'    "{r}": {{' + ", ".join(f"{n}: {x}" for n, x in o.items()) + "},", flush=True)

# -*- coding: utf-8 -*-
"""Karar calismasinin secim/sinama hukmu, Dunya Endeksi adayi ve en iyi varlik katkisi (ag/DB gerektirmez)."""
import datetime as dt

import numpy as np
import pandas as pd

import simulasyon_karar as K

S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# pencere -> donem
p = K.pencereler()
g = {e: K.donem(b, s) for e, b, s in p}
ok(g["2024-01"] == "secim" and g["2025-01"] == "secim" and g["2025-03"] == "arada" and g["2025-05"] == "arada" and g["2025-07"] == "sinama", "donemler: sinira tasan pencere hukme girmez")
ok(not any(s >= K.SINAMA_BAS for e, b, s in p if g[e] == "secim") and not any(b <= K.SECIM_SON for e, b, s in p if g[e] == "sinama"), "secim ve sinama gunleri kesismez")


class V:
    dates = pd.DatetimeIndex(pd.bdate_range("2025-07-01", periods=5))
    ids = np.array([1, 2])
    kolon = {1: 0, 2: 1}
    C = np.array([[100.0, 10.0], [101, 11], [102, 12], [103, 12], [110, 20]])


bas, bit = dt.date(2025, 7, 1), dt.date(2025, 7, 7)
a, b = K.al_tut(V, bas, bit, 1, False), K.al_tut(V, bas, bit, 1, True)
ok(abs(a["getiri"] - 10.0) < 1e-9, "Dunya Endeksi: maliyetsiz al-tut fiyat getirisi")
ok(a["getiri"] - 0.6 < b["getiri"] < a["getiri"] - 0.2, "Dunya Endeksi: tek alimin ucret ve spread maliyeti dusuluyor")
ok(K.al_tut(V, bas, bit, 99, True) is None and K.al_tut(V, bas, bit, None, True) is None, "evrende olmayan enstruman: None")
sim = {"islemler": [{"yon": "AL", "iid": 1, "adet": 10, "fiyat": 100.0}, {"yon": "SAT", "iid": 1, "adet": 10, "fiyat": 102.0}, {"yon": "AL", "iid": 2, "adet": 100, "fiyat": 10.0}]}
ok(abs(K.en_iyi_katki(V, sim, bit) - 10.0) < 1e-9, "en iyi varlik katkisi: elde kalan pozisyon kapanisla degerlenir (1.000 EUR = %10)")
ok(K.en_iyi_katki(V, {"islemler": []}, bit) == 0.0, "islem yoksa katki 0")


def tablo(x_sinama):
    r = []
    for d, w, deg in (("secim", "a", {"x": 5, "y": 3, K.ENDEKS: 2}), ("sinama", "b", {"x": x_sinama, "y": 9, K.ENDEKS: 4}), ("arada", "c", {"x": 99, "y": 99, K.ENDEKS: 99})):
        r += [{"donem": d, "pencere": w, "yontem": y, "getiri": float(v), "getiri_haric": float(v) - 1, "para": 1.0} for y, v in deg.items()]
    return pd.DataFrame(r)


h1, h2 = K.hukum(tablo(3)), K.hukum(tablo(6))
ok(h1["secim_en_iyi"] == "x" and h1["oneri"] == K.ENDEKS, "hukum: secimin birincisi sinamada endeksi gecemezse oneri Dunya Endeksi (sinamanin birincisi y secilmez)")
ok(h2["oneri"] == "x", "hukum: gecerse yontem onerilir")
ok(h2["sinama"]["x"] == 6.0, "hukum: ara pencereler hesaba katilmaz")
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

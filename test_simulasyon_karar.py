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


p = K.pencereler()
ok(len(p) == 20 and p[0][0] == "2023-05" and p[-1] == ("2026-07", dt.date(2026, 7, 1), dt.date(2026, 12, 31)), "20 pencere: Mayis 2023 - Aralik 2026")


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


def tablo(getiriler):
    """getiriler: {yontem: pencere basina getiri fonksiyonu}; gercek takvimdeki 20 pencere."""
    return pd.DataFrame([{"pencere": e, "bas": b_, "bit": s_, "yontem": y, "getiri": float(f(i)), "getiri_haric": float(f(i)) - 1, "para": 1.0}
                         for i, (e, b_, s_) in enumerate(p) for y, f in getiriler.items()])


w = K.yuruyen(tablo({"trend_risk": lambda i: 5, "kuresel": lambda i: 3, K.ENDEKS: lambda i: 2}))
ok(len(w) == 14 and w["gecmis"].iloc[0] == 4 and w["gecmis"].iloc[-1] == 17, "yuruyen: 14 sinama; secim 4 pencereyle baslar, sonda 17 pencere (2026 ilk yarisi dahil)")
bas_ = {e: b_ for e, b_, _ in p}; bit_ = {e: s_ for e, _, s_ in p}
ok(all(sum(bit_[e] < bas_[x.pencere] for e in bit_) == x.gecmis for x in w.itertuples()), "yuruyen: yalniz pencere baslamadan bitmis donemler kullanilir")
# gelecege bakmaz: kuresel yalniz son 3 pencerede cok yuksek; secim onu ancak o pencereler BITTIKTEN sonra gorebilir
w = K.yuruyen(tablo({"trend_risk": lambda i: 5, "kuresel": lambda i: 500 if i >= 17 else 0, K.ENDEKS: lambda i: 2}))
ok(set(w["secilen"]) == {"trend_risk"}, "yuruyen: devam eden ya da gelecek pencerenin sonucu secimi etkilemez")
iyi = K.hukum(tablo({"trend_risk": lambda i: 5, "kuresel": lambda i: 3, K.ENDEKS: lambda i: 2}))
ok(iyi["oneri"] == "trend_risk" and all(iyi["kosullar"].values()), "hukum: uc kosul saglaninca yontem onerilir")
kotu = K.hukum(tablo({"trend_risk": lambda i: 5, "kuresel": lambda i: 3, K.ENDEKS: lambda i: 7}))
ok(kotu["oneri"] == K.ENDEKS and kotu["son_aday"] == "trend_risk", "hukum: endeksi gecemezse oneri Dunya Endeksi")
tek = K.hukum(tablo({"trend_risk": lambda i: 200 if i == 10 else 1, K.ENDEKS: lambda i: 2}))
ok(tek["kosullar"]["yuruyen_ortalama"] and not tek["kosullar"]["en_az_yarisi"] and tek["oneri"] == K.ENDEKS, "hukum: tek parlak pencere yetmez")
eski = K.hukum(tablo({"trend_risk": lambda i: 30 if i < 6 else 0, "kuresel": lambda i: 1, K.ENDEKS: lambda i: 3}))
ok(not eski["kosullar"]["yuruyen_ortalama"] and eski["oneri"] == K.ENDEKS, "hukum: yalniz ilk donemde parlayan yontem sinamada elenir")
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

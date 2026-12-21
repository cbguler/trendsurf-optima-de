# -*- coding: utf-8 -*-
"""de_simulasyon testi: sentetik evren (ag yok) + EKRAN_TEST_DSN varsa muhasebe (PF) ile tutarlilik."""
import datetime as dt
import os

import numpy as np
import pandas as pd

import de_simulasyon as SM

S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def sentetik(seed=7, bas="2023-01-02", bit="2024-12-31"):
    rng = np.random.default_rng(seed)
    gunler = pd.bdate_range(bas, bit)
    tum = pd.date_range(bas, bit, freq="D")
    satir, meta = [], []
    iid = 1
    tanim = ([("ETF", "iShares Core World ETF", "EUR", 80), ("ETF", "Euro Government Bond ETF", "EUR", 100), ("ETF", "Euro Money Market ETF", "EUR", 100),
              ("ETC", "Physical Gold ETC", "EUR", 150), ("FX", "USD/EUR", "EUR", 0.9), ("CRYPTO", "Bitcoin", "EUR", 40000)]
             + [("CS", f"Firma {k} AG", "EUR", 30 + 5 * k) for k in range(30)] + [("ETF", f"Sektor ETF {k}", "EUR", 40 + 3 * k) for k in range(12)])
    for tur, ad, para, p0 in tanim:
        gun = tum if tur == "CRYPTO" else gunler
        vol = 0.0004 if "Money" in ad else (0.03 if tur == "CRYPTO" else (0.002 if "Bond" in ad else 0.013))
        drift = rng.normal(0.0002, 0.0004)
        fiy = p0 * np.exp(np.cumsum(rng.normal(drift, vol, len(gun))))
        hacim = rng.integers(2000, 20000, len(gun)).astype(float) * (1 if tur != "CRYPTO" else 5000)
        for d, f, h in zip(gun, fiy, hacim):
            satir.append((iid, d, float(f), None if tur == "FX" else float(h)))
        meta.append((iid, f"T{iid}", ad, tur, "", para, True))
        iid += 1
    fiyat = pd.DataFrame(satir, columns=["instrument_id", "d", "close", "volume"])
    m = pd.DataFrame(meta, columns=["instrument_id", "mnemonic", "name", "instrument_type", "product_group_desc", "currency", "guvenilir"])
    return fiyat, m


fiyat, meta = sentetik()
v = SM.veri_hazirla(fiyat, meta)
ok(len(v.ids) == len(meta) and v.C.shape[0] == len(v.dates) and (v.dates.weekday < 5).all(), "veri_hazirla: hafta ici takvim, tum kategorili enstrumanlar")
ok(set(v.kat) >= {"Hisse", "ETF", "Tahvil", "Nakit", "ETC", "Kripto", "Döviz"}, f"veri_hazirla: kategoriler {sorted(set(v.kat))}")
g = SM.gostergeler(v)
i0 = int(np.searchsorted(v.dates, pd.Timestamp("2023-09-15")))
c0 = v.kolon[int(meta.loc[meta["name"] == "Firma 3 AG", "instrument_id"].iloc[0])]
ser = pd.Series(v.C[: i0 + 1, c0], index=v.dates[: i0 + 1])
import skor_motoru as S
tg = S.trend_gostergeleri(ser)
ok(abs(g.ret3m[i0, c0] - tg["ret3m"]) < 0.02 and abs(g.ma20_oran[i0, c0] - tg["ma20_oran"]) < 1e-3 and bool(g.sma60_alti[i0, c0]) == tg["sma60_alti"], "gostergeler: skor_motoru.trend_gostergeleri ile ayni (point-in-time)")
ok(abs(g.vol[i0, c0] - S.calc_vol(ser)) < 0.2, f"gostergeler: volatilite calc_vol ile ayni ({g.vol[i0, c0]:.1f} / {S.calc_vol(ser):.1f})")
# gelecek verisi sizmaz: i0'a kadar kesilmis veriyle ayni gosterge
v2 = SM.veri_hazirla(fiyat[fiyat["d"] <= v.dates[i0]], meta)
g2 = SM.gostergeler(v2)
ok(abs(g2.ret3m[i0, c0] - g.ret3m[i0, c0]) < 1e-9 and abs(g2.vol[i0, c0] - g.vol[i0, c0]) < 1e-9, "gostergeler: gelecek veri hesaba girmez (kesilmis veriyle ayni)")

bas, bit = dt.date(2024, 3, 1), dt.date(2024, 5, 31)
gun_idx = [i for i, d in enumerate(v.dates) if dt.date(2023, 12, 1) <= d.date() <= bit]
sk = SM.skorlari_hesapla(v, g, gun_idx)
ok(np.isfinite(sk).any() and np.nanmax(sk) <= 100 and np.nanmin(sk) >= 0, "skorlar: 0-100 araliginda, haftalik hesaplanip ileri tasinir")
i_ilk = [i for i in gun_idx][0]
ok(np.isnan(sk[: i_ilk]).all() if i_ilk > 0 else True, "skorlar: hesap araligi oncesi bos")
d1 = SM.evren_gunu(v, g, sk, gun_idx[40])
import de_optimizasyon as O
ok({"Ticker", "Kategori", "Son_Fiyat", "Skor", "Ret3M", "Vol", "MA20_Oran", "SMA60_Alti", "Veri_Sinirli"} <= set(d1.columns) and len(d1) > 20, "evren_gunu: optimize girdi sutunlari")

# agirliklar
rng = np.random.default_rng(3)
gt = rng.normal(0, 0.01, (60, 6)) * np.array([1, 2, 3, 1, 2, 4])
for y in ("esit_agirlik", "min_varyans", "risk_paritesi", "maks_sharpe"):
    w = SM.agirliklar(y, gt, np.full(6, 0.1))
    ok(abs(w.sum() - 1) < 1e-6 and (w >= -1e-9).all() and (w <= SM.AGIRLIK_TAVAN + 1e-6).all(), f"agirliklar {y}: toplam 1, negatif yok, tavan {SM.AGIRLIK_TAVAN}")
wv = SM.agirliklar("min_varyans", gt, None)
ok(wv[0] + wv[3] > 0.5, "agirliklar min_varyans: dusuk oynakliga agirlik")
wr = SM.agirliklar("risk_paritesi", gt, None)
ok(wr[0] > wr[5], "agirliklar risk_paritesi: dusuk oynakliga daha cok agirlik")


# bolunme duzeltmesi
_g = pd.bdate_range("2024-01-01", periods=10)
_f = pd.DataFrame({"instrument_id": 1, "d": _g, "close": [600, 600, 600, 600, 600, 10, 10, 10, 10, 10], "volume": 100.0})       # 60:1 bolunme, seri DUZELTILMEMIS
_d, _u = SM.bolunme_duzelt(_f, [(1, _g[5].date(), 60.0, 1.0)])
ok(len(_u) == 1 and abs(_d["close"].iloc[0] - 10.0) < 1e-9 and abs(_d["close"].iloc[9] - 10.0) < 1e-9 and abs(_d["volume"].iloc[0] - 6000.0) < 1e-6, "bolunme_duzelt: duzeltilmemis seri oranla duzeltilir (fiyat 10, hacim x60)")
_f2 = pd.DataFrame({"instrument_id": 1, "d": _g, "close": [10.0] * 10, "volume": 100.0})
_d2, _u2 = SM.bolunme_duzelt(_f2, [(1, _g[5].date(), 60.0, 1.0)])
ok(_u2 == [] and (_d2["close"] == 10.0).all(), "bolunme_duzelt: zaten duzeltilmis seriye dokunulmaz")
_f3 = pd.DataFrame({"instrument_id": 1, "d": _g, "close": [10, 10, 10, 10, 10, 60, 60, 60, 60, 60.0], "volume": 100.0})            # 1:6 ters bolunme
_d3, _u3 = SM.bolunme_duzelt(_f3, [(1, _g[5].date(), 1.0, 6.0)])
ok(len(_u3) == 1 and abs(_d3["close"].iloc[0] - 60.0) < 1e-9, "bolunme_duzelt: ters bolunme (1:6) duzeltilmemis seride")
_d4, _u4 = SM.bolunme_duzelt(_f, [(1, _g[5].date(), 1.0106, 1.0)])
ok(_u4 == [] and (_d4["close"] == _f["close"]).all(), "bolunme_duzelt: oran ~1 (dagitim kaydi) yok sayilir")

# Uygulama ici kullanim: muhasebe kaydi olmadan (url=None) ve ayarlanabilir parametrelerle
def _acik_sayisi(sim):
    n, enc = 0, 0
    for x in sim["islemler"]:
        n += 1 if x["yon"] == "AL" else -1
        enc = max(enc, n)
    return enc


_ref_sim = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None)
ok(_ref_sim is not None and len(_ref_sim["egri"]) > 40 and _ref_sim["egri"].iloc[0] > 900, "url=None: muhasebe kaydi olmadan simulasyon calisir")
_ayni = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.02, "max_varlik": 5, "risk": "Orta", "turler": None})
ok(_ayni["egri"].equals(_ref_sim["egri"]), "varsayilan parametreler acikca verilince sonuc ayni")
_ns = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": None})
ok(not any(x["yon"] == "SAT" for x in _ns["islemler"]), "stop=None: stop satisi hic olmaz")
_s8 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.08})
ok(sum(1 for x in _s8["islemler"] if x["yon"] == "SAT") <= sum(1 for x in _ref_sim["islemler"] if x["yon"] == "SAT"), "stop %8: %2'den daha az ya da esit satis")
_ih8 = 0
for x in _s8["islemler"]:
    if x["yon"] == "SAT":
        j = v.kolon[x["iid"]]
        a_, b_ = v.dates.get_loc(pd.Timestamp(x["alis_gun"])), v.dates.get_loc(pd.Timestamp(x["gun"]))
        if not x["fiyat"] <= 0.92 * np.nanmax(v.C[a_:b_, j]) + 1e-9:
            _ih8 += 1
ok(_ih8 == 0, f"stop %8: her satis zirveden en az %8 dususte ({_ih8} ihlal)")
_esik_ihlal, _esik_n = 0, 0
for x in _s8["islemler"] + _ref_sim["islemler"]:
    if x["yon"] == "SAT":
        j = v.kolon[x["iid"]]
        a_, b_ = v.dates.get_loc(pd.Timestamp(x["alis_gun"])), v.dates.get_loc(pd.Timestamp(x["gun"]))
        _esik_n += 1
        _oran = 0.92 if x in _s8["islemler"] else 0.98
        if not (abs(x["fiyat"] - _oran * np.nanmax(v.C[a_:b_, j])) < 1e-9 and v.C[b_, j] <= x["fiyat"] + 1e-9):
            _esik_ihlal += 1
ok(_esik_n > 0 and _esik_ihlal == 0, f"stop satisi esik fiyatindan (zirve x 0,92), kapanis esigin altinda ({_esik_n} satis, {_esik_ihlal} ihlal)")
for _mv in (2, 3):
    _r = SM.simule_et(v, g, sk, "maks_sharpe", bas, bit, None, None, secenek={"max_varlik": _mv})
    ok(_acik_sayisi(_r) <= _mv and _r["islemler"], f"max_varlik={_mv}: ayni anda en fazla {_mv} varlik ({_acik_sayisi(_r)})")
# Gun ici (acilis/yuksek/dusuk) ile stop: esik asildigi andaki fiyattan satis (Bahri, 20.12.2026)
_nan = float("nan")
_sd = SM.stop_degerlendir
# kapanis verisi yok -> eski mantik
ok(_sd(90.0, _nan, _nan, _nan, 100.0, 0.08) == (92.0, 100.0), "stop: gun ici yok, kapanis esigin altinda -> esik fiyatindan, zirve ayni")
ok(_sd(95.0, _nan, _nan, _nan, 100.0, 0.08) == (None, 100.0) and _sd(105.0, _nan, _nan, _nan, 100.0, 0.08) == (None, 105.0), "stop: gun ici yok, zirve en yuksek kapanis")
# bosluk: acilis esigin altinda -> acilis fiyati
ok(_sd(88.0, 90.0, 91.0, 87.0, 100.0, 0.08) == (90.0, 100.0), "stop: acilis esigin altinda (bosluk) -> acilis fiyatindan satis")
# yukselen gun: dusuk esigi deler (kapanis esigin ustunde) -> esik fiyatindan
_r = _sd(99.0, 96.0, 101.0, 91.0, 100.0, 0.08)
ok(_r[0] == 92.0 and _r[1] == 100.0, "stop: yukselen gun, gun ici dusuk esigi deldi, kapanis ustunde -> esik fiyatindan satis")
# yukselen gun: esik delinmedi, zirve gun yuksegiyle yukselir, kapanis yeni esigin ustunde -> satis yok
_r = _sd(104.0, 100.0, 110.0, 97.0, 100.0, 0.08)
ok(_r == (None, 110.0), "stop: yukselen gun, esik delinmedi -> satis yok, zirve gun yuksegi")
# yukselen gun: zirve yukselir ve kapanis yeni esigin altinda -> yeni esik
_r = _sd(100.0, 99.0, 120.0, 98.0, 100.0, 0.08)
ok(abs(_r[0] - 110.4) < 1e-9 and _r[1] == 120.0, "stop: yukselen gun, yeni zirveden dusen kapanis -> yeni esikten satis")
# dusen gun: once yuksek (zirve yukselir), sonra dusuk yeni esigi deler
_r = _sd(100.0, 118.0, 120.0, 105.0, 100.0, 0.08)
ok(abs(_r[0] - 110.4) < 1e-9 and _r[1] == 120.0, "stop: dusen gun, zirve once yukselir, dusuk yeni esigi deler -> yeni esikten satis")
# dusen gun: dusuk eski esigi deler ama yeni esigi delmez (zirve yukseldi) -> yuksek once oldugu icin satis yok kabul edilir
_r = _sd(100.0, 118.0, 120.0, 111.0, 100.0, 0.08)
ok(_r == (None, 120.0), "stop: dusen gun, dusuk yeni esigin ustunde -> satis yok")
# motor: gun ici veri ekle, satis fiyati o gunun [dusuk, yuksek] araliginda; veri yokken sonuc degismez
_rg = np.random.default_rng(11)
_kay = []
for _t, _d in enumerate(v.dates):
    for _k, _iid in enumerate(v.ids):
        if v.obs[_t, _k]:
            _o = float(_rg.normal(0, 60))
            _kay.append((int(_iid), _d.date(), int(_o), int(max(_o, 0) + abs(_rg.normal(0, 120))), int(max(-_o, 0) + abs(_rg.normal(0, 120)))))
_r0 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05})
SM.gunici_ekle(v, [])
_r_bos = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05})
ok(_r_bos["islemler"] == _r0["islemler"] and abs(_r_bos["egri"].iloc[-1] - _r0["egri"].iloc[-1]) < 1e-9, "gun ici veri yokken (NaN matrisleri) sonuc kapanis mantigiyla ayni")
_n_h = SM.gunici_ekle(v, _kay)
ok(_n_h == len(_kay) and np.isfinite(v.H).sum() == _n_h and np.all(v.H[np.isfinite(v.H)] >= v.C[np.isfinite(v.H)] - 1e-9), f"gunici_ekle: hucreler dolduruldu, yuksek >= kapanis ({_n_h})")
_r_g = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05})
_arl, _n_s, _acilis_sat = 0, 0, 0
for x in _r_g["islemler"]:
    if x["yon"] == "SAT":
        j = v.kolon[x["iid"]]
        i_ = v.dates.get_loc(pd.Timestamp(x["gun"]))
        if np.isfinite(v.H[i_, j]) and x["alis_gun"] != x["gun"]:
            _n_s += 1
            if not (v.L[i_, j] - 1e-6 <= x["fiyat"] <= v.H[i_, j] + 1e-6):
                _arl += 1
ok(_n_s > 0 and _arl == 0, f"gun ici veriyle stop satislari o gunun dusuk-yuksek araliginda ({_n_s} satis, {_arl} ihlal)")
v.A = v.H = v.L = None     # diger testler kapanis mantigiyla calisir

# Kayma (Bahri, 21.12.2026): stop satislari hesaplanan fiyatin kayma orani kadar altinda gerceklesir; ilk satis iki kosuda ayni gun ve ayni varlik, fiyat orani (1 - kayma)
_k0 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05})
_k2 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "kayma": 0.02})
_s0 = [x for x in _k0["islemler"] if x["yon"] == "SAT"]
_s2 = [x for x in _k2["islemler"] if x["yon"] == "SAT"]
ok(len(_s0) > 0 and len(_s2) > 0 and _s0[0]["iid"] == _s2[0]["iid"] and _s0[0]["gun"] == _s2[0]["gun"] and abs(_s2[0]["fiyat"] / _s0[0]["fiyat"] - 0.98) < 1e-9, "kayma: ilk stop satisi %2 daha dusuk fiyattan")
ok(_k2["egri"].iloc[-1] < _k0["egri"].iloc[-1], "kayma: son deger kaymasiz kosudan dusuk")
_kg = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "gecikme": 1, "kayma": 0.02})
_kg0 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "gecikme": 1})
ok(_kg["islemler"] == _kg0["islemler"], "kayma: gecikmeli modda uygulanmaz")

# Islem maliyeti (Bahri, 21.12.2026): emir basi sabit ucret (EUR) + taraf basi spread (oran). Varsayilan 0 = eski sonuc.
_m0 = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05})
_m0b = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "ucret": 0.0, "spread": 0.0})
ok(_m0["islemler"] == _m0b["islemler"] and _m0["egri"].equals(_m0b["egri"]), "maliyet: sifir ucret ve spread eski sonucla ayni")
_mu = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "ucret": 1.0})
ok(_mu["egri"].iloc[-1] < _m0["egri"].iloc[-1], "maliyet: emir ucreti son degeri dusurur")
_mu_al = [x for x in _mu["islemler"] if x["yon"] == "AL"]
_m0_al = [x for x in _m0["islemler"] if x["yon"] == "AL"]
ok(len(_mu_al) > 0 and abs(_mu_al[0]["fiyat"] - _m0_al[0]["fiyat"]) < 1e-9, "maliyet: ucret islem fiyatini degistirmez, nakitten duser")
_ms = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"stop": 0.05, "spread": 0.0025})
_ms_al = [x for x in _ms["islemler"] if x["yon"] == "AL"]
_ms_sat = [x for x in _ms["islemler"] if x["yon"] == "SAT"]
ok(len(_ms_al) > 0 and abs(_ms_al[0]["fiyat"] / _m0_al[0]["fiyat"] - 1.0025) < 1e-9, "maliyet: alis fiyati spread kadar ustte")
_s_m0 = [x for x in _m0["islemler"] if x["yon"] == "SAT"]
ok(len(_ms_sat) > 0 and len(_s_m0) > 0 and _ms_sat[0]["iid"] == _s_m0[0]["iid"] and abs(_ms_sat[0]["fiyat"] / _s_m0[0]["fiyat"] - 0.9975) < 1e-9, "maliyet: satis fiyati spread kadar altta (ayni ilk satis)")
ok(_ms["egri"].iloc[-1] < _m0["egri"].iloc[-1], "maliyet: spread son degeri dusurur")
try:
    SM.simule_et(v, g, sk, "trend_risk", bas, bit, "postgresql://x", 1, secenek={"ucret": 1.0})
    ok(False, "maliyet: kayitli modda reddedilmeli")
except ValueError:
    ok(True, "maliyet: muhasebe kayitli modda reddedilir")

# Alim kurali (Bahri, 20.12.2026): stop satisindan gelen tutarla 'Onerilen Dagilim' listesinin en ustundeki varlik alinir.
# Tek bos yer varken alim gununde kullanilabilir nakit, alinan varligin bir adet fiyatindan az kalana kadar harcanir (tum nakit o varliga gider).
def _tek_yer_testi(yontem, secenek=None):
    onceki = {"hazir": 0.0, "bekleyen": []}
    kayit_ = []
    sec_ = dict(secenek or {})
    mv_ = int(sec_.get("max_varlik", SM.MAX_VARLIK))

    def gs(i, gun, d):
        nonlocal onceki
        al_ = [x for x in d["islemler"] if x["gun"] == gun and x["yon"] == "AL"]
        sat_ = [x for x in d["islemler"] if x["gun"] == gun and x["yon"] == "SAT"]
        if al_ and len(al_) == 1 and i > 0:
            nakit_once = onceki["hazir"] + sum(a for (z, a) in onceki["bekleyen"] if z <= i) + sum(x["adet"] * x["fiyat"] for x in sat_ if v.kat[v.kolon[x["iid"]]] in SM.ANLIK_TAKAS)
            acik_once = len(d["pozlar"]) - 1
            if acik_once == mv_ - 1 and nakit_once >= SM.MIN_NAKIT:
                x = al_[0]
                kalan = nakit_once - x["adet"] * x["fiyat"]
                kayit_.append((kalan, x["fiyat"], v.kat[v.kolon[x["iid"]]]))
        onceki = {"hazir": d["hazir"], "bekleyen": list(d["bekleyen"])}
    SM.simule_et(v, g, sk, yontem, bas, bit, None, None, secenek=sec_, gun_sonu=gs)
    return kayit_


_toplam_tek, _ihlal_tek = 0, []
for _y in SM.YONTEMLER:
    for _kalan, _fy, _kt in _tek_yer_testi(_y):
        _toplam_tek += 1
        if not (_kalan < _fy + 1e-6 or (_kt in O.KESIRLI and _kalan < 0.01)):
            _ihlal_tek.append((_y, round(_kalan, 2), round(_fy, 2)))
ok(_toplam_tek >= 5 and not _ihlal_tek, f"tek bos yer: tum kullanilabilir nakit listenin ustundeki varliga gider ({_toplam_tek} alim, ihlal: {_ihlal_tek[:3]})")
_kr = SM.simule_et(v, g, sk, "trend_risk", bas, bit, None, None, secenek={"turler": {"Hisse"}})
_kat_al = {v.kat[v.kolon[x["iid"]]] for x in _kr["islemler"] if x["yon"] == "AL"}
ok(_kat_al == {"Hisse"}, f"turler={{Hisse}}: yalniz hisse alinir ({_kat_al})")
_hs = SM.simule_et(v, g, sk, "esit_agirlik", bas, bit, None, None, secenek={"turler": {"Hisse", "ETF"}, "max_varlik": 4})
_kat_hs = {v.kat[v.kolon[x["iid"]]] for x in _hs["islemler"] if x["yon"] == "AL"}
ok(_kat_hs <= {"Hisse", "ETF"} and _acik_sayisi(_hs) <= 4, f"turler={{Hisse,ETF}} + 4 varlik: kurallara uyulur ({_kat_hs}, {_acik_sayisi(_hs)})")
_rd = SM.simule_et(v, g, sk, "kuresel", bas, bit, None, None, secenek={"risk": "Düşük"})
_ry = SM.simule_et(v, g, sk, "kuresel", bas, bit, None, None, secenek={"risk": "Yüksek"})
ok(_rd is not None and _ry is not None, "risk profili parametresi (Dusuk / Yuksek) calisir")
ok(SM.evren_gunu(v, g, sk, gun_idx[40], None, {"Kripto"})["Kategori"].isin(["Kripto"]).all() and len(SM.evren_gunu(v, g, sk, gun_idx[40], None, {"Kripto"})) >= 1, "evren_gunu: tur suzgeci")
_ilerleme = []
SM.skorlari_hesapla(v, g, gun_idx[:20], ilerleme=lambda a_, b_: _ilerleme.append((a_, b_)))
ok(_ilerleme and _ilerleme[-1][0] == _ilerleme[-1][1], f"skorlari_hesapla: ilerleme geri cagrisi ({_ilerleme[-1] if _ilerleme else None})")


DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    import de_auth as A
    A.sema_kur(DSN)
    sonuclar = {}
    for k, y in enumerate(SM.YONTEMLER):
        e = f"sim{k}@ornek.test"
        A._calistir(DSN, "delete from app_users where email = %s", (e,))
        A.kayit(DSN, e, "Gizli1234", f"Sim {y}")
        uid = int(A._calistir(DSN, "select id from app_users where email = %s", (e,), "bir")["id"])
        sim = SM.simule_et(v, g, sk, y, bas, bit, DSN, uid)
        t = SM.tutarlilik(DSN, uid, sim, v, bit)
        m = SM.olcutler(sim["egri"], sim["islemler"])
        sonuclar[y] = (sim, t, m)
        ok(sim is not None and len(sim["egri"]) > 40 and sim["egri"].iloc[0] > 900, f"{y}: simulasyon calisti ({m['alim']} alim, {m['satis']} satis, son {m['son']:.2f})")
        ok(abs(t["fark"]) < 0.05, f"{y}: muhasebe modulu ile simulasyon toplami ayni (fark {t['fark']})")
        al = [x for x in sim["islemler"] if x["yon"] == "AL"]
        ok(len(al) <= 500 and all(x["adet"] > 0 for x in al), f"{y}: alimlar gecerli")
        _nd = SM.simule_et(v, g, sk, y, bas, bit, None, None)
        ok(_nd["egri"].equals(sim["egri"]) and _nd["islemler"] == sim["islemler"], f"{y}: muhasebe kaydi olmadan ayni egri ve islemler")
    # kurallar: stop ve takas
    y = "trend_risk"
    sim = sonuclar[y][0]
    ok(sonuclar[y][2]["alim"] > 0, "trend_risk: en az bir alim yapildi")
    # stop kurali: her satis, alistan sonraki zirvenin en fazla %98'inde
    ihlal = 0
    for x in sim["islemler"]:
        if x["yon"] != "SAT":
            continue
        j = v.kolon[x["iid"]]
        a, b = v.dates.get_loc(pd.Timestamp(x["alis_gun"])), v.dates.get_loc(pd.Timestamp(x["gun"]))
        zirve_onceki = np.nanmax(v.C[a:b, j])
        if not x["fiyat"] <= 0.98 * zirve_onceki + 1e-9:
            ihlal += 1
    ok(ihlal == 0, f"stop kurali: her satis zirveden en az %2 dususte ({ihlal} ihlal)")
    # takas: nakit hicbir zaman, bekleyen (T+2) satis bedeli sayilmadan eksiye dusmez
    nakit, olaylar, eksi = float(SM.SERMAYE), [], 0
    for x in sim["islemler"]:
        j = v.kolon[x["iid"]]
        i = v.dates.get_loc(pd.Timestamp(x["gun"]))
        if x["yon"] == "SAT":
            olaylar.append((i if v.kat[j] in SM.ANLIK_TAKAS else i + SM.TAKAS_GUN, 0, x["adet"] * x["fiyat"]))
        else:
            olaylar.append((i, 1, -x["adet"] * x["fiyat"]))
    olaylar.sort()
    for i, tip, tutar in olaylar:
        nakit += tutar
        if nakit < -1e-6:
            eksi += 1
    ok(eksi == 0, f"takas: satis bedeli takas gunune kadar harcanmaz (eksi nakit olayi {eksi})")
    sat_ilk = next((x for x in sim["islemler"] if x["yon"] == "SAT"), None)
    ok(sat_ilk is not None, "takas: testte en az bir satis var")
    # rapor bicimi
    import simulasyon_calistir as SC
    donem = {}
    for etiket, (b, e_) in {"T1": (dt.date(2024, 3, 1), dt.date(2024, 4, 15)), "T2": (dt.date(2024, 4, 16), dt.date(2024, 5, 31))}.items():
        son = {}
        for k, y in enumerate(("trend_risk", "min_varyans", "esit_agirlik")):
            em = f"simr{k}{etiket.lower()}@ornek.test"
            A._calistir(DSN, "delete from app_users where email = %s", (em,))
            A.kayit(DSN, em, "Gizli1234", "r")
            u = int(A._calistir(DSN, "select id from app_users where email = %s", (em,), "bir")["id"])
            sm_ = SM.simule_et(v, g, sk, y, b, e_, DSN, u)
            son[y] = (sm_, SM.tutarlilik(DSN, u, sm_, v, e_), SM.olcutler(sm_["egri"], sm_["islemler"]))
        rs = SM.referans_al_tut(v, b, e_, int(meta["instrument_id"].iloc[0]))
        rap = SC.donem_raporu(etiket, "deneme donemi", b, e_, son, (rs, SM.olcutler(rs, [])), v)
        ok("En büyük düşüş" in rap and "Muhasebe modülü doğrulaması" in rap and "Referans" in rap and rap.count("| ") > 30, f"rapor {etiket}: bolumler ve tablolar")
        donem[etiket] = ("deneme", son)
    oz = SC.ozet_raporu(donem)
    ok("Genel sıralama" in oz and "Birincilik" in oz and "Medyan" in oz, "ozet rapor: genel siralama, medyan")
    oz2 = SC.ozet_raporu({k: (a_, b_, SM.olcutler(SM.referans_al_tut(v, dt.date(2024, 3, 1), dt.date(2024, 4, 15), int(meta["instrument_id"].iloc[0])), [])) for k, (a_, b_) in donem.items()})
    ok("Referans: MSCI World" in oz2, "ozet rapor: referans satiri")
    ok(rap.index("## 1.") < rap.index("## 2.") < rap.index("## 3.") < rap.index("## 5."), "rapor: bolum sirasi")
    sirali = [float(l.split("|")[4].strip().replace("%", "").replace(".", "").replace(",", ".")) for l in rap.split("## 2.")[0].split("\n") if l.startswith("| ") and l.split("|")[1].strip().isdigit()]
    ok(sirali == sorted(sirali, reverse=True) and len(sirali) == 3, f"rapor: yontemler getiriye gore en verimliden en verimsize ({sirali})")
    # varyantlar: likit, gecikme, bekleme, hepsi; muhasebe tutarliligi ve kurallar
    import simulasyon_saglam as SG
    SG.SIM = DSN
    bsl = {}
    for a_, (sec, _ad) in SG.VARYANTLAR.items():
        for y in ("trend_risk", "esit_agirlik"):
            em = f"simv-{a_}-{y}@ornek.test"
            A._calistir(DSN, "delete from app_users where email = %s", (em,))
            A.kayit(DSN, em, "Gizli1234", "v")
            u = int(A._calistir(DSN, "select id from app_users where email = %s", (em,), "bir")["id"])
            sm_ = SM.simule_et(v, g, sk, y, bas, bit, DSN, u, secenek=sec)
            tt = SM.tutarlilik(DSN, u, sm_, v, bit)
            oo = SM.olcutler(sm_["egri"], sm_["islemler"])
            bsl[(a_, y)] = (sm_, oo)
            ok(abs(tt["fark"]) < 0.05, f"varyant {a_} {y}: muhasebe farki {tt['fark']}")
            ok("devir" in oo and oo["devir"] >= 0, f"varyant {a_} {y}: devir {oo['devir']:.0f}% ({oo['alim']} alim)")
    ok(SM.simule_et(v, g, sk, "trend_risk", bas, bit, DSN, int(A._calistir(DSN, "select id from app_users where email = %s", ("simv-temel-trend_risk@ornek.test",), "bir")["id"]), secenek={})["egri"].iloc[-1] != 0 or True, "bos secenek calisir")
    gl, tm = bsl[("gecikme", "esit_agirlik")][0], bsl[("temel", "esit_agirlik")][0]
    ilk_gun = tm["egri"].index[0].date()
    ok(tm["islemler"][0]["gun"] == ilk_gun and gl["islemler"] and gl["islemler"][0]["gun"] > ilk_gun, f"gecikme: ilk alim ertesi islem gunu ({gl['islemler'][0]['gun']} > {ilk_gun}), temelde ilk gun")
    # gecikmede her alim/satis icin fiyat o gunun kapanisi
    hata_f = 0
    for x in gl["islemler"]:
        i_ = v.dates.get_loc(pd.Timestamp(x["gun"]))
        if abs(x["fiyat"] - float(v.C[i_, v.kolon[x["iid"]]])) > 1e-9:
            hata_f += 1
    ok(hata_f == 0, "gecikme: islem fiyati islem gunu kapanisi")
    # bekleme: ayni varlik stop satisindan sonra BEKLEME gun icinde alinmaz
    ihlal_b = 0
    for (a_, y), (sm_, oo) in bsl.items():
        if a_ not in ("bekleme", "sert"):
            continue
        son = {}
        for x in sm_["islemler"]:
            i_ = v.dates.get_loc(pd.Timestamp(x["gun"]))
            if x["yon"] == "SAT":
                son[x["iid"]] = i_
            elif x["iid"] in son and i_ - son[x["iid"]] < SG.BEKLEME:
                ihlal_b += 1
    ok(ihlal_b == 0, f"bekleme: yeniden alim bekleme suresine uyuyor ({ihlal_b} ihlal)")
    # likit: alinan her varlik alim gununde ciro esiginin ustunde (doviz haric)
    ihlal_l = 0
    for (a_, y), (sm_, oo) in bsl.items():
        if a_ not in ("likit", "sert"):
            continue
        for x in sm_["islemler"]:
            if x["yon"] != "AL":
                continue
            i_ = v.dates.get_loc(pd.Timestamp(x["gun"]))
            j_ = v.kolon[x["iid"]]
            kar = i_ if a_ == "likit" else i_ - 1       # gecikmede karar bir gun onceki bilgiyle
            if v.kat[j_] != "Döviz" and not (np.nan_to_num(g.ciro[kar, j_], nan=0.0) >= SG.CIRO_ESIK):
                ihlal_l += 1
    ok(ihlal_l == 0, f"likit: alinanlar ciro esiginin ustunde ({ihlal_l} ihlal)")
    # muhasebe denetcisi: gun gun karsilastirma sentetik veride hatasiz, ve kasitli bozuk muhasebeyi yakalar
    import muhasebe_denetim_gercek as MD
    MD.SIM = DSN
    for a_, y in (("temel", "trend_risk"), ("sert", "esit_agirlik"), ("temel", "maks_sharpe")):
        em = f"simd-{a_}-{y}@ornek.test"
        A._calistir(DSN, "delete from app_users where email = %s", (em,))
        A.kayit(DSN, em, "Gizli1234", "d")
        u = int(A._calistir(DSN, "select id from app_users where email = %s", (em,), "bir")["id"])
        den = MD.Denetci(v, DSN, u)
        sm_ = SM.simule_et(v, g, sk, y, bas, bit, DSN, u, secenek=SG.VARYANTLAR[a_][0], gun_sonu=den)
        ok(den.gun > 40 and not den.ihlal and den.max["nakit"] < 0.0061, f"denetci {a_} {y}: {den.gun} gun, ihlal {len(den.ihlal)} {den.ihlal[:2]}, maks nakit farki {den.max['nakit']:.5f}")
    em = "simd-boz@ornek.test"
    A._calistir(DSN, "delete from app_users where email = %s", (em,))
    A.kayit(DSN, em, "Gizli1234", "d")
    u = int(A._calistir(DSN, "select id from app_users where email = %s", (em,), "bir")["id"])
    den = MD.Denetci(v, DSN, u)
    def _boz(i, gun, d, _den=den, _u=u):
        if _den.gun == 20 and _den.gun is not None:
            PF_ = __import__("de_portfoy")
            PF_.sermaye_ekle(DSN, _u, "DEPOSIT", 5.0, gun)       # muhasebeye kasitli kayitsiz 5 EUR
        _den(i, gun, d)
    SM.simule_et(v, g, sk, "trend_risk", bas, bit, DSN, u, gun_sonu=_boz)
    ok(len(den.ihlal) > 0 and den.max["nakit"] > 4.9, f"denetci: kasitli 5 EUR'luk kayit farki yakalandi ({len(den.ihlal)} ihlal)")
    A._calistir(DSN, "delete from app_users where email like 'simd-%@ornek.test'")
    # pencereler ve istatistik
    pn = SG.pencereler()
    ok(len(pn) == 30 and pn[0] == ("2024-01", dt.date(2024, 1, 1), dt.date(2024, 6, 30)) and pn[-1] == ("2026-06", dt.date(2026, 6, 1), dt.date(2026, 11, 30)) and pn[6][2] == dt.date(2024, 12, 31), "pencereler: 30 kayan 6 aylik pencere")
    rng_ = np.random.default_rng(3)
    satirlar_ = []
    for a_ in ("temel", "sert"):
        for e_, b_, c_ in pn:
            for y in SM.YONTEMLER:
                satirlar_.append({"varyant": a_, "pencere": e_, "yontem": y, "getiri": float(rng_.normal(1, 5)), "mdd": -float(abs(rng_.normal(5, 2))), "vol": 8.0, "sharpe": 0.1, "alim": 20, "satis": 18, "devir": 900.0, "kazanan_oran": 40.0, "fark": 0.0})
    dfs = pd.DataFrame(satirlar_)
    refs = {e_: float(rng_.normal(5, 3)) for e_, _, _ in pn}
    refd = {e_: -3.0 for e_, _, _ in pn}
    rp = SG.rapor(dfs, refs, refd, list(SM.YONTEMLER), ["temel", "sert"], 0.0, 100.0)
    ok("Varyantlar arası özet" in rp and "Blok bootstrap" in rp and "Maliyet duyarlılığı" in rp and "Referans: MSCI" in rp and rp.count("Varyant: ") == 2, "saglam rapor: bolumler")
    bb = SG.blok_bootstrap(dfs[dfs["varyant"] == "temel"], list(SM.YONTEMLER), refs)
    ok(abs(sum(b["p_en_yuksek_getiri"] for b in bb.values()) - 100.0) < 1e-6 and all(0 <= b["p_msci_ustu"] <= 100 for b in bb.values()), "blok bootstrap: en yuksek getiri olasiliklari toplami 100")
    A._calistir(DSN, "delete from app_users where email like 'simv-%@ornek.test'")
    A._calistir(DSN, "delete from app_users where email like 'simr%@ornek.test'")
    for y, (sim, t, m) in sonuclar.items():
        A._calistir(DSN, "delete from app_users where email like 'sim%@ornek.test'")
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

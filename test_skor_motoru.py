"""Faz 1 - skor motoru testleri. (1) Elle hesaplanmis ornekler, (2) Turkiye kodunun KENDISIYLE karsilastirma (../trendsurf-optima varsa;
fonksiyonlar ast ile cikarilip calistirilir, modul import edilmez), (3) bos/kisa veri. Ag ve veritabani gerekmez."""
import ast
import os
import random

import numpy as np
import pandas as pd

import skor_motoru as S

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# ---- (1) elle hesaplanmis degerler
ok(S.teknik_ayristirilmis(50, 12, 18) == (25, 24, 15), "teknik bilesenler: RSI 50 -> 25, getiri %12 -> 24, vol 18 -> 15")
ok(S.teknik_ayristirilmis(66, -3, 40) == (10, 4, 5) and S.teknik_ayristirilmis(20, -9, 80) == (0, 0, 0), "teknik bilesenler: ara ve en dusuk basamaklar")
ok(S.temel_ayristirilmis(pb=1.0, pe=10, dy=0.09) == (10, 8, 7) and S.temel_ayristirilmis(pb=2.0, pe=20, dy=0.05) == (5, 4, 3), "temel bilesenler")
ok(S.temel_ayristirilmis(pb=-1, pe=None, dy=None) == (0, 0, 0), "negatif/bos temel deger puan vermez")
ok(S.optima_score(50, 12, 18, True, 1.0, 10, 0.09) == 89.0 and S.optima_score(50, 12, 18, False) == min(100, round(64 * 100 / 75, 1)), "optima_score: temelli 64+25=89, temelsiz 64 x 100/75 normalize")
ok(S.get_signal(0.97, True) == "SAT" and S.get_signal(0.98, True) == "AL" and S.get_signal(1.02, False) == "TUT_IZLE" and S.get_signal(None, True) == "AL" and S.get_signal(None, None) == "TUT_IZLE", "sinyal: SAT (<0,98 x MA20) her seyden once, AL (trend-risk uygun), digeri TUT IZLE")
ok(S.trend_risk_uygun_mu(False, 5.0) and not S.trend_risk_uygun_mu(True, 5.0) and not S.trend_risk_uygun_mu(None, 5.0) and not S.trend_risk_uygun_mu(False, 0) and not S.trend_risk_uygun_mu(False, None), "trend-risk uygunlugu: 60g ortalama ustu ve 3A getiri > 0")
ok(S.vol_puani(10, (12, 20, 30)) == 15 and S.vol_puani(12, (12, 20, 30)) == 15 and S.vol_puani(20, (12, 20, 30)) == 10 and S.vol_puani(25, (12, 20, 30)) == 5 and S.vol_puani(31, (12, 20, 30)) == 0 and S.vol_puani(25) == 10, "volatilite puani: grup ici ceyreklik sira (<=q1 15, <=medyan 10, <=q3 5, ustu 0), esik yoksa sabit bant")
_o = [("A", float(v)) for v in range(1, 101)] + [("B", 1.0), ("B", 2.0)]
_e = S.vol_esiklerini_hesapla(_o)
ok(set(_e) == {"A"} and abs(_e["A"][1] - 50.5) < 1e-9, "esik hesabi: 5'ten az uyeli grup kaydedilmez, medyan dogru")
_ix = pd.date_range("2025-06-01", periods=130, freq="D")
_tg = S.trend_gostergeleri(pd.Series(np.linspace(100, 130, 130), index=_ix))
ok(_tg["sma60_alti"] is False and _tg["ret3m"] is not None and _tg["ret3m"] > 0 and S.trend_gostergeleri(pd.Series(np.linspace(100, 130, 130)))["ret3m"] is None, "trend gostergeleri: takvim gunu 3A getiri; tarih indeksi yoksa None")
ok([S.yas_kademesi(g) for g in (100, 259, 260, 519, 520, 779, 780, 2000)] == [0, 0, 1, 1, 2, 2, 3, 3] and S.yas_kademesi(0) is None, "yas kademeleri")
ok([S.yas_carpani(k) for k in (0, 1, 2, 3, None)] == [0.7, 0.8, 0.9, 1.0, 1.0], "yas carpanlari")
# hacim ve dusus duzeltmesi
c = pd.Series(np.linspace(100, 110, 30))
v_art = pd.Series([100.0] * 25 + [200.0] * 5)
ok(S.hacim_dd_duzeltmesi(c, v_art, "YUKSELIS")[:3] == (5, 0, "ARTIYOR"), "hacim artiyor + yukselis -> +5")
v_az = pd.Series([200.0] * 25 + [50.0] * 5)
ok(S.hacim_dd_duzeltmesi(c, v_az, "YUKSELIS")[0] == -10 and S.hacim_dd_duzeltmesi(c, v_az, "DUSUS")[0] == 2, "hacim azaliyor: yukselis -10, dusus +2")
dusus = pd.Series([100.0] * 10 + [25.0] * 15 + [24.0] * 5)
ok(S.hacim_dd_duzeltmesi(dusus, None, "DUSUS")[1] == -7, "maks. dusus < -%70 -> -7")
ok(S.hacim_dd_duzeltmesi(pd.Series([100.0] * 10 + [45.0] * 20), None, "DUSUS")[1] == -3, "maks. dusus < -%50 -> -3")
# ana islev
ok(S.hesapla(pd.Series([100.0] * 10))["durum"] == "yetersiz_veri", "22 gunden kisa seri: yetersiz veri")
r = S.hesapla(pd.Series(np.linspace(100, 130, 300)), pd.Series([1000.0] * 300), pe=10, pb=1.0, dy=0.05, has_fundamental=True)
beklenen = round(max(0, min(100, r["taban_skor"] + r["skor_duz"] + r["dd_duz"])) * 0.8, 1)
ok(r["durum"] == "ok" and r["yas_kademe"] == 1 and r["yas_carpan"] == 0.8 and r["skor"] == beklenen,
   f"ana islev: 300 gun -> kademe 1, carpan 0,8, skor {r['skor']} (beklenen {beklenen})")
r0 = S.hesapla(pd.Series(np.linspace(100, 140, 100)), pd.Series([1000.0] * 100))
ok(r0["veri_sinirli"] and r0["sinyal"] in ("TUT_IZLE", "SAT"), f"100 gun: veri sinirli, AL sinyali yok ({r0['sinyal']})")
rg = S.hesapla(pd.Series(np.linspace(100, 130, 300)), None, gecmis_gun=2500)
ok(rg["yas_kademe"] == 3 and rg["yas_carpan"] == 1.0 and rg["gecmis_gun"] == 2500, "gecmis_gun verilirse yas kademesi toplam gunden hesaplanir (300 gunluk seri, 2500 toplam -> kademe 3)")
ok(set(["rsi", "ret1m", "vol", "skor", "sinyal", "rsi_s", "mom_s", "vol_s", "macd", "pos52"]) <= set(r), "sonuc sozlugu beklenen alanlari icerir")

# ---- (2) Turkiye koduyla karsilastirma
TR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "trendsurf-optima")


def tr_fonk(dosya, ad, ekstra=None):
    kaynak = open(os.path.join(TR, dosya), encoding="utf-8").read()
    for dugum in ast.parse(kaynak).body:
        if isinstance(dugum, ast.FunctionDef) and dugum.name == ad:
            ns = {"pd": pd, "np": np}
            exec(compile(ast.Module([dugum], []), dosya, "exec"), ns)
            return ns[ad]
    raise KeyError(ad)


if os.path.exists(os.path.join(TR, "scoring.py")):
    import importlib.util
    spec = importlib.util.spec_from_file_location("tr_scoring", os.path.join(TR, "scoring.py"))
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)
    rnd = random.Random(1)
    uyumsuz = 0
    for _ in range(3000):
        rsi, ret, vol = rnd.uniform(0, 100), rnd.uniform(-40, 60), rnd.uniform(5, 90)
        hf = rnd.random() < 0.6
        pb, pe, dy = rnd.choice([None, rnd.uniform(-1, 8)]), rnd.choice([None, rnd.uniform(-5, 60)]), rnd.choice([None, rnd.uniform(0, 0.15)])
        if S.optima_score(rsi, ret, vol, hf, pb, pe, dy) != tr.optima_score(rsi, ret, vol, hf, pb, pe, dy):
            uyumsuz += 1
        ma20o, s60, r3 = rnd.choice([None, rnd.uniform(0.9, 1.1)]), rnd.choice([None, True, False]), rnd.choice([None, rnd.uniform(-20, 30)])
        tr_etiket = tr.get_signal(0, 0, 0, ma20_oran=ma20o, trend_uygun=tr.trend_risk_uygun_mu(s60, r3))[0]
        if {"SAT": "SAT", "AL": "AL", "TUT": "TUT_IZLE", "TUT İZLE": "TUT_IZLE"}[tr_etiket] != S.get_signal(ma20o, S.trend_risk_uygun_mu(s60, r3)):
            uyumsuz += 1
    ok(uyumsuz == 0, f"optima_score ve sinyal (SAT/AL/TUT IZLE): Turkiye scoring.py ile 3000 rastgele girdide birebir ({uyumsuz} uyumsuz)")
    # kategori ici volatilite: Turkiye esik hesabi ve puani
    rv = np.random.default_rng(7)
    tr_df = pd.DataFrame({"Kategori": rv.choice(["BIST", "KRIPTO"], 400), "Vol": rv.uniform(5, 90, 400), "Son_Fiyat": 1.0})
    tr_e = tr.vol_esiklerini_hesapla(tr_df)
    tr.vol_esiklerini_ayarla(tr_e)
    my_e = S.vol_esiklerini_hesapla(list(zip(tr_df["Kategori"], tr_df["Vol"])))
    ok(all(np.allclose(tr_e[(k, "")], my_e[k]) for k in my_e) and len(my_e) == 2, "volatilite esikleri (grup ceyrekleri) Turkiye ile ayni")
    fv = sum(tr._vol_puani(v, k) != S.vol_puani(v, my_e[k]) for k in ("BIST", "KRIPTO") for v in rv.uniform(3, 100, 500))
    ok(fv == 0, f"grup ici volatilite puani Turkiye ile 1000 degerde birebir ({fv} fark)")
    tr.vol_esiklerini_ayarla(None)
    # trend gostergeleri (hacim disi) Turkiye ile
    fg = 0
    for _ in range(150):
        n = int(rng0.integers(15, 400)) if (rng0 := np.random.default_rng(_)) is not None else 0
        ix = pd.date_range("2024-01-01", periods=n, freq="B")
        cl = pd.Series(100 * np.exp(np.cumsum(rng0.normal(0, 0.02, n))), index=ix)
        a, b = tr.trend_gostergeleri(cl), S.trend_gostergeleri(cl)
        if (a["SMA60_Alti"], a["Ret3M"], a["MA20_Oran"]) != (b["sma60_alti"], b["ret3m"], b["ma20_oran"]):
            fg += 1
    ok(fg == 0, f"trend gostergeleri (MA20 orani, 60g ortalama, 3A getiri) Turkiye scoring.trend_gostergeleri ile 150 rastgele seride birebir ({fg} fark)")
    ok(all(S.yas_kademesi(g) == tr.yas_kademesi("BIST", g) and S.yas_carpani(S.yas_kademesi(g)) == tr.yas_carpani(tr.yas_kademesi("BIST", g)) for g in range(1, 1500, 7)), "yas kademesi ve carpani Turkiye ile ayni")
    bd = tr.optima_score_breakdown(55, 7, 25, True, 1.2, 9, 0.05)
    ok((bd["RSI Bölgesi"], bd["Momentum"], bd["Volatilite"], bd["F/K"], bd["PD/DD"], bd["Temettü Verimi"]) == (25, 18, 10, 10, 8, 3) and S.teknik_ayristirilmis(55, 7, 25) == (25, 18, 10) and S.temel_ayristirilmis(1.2, 9, 0.05) == (10, 8, 3), "bilesen ayristirmasi Turkiye ile ayni")
    t_rsi, t_macd = tr_fonk("app.py", "calc_rsi"), tr_fonk("app.py", "calc_macd")
    t_hdd = tr_fonk("worker.py", "_hacim_dd_duzeltmesi")
    rng = np.random.default_rng(3)
    fark = 0
    for _ in range(200):
        n = int(rng.integers(5, 400))
        cl = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))))
        vo = pd.Series(rng.integers(0, 5000, n).astype(float))
        if t_rsi(cl) != S.calc_rsi(cl) or t_macd(cl) != S.calc_macd(cl):
            fark += 1
        ret1m = S.calc_ret1m(cl)
        trend = "YUKSELIS" if ret1m >= 0 else "DUSUS"      # worker, trendi ret1m'den turetir; ayni trendi vererek esikleri karsilastiriyoruz
        a, b = t_hdd(cl, vo, ret1m), S.hacim_dd_duzeltmesi(cl, vo, trend)[:2]
        if tuple(a) != tuple(b):
            fark += 1
    ok(fark == 0, f"RSI, MACD ve hacim/dusus duzeltmesi Turkiye kodu (app.py, worker.py) ile 200 rastgele seride birebir ({fark} fark)")
else:
    print("ATLANDI: Turkiye deposu bulunamadi, karsilastirma testleri calistirilmadi")

# donmus seri: 20 gun ayni kapanis + hacim 0 -> skor uretilmez (BBZA, 26.12.2026)
_ix = pd.bdate_range("2026-06-01", periods=80)
_c = pd.Series([30 + i * .05 for i in range(55)] + [33.4] * 25, index=_ix)
_v = pd.Series([1000.0] * 55 + [0.0] * 25, index=_ix)
ok(S.hesapla(_c, _v)["durum"] == "donuk" and "skor" not in S.hesapla(_c, _v), "donmus seri: durum 'donuk', skor yok")
ok(S.hesapla(_c, _v + 1)["durum"] == "ok" and S.hesapla(_c, None)["durum"] == "ok" and S.hesapla(_c, _v * float("nan"))["durum"] == "ok", "hacim varsa ya da bilinmiyorsa (doviz) donuk sayilmaz")
ok(S.hesapla(_c.iloc[:74], _v.iloc[:74])["durum"] == "ok", "19 gun ayni kapanis donuk sayilmaz")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

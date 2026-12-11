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
ok(S.get_signal(85, 50, "YUKSELIS") == "GUCLU_AL" and S.get_signal(85, 70, "YUKSELIS") == "KADEMELI_AL" and S.get_signal(30, 50, "DUSUS") == "NET_SAT" and S.get_signal(30, 50, "YUKSELIS") == "TUT_IZLE", "sinyal etiketleri")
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
ok(r0["veri_sinirli"] and r0["sinyal"] in ("TUT_IZLE", "NET_SAT", "KADEMELI_SAT"), f"100 gun: veri sinirli, AL sinyali yok ({r0['sinyal']})")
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
        trend = rnd.choice(["YUKSELIS", "DUSUS"])
        sk = rnd.uniform(0, 100)
        if S.get_signal(sk, rsi, trend) != tr.get_signal(sk, rsi, trend)[0].replace("Ü", "U").replace("İ", "I").replace("Ç", "C").replace(" ", "_").replace("KADEMELİ", "KADEMELI"):
            uyumsuz += 1
    ok(uyumsuz == 0, f"optima_score ve sinyal: Turkiye scoring.py ile 3000 rastgele girdide birebir ({uyumsuz} uyumsuz)")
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

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

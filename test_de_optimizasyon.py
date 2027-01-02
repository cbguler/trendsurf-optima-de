"""de_optimizasyon testleri: sentetik evren + Turkiye yer_sayilari ile karsilastirma."""
import datetime as dt
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

import de_optimizasyon as O

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


GUN = dt.date(2026, 12, 11)


def satir(tick, kat, fiyat, ret3m=10.0, vol=20.0, sma60_alti=False, ma20=1.02, ciro=50000.0, tarih=GUN, sinirli=False, guvenilir=True, bayat=False):
    return dict(instrument_id=abs(hash(tick)) % 10**6, Ticker=tick, Ad=tick, Kategori=kat, Son_Fiyat=fiyat, Skor=60.0, RSI=50.0, Ret1M=1.0,
                Ret3M=ret3m, Vol=vol, SMA60_Alti=sma60_alti, MA20_Oran=ma20, Veri_Sinirli=sinirli, bayat=bayat, fiyat_tarihi=tarih,
                ort_ciro=ciro, guvenilir=guvenilir)


def evren(rows):
    return pd.DataFrame(rows)


# yer_sayilari: Turkiye ile ayni algoritma (kategori adlari farkli olsa da sayilar ayni olmali)
tr_yol = "/home/claude/trendsurf-optima/portfoy_optimizasyon.py"
tr_ok = False
if os.path.exists(tr_yol):
    try:
        sys.path.insert(0, os.path.dirname(tr_yol))
        spec = importlib.util.spec_from_file_location("tr_opt", tr_yol)
        TR = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(TR)
        tr_ok = True
    except Exception as e:
        print("ATLANDI (Turkiye modulu yuklenemedi):", str(e)[:80])
if tr_ok:
    fark = 0
    for w in ({"A": .35, "B": .3, "C": .15, "D": .1, "E": .1}, {"A": .08, "B": .6, "C": .1, "D": .2, "E": .02}, {"A": 1, "B": 1, "C": 1}):
        for n in range(1, 31):
            if TR.yer_sayilari(w, n) != O.yer_sayilari(w, n):
                fark += 1
    ok(fark == 0, "yer_sayilari: Turkiye ile 90 durumda birebir ayni")
for p, a in O.RISK_AGIRLIK.items():
    ok(abs(sum(a.values()) - 1.0) < 1e-9, f"risk profili '{p}' agirliklari %100")
y = O.yer_sayilari(O.RISK_AGIRLIK["Orta"], 10)
ok(sum(y.values()) == 10 and y == {"Nakit": 1, "Tahvil": 1, "ETF": 1, "ETC": 2, "Hisse": 3, "Kripto": 1, "Döviz": 1}, f"Orta profil 10 varlik yer dagilimi (doviz %5 eklendi): {y}")

# havuz suzgeci
d = evren([satir("OK1", "Hisse", 50, ret3m=20), satir("SAT1", "Hisse", 50, ma20=0.97), satir("DUS1", "Hisse", 50, sma60_alti=True),
           satir("NEG1", "Hisse", 50, ret3m=-1), satir("YENI1", "Hisse", 50, sinirli=True), satir("BAYAT1", "Hisse", 50, tarih=GUN - dt.timedelta(days=20)),
           satir("SUZ1", "Hisse", 50, ciro=500.0), satir("GUV1", "Hisse", 50, guvenilir=False), satir("BAYR1", "Hisse", 50, bayat=True),
           satir("BILMEZ1", "Hisse", 50, ret3m=None), satir("MA0", "Hisse", 50, ma20=None)])
h = O.havuz(d, "Hisse", GUN)
ok(list(h["Ticker"]) == ["OK1", "MA0"] or list(h["Ticker"]) == ["MA0", "OK1"] or set(h["Ticker"]) == {"OK1", "MA0"},
   f"havuz: SAT, SMA60 alti, Ret3M<=0, sinirli, bayat, dusuk ciro, guvenilmez, bilinmeyen elenir (kalan: {sorted(h['Ticker'])})")
ok(set(h["Ticker"]) == {"OK1", "MA0"}, "MA20 orani bilinmiyorsa SAT kurali uygulanmaz (Turkiye ile ayni)")

# siralama ve puan
d = evren([satir("A", "Hisse", 10, ret3m=30, vol=10), satir("B", "Hisse", 10, ret3m=10, vol=10), satir("C", "Hisse", 10, ret3m=20, vol=10)])
h = O.havuz(d, "Hisse", GUN)
ok(list(h["Ticker"]) == ["A", "C", "B"] and list(h["_tr"]) == [100.0, 66.7, 33.3], f"_m sirasi ve Trend-Risk puani: {list(h['_tr'])}")

# optimizasyon: tam adet, kesirli kripto, yedek nakit, artan bakiye
rows = []
for i in range(6):
    rows.append(satir(f"H{i}", "Hisse", 40 + i * 7, ret3m=30 - i))
for i in range(3):
    rows.append(satir(f"T{i}", "Tahvil", 90 + i, ret3m=3 - i * .5, vol=3))
rows += [satir("N1", "Nakit", 110, ret3m=0.6, vol=0.2), satir("N2", "Nakit", 100, ret3m=0.5, vol=0.2)]
rows += [satir("G1", "ETC", 55, ret3m=8), satir("E1", "ETF", 70, ret3m=9), satir("E2", "ETF", 65, ret3m=7)]
rows += [satir("BTC", "Kripto", 87000.0, ret3m=15, vol=45), satir("DOGE", "Kripto", 0.31, ret3m=12, vol=80)]
rows += [satir("EURAUD", "Döviz", 1 / 1.6561, ret3m=2.5, vol=6, ciro=None)]
d = evren(rows)
s = O.optimize(d, 10000.0, O.RISK_AGIRLIK["Orta"], 10, GUN)
sec = {r["ticker"]: r for r in s["secilenler"]}
ok(len(s["secilenler"]) == 10, f"10 varlik secildi ({len(s['secilenler'])})")
ok(sum(r["gercek"] for r in s["secilenler"]) <= 10000.0 + 1e-6 and abs(sum(r["gercek"] for r in s["secilenler"]) + s["kalan_butce"] - 10000.0) < 0.05,
   f"toplam harcama + kalan = butce ({sum(r['gercek'] for r in s['secilenler']):.2f} + {s['kalan_butce']:.2f})")
ok(all(isinstance(r["miktar"], int) and r["miktar"] >= 1 for r in s["secilenler"] if not r["kesirli"]), "tam adetli varliklarda miktar tam sayi >= 1")
btc = [r for r in s["secilenler"] if r["cat"] == "Kripto"][0]
ok(btc["kesirli"] and abs(btc["miktar"] * btc["fiyat"] - 1000.0) < 1.0 and btc["gercek"] == 1000.0, f"kripto kesirli miktar: {btc['miktar']} adet = {btc['gercek']} EUR")
ok(all(r["gercek"] <= r["fiyat"] * r["miktar"] + 0.01 for r in s["secilenler"]), "gercek tutar = fiyat x miktar")
# deterministik
ok([r["ticker"] for r in O.optimize(d, 10000.0, O.RISK_AGIRLIK["Orta"], 10, GUN)["secilenler"]] == [r["ticker"] for r in s["secilenler"]], "ayni girdi ayni sonuc")
# pahali varlik atlanir
d2 = evren([satir("PAHALI", "Hisse", 5000, ret3m=50), satir("UCUZ", "Hisse", 20, ret3m=5)])
s2 = O.optimize(d2, 1000.0, {"Hisse": 1.0}, 2, GUN)
ok([r["ticker"] for r in s2["secilenler"]] == ["UCUZ"], "payina dusen tutardan pahali hisse atlanir")
# dolmayan yer nakitle
d3 = evren([satir("H0", "Hisse", 30, ret3m=10), satir("N1", "Nakit", 100, ret3m=0.6, vol=0.2)])
s3 = O.optimize(d3, 1000.0, {"Hisse": 0.5, "Tahvil": 0.5}, 2, GUN)
ok(s3["nakit_yedek"] == 1 and any(r["yedek_nakit"] for r in s3["secilenler"]) and s3["elenen"] == ["Tahvil"], f"bos tahvil yeri nakit ETF ile dolar (elenen: {s3['elenen']})")
ok(O.optimize(d3, 0, {"Hisse": 1.0}, 2, GUN)["secilenler"] == [] and O.optimize(d3, 1000, {"Hisse": 1.0}, 0, GUN)["secilenler"] == [], "butce 0 / 0 varlik: bos sonuc")
ok(O.en_yeni_gun(evren([satir("X", "Hisse", 1, tarih=GUN), satir("Y", "Hisse", 1, tarih=None)])) == GUN and O.en_yeni_gun(evren([])) is None, "en_yeni_gun: bos/NaN tarihler yok sayilir")

# ---- Optimal Dagilim (kuresel) ve Kategorik Dagilim (kategori_guvenceli)
def ssatir(tick, kat, fiyat, skor=70.0, ret1m=2.0, ret3m=10.0, sma60_alti=False, ma20=1.02):
    r = satir(tick, kat, fiyat, ret3m=ret3m, sma60_alti=sma60_alti, ma20=ma20)
    r["Skor"], r["Ret1M"] = skor, ret1m
    return r


SK = [ssatir(f"H{i}", "Hisse", 20, skor=90 - i) for i in range(8)] + [ssatir(f"E{i}", "ETF", 30, skor=80 - i) for i in range(4)] + \
     [ssatir("T0", "Tahvil", 40, skor=65), ssatir("K0", "Kripto", 0.5, skor=75)]
dsk = evren(SK)
agirl = {"Hisse": 0.5, "ETF": 0.3, "Tahvil": 0.1, "Kripto": 0.1}
sk = O.optimize(dsk, 10000.0, agirl, 10, GUN, "kuresel")
yer = {}
for r in sk["secilenler"]:
    yer[r["cat"]] = yer.get(r["cat"], 0) + 1
ok(sk["strateji"] == "kuresel" and yer == {"Hisse": 5, "ETF": 3, "Tahvil": 1, "Kripto": 1}, f"kuresel: kategori yer sayisi risk agirligini izler ({yer})")
ok(sum(r["gercek"] for r in sk["secilenler"]) <= 10000.0 + 1e-6 and all(r["tr_puan"] is None for r in sk["secilenler"]), "kuresel: butce asilmaz, Trend-Risk puani yok")
ok([(-round(r["skor"], 1), r["ticker"]) for r in sk["secilenler"]] == sorted((-round(r["skor"], 1), r["ticker"]) for r in sk["secilenler"]), "kuresel: tablo skor azalan, esitte Ticker artan")
kr = [r for r in sk["secilenler"] if r["cat"] == "Kripto"][0]
ok(kr["kesirli"] and kr["miktar"] > 1 and abs(kr["gercek"] - kr["miktar"] * 0.5) < 0.01, "kuresel: kripto kesirli miktar")
# elemeler: dusuk skor, negatif 1A, SAT, goreli dusus trendi
d_el = evren([ssatir(f"A{i}", "Hisse", 20, ret3m=10.0 + i) for i in range(6)] + [ssatir("DUSUK", "Hisse", 20, skor=59.9), ssatir("NEG1A", "Hisse", 20, ret1m=-0.1),
              ssatir("SAT", "Hisse", 20, ma20=0.97), ssatir("TREND", "Hisse", 20, ret3m=-5.0, sma60_alti=True), ssatir("TREND_USTU", "Hisse", 20, ret3m=-5.0, sma60_alti=False)])
se = O.optimize(d_el, 10000.0, {"Hisse": 1.0}, 20, GUN, "kuresel")
tk = {r["ticker"] for r in se["secilenler"]}
ok(tk == {f"A{i}" for i in range(6)}, f"kuresel elemeleri: skor<60, 1A<=0, SAT ve TUT disarida ({sorted(tk)})")
ok(se["trend_elenen"] == {"Hisse": 1} and se["sat_elenen"] == {"Hisse": 1}, "kuresel: elenen adetleri sayilir")
# kategorik: aday olan her kategoriye yer
dk = evren([ssatir(f"H{i}", "Hisse", 20, skor=95 - i) for i in range(6)] + [ssatir("E0", "ETF", 30, skor=61), ssatir("T0", "Tahvil", 40, skor=62), ssatir("K0", "Kripto", 0.5, skor=63)])
kg = O.optimize(dk, 10000.0, {"Hisse": 0.9, "ETF": 0.04, "Tahvil": 0.03, "Kripto": 0.03}, 8, GUN, "kategori_guvenceli")
yk = {}
for r in kg["secilenler"]:
    yk[r["cat"]] = yk.get(r["cat"], 0) + 1
ok(yk.get("ETF") == 1 and yk.get("Tahvil") == 1 and yk.get("Kripto") == 1 and sum(yk.values()) <= 8 and yk.get("Hisse", 0) >= 2, f"kategorik: her adayli kategori yer alir ({yk})")
kg2 = O.optimize(dk, 10000.0, {"Hisse": 0.9, "ETF": 0.04, "Tahvil": 0.03, "Kripto": 0.03}, 2, GUN, "kategori_guvenceli")
ok(len(kg2["secilenler"]) == 2 and {r["cat"] for r in kg2["secilenler"]} == {"Hisse", "Kripto"}, "kategorik: kategori sayisi > varlik sayisi: en iyi adayi en yuksek skorlu kategoriler")
# dagitici
ok(O.optimize(dsk, 10000.0, agirl, 10, GUN)["strateji"] == "trend_risk" and O.optimize(dsk, 10000.0, agirl, 10, GUN, "gecersiz")["strateji"] == "trend_risk", "varsayilan ve gecersiz strateji: trend_risk")
ok(O.optimize(dsk, 0, agirl, 10, GUN, "kuresel")["secilenler"] == [] and O.optimize(dsk, 1000, agirl, 0, GUN, "kategori_guvenceli")["secilenler"] == [], "skor stratejileri: butce 0 / 0 varlik bos")
ok(O.optimize(evren([ssatir("X", "Hisse", 20, skor=10)]), 1000.0, {"Hisse": 1.0}, 3, GUN, "kuresel")["secilenler"] == [], "kuresel: hic aday yoksa bos")
dp = evren([ssatir("PAHALI", "Hisse", 5000, skor=95), ssatir("UCUZ", "Hisse", 20, skor=70)])
ok([r["ticker"] for r in O.optimize(dp, 1000.0, {"Hisse": 1.0}, 2, GUN, "kuresel")["secilenler"]] == ["UCUZ"], "kuresel: payina dusen tutardan pahali varlik elenir")
# Trend-Risk puani: tum liste icin, havuz() ile ayni formul (Ret3M / max(Vol, 1) yuzdeligi, en iyi 100)
_p = O.trend_risk_puani(pd.Series([10.0, 5.0, -4.0, None]), pd.Series([20.0, 5.0, 10.0, 10.0]))
ok(list(_p.iloc[:3]) == [66.7, 100.0, 33.3] and pd.isna(_p.iloc[3]), f"trend_risk_puani: sira ve bilinmeyen getiri NaN: {list(_p)}")
ok(float(O.trend_risk_puani(pd.Series([2.0]), pd.Series([None])).iloc[0]) == 100.0, "trend_risk_puani: tek varlik 100, vol bilinmiyorsa 30 varsayilir")
_u = O.trend_risk_puani(pd.Series([10.0, 5.0, -4.0, 8.0]), pd.Series([20.0, 5.0, 10.0, 10.0]), uygun=pd.Series([True, True, False, True]))
ok(list(_u.iloc[[0, 1, 3]]) == [33.3, 100.0, 66.7] and pd.isna(_u.iloc[2]), f"trend_risk_puani(uygun): yuzdelik yalniz uygunlar arasinda, digerleri NaN: {list(_u)}")
# Doviz (13.12.2026): kategori, kur -> 1 birim XXX fiyati (EUR), likidite muafiyeti, tam adet, risk payi
import de_kategori as _K
ok(_K.kategori("FX", None, "USD/EUR", "EUR")[0] == "Döviz" and _K.kategori("FX", None, "JPY/EUR", "EUR")[0] == "Döviz", "kategori: FX enstrumani (para birimi EUR) 'Doviz'")
ok(_K.kategori("CS", "X", "Corp", "USD")[0] is None, "kategori: EUR disi hisse yine alinmaz")
ok({r: round(O.RISK_AGIRLIK[r]["Döviz"], 4) for r in O.RISK_AGIRLIK} == {"Çok Düşük": 0.1, "Düşük": 0.075, "Orta": 0.05, "Yüksek": 0.04, "Çok Yüksek": 0.025}, "doviz payi: 10 / 7,5 / 5 / 4 / 2,5")
for _r, _a in O.RISK_AGIRLIK.items():
    _e = O._ESKI_AGIRLIK[_r]; _k = [c for c in _e if _e[c] > 0]
    ok(all(abs(_a[c] / _a[_k[0]] - _e[c] / _e[_k[0]]) < 1e-4 for c in _k), f"'{_r}': eski kategorilerin birbirine orani degismedi")
_ham = pd.DataFrame({"instrument_id": [1, 2], "mnemonic": ["USDEUR", "JPYEUR"], "name": ["USD/EUR", "JPY/EUR"], "instrument_type": ["FX", "FX"], "product_group_desc": [None, None],
                     "currency": ["EUR", "EUR"], "son_fiyat": [0.8, 0.00625]})
_ev = O.evren_hazirla(_ham)
ok(list(_ev["Kategori"]) == ["Döviz", "Döviz"] and abs(_ev["Son_Fiyat"].iloc[0] - 0.8) < 1e-9 and abs(_ev["Son_Fiyat"].iloc[1] - 0.00625) < 1e-9, f"evren_hazirla: doviz fiyati (zaten avro) degismeden gecer: {list(_ev['Son_Fiyat'])}")
_fx = [r for r in s["secilenler"] if r["cat"] == "Döviz"]
ok(len(_fx) == 1 and not _fx[0]["kesirli"] and isinstance(_fx[0]["miktar"], int) and _fx[0]["miktar"] >= 1, f"doviz secildi, tam adet, hacimsiz oldugu halde likidite suzgecine takilmadi: {_fx and (_fx[0]['miktar'], _fx[0]['gercek'])}")
ok(len(O.havuz(evren([satir("USDEUR", "Döviz", 0.8, ret3m=2, vol=6, ciro=None), satir("HIS", "Hisse", 50, ciro=None)]), "Döviz", GUN)) == 1
   and len(O.havuz(evren([satir("HIS", "Hisse", 50, ciro=None)]), "Hisse", GUN)) == 0, "likidite suzgeci yalniz doviz icin muaf")

# ---- klasik yontemler (Maksimum Sharpe, Risk paritesi, Minimum varyans, Esit agirlik) ve Saf Optima
import numpy as _np
import de_simulasyon as _SM
ok(_SM.agirliklar is O.agirliklar and _SM._sinirla is O._sinirla, "klasik yontemlerin agirlik hesabi simulasyonla ortak (ayni fonksiyon)")
ok(O.VARSAYILAN_STRATEJI == O.DENGELI == O.STRATEJILER[0] and O.STRATEJILER[:2] == (O.DENGELI, O.ENDEKS) and len(O.STRATEJILER) == 10 and set(O.KLASIK) <= set(O.STRATEJILER), "urun varsayilani: Dengeli Sepet (listenin ilki), ardindan Dunya Endeksi, toplam on yontem")
ok(O.SIM_YONTEMLER == ("trend_risk", "esit_agirlik", "maks_sharpe", "risk_paritesi", "min_varyans", "kuresel", "optima_skor", "kategori_guvenceli") and O.STRATEJILER[2:] == O.SIM_YONTEMLER, "yontem sirasi: 2.01.2027 al-ve-tut calismasinda 12 aylik ortalama getiriye gore en yuksekten en dusuge; simulasyon yalniz varlik secen 8 yontemi calistirir")
import de_auth as _AU
import de_sim_veri as _SVR
ok(set(_AU.STRATEJILER) == set(O.STRATEJILER) and O.ENDEKS_ISIN == _SVR.ISIN_MSCI, "hesap tercihleri butun yontemleri tanir; fon simulasyondaki kiyasla ayni")
# Dunya Endeksi: tek fon, tam adet; sinyal/skor/risk/varlik sayisi etkilemez
_eg = dt.date(2026, 12, 30)
_ed = pd.DataFrame({"instrument_id": [1, 2], "isin": [O.ENDEKS_ISIN, "XX"], "Ticker": ["EUNL", "ZZZ"], "Ad": ["MSCI World", "Diger"], "Kategori": ["ETF", "ETF"], "Son_Fiyat": [133.38, 10.0], "fiyat_tarihi": [_eg, _eg],
                    "Skor": [10.0, 99.0], "RSI": [50.0, 50.0], "Ret1M": [-5.0, 9.0], "Ret3M": [-9.0, 30.0], "sinyal": ["AL", "AL"]})
_e = O.optimize(_ed, 500.0, O.RISK_AGIRLIK["Orta"], 5, dt.date(2026, 12, 31), O.ENDEKS)
ok([(r["ticker"], r["miktar"], r["gercek"], r["agirlik"]) for r in _e["secilenler"]] == [("EUNL", 3, 400.14, 1.0)] and _e["kalan_butce"] == 99.86, "500 EUR: 3 adet, kalan nakit; dusuk skor secimi etkilemez")
_e2 = O.optimize(_ed, 500.0, O.RISK_AGIRLIK["Çok Düşük"], 30, dt.date(2026, 12, 31), O.ENDEKS)
ok(_e2["secilenler"] == _e["secilenler"], "risk profili ve varlik sayisi sonucu degistirmez")
_e = O.optimize(_ed, 100.0, O.RISK_AGIRLIK["Orta"], 5, dt.date(2026, 12, 31), O.ENDEKS)
ok(_e["secilenler"] == [] and _e["asgari"] == 133.38, "butce bir adede yetmezse bos ve asgari tutar")
ok(O.optimize(_ed, 500.0, O.RISK_AGIRLIK["Orta"], 5, dt.date(2027, 1, 20), O.ENDEKS)["secilenler"] == [] and O.optimize(_ed.iloc[1:], 500.0, O.RISK_AGIRLIK["Orta"], 5, _eg, O.ENDEKS)["secilenler"] == [], "eski fiyat ya da fon yoksa oneri yok")
ok(O.yontem_haritasi(_ed, 500.0, 5, _eg, O.ENDEKS, O.RISK_AGIRLIK["Orta"]) == {}, "varlik sayfalari: endekste ozel sutun yok, Trend-Risk kullanilir")
# Butun stratejiler: oneride AL disinda varlik olamaz (skor_motoru.get_signal ile ayni kosul)
import skor_motoru as S
_rg, _U = np.random.default_rng(11), []
for _i in range(160):
    _kt = ("Hisse", "ETF", "Tahvil", "Nakit", "ETC", "Kripto")[_i % 6]
    _sm, _r3, _ma = bool(_rg.integers(0, 2)), float(_rg.normal(3, 12)), float(_rg.normal(1.0, .03))
    _x = ssatir(f"R{_i}", _kt, float(_rg.uniform(5, 90)), skor=float(_rg.uniform(60, 95)), ret1m=float(_rg.uniform(.1, 9)), ret3m=_r3, sma60_alti=_sm, ma20=_ma)
    _x["sinyal"] = S.get_signal(_ma, S.trend_risk_uygun_mu(_sm, _r3)); _U.append(_x)
_ud, _gor = evren(_U), {}
for _s in ("trend_risk", "kuresel", "kategori_guvenceli", "optima_skor"):
    for _r in O.RISK_AGIRLIK:
        for _k in (3, 10, 30):
            for _x in O.optimize(_ud, 5000.0, O.RISK_AGIRLIK[_r], _k, GUN, _s)["secilenler"]:
                _gor.setdefault(_s, set()).add(_x["sinyal"])
ok(_gor == {k: {"AL"} for k in ("trend_risk", "kuresel", "kategori_guvenceli", "optima_skor")}, f"Trend-Risk, Optimal, Kategorik, Saf Optima: 60 durumda oneride yalniz AL ({_gor})")
_hs = evren([ssatir("S1", "Hisse", 20, ma20=.9), ssatir("S2", "Nakit", 20, ma20=.9)])
ok(all(O.optimize(_hs, 1000.0, O.RISK_AGIRLIK["Orta"], 5, GUN, _s)["secilenler"] == [] for _s in ("trend_risk", "kuresel", "kategori_guvenceli", "optima_skor")), "butun adaylar SAT ise oneri bos, hata yok")
# Dengeli Sepet: farkli varlik turleri, yalniz AL sinyalliler
ok(O.VARSAYILAN_BUTCE == 1000 and O.VARSAYILAN_STRATEJI == O.DENGELI and set(O.DENGELI_PAY) == set(O.DENGELI_GECMIS) == set(O.RISK_AGIRLIK) and all(abs(sum(w.values()) - 1) < 1e-9 for w in O.DENGELI_PAY.values()), "dengeli: varsayilan strateji; her risk basamaginin payi (toplam 1) ve gecmisi var")
ok([O.DENGELI_PAY[r]["h"] for r in O.RISK_AGIRLIK] == [.2, .4, .6, .75, .9] and all(list(O.DENGELI_GECMIS[r]) == list(range(2, len(O.dengeli_adaylar(r)) + 1)) for r in O.RISK_AGIRLIK), "dengeli: risk arttikca hisse payi artar; her varlik sayisinin gecmisi var")
_df_ = {"EUNL": (133.38, "ETF"), "XEON": (151.32, "Nakit"), "4GLD": (106.99, "ETC"), "EUNM": (52.66, "ETF"), "EUN5": (117.71, "Tahvil"), "IQQ6": (23.6, "ETF"), "EUNH": (106.35, "Tahvil"), "EXSA": (65.55, "ETF"), "IUS3": (102.86, "ETF")}


def _dveri(**sin):
    return pd.DataFrame([{"instrument_id": i, "isin": O.DENGELI_FON[k][0], "Ticker": k, "Ad": k, "Kategori": c, "Son_Fiyat": f, "fiyat_tarihi": _eg, "sinyal": sin.get("G" if k == "4GLD" else k, "AL"), "Skor": 5.0} for i, (k, (f, c)) in enumerate(_df_.items())]
                        + [{"instrument_id": 99, "isin": "XX", "Ticker": "ZZZ", "Ad": "Diger", "Kategori": "ETF", "Son_Fiyat": 1.0, "fiyat_tarihi": _eg, "sinyal": "AL", "Skor": 99.0}])


_dd = _dveri()
_bugun = _dveri(G="SAT", EUNM="TUT_IZLE")                                   # 30.12.2026 gercek sinyalleri
_dop = lambda b, r, k=5, d=_dd, g=_eg: O.optimize(d, float(b), O.RISK_AGIRLIK[r], k, g, O.DENGELI)
_say = lambda s: len(s["secilenler"])
_ad = lambda s: [(r["ticker"], r["miktar"]) for r in s["secilenler"]]
ok(_ad(_dop(1000, "Orta")) == [("EUNL", 3), ("XEON", 1), ("4GLD", 2), ("EUNM", 2), ("EUN5", 1)] and _dop(1000, "Orta")["bekleyen"] == {}, "dengeli: hepsi AL iken 1000 EUR, Orta, 5 varlik")
_b = _dop(1000, "Orta", 5, _bugun)
ok(sorted(_ad(_b)) == [("EUN5", 1), ("EUNH", 1), ("EUNL", 4), ("IQQ6", 3), ("XEON", 1)] and _b["bekleyen"] == {"a": [("4GLD", "SAT")]} and _b["nakit_bekleyen"] == 0, "dengeli: SAT veren altin ve TUT veren EUNM girmez, yerlerine AL verenler; altin bekleyen olarak bildirilir")
ok(abs({r["ticker"]: r["agirlik"] for r in _b["secilenler"]}["XEON"] - (.2 + .2 / 3)) < 1e-9 and abs(sum(r["agirlik"] for r in _b["secilenler"]) - 1) < 1e-9, "dengeli: bekleyen pay para piyasasina eklenir, hisse payi buyumez")
_sin = ("AL", "SAT", "TUT_IZLE", None)
_rs = np.random.default_rng(7)
_ok = True
for _ in range(400):
    _v = _dveri(**{k: _sin[_rs.integers(0, 4)] for k in ("EUNL", "XEON", "G", "EUNM", "EUN5", "IQQ6", "EUNH", "EXSA", "IUS3")})
    _r, _k, _b2 = list(O.RISK_AGIRLIK)[_rs.integers(0, 5)], int(_rs.integers(2, 12)), float(_rs.choice([150, 500, 1000, 5000, 50000]))
    _s = _dop(_b2, _r, _k, _v)
    _t = sum(r["gercek"] for r in _s["secilenler"])
    _ok &= all(r["sinyal"] == "AL" for r in _s["secilenler"]) and _say(_s) <= _k and _t <= _b2 + .005 and abs(_s["kalan_butce"] + _t - _b2) < .011 and sum(r["agirlik"] for r in _s["secilenler"]) <= 1 + 1e-9
    _h = sum(r["gercek"] for r in _s["secilenler"] if O.DENGELI_FON[r["fon"]][1] == "h") / _b2
    _ok &= _b2 < 50000 or _h <= O.DENGELI_PAY[_r]["h"] + .01 or _k == 2
ok(_ok, "dengeli: rastgele 400 sinyal/risk/sayi/butce durumunda oneride AL disinda varlik yok; sayi ve butce asilmaz; bekleme yuzunden hisse payi artmaz")
_x = _dop(1000, "Orta", 5, _dveri(G="SAT", XEON="TUT_IZLE"))
ok(abs(_x["nakit_bekleyen"] - .2) < 1e-9 and "XEON" not in [t for t, _ in _ad(_x)], "dengeli: para piyasasi fonu da AL degilse bekleyen pay nakitte durur")
_y = _dop(1000, "Orta", 5, _dveri(**{k: "SAT" for k in ("EUNL", "XEON", "G", "EUNM", "EUN5", "IQQ6", "EUNH", "EXSA", "IUS3")}))
ok(_say(_y) == 0 and not _y["al_var"] and _y["asgari"] is None and _y["kalan_butce"] == 1000, "dengeli: hicbir fon AL degilse oneri yok")
ok([_say(_dop(5000, "Orta", k)) for k in range(2, 10)] == list(range(2, 10)) and _say(_dop(5000, "Orta", 30)) == 9, "dengeli: varlik sayisi kaydiricisi 2'den 9'a kadar birebir uygulanir")
ok({r["ticker"]: round(r["agirlik"], 3) for r in _dop(5000, "Orta", 2)["secilenler"]} == {"EUNL": .6, "XEON": .4}, "dengeli 2 varlik: yer almayan altinin payi para piyasasina gecer")
ok(_dop(300, "Çok Düşük")["sapma"] > .10 and _dop(50000, "Çok Düşük")["sapma"] < .01, "dengeli: kucuk butcede risk payindan sapma bildirilir")
ok(_say(_dop(20, "Orta")) == 0 and _dop(20, "Orta")["asgari"] == 23.6, "dengeli: butce hicbir fona yetmiyorsa en ucuz AL fonunun fiyati bildirilir")
ok(_say(_dop(1000, "Orta", 5, _dd, dt.date(2027, 1, 20))) == 0, "dengeli: fiyatlar eskiyse oneri yok")
_es = _ed.copy(); _es["sinyal"] = "SAT"
_e2 = O.optimize(_es, 1000.0, O.RISK_AGIRLIK["Orta"], 5, _eg, O.ENDEKS)
ok(_e2["secilenler"] == [] and _e2["bekleyen_sinyal"] == "SAT", "Dunya Endeksi: fonun sinyali AL degilse oneri yok")
ok(O.yontem_haritasi(_dd, 1000.0, 5, _eg, O.DENGELI, O.RISK_AGIRLIK["Orta"]) == {}, "varlik sayfalari: dengeli sepette ozel sutun yok")
ok(O.optimize(dsk, 10000.0, agirl, 10, GUN)["strateji"] == "trend_risk", "motor varsayilani (strateji verilmezse) eski davranis: trend_risk")
_rng = _np.random.default_rng(7)
_kl = []
for _i in range(12):
    _kl.append(satir(f"K{_i}", "Hisse", 20 + _i, ret3m=25 - _i, vol=15 + _i))
_kl += [satir("KE1", "ETF", 50, ret3m=9, vol=12), satir("KC1", "Kripto", 400.0, ret3m=18, vol=60)]
_dk = evren(_kl)
_havuz = O.klasik_havuz(_dk, 1000.0, 5, GUN)
_ids = [int(x) for x in _havuz["instrument_id"]]
_sig = {i: (0.004 + 0.012 * (k % 4)) for k, i in enumerate(_ids)}
_gun_say = 90
_P = pd.DataFrame({i: 50 * _np.exp(_np.cumsum(_rng.normal(0.0004, _sig[i], _gun_say))) for i in _ids}, index=pd.bdate_range("2026-08-03", periods=_gun_say))
_fn = lambda ids: _P[list(ids)]
_cag = []
def _fn_say(ids):
    _cag.append(list(ids)); return _fn(ids)
for _y in O.KLASIK:
    _r = O.optimize(_dk, 1000.0, agirl, 5, GUN, _y, gecmis_fn=_fn_say)
    _w = [r["agirlik"] for r in _r["secilenler"]]
    _top = sum(r["gercek"] for r in _r["secilenler"]) + _r["kalan_butce"]
    ok(_r["strateji"] == _y and 1 <= len(_r["secilenler"]) <= 5 and sum(_w) <= 1.0 + 1e-9 and max(_w) <= 0.40 + 1e-6 and _top <= 1000.0 + 0.011, f"{_y}: en cok 5 varlik, agirlik toplami <= 1, tek varlik <= %40, butceyi asmaz ({len(_w)}, {sum(_w):.3f}, {max(_w):.2f})")
    _r2 = O.optimize(_dk, 1000.0, agirl, 5, GUN, _y, gecmis_fn=_fn)
    ok([(x["ticker"], x["miktar"]) for x in _r["secilenler"]] == [(x["ticker"], x["miktar"]) for x in _r2["secilenler"]], f"{_y}: ayni girdi ayni sonuc")
    ok(all(isinstance(x["miktar"], int) or x["kesirli"] for x in _r["secilenler"]) and all(x["agirlik"] > 0 for x in _r["secilenler"]), f"{_y}: tam adet (kripto kesirli), agirliklar pozitif")
ok(_cag and all(set(c) <= set(_ids) for c in _cag), "klasik yontemler fiyat gecmisini yalniz aday havuzu icin ister")
_rs = {y: O.optimize(_dk, 1000.0, agirl, 5, GUN, y, gecmis_fn=_fn) for y in O.KLASIK}
_w_es = [r["agirlik"] for r in _rs["esit_agirlik"]["secilenler"]]
ok(max(_w_es) - min(_w_es) < 1e-9, "esit_agirlik: agirliklar esit")
ok(max(r["agirlik"] for r in _rs["maks_sharpe"]["secilenler"]) - min(r["agirlik"] for r in _rs["maks_sharpe"]["secilenler"]) > 0.01, "maks_sharpe: agirliklar esit degil (kovaryansa gore)")
# risk paritesi ve min varyans: dusuk oynakliktaki varlik, yuksek oynakliktakinden agir (sentetik)
_i1, _i2 = _ids[0], _ids[1]
_G = _np.column_stack([_rng.normal(0, 0.004, 80), _rng.normal(0, 0.02, 80), _rng.normal(0, 0.01, 80)])
_wrp = O.agirliklar("risk_paritesi", _G, _np.array([0.1, 0.1, 0.1])); _wmv = O.agirliklar("min_varyans", _G, _np.array([0.1, 0.1, 0.1]))
ok(_wrp[0] > _wrp[2] > _wrp[1] and abs(_wrp.sum() - 1) < 1e-9 and _wmv[0] > _wmv[1] and abs(_wmv.sum() - 1) < 1e-9, f"risk paritesi / min varyans: oynaklik azaldikca agirlik artar ({_wrp.round(2)}, {_wmv.round(2)})")
_rk = _np.random.default_rng(5); _Gk = _rk.normal(0, _np.array([.002, .003, .004, .006, .01, .02, .03, .05]) / 252 ** .5, (60, 8)); _mk = _np.full(8, .05)
_vk = lambda w: float(w @ (_np.cov(_Gk, rowvar=False) * 252) @ w)
_w1 = O.agirliklar("min_varyans", _Gk, _mk); _w100 = O.agirliklar("min_varyans", _Gk * 100, _mk)
ok(_vk(_w1) < 0.2 * _vk(_np.full(8, 1 / 8)) and abs(_w1 - _w100).max() < 0.02, f"min varyans sakin varliklarda da calisir (esit agirlikta takilmaz), olcekten bagimsiz ({_w1.round(2)})")
_wms = O.agirliklar("maks_sharpe", _G, _np.array([0.5, 0.01, 0.01]))
ok(_wms[0] >= max(_wms[1], _wms[2]) and _wms.max() <= 0.40 + 1e-6 and abs(_wms.sum() - 1) < 1e-9, f"maks_sharpe: en yuksek beklenen getiri/risk en agir ve tavan %40 ({_wms.round(2)})")
_yok = O.optimize(_dk, 1000.0, agirl, 5, GUN, "maks_sharpe")
ok(_yok["secilenler"] and any("geçmişi yetersiz" in u for u in _yok["uyarilar"]) and max(r["agirlik"] for r in _yok["secilenler"]) - min(r["agirlik"] for r in _yok["secilenler"]) < 1e-9, "fiyat gecmisi yoksa esit agirlik + uyari")
_kisa = O.optimize(_dk, 1000.0, agirl, 5, GUN, "maks_sharpe", gecmis_fn=lambda ids: _P[list(ids)].head(10))
ok(any("geçmişi yetersiz" in u for u in _kisa["uyarilar"]), "fiyat gecmisi 20 gunden kisaysa esit agirlik + uyari")
def _hata(ids):
    raise RuntimeError("db yok")
ok(any("geçmişi yetersiz" in u for u in O.optimize(_dk, 1000.0, agirl, 5, GUN, "min_varyans", gecmis_fn=_hata)["uyarilar"]), "fiyat gecmisi okunamazsa cokmez, esit agirlik + uyari")
ok(O.optimize(evren([]), 1000.0, agirl, 5, GUN, "maks_sharpe", gecmis_fn=_fn)["secilenler"] == [] and O.optimize(_dk, 0, agirl, 5, GUN, "maks_sharpe", gecmis_fn=_fn)["secilenler"] == [], "klasik: bos evren ve butce 0 -> bos sonuc")
# artan para: payi bir adede yetmeyenler once, tavan asilmaz, eksik nedenleri istenen sayiyi tamamlar
def _sec(*x):
    return [("ETF", _pd.Series({"Ticker": f"K{i}", "Son_Fiyat": f, "Ad": "x", "Skor": 50, "instrument_id": i}), w) for i, (f, w) in enumerate(x)]
import pandas as _pd
_sc = _sec((58.28, 0.40), (44.70, 0.30), (90.0, 0.08), (70.0, 0.065), (95.0, 0.004))
_rw = O._tutardan_satirlar(_sc, 1000.0); _k0 = round(1000 - sum(r["gercek"] for r in _rw), 2)
_k1 = O._bir_adet_ekle(_sc, _rw, 1000.0, _k0, 400.0)
ok([r["ticker"] for r in _rw] == ["K0", "K1", "K3", "K2"] and all(r["miktar"] == 1 and r["gercek"] == r["fiyat"] for r in _rw[2:]) and _rw[2]["agirlik"] == 0.065 and _k1 == round(_k0 - 160, 2), f"artan para: payi bir adede yakin olan once, %1 altindaki alinmaz, agirlik yontemin payi kalir ({_k0} -> {_k1})")
_k2 = O._artan_bakiye(_rw, _k1, 400.0)
ok(max(r["gercek"] for r in _rw) <= 400.005 and abs(sum(r["gercek"] for r in _rw) + _k2 - 1000) < 0.01, f"ekleme %40 tavanini asmaz (kalan {_k2})")
ok(O._bir_adet_ekle(_sc, O._tutardan_satirlar(_sc[:2], 1000.0), 1000.0, 50.0, 400.0) == 50.0, "para yetmiyorsa adet alinmaz")
for _b in (300.0, 1000.0, 5000.0):
    for _y in O.KLASIK:
        for _m in (1, 3, 10):
            _r = O.optimize(_dk, _b, agirl, _m, GUN, _y, gecmis_fn=_fn)
            if _r["secilenler"]:
                _tv = max(0.40, 1.0 / (_m - _r["eksik_neden"]["aday"])) * _b
                ok(sum(_r["eksik_neden"].values()) == _m - len(_r["secilenler"]) and min(_r["eksik_neden"].values()) >= 0 and max(x["gercek"] for x in _r["secilenler"]) <= _tv + 0.02
                   and abs(sum(x["gercek"] for x in _r["secilenler"]) + _r["kalan_butce"] - _b) < 0.02, f"{_y} butce {_b:.0f} en cok {_m}: {len(_r['secilenler'])} varlik, eksik {_r['eksik_neden']}, tavan ve toplam tutar dogru")
# saf optima
_os = evren([dict(satir(f"S{i}", ["Hisse", "ETF", "Hisse", "Tahvil", "Kripto", "Hisse", "ETF"][i], 30 + i, ret3m=10), Skor=70.0 + i) for i in range(7)])
_ro = O.optimize(_os, 1000.0, agirl, 3, GUN, "optima_skor")
ok(_ro["strateji"] == "optima_skor" and len(_ro["secilenler"]) == 3 and [r["ticker"] for r in _ro["secilenler"]] == ["S6", "S5", "S4"], f"optima_skor: kategori kisitsiz en yuksek 3 skor ({[r['ticker'] for r in _ro['secilenler']]})")

# ---- gercek veri tabani (varsa): fiyat gecmisi okuyucu ve uctan uca Maksimum Sharpe
_dsn = os.environ.get("TEST_DSN", "")
if _dsn:
    import de_opt_veri as _OV
    _ev = O.evren_hazirla(_OV.evren_oku(_dsn))
    _gun = O.en_yeni_gun(_ev)
    _g = O.klasik_havuz(_ev, 2000.0, 5, _gun)
    _gi = [int(x) for x in _g["instrument_id"]]
    _H = _OV.fiyat_gecmisi_oku(_dsn, _gi)
    ok(len(_gi) >= 5 and not _H.empty and set(_H.columns) <= set(_gi) and (_H.index.weekday < 5).all() and _H.shape[0] >= 61, f"fiyat_gecmisi_oku: aday havuzu icin {_H.shape} (hafta ici, >= 61 gun)")
    ok(_OV.fiyat_gecmisi_oku(_dsn, []).empty, "fiyat_gecmisi_oku: bos kimlik listesi bos doner")
    _gercek = O.optimize(_ev, 2000.0, O.RISK_AGIRLIK["Orta"], 5, _gun, "maks_sharpe", gecmis_fn=lambda ids: _OV.fiyat_gecmisi_oku(_dsn, ids))
    _wg = [r["agirlik"] for r in _gercek["secilenler"]]
    ok(len(_gercek["secilenler"]) >= 1 and not _gercek["uyarilar"] and max(_wg) <= 0.40 + 1e-6 and sum(r["gercek"] for r in _gercek["secilenler"]) <= 2000.0 + 0.011,
       f"uctan uca maks_sharpe (gercek gecmis): {len(_wg)} varlik, uyari yok, tavan %40 saglandi, butce asilmadi")
# hisse/ETF fiyatlari topluca eskiyince oneri kriptoya yigilmasin (1.01.2027)
def _evr(borsa_gun, bayat=False):
    return pd.DataFrame({"Kategori": ["Hisse", "ETF", "Hisse", "Kripto", "Döviz"], "fiyat_tarihi": [borsa_gun] * 3 + [dt.date(2026, 12, 31)] * 2, "bayat": [bayat] * 3 + [False] * 2})


_son = dt.date(2026, 12, 31)
ok(O.borsa_fiyati_eski(_evr(dt.date(2026, 12, 23)), _son) == dt.date(2026, 12, 23), "borsa fiyatlari 8 gun eski: son fiyat gunu doner (oneri gosterilmez)")
ok(O.borsa_fiyati_eski(_evr(dt.date(2026, 12, 30)), _son) is None, "guncel borsa fiyati: oneri gosterilir")
ok(O.borsa_fiyati_eski(_evr(dt.date(2026, 12, 30), True), _son) == dt.date(2026, 12, 30), "fiyat geldi ama skorlar eski: oneri yine gosterilmez")
ok(O.borsa_fiyati_eski(_evr(_son).iloc[3:], _son) is None and O.borsa_fiyati_eski(pd.DataFrame(), _son) is None, "borsa varligi yoksa kural calismaz")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

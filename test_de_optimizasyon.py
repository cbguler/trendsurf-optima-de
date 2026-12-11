"""de_optimizasyon testleri: sentetik evren + Turkiye yer_sayilari ile karsilastirma."""
import datetime as dt
import importlib.util
import os
import sys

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
ok(sum(y.values()) == 10 and y == {"Nakit": 1, "Tahvil": 1, "ETF": 1, "ETC": 2, "Hisse": 4, "Kripto": 1}, f"Orta profil 10 varlik yer dagilimi (esit artikta agirlik, sonra ad: Hisse 4, ETC 2): {y}")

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
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

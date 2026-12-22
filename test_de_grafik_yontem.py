"""de_grafik_yontem / de_grafik_metin testleri: bilinen sekiller bulunur, kurala uymayanlar bulunmaz, gelecek veri kullanilmaz, metin 3 dilde eksiksiz."""
import numpy as np
import pandas as pd

import de_grafik_metin as T
import de_grafik_yontem as G
import de_yorum as Y

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def yol(noktalar, gurultu=0.0, tohum=0, bas="2025-01-06", hacim=1000.0):
    """[(mum, fiyat)] kirik cizgisi -> OHLCV (gunluk is gunu)."""
    n = noktalar[-1][0] + 1
    c = np.interp(np.arange(n), [p[0] for p in noktalar], [p[1] for p in noktalar])
    r = np.random.default_rng(tohum)
    c = c + r.normal(0, gurultu, n) if gurultu else c
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Close": c, "Open": o, "High": np.maximum(o, c) + 0.3, "Low": np.minimum(o, c) - 0.3, "Volume": np.full(n, hacim)}, index=pd.bdate_range(bas, periods=n))


yakin = lambda a, b, e=1e-6: abs(a - b) <= e

# --- 1. matematiksel araclar
h = yol([(0, 110), (10, 100), (50, 200), (60, 161.8)])
f = G.fibonacci(h)
ok(f["yukari"] and yakin(f["dip"], 99.7) and yakin(f["zirve"], 200.3) and yakin(f["oran"], (200.3 - 161.8) / 100.6) and yakin(f["seviyeler"][0.5], 150.0) and yakin(f["uzanti"][1.618], 99.7 + 100.6 * 1.618) and f["yakin"] == 0.382, "Fibonacci: duzeltme orani, seviyeler ve uzanti")
f = G.fibonacci(yol([(0, 200), (40, 100), (50, 170)]))
ok(not f["yukari"] and f["yon"] == 1 and f["seviyeler"][0.618] > f["seviyeler"][0.382], "Fibonacci: dusus sonrasi %61,8 ustu tepki yukari")
N = lambda *v: [(i * 10, float(x), 1 if (i % 2 == 1) == (v[1] > v[0]) else -1) for i, x in enumerate(v)]
XA = lambda b, c, d: N(100, 200, 200 - 100 * b, 200 - 100 * b + 100 * b * c, 200 - 100 * d)
ok([G.harmonik(XA(*q), 0)["ad"] for q in ((.618, .6, .786), (.45, .6, .886), (.786, .6, 1.4), (.618, .6, 1.618))] == ["gartley", "yarasa", "kelebek", "yengec"], "Harmonik: Gartley, Yarasa, Kelebek, Yengec oranlari")
ok(G.harmonik(XA(.618, .6, .786), 0)["yon"] == 1 and G.harmonik([(i, 300 - p, -y) for i, p, y in XA(.618, .6, .786)], 0)["yon"] == -1, "Harmonik: boga ve ayi yonu")
b = G.harmonik(XA(.45, .6, .60), 0)
ok(b["durum"] == "bekliyor" and b["ad"] == "yarasa" and yakin(b["d_alt"], 111.4), "Harmonik: tamamlanmamis yapida D bolgesi")
ok(G.harmonik(XA(.618, 1.2, .786), 0) is None and G.harmonik(XA(.25, .6, .786), 0) is None and G.harmonik(N(1, 2, 1.5), 0) is None, "Harmonik: C, A'yi asarsa / B orani uymazsa / nokta azsa yok")
g = G.gann(yol([(0, 110), (10, 100), (60, 200)]))
ok(g["yukari"] and yakin(g["acilar"]["1x1"], 99.7 + (200.3 - 99.7) / 60 * 50) and yakin(g["acilar"]["1x2"], 99.7 + (200.3 - 99.7) / 60 * 25) and g["yon"] == 1, "Gann: 1x1 ve 1x2 degerleri")
d = G.dirgen([(0, 100., -1), (10, 130., 1), (20, 110., -1), (30, 140., 1)], 41, 150.0)
ok(yakin(d["medyan"], 100 + (120 - 100) / 15 * 40) and yakin(d["ust"] - d["alt"], abs((130 + 20 / 15 * 30) - (110 + 20 / 15 * 20))) and d["yer"] == "alt_yari", "Andrews dirgeni: medyan ve paralel cizgiler")
e = G.elliott(N(100, 120, 110, 150, 135, 160))
ok(e["durum"] == "bes" and e["s"] == 1 and e["yon"] == -1 and yakin(e["bolge"][1], 160 - 60 * .382), "Elliott: bes dalga")
ok(G.elliott(N(100, 120, 110, 150, 115, 160)) is None and G.elliott(N(100, 120, 95, 150, 135, 160)) is None and G.elliott(N(100, 130, 120, 140, 132, 170)) is None, "Elliott: 4. dalga 1'e girerse, 2. dalga baslangici asarsa, 3. dalga en kisaysa sayilmaz")
ok(G.elliott(N(100, 120, 110, 150, 135, 160, 140))["kalan"] == 1 and G.elliott(N(100, 120, 110, 150, 135, 160, 140, 150, 130))["kalan"] == 3 and G.elliott(N(200, 180, 190, 150, 165, 140))["s"] == -1, "Elliott: a ve c duzeltmesi, dusen itki")
ok(G.elliott(N(100, 120, 110, 150, 135))["durum"] == "dort", "Elliott: 4. dalga suruyor")
h = yol([(0, 100), (30, 130)])
p = G.pivot_noktalari(h, 90)
o_ = h[h.index.to_period("W") == h.index[-1].to_period("W") - 1]
H, L, C = o_["High"].max(), o_["Low"].min(), o_["Close"].iloc[-1]
P = (H + L + C) / 3
ok(len(o_) == 5 and yakin(p["s"]["P"], P) and yakin(p["s"]["R1"], 2 * P - L) and yakin(p["s"]["S2"], P - H + L) and yakin(p["s"]["R3"], H + 2 * (P - L)) and p["hafta"] and not G.pivot_noktalari(yol([(0, 100), (60, 130)]), 180)["hafta"], "Pivot: onceki tamamlanmis hafta, klasik formul; uzun gorunumde ay")

# --- 2. destek / direnc / trend
h = yol([(0, 105), (10, 100), (20, 110), (30, 100), (40, 110), (50, 100), (60, 106)])
s = G.destek_direnc(h, G.atr(h))
ok(s["alt"][1] == 3 and yakin(s["alt"][0], 99.7, .01) and s["ust"][1] == 2 and yakin(s["ust"][0], 110.3, .01) and s["kirilim"] is None, "Destek 3 temas, direnc 2 temas")
h = yol([(0, 105), (10, 110), (20, 100), (30, 110), (40, 100), (52, 114)])
h.iloc[-7:, h.columns.get_loc("Volume")] = 3000.0
s = G.destek_direnc(h, G.atr(h))
ok(s["kirilim"] and s["kirilim"]["yukari"] and s["yon"] == 1, "Hacimli direnc kirilimi")
h = yol([(0, 105), (10, 100), (20, 112), (30, 106), (40, 118), (50, 112), (60, 121)])
s = G.trend_cizgisi(h, G.atr(h))
ok(s["yukselen"] and s["temas"] == 3 and yakin(s["simdi"], 114.7, .05) and not s["kirik"] and s["kanal"] > s["simdi"], "Yukselen dip cizgisi: 3 temas ve kanal")
h2 = yol([(0, 105), (10, 100), (20, 112), (30, 106), (40, 118), (50, 112), (56, 118), (60, 110)])
s = G.trend_cizgisi(h2, G.atr(h2))
ok(s["yukselen"] and s["kirik"] and s["yon"] == -1, "Trend cizgisi kirilinca yon asagi")

# --- 3. formasyonlar
def sekiller(h):
    a = G.atr(h)
    return G.formasyonlar(h, G.zigzag(h["High"].values, h["Low"].values, G.ZIGZAG_KAT * a), a)


OBO = [(0, 60), (30, 110), (40, 100), (55, 125), (70, 100), (80, 110), (88, 101)]
f = [x for x in sekiller(yol(OBO)) if x["ad"] == "obo"]
ok(f and not f[0]["kirik"] and yakin(f[0]["boyun"], 99.7, .5) and yakin(f[0]["hedef"], 74.1, 1.0), "OBO: boyun cizgisi ve olculen hedef")
f = [x for x in sekiller(yol(OBO[:-1] + [(92, 94)])) if x["ad"] == "obo"]
ok(f and f[0]["kirik"] and f[0]["yon"] == -1, "OBO: boyun kirildi, yon asagi")
f = [x for x in sekiller(yol([(i, 200 - p) for i, p in OBO])) if x["ad"] == "ters_obo"]
ok(bool(f), "Ters OBO")
ok(not any(x["ad"] == "obo" for x in sekiller(yol([(0, 60), (30, 110), (40, 100), (55, 112), (70, 100), (80, 111), (88, 101)]))), "OBO: bas omuzlardan belirgin degilse yok")
f = [x["ad"] for x in sekiller(yol([(0, 90), (10, 120), (22, 100), (32, 117), (42, 104), (50, 114.5), (58, 107)]))]
ok("simetrik_ucgen" in f, f"Simetrik ucgen {f}")
f = [x["ad"] for x in sekiller(yol([(0, 90), (10, 120), (22, 100), (34, 120), (44, 107), (54, 120), (60, 113)]))]
ok("yukselen_ucgen" in f, f"Yukselen ucgen {f}")
f = sekiller(yol([(0, 100), (20, 102), (25, 101), (35, 131), (44, 128)]))
ok(any(x["ad"] in ("bayrak", "flama") and x["yukari"] for x in f), "Bayrak / flama: direkten sonra dar mola")
x_ = np.linspace(-1, 1, 61)
c = np.r_[np.linspace(85, 100, 15), 80 + 20 * x_[1:] ** 2, np.linspace(99.5, 95, 9)]
h = yol(list(enumerate(c)))
f = sekiller(h)
ok(any(x["ad"] == "fincan" and not x["kirik"] and x["hedef"] > x["kenar"] for x in f), "Fincan-kulp")


def mum(son, onceki_yon=-1):
    """35 mumluk trend + verilen son mumlar (o, y, d, c)."""
    n = 35
    c0 = 100 + onceki_yon * np.arange(n) * 1.0
    r = [(c - onceki_yon * .8, max(c, c - onceki_yon * .8) + .4, min(c, c - onceki_yon * .8) - .4, c) for c in c0]
    v = c0[-1]
    r += [tuple(v + z for z in s) for s in son]
    return pd.DataFrame(r, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range("2026-01-05", periods=len(r))).assign(Volume=1.0)


ORNEK = {"cekic": ([(-1, -.75, -4, -.8)], -1), "asili_adam": ([(1, 1.25, -2, 1.2)], 1), "ters_cekic": ([(-1, 2.2, -1.1, -.7)], -1), "kayan_yildiz": ([(1, 4, .9, 1.3)], 1),
         "doji": ([(0, 1.5, -1.5, .02)], -1), "yutan_boga": ([(0, .1, -1.2, -1), (-1.2, .8, -1.4, .6)], -1), "yutan_ayi": ([(0, 1.2, -.1, 1), (1.2, 1.4, -.8, -.6)], 1),
         "sabah": ([(0, .2, -3.2, -3), (-3.2, -2.9, -3.8, -3.4), (-3, -.4, -3.1, -.6)], -1), "aksam": ([(0, 3.2, -.2, 3), (3.2, 3.8, 2.9, 3.4), (3, 3.1, .4, .6)], 1),
         "uc_asker": ([(0, 1.6, -.1, 1.5), (1, 2.9, .9, 2.8), (2.3, 4.2, 2.2, 4.1)], -1), "uc_karga": ([(0, .1, -1.6, -1.5), (-1, -.9, -2.9, -2.8), (-2.3, -2.2, -4.2, -4.1)], 1)}
bulunan = {k: (G.mumlar(mum(*v)) or {}).get("ad") for k, v in ORNEK.items()}
ok(all(k == v for k, v in bulunan.items()), f"Mum formasyonlari 11/11 {[k for k, v in bulunan.items() if k != v]}")
h = mum(*ORNEK["cekic"])
ok(G.mumlar(h, h.index[-1])["ad"] != "cekic", "Bugunun tamamlanmamis mumu sayilmaz")

# --- 4. dinamik araclar
r = np.random.default_rng(3)
h = yol([(0, 100), (120, 160), (260, 140), (400, 210)], gurultu=.8, tohum=3)
i = G.ichimoku(h)
eski = h.iloc[:-26]
or_ = lambda n: (eski["High"].tail(n).max() + eski["Low"].tail(n).min()) / 2
ok(yakin(max((or_(9) + or_(26)) / 2, or_(52)), i["ust"]) and i["yer"] == 1 and i["chikou"], "Ichimoku: bugunun bulutu 26 mum onceki degerlerden")
ok(yakin(G.ma200(h)["deger"], h["Close"].tail(200).mean()) and G.ma200(h.tail(150)) is None, "200 gunluk ortalama; veri azsa yok")
bb = G.bollinger(h)
ok(yakin(bb["orta"], h["Close"].tail(20).mean()) and yakin(bb["ust"] - bb["alt"], 4 * h["Close"].tail(20).std(ddof=0)), "Bollinger 20 / 2")
v = yol([(0, 100), (30, 120), (60, 100)])
v.loc[(v["Close"] > 109) & (v["Close"] < 111), "Volume"] = 50000.0
hp = G.hacim_profili(v)
ok(108.5 < hp["poc"] < 111.5 and hp["alt"] < hp["poc"] < hp["ust"] and G.hacim_profili(v.assign(Volume=0.0)) is None, "Hacim profili: POC yogun bolgede; hacim yoksa yok")
ks = G.kesisim({"fibonacci": {"seviyeler": {0.5: 95.0, 0.382: 95.2}}, "ma200": {"deger": 95.3}, "hacim": {"poc": 95.4}}, 100.0, 2.0)
ok(ks["alt"] and len(ks["alt"]["yontem"]) == 3 and ks["ust"] is None and G.kesisim({"fibonacci": {"seviyeler": {0.5: 95.0, 0.382: 95.2}}, "ma200": {"deger": 95.3}}, 100.0, 2.0)["alt"] is None, "Kesisim: en az 3 AYRI yontem (iki Fibonacci seviyesi bir sayilir)")

# --- gelecek veri kullanilmaz, metin eksiksiz
ok(set(T.M["tr"]) == set(T.M["de"]) == set(T.M["en"]) and all(set(T.M["tr"][k]) == set(T.M[d][k]) for d in ("de", "en") for k, v in T.M["tr"].items() if isinstance(v, dict)), "metin: uc dilde ayni anahtarlar")


def metin(s, dil):
    return T.bolum(s, dil, Y.bicimci(dil), lambda v, o: Y._sayi(float(v), dil, o), lambda d: Y.tarih_uzun(d, dil), "EUR")


temiz, gelecek, sayi = True, True, 0
for tohum in range(40):
    r = np.random.default_rng(tohum)
    c = 50 * np.exp(np.cumsum(r.normal(0, .02, 420)))
    df = pd.DataFrame({"d": pd.bdate_range("2025-01-01", periods=420), "open": c * (1 + r.normal(0, .006, 420)), "close": c, "volume": r.integers(1, 9999, 420).astype(float)})
    df["high"], df["low"] = df[["open", "close"]].max(axis=1) * 1.006, df[["open", "close"]].min(axis=1) * .994
    tum = Y.hazirla(df)
    for gun in (90, 365):
        dilim, k = Y.dilimle(tum.iloc[:350], gun=gun)
        s = G.hesapla(tum.iloc[:350], dilim, gun=k)
        for dil in ("tr", "de", "en"):
            m = metin(s, dil)
            tab = [x for x in m.split("\n") if x.startswith("|")]
            temiz &= not any(z in m for z in ("{", "}", "nan", "None", "inf")) and all(x.count("|") == 4 for x in tab)
            sayi += 1
        gelecek &= metin(s, "tr") == metin(G.hesapla(tum, dilim, gun=k), "tr")
ok(temiz, f"metin: {sayi} rastgele grafikte yer tutucu / bos deger yok, tablo duzgun")
ok(gelecek, "gorunen araligin sonrasindaki veri sonucu degistirmez")
bos = {k: None for k in ("fibonacci", "harmonik", "gann", "dirgen", "elliott", "pivot", "destek_direnc", "trend", "mum", "ma200", "bollinger", "ichimoku", "hacim", "momentum")}
ix = pd.bdate_range("2026-01-01", periods=60)
sek = [{"ad": "obo", "boyun": 9., "hedef": 8., "kirik": True, "yon": -1}, {"ad": "ters_obo", "boyun": 9., "hedef": 8., "kirik": False, "yon": 0}, {"ad": "bayrak", "ust": 9., "alt": 8., "hedef": None, "yon": 1}, {"ad": "flama", "ust": 9., "alt": 8., "hedef": 12., "yon": 1},
       {"ad": "fincan", "kenar": 9., "hedef": 11., "kirik": True, "yon": 1}, {"ad": "fincan", "kenar": 9., "hedef": 11., "kirik": False, "yon": 0}] + [{"ad": a, "ust": 9., "alt": 8., "kirik": k, "yon": k} for a in T.M["tr"]["sekil"] for k in (1, 0, -1)]
har = [{"durum": "tamam", "ad": a, "b": .6, "d_oran": .8, "d": 9., "i": 5, "yon": 1} for a in G.HARMONIK] + [{"durum": "bekliyor", "ad": "kelebek", "b": .8, "d_alt": 8., "d_ust": 9., "yon": 0}]
ell = [{"durum": "duzeltme", "s": 1, "kalan": k, "i0": 1, "i5": 9, "bolge": [8., 9.], "yon": -1} for k in (1, 2, 3)] + [{"durum": "dort", "s": -1, "kalan": 0, "i0": 1, "i5": 9, "sinir": 9., "yon": -1}]
tamam = True
for dil in ("tr", "de", "en"):
    for ek in [{"formasyon": [x]} for x in sek] + [{"harmonik": x} for x in har] + [{"elliott": x} for x in ell] + [{"mum": {"ad": a, "tarih": ix[3], "yon": 0}} for a in T.M["tr"]["mum_ad"]]:
        m = metin({**bos, "formasyon": [], "index": ix, "kesisim": {"alt": None, "ust": None}, **ek}, dil)
        tamam &= "{" not in m and len([x for x in m.split("\n") if x.startswith("|")]) == 4
ok(tamam, "metin: her formasyon, harmonik, Elliott ve mum turu 3 dilde yazilir")
ok(G.hesapla(tum, tum.tail(10)) is None and metin(None, "tr") == "", "20 mumdan kisa gorunumde bolum gosterilmez")
k = pd.DataFrame({"d": pd.bdate_range("2025-01-01", periods=300), "close": c[:300]})
s = G.hesapla(Y.hazirla(k), Y.hazirla(k).tail(90))
ok(s["mum"] is None and s["pivot"] is None and s["ichimoku"] is None and s["hacim"] is None and s["fibonacci"] and "{" not in metin(s, "de"), "yalniz kapanis varsa (yedek grafik) yuksek/dusuk isteyen yontemler atlanir")

# --- grafige cizim (de_grafik_cizim)
import json
import de_grafik_cizim as C
yz = T.yuzde_bicim("tr", lambda v, o: Y._sayi(float(v), "tr", o))
gecerli, hepsi, cizilen, kaynak = True, True, set(), True
for tohum in range(60):
    r = np.random.default_rng(tohum)
    c_ = 50 * np.exp(np.cumsum(r.normal(0, .02, 420)))
    df = pd.DataFrame({"d": pd.bdate_range("2025-01-01", periods=420), "open": c_ * (1 + r.normal(0, .006, 420)), "close": c_, "volume": r.integers(1, 9999, 420).astype(float)})
    df["high"], df["low"] = df[["open", "close"]].max(axis=1) * 1.006, df[["open", "close"]].min(axis=1) * .994
    tum = Y.hazirla(df)
    for gun in (90, 365):
        dilim, k = Y.dilimle(tum.iloc[:380], gun=gun)
        s = G.hesapla(tum, dilim, gun=k)
        iz, yok = C.izler(s, tum, C.YONTEMLER, "de", Y.bicimci("de"), yz)
        json.dumps(iz, allow_nan=False)
        g_ = {x.strftime("%Y-%m-%d") for x in dilim.index}
        gecerli &= all(len(z["x"]) == len(z["y"]) > 0 and set(z["x"]) <= g_ and min(z["y"]) > 0 and z["hoverinfo"] == "skip" for z in iz)
        var = {z["legendgroup"] for z in iz} - {"etiket"}
        hepsi &= var | set(yok) == set(C.YONTEMLER) and not var & set(yok) and all(sum(z["showlegend"] for z in iz if z["legendgroup"] == v) == 1 for v in var)
        cizilen |= var
        et = [z for z in iz if z["legendgroup"] == "etiket"]
        kaynak &= len(et) <= 1 and all(b - a >= C.ETIKET_ARA * (dilim["High"].max() - dilim["Low"].min()) - 1e-9 for z in et for a, b in zip(z["y"], z["y"][1:]))
        kaynak &= C.izler(G.hesapla(tum.iloc[:380], dilim, gun=k), tum.iloc[:380], C.YONTEMLER, "de", Y.bicimci("de"), yz)[0][:-1] == iz[:-1]
        kaynak &= et[0]["textposition"] == "top left" and C.izler(G.hesapla(tum, tum.tail(90)), tum, C.YONTEMLER, "de", Y.bicimci("de"), yz)[0][-1]["textposition"] == "middle right"
ok(gecerli, "cizim: izler yalniz gorunen aralikta, gecerli JSON, arti fiyat")
ok(hepsi, "cizim: her yontem ya cizilir ya 'sonucu yok' listesindedir; efsanede bir kez")
ok(cizilen == set(C.YONTEMLER), f"cizim: 15 yontemin hepsi en az bir grafikte cizilir {set(C.YONTEMLER) - cizilen}")
ok(kaynak, "cizim: etiketler ust uste binmez; araligin sonrasindaki veri cizimi degistirmez")
h = yol([(0, 110), (10, 100), (50, 200), (60, 161.8)])
iz, _ = C.izler(G.hesapla(h, h), h, ["fibonacci"], "tr", Y.bicimci("tr"), yz)
ok(any(yakin(z["y"][0], 150.0) and z["x"][0] == h.index[10].strftime("%Y-%m-%d") for z in iz) and any("%61,8" in x for x in iz[-1]["text"]), "cizim: Fibonacci seviyeleri hesaptaki fiyatta, hareketin basindan baslar")
ok(C.izler(None, h, ["gann"], "tr", str, str) == ([], ["gann"]) and all(C.ad(k, d) for k in C.YONTEMLER for d in ("tr", "de", "en")), "cizim: kisa gorunumde bos; adlar 3 dilde")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

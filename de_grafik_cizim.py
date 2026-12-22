"""Grafigi Yorumla'daki yontemlerin grafik uzerine cizimi: de_grafik_yontem.hesapla() sonucundan Plotly 'scatter' izleri (dict listesi). Hesap yapmaz, yalniz bulunani cizer.
Izler ana figure EKLENMEZ, ayri katman olarak bilesene verilir (de_mum.goster cizim=...): boylece cizim degisince kullanicinin yakinlastirmasi bozulmaz."""
import numpy as np
import pandas as pd

import de_grafik_metin as GMT

# cizilebilen yontemler (menu sirasi); RSI ve MACD'nin kendi paneli var
YONTEMLER = ("fibonacci", "trend", "destek_direnc", "formasyon", "kesisim", "harmonik", "gann", "dirgen", "elliott", "pivot", "mum", "ma200", "bollinger", "ichimoku", "hacim")
VARSAYILAN = ("fibonacci", "trend", "destek_direnc", "formasyon")
RENK = {"fibonacci": "#8a5a00", "trend": "#1f4fd8", "destek_direnc": "#b71c1c", "formasyon": "#6a1b9a", "kesisim": "#c77700", "harmonik": "#00838f", "gann": "#5d4037", "dirgen": "#ad1457",
        "elliott": "#00695c", "pivot": "#455a64", "mum": "#37474f", "ma200": "#d81b60", "bollinger": "#7f9cc9", "ichimoku": "#2e7d6b", "hacim": "#5b7fb5"}
RENK_DESTEK = "#0b7a3b"
ETIKET_ARA = 0.05         # yan yana iki etiketin en az araligi (gorunen fiyat araligina oran; yaklasik bir yazi satiri)
KESISIM_AD = {"tr": "Kesişim bölgesi", "de": "Konfluenzzone", "en": "Confluence zone"}
SOZ = {"tr": dict(destek="Destek", direnc="Direnç", kanal="kanal", trend="trend", hedef="hedef", boyun="boyun", medyan="medyan", kenar="kenar", d="D bölgesi"),
       "de": dict(destek="Unterstützung", direnc="Widerstand", kanal="Kanal", trend="Trend", hedef="Ziel", boyun="Nackenlinie", medyan="Median", kenar="Rand", d="Zone D"),
       "en": dict(destek="Support", direnc="Resistance", kanal="channel", trend="trend", hedef="target", boyun="neckline", medyan="median", kenar="rim", d="zone D")}


def ad(k, dil):
    return KESISIM_AD.get(dil, KESISIM_AD["tr"]) if k == "kesisim" else GMT.M.get(dil, GMT.M["tr"])[k]


def _rgba(renk, a):
    return "rgba(%d,%d,%d,%s)" % (int(renk[1:3], 16), int(renk[3:5], 16), int(renk[5:7], 16), a)


def izler(s, tum, secim, dil, f, yuzde):
    """s: hesapla() sonucu; tum: tam gecmis (ortalama serileri icin); f(fiyat) ve yuzde(oran) metin bicimi. Dondurur (iz listesi, sonucu olmayan secili yontemler)."""
    if not s:
        return [], list(secim)
    w = SOZ.get(dil, SOZ["tr"])
    gun = [d.strftime("%Y-%m-%d") for d in s["index"]]
    n = len(gun)
    cikti, bos, etiketler = [], [], []

    def etiket(k, v, yazi, renk=None):
        """Son mumun sagindaki boslukta duran yazi (bilesen cizim varken bu boslugu acar)."""
        etiketler.append([float(v), yazi, renk or RENK[k], k])

    def ekle(k, x, y, metin=None, yer="top right", dash="solid", kalin=1.5, mod=None, **ek):
        """x: mum sirasi listesi. metin: {nokta sirasi: yazi}. Efsanede yontem basina tek satir."""
        ilk = not any(z["legendgroup"] == k for z in cikti)
        tr = dict(type="scatter", x=[gun[int(i)] for i in x], y=[float(v) for v in y], mode=mod or ("lines+text" if metin else "lines"), name=ad(k, dil), legendgroup=k, showlegend=ilk,
                  line=dict(color=RENK[k], width=kalin, dash=dash), hoverinfo="skip", cliponaxis=True)
        if metin:
            tr.update(text=[metin.get(i, "") for i in range(len(tr["x"]))], textposition=yer, textfont=dict(color=RENK[k], size=11))
        tr.update(ek)
        cikti.append(tr)

    def yatay(k, i0, v, yazi, renk=None, dash="solid", kalin=1.5):
        ekle(k, [i0, n - 1], [v, v], line=dict(color=renk or RENK[k], width=kalin, dash=dash))
        etiket(k, v, yazi, renk)

    def dogru(k, i0, p0, e, i1=None, yazi=None, **ek):
        """Egik cizgi her mumda bir nokta ile cizilir (tatil gunleri eksende bosluk biraktigi icin iki noktali cizgi kayardi). Sifirin altina inmez."""
        x = np.arange(i0, (n - 1 if i1 is None else i1) + 1)
        y = p0 + e * (x - i0)
        x, y = x[y > 0], y[y > 0]
        if len(x) > 1:
            ekle(k, x, y, **ek)
            if yazi and x[-1] == n - 1:
                etiket(k, y[-1], yazi)

    def bant(k, i0, alt, ust, yazi=None):
        ekle(k, [i0, n - 1, n - 1, i0, i0], [alt, alt, ust, ust, alt], kalin=0.8, fill="toself", fillcolor=_rgba(RENK[k], 0.16))
        if yazi:
            etiket(k, (alt + ust) / 2, yazi)

    def seri(k, y, **ek):
        y = y.reindex(s["index"])
        m = y.notna().values
        if m.sum() > 1:
            ekle(k, np.arange(n)[m], y.values[m], **ek)

    def ciz(k):
        x = s.get(k)
        if not x or (k == "mum" and not x["ad"]) or (k == "kesisim" and not (x["alt"] or x["ust"])):
            return
        if k == "fibonacci":
            boy, y0 = x["zirve"] - x["dip"], (x["zirve"] if x["yukari"] else x["dip"])
            yon = -1 if x["yukari"] else 1
            ix = min(int(np.argmin(np.abs(s["_dus"] - x["dip"]))), int(np.argmax(s["_yuk"])))
            for o in (0.0, *x["seviyeler"], 1.0):
                yatay(k, ix, y0 + yon * boy * o, f"{yuzde(o * 100)}  {f(y0 + yon * boy * o)}", dash="solid" if o in (0.0, 1.0) else "dot", kalin=1.8 if o == 0.618 else 1.0)
            for o, v in x["uzanti"].items():
                yatay(k, ix, v, f"{yuzde(o * 100)}  {f(v)}", dash="dash", kalin=0.8)
        elif k == "trend":
            dogru(k, x["i0"], x["p0"], x["e"], yazi=f"{w['trend']} {f(x['simdi'])}", kalin=2.0)
            dogru(k, x["i0"], x["p0"] + x["kayma"], x["e"], yazi=f"{w['kanal']} {f(x['kanal'])}", dash="dash", kalin=1.2)
        elif k == "destek_direnc":
            for y, yazi, r in (("ust", w["direnc"], None), ("alt", w["destek"], RENK_DESTEK)):
                if x[y]:
                    yatay(k, 0, x[y][0], f"{yazi} {f(x[y][0])}", r, kalin=2.0)
        elif k == "kesisim":
            for y in ("alt", "ust"):
                if x[y]:
                    a, u = x[y]["alt"], x[y]["ust"]
                    bant(k, max(n - 1 - max(n // 3, 10), 0), a, u, f(a) if f(a) == f(u) else f"{f(a)} - {f(u)}")
        elif k == "harmonik":
            p = x["nokta"]
            ekle(k, [q[0] for q in p], [q[1] for q in p], dict(enumerate("XABCD")), ["top center" if q[2] > 0 else "bottom center" for q in p], kalin=2.0, fill="none")
            if x["durum"] == "bekliyor":
                a, u = x["d_alt"], x["d_ust"]
                bant(k, p[-1][0], a, u, w["d"]) if u - a > 1e-12 else yatay(k, p[-1][0], a, f"{w['d']} {f(a)}", dash="dash")
        elif k == "gann":
            for a, kat in (("2x1", 2.0), ("1x1", 1.0), ("1x2", 0.5)):
                dogru(k, x["i0"], x["baslangic"], x["birim"] * kat, yazi=a, kalin=2.0 if a == "1x1" else 1.0, dash="solid" if a == "1x1" else "dot")
        elif k == "dirgen":
            p1, p2, p3 = x["nokta"]
            ekle(k, [p1[0], p2[0], p3[0]], [p1[1], p2[1], p3[1]], {0: "1", 1: "2", 2: "3"}, ["top center" if q[2] > 0 else "bottom center" for q in x["nokta"]], kalin=0.9, dash="dot")
            dogru(k, p1[0], p1[1], x["e"], yazi=w["medyan"], kalin=2.0)
            for q in (p2, p3):
                dogru(k, q[0], q[1], x["e"], kalin=1.2)
        elif k == "elliott":
            p = x["nokta"]
            yazi = ["", "1", "2", "3", "4", "5", "a", "b", "c"] if x["durum"] != "dort" else ["", "1", "2", "3", "4?"]
            ekle(k, [q[0] for q in p], [q[1] for q in p], dict(enumerate(yazi[:len(p)])), ["top center" if q[2] > 0 else "bottom center" for q in p], kalin=2.0)
        elif k == "pivot":
            for a, v in x["s"].items():
                yatay(k, max(n - 1 - max(n // 4, 8), 0), v, f"{a} {f(v)}", kalin=1.8 if a == "P" else 1.0, dash="solid" if a == "P" else "dot")
        elif k == "mum":
            i = list(s["index"]).index(x["tarih"]) if x["tarih"] in s["index"] else None
            if i is None:
                return
            ust = x["yon"] < 0
            ekle(k, [i], [s["_yuk"][i] if ust else s["_dus"][i]], {0: GMT.M.get(dil, GMT.M["tr"])["mum_ad"][x["ad"]]}, "top left" if ust else "bottom left", mod="markers+text",
                 marker=dict(symbol="triangle-down" if ust else "triangle-up", size=11, color=RENK[k]))
        elif k == "ma200":
            seri(k, tum["Close"].rolling(200).mean(), kalin=1.8)
        elif k == "bollinger":
            o_, ss = tum["Close"].rolling(20).mean(), tum["Close"].rolling(20).std(ddof=0)
            seri(k, o_ + 2 * ss, kalin=1.0)
            seri(k, o_ - 2 * ss, kalin=1.0, fill="tonexty", fillcolor=_rgba(RENK[k], 0.12))
        elif k == "ichimoku":
            orta = lambda m: (tum["High"].rolling(m).max() + tum["Low"].rolling(m).min()) / 2
            a, b = ((orta(9) + orta(26)) / 2).shift(26), orta(52).shift(26)
            gec = a.notna() & b.notna()
            seri(k, a.where(gec), kalin=0.8)
            seri(k, b.where(gec), kalin=0.8, fill="tonexty", fillcolor=_rgba(RENK[k], 0.18))
            seri(k, orta(9), kalin=1.0, dash="dot")
            seri(k, orta(26), kalin=1.4)
        elif k == "hacim":
            en, mx = max(n // 5, 5), max(x["kutu"])
            xs, ys = [n - 1], [x["kenar"][0]]
            for i, v in enumerate(x["kutu"]):
                g = n - 1 - int(round(en * v / mx))
                xs += [g, g]
                ys += [x["kenar"][i], x["kenar"][i + 1]]
            ekle(k, xs + [n - 1, n - 1], ys + [x["kenar"][-1], x["kenar"][0]], kalin=0.6, fill="toself", fillcolor=_rgba(RENK[k], 0.28))
            yatay(k, 0, x["poc"], f"POC {f(x['poc'])}", kalin=1.8)

    def sekil_ciz(x):
        k, a = "formasyon", x["ad"]
        if a in ("obo", "ters_obo"):
            p = x["nokta"]
            yer = ["top center" if q[2] > 0 else "bottom center" for q in p]
            ekle(k, [q[0] for q in p], [q[1] for q in p], {2: GMT.M.get(dil, GMT.M["tr"])[a]}, yer, kalin=2.0)
            dogru(k, p[1][0], p[1][1], (p[3][1] - p[1][1]) / (p[3][0] - p[1][0]), yazi=f"{w['boyun']} {f(x['boyun'])}", kalin=1.4, dash="dash")
            yatay(k, p[4][0], x["hedef"], f"{w['hedef']} {f(x['hedef'])}", dash="dot", kalin=1.2)
        elif a in ("bayrak", "flama"):
            (i0, p0), (i1, p1) = x["direk"]
            ekle(k, [i0, i1], [p0, p1], {1: GMT.M.get(dil, GMT.M["tr"])[a]}, "top left", kalin=2.4)
            for v in (x["ust"], x["alt"]):
                ekle(k, [n - x["k"], n - 1], [v, v], kalin=1.4)
        elif a == "fincan":
            ekle(k, range(x["i1"], x["i2"] + 1), x["egri"], kalin=2.2)
            yatay(k, x["i1"], x["kenar"], f"{w['kenar']} {f(x['kenar'])}", dash="dash", kalin=1.2)
            yatay(k, x["i2"], x["hedef"], f"{w['hedef']} {f(x['hedef'])}", dash="dot", kalin=1.2)
        else:
            m = n - 1 - x["i0"]
            dogru(k, x["i0"], x["ust0"], (x["ust"] - x["ust0"]) / m, yazi=GMT.M.get(dil, GMT.M["tr"])["sekil"][a], kalin=2.0)
            dogru(k, x["i0"], x["alt0"], (x["alt"] - x["alt0"]) / m, kalin=2.0)

    g_ = tum.reindex(s["index"])
    s = {**s, "_yuk": g_["High"].values, "_dus": g_["Low"].values}
    for k in YONTEMLER:
        if k not in secim:
            continue
        once = len(cikti)
        if k == "formasyon":
            for x in s["formasyon"]:
                sekil_ciz(x)
        else:
            ciz(k)
        if len(cikti) == once:
            bos.append(k)
    cikti += _etiket_izleri(etiketler, float(np.nanmin(s["_dus"])), float(np.nanmax(s["_yuk"])), gun[-1], s["index"][-1] >= tum.index[-1])
    return cikti, bos


def _etiket_izleri(etiketler, alt, ust, son_gun, sonda=True):
    """Etiketleri son mumun sagina dizer: ust uste binenler en az ETIKET_ARA kadar acilir (cizgi yerinde kalir, yalniz yazi kayar). Eksene sigmayacak uzaktaki etiketler yazilmaz.
    sonda=False: grafik gecmise kaydirilmis, sagda bosluk yok; yazi son mumun soluna gelir."""
    h = ust - alt
    lst = sorted(e for e in etiketler if alt - 0.25 * h <= e[0] <= ust + 0.25 * h)
    if not lst or not h > 0:
        return []
    ara = ETIKET_ARA * h
    kume = []                                   # [ilk konum, oge sayisi, hedeflerin toplami]: komsu kumeler carpisinca birlesir
    for i, e in enumerate(lst):
        kume.append([e[0], [e[0]]])
        while len(kume) > 1 and kume[-2][0] + ara * len(kume[-2][1]) > kume[-1][0]:
            v = kume[-2][1] + kume[-1][1]
            kume[-2:] = [[float(np.mean([q - j * ara for j, q in enumerate(v)])), v]]
    yer = [k[0] + j * ara for k in kume for j in range(len(k[1]))]
    taban = max(alt - 0.2 * h, 0.01 * ust)                                            # etiket sifirin altina / eksenin disina kaymasin
    yer = [max(y, taban + i * ara) for i, y in enumerate(yer)]
    renkler = [e[2] for e in lst]
    return [dict(type="scatter", x=[son_gun] * len(lst), y=yer, mode="text", text=[("  " + e[1]) if sonda else (e[1] + " ") for e in lst], textposition="middle right" if sonda else "top left", textfont=dict(color=renkler, size=11), showlegend=False,
                 legendgroup="etiket", name="", hoverinfo="skip", cliponaxis=True)]

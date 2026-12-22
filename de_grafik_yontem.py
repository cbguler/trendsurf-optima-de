"""Grafigi Yorumla: Bahri'nin 22.12.2026 tarihli belgesindeki grafik yontemleri (4 grup) + kesisim (konfluans). Kurala dayali; yapay zeka, ag, Streamlit yok.
Girdi: hazirla() bicimi (tarih indeksli Close, High, Low, Volume; varsa Open). `tum`: gorunen araligin SONUNA kadarki butun gecmis (uzun ortalama, Ichimoku, Bollinger, pivot icin),
`gor`: gorunen aralik (sekiller, Fibonacci, dirgen, hacim profili icin). Araligin sonundan sonraki veri HIC kullanilmaz.
Her yontem ya bir sozluk (kod + sayilar + yon) ya da None (uygulanamadi / kurallara uyan sekil yok) dondurur; metin de_grafik_metin.py'dedir.
yon: 1 yukari, -1 asagi, 0 notr. Oznel secim isteyen yontemlerde (Elliott, harmonik, dirgen, Gann) secim kurali asagida sabittir; ayni grafik her zaman ayni sonucu verir."""
import numpy as np
import pandas as pd

FIB = (0.236, 0.382, 0.5, 0.618, 0.786)
FIB_UZANTI = (1.272, 1.618)
HARMONIK = {            # ad: (B alt, B ust, D alt, D ust) - XA'nin orani (belgedeki oranlar)
    "gartley": (0.618, 0.618, 0.786, 0.786), "yarasa": (0.382, 0.50, 0.886, 0.886),
    "kelebek": (0.786, 0.786, 1.272, 1.618), "yengec": (0.382, 0.618, 1.618, 1.618)}
HARMONIK_PAY = 0.04     # oran toleransi (4 puan)
ZIGZAG_KAT = 3.0        # donus noktasi: fiyat, ortalama gunluk araligin (ATR) bu kati kadar geri donmeli
PROFIL_KUTU = 24


# ------------------------------------------------------------------ temel araclar
def atr(h, n=14):
    onceki = h["Close"].shift(1)
    tr = pd.concat([h["High"] - h["Low"], (h["High"] - onceki).abs(), (h["Low"] - onceki).abs()], axis=1).max(axis=1)
    v = tr.tail(n).mean()
    return float(v) if v == v else 0.0


def zigzag(yuk, dus, esik):
    """Sirali donus noktalari [(i, fiyat, 1 tepe / -1 dip)]. Son nokta GECICIDIR (ters yonde esik kadar donus henuz yok)."""
    n = len(yuk)
    if n < 3 or not esik > 0:
        return []
    nok, yon = [], 0
    ti = di = 0
    for i in range(1, n):
        if yon >= 0 and yuk[i] > yuk[ti]:
            ti = i
        if yon <= 0 and dus[i] < dus[di]:
            di = i
        if yon == 0:
            if yuk[ti] - dus[i] >= esik and ti < i:
                nok.append((ti, float(yuk[ti]), 1)); yon, di = -1, i
            elif yuk[i] - dus[di] >= esik and di < i:
                nok.append((di, float(dus[di]), -1)); yon, ti = 1, i
        elif yon == 1 and yuk[ti] - dus[i] >= esik and ti < i:
            nok.append((ti, float(yuk[ti]), 1)); yon, di = -1, i
        elif yon == -1 and yuk[i] - dus[di] >= esik and di < i:
            nok.append((di, float(dus[di]), -1)); yon, ti = 1, i
    if yon == 1:
        nok.append((ti, float(yuk[ti]), 1))
    elif yon == -1:
        nok.append((di, float(dus[di]), -1))
    return nok


def _dogru(p, q, x):
    return p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0])


# ------------------------------------------------------------------ 1. matematiksel ve geometrik araclar
def fibonacci(gor):
    """Gorunen araligin en yuksek ve en dusuk noktasi arasindaki ana hareket."""
    iy, id_ = int(np.argmax(gor["High"].values)), int(np.argmin(gor["Low"].values))
    y, d, son = float(gor["High"].iloc[iy]), float(gor["Low"].iloc[id_]), float(gor["Close"].iloc[-1])
    if not y > d or iy == id_:
        return None
    yukari = id_ < iy
    boy = y - d
    sev = {o: (y - boy * o if yukari else d + boy * o) for o in FIB}
    uz = {o: (d + boy * o if yukari else y - boy * o) for o in FIB_UZANTI}
    oran = (y - son) / boy if yukari else (son - d) / boy          # duzeltme / tepki orani
    yakin = min(FIB, key=lambda o: abs(sev[o] - son))
    if yukari:
        yon = 1 if oran <= 0.382 else -1 if oran >= 0.618 else 0
    else:
        yon = -1 if oran <= 0.382 else 1 if oran >= 0.618 else 0
    return {"yukari": yukari, "oran": float(oran), "seviyeler": sev, "uzanti": {k: v for k, v in uz.items() if v > 0}, "yakin": yakin, "dip": d, "zirve": y, "yon": yon}


def harmonik(nok, son):
    """Son 5 donus noktasi X-A-B-C-D (D gecici olabilir) ya da X-A-B-C (D bekleniyor). C, A'yi asmaz ve AB'nin 38,2-88,6'si kadardir."""
    def b_uyar(b, k):
        return HARMONIK[k][0] - HARMONIK_PAY <= b <= HARMONIK[k][1] + HARMONIK_PAY

    def oranlar(x, a, b, c):
        xa, ab = abs(a[1] - x[1]), abs(b[1] - a[1])
        if not xa or not ab:
            return None
        c_or = abs(c[1] - b[1]) / ab
        return (ab / xa) if 0.382 - HARMONIK_PAY <= c_or <= 0.886 + HARMONIK_PAY else None

    if len(nok) >= 5:
        x, a, b, c, d = nok[-5:]
        bo = oranlar(x, a, b, c)
        if bo is not None:
            do = abs(d[1] - a[1]) / abs(a[1] - x[1])
            boga = a[1] > x[1]
            uygun = [k for k in HARMONIK if b_uyar(bo, k) and HARMONIK[k][2] - HARMONIK_PAY <= do <= HARMONIK[k][3] + HARMONIK_PAY]
            if uygun:
                k = min(uygun, key=lambda k: abs(do - (HARMONIK[k][2] + HARMONIK[k][3]) / 2))
                return {"durum": "tamam", "ad": k, "b": bo, "d_oran": do, "d": d[1], "i": d[0], "nokta": nok[-5:], "yon": 1 if boga else -1}
            bek = [k for k in HARMONIK if b_uyar(bo, k) and do < HARMONIK[k][2] - HARMONIK_PAY]
            if bek:                                     # D yonunde ilerliyor: en yakin hedef bolge
                k = min(bek, key=lambda k: HARMONIK[k][2])
                xa = a[1] - x[1]
                h = sorted(a[1] - xa * o for o in HARMONIK[k][2:])
                if h[0] > 0:
                    return {"durum": "bekliyor", "ad": k, "b": bo, "d_alt": h[0], "d_ust": h[1], "boga": boga, "nokta": nok[-5:-1], "yon": 0}
    return None


def gann(gor):
    """Gorunen ana hareketin baslangicindan 1x1, 2x1, 1x2 acilari. 45 derece = grafigin kosegeni (aralik yuksekligi / mum sayisi)."""
    n = len(gor)
    iy, id_ = int(np.argmax(gor["High"].values)), int(np.argmin(gor["Low"].values))
    y, d, son = float(gor["High"].iloc[iy]), float(gor["Low"].iloc[id_]), float(gor["Close"].iloc[-1])
    if not y > d or iy == id_:
        return None
    yukari = id_ < iy
    i0, p0 = (id_, d) if yukari else (iy, y)
    gecen = n - 1 - i0
    if gecen < 5:
        return None
    birim = (y - d) / (n - 1) * (1 if yukari else -1)
    a = {ad: p0 + birim * k * gecen for ad, k in (("2x1", 2.0), ("1x1", 1.0), ("1x2", 0.5))}
    if min(a.values()) <= 0:
        a = {k: v for k, v in a.items() if v > 0}
        if "1x1" not in a:
            return None
    if yukari:
        yon = 1 if son >= a["1x1"] else -1 if son < a["1x2"] else 0
    else:
        yon = -1 if son <= a["1x1"] else 1 if "1x2" in a and son > a["1x2"] else 0
    return {"yukari": yukari, "tarih": gor.index[i0], "baslangic": p0, "i0": i0, "birim": birim, "acilar": a, "ustunde": son >= a["1x1"], "yon": yon}


def dirgen(nok, n, son):
    """Andrews: kesinlesmis son uc donus noktasi. Medyan, 1. noktadan 2-3'un ortasina gider; dis cizgiler 2 ve 3'ten paraleldir."""
    if len(nok) < 4:
        return None
    p1, p2, p3 = nok[-4:-1]
    ox, oy = (p2[0] + p3[0]) / 2, (p2[1] + p3[1]) / 2
    if ox <= p1[0]:
        return None
    e = (oy - p1[1]) / (ox - p1[0])
    x = n - 1
    med = p1[1] + e * (x - p1[0])
    d2, d3 = p2[1] + e * (x - p2[0]), p3[1] + e * (x - p3[0])
    alt, ust = min(d2, d3), max(d2, d3)
    if alt <= 0 or not alt < med < ust:
        return None
    gen = ust - alt
    if son > ust + gen or son < alt - gen:              # cizgiler fiyattan kopmus: anlamsiz
        return None
    yer = "ust_disi" if son > ust else "alt_disi" if son < alt else "ust_yari" if son >= med else "alt_yari"
    return {"nokta": (p1, p2, p3), "e": e, "medyan": med, "alt": alt, "ust": ust, "yer": yer, "egim": 1 if e > 0 else -1, "yon": {"ust_disi": 1, "alt_disi": -1}.get(yer, 0)}


def elliott(nok):
    """5 itki dalgasi kurallari: 2. dalga 1'in baslangicini gecmez, 3. dalga 1-3-5'in en kisasi degildir, 4. dalga 1'in alanina girmez, 3 ve 5 yeni uc yapar."""
    def itki(p):
        s = 1 if p[1][1] > p[0][1] else -1
        v = [s * q[1] for q in p]
        d1, d3, d5 = v[1] - v[0], v[3] - v[2], v[5] - v[4]
        return s if (v[2] > v[0] and v[3] > v[1] and v[4] > v[1] and v[5] > v[3] and d3 >= min(d1, d5)) else 0
    for kalan in (3, 2, 1, 0):                          # tamamlanmis itkiden sonra kac duzeltme dalgasi var
        if len(nok) >= 6 + kalan:
            p = nok[len(nok) - 6 - kalan:len(nok) - kalan]
            s = itki(p)
            if not s:
                continue
            bas, bit = p[0][1], p[5][1]
            z = sorted(bit - (bit - bas) * o for o in (0.382, 0.618))
            r = nok[len(nok) - kalan:] if kalan else []
            if any(s * q[1] > s * bit for q in r) or any(s * q[1] < s * bas for q in r):
                continue                                # duzeltme 5'in ucunu ya da itkinin baslangicini asti: sayim gecersiz
            return {"durum": "duzeltme" if kalan else "bes", "s": s, "kalan": kalan, "bas": bas, "bit": bit, "i0": p[0][0], "i5": p[5][0], "nokta": list(p) + list(r), "bolge": z, "yon": (s if kalan == 3 else -s)}
    if len(nok) >= 5:                                   # 1-2-3 tamam, 4 suruyor (son nokta gecici)
        p = nok[-5:]
        s = 1 if p[1][1] > p[0][1] else -1
        v = [s * q[1] for q in p]
        if v[2] > v[0] and v[3] > v[1] and v[4] > v[1] and (v[3] - v[2]) >= (v[1] - v[0]):
            return {"durum": "dort", "s": s, "kalan": 0, "bas": p[0][1], "bit": p[3][1], "i0": p[0][0], "i5": p[3][0], "nokta": list(p), "sinir": p[1][1], "yon": s}
    return None


def pivot_noktalari(tum, gun):
    """Onceki TAMAMLANMIS haftanin (kisa gorunum) ya da ayin klasik pivotlari."""
    son = tum.index[-1]
    kod = "W" if gun <= 100 else "M"
    donem = tum.index.to_period(kod)
    onceki = tum[donem < son.to_period(kod)]
    if onceki.empty:
        return None
    onceki = onceki[onceki.index.to_period(kod) == onceki.index[-1].to_period(kod)]
    h, l, c, f = float(onceki["High"].max()), float(onceki["Low"].min()), float(onceki["Close"].iloc[-1]), float(tum["Close"].iloc[-1])
    if not h > l:
        return None
    p = (h + l + c) / 3
    s = {"S3": l - 2 * (h - p), "S2": p - (h - l), "S1": 2 * p - h, "P": p, "R1": 2 * p - l, "R2": p + (h - l), "R3": h + 2 * (p - l)}
    s = {k: v for k, v in s.items() if v > 0}
    alt = max((k for k in s if s[k] <= f), key=lambda k: s[k], default=None)
    ust = min((k for k in s if s[k] > f), key=lambda k: s[k], default=None)
    return {"hafta": kod == "W", "s": s, "alt": alt, "ust": ust, "yon": 1 if f > p else -1}


# ------------------------------------------------------------------ 2. destek, direnc, trend
def _yerel(h, k=5):
    """k mum saginda ve solunda en uc olan noktalar: (tepeler, dipler) [(i, fiyat)]. Esit komsularda yalniz ilki (bir donus iki temas sayilmaz)."""
    y, d, n = h["High"].values, h["Low"].values, len(h)
    t = [(i, float(y[i])) for i in range(k, n - k) if int(np.argmax(y[i - k:i + k + 1])) == k]
    b = [(i, float(d[i])) for i in range(k, n - k) if int(np.argmin(d[i - k:i + k + 1])) == k]
    return t, b


def destek_direnc(gor, a):
    """Yarim ATR icinde kumelenen donus noktalari; en az 2 temas. Son 10 mumda hacimli kirilim ayrica bildirilir."""
    t, b = _yerel(gor)
    nok = sorted(p for _, p in t + b)
    son = float(gor["Close"].iloc[-1])
    if not nok or a <= 0:
        return None
    kume = [[nok[0]]]
    for p in nok[1:]:
        if p - kume[-1][0] <= 0.5 * a:
            kume[-1].append(p)
        else:
            kume.append([p])
    sev = [(float(np.mean(k)), len(k)) for k in kume if len(k) >= 2]
    if not sev:
        return None
    alt = max((s for s in sev if s[0] <= son), default=None)
    ust = min((s for s in sev if s[0] > son), default=None)
    kir = None
    c, v = gor["Close"].values, gor["Volume"].fillna(0)
    ort = v.rolling(20).mean().shift(1).values
    for s, k in sev:
        for i in range(max(len(c) - 10, 1), len(c)):
            hacimli = ort[i] == ort[i] and ort[i] > 0 and v.values[i] > 1.2 * ort[i]
            if hacimli and c[i - 1] <= s < c[i] and son > s:
                kir = {"seviye": s, "yukari": True, "tarih": gor.index[i]}
            elif hacimli and c[i - 1] >= s > c[i] and son < s:
                kir = {"seviye": s, "yukari": False, "tarih": gor.index[i]}
    return {"alt": alt, "ust": ust, "kirilim": kir, "yon": 0 if not kir else 1 if kir["yukari"] else -1}


def trend_cizgisi(gor, a):
    """Yukselen dipler / alcalan tepeler: en cok temasli, son 5 mumdan once kapanisla kirilmamis dogru. Paraleli karsi uca tasinir (kanal)."""
    if a <= 0:
        return None
    t, b = _yerel(gor)
    c, n = gor["Close"].values, len(gor)
    son = float(c[-1])
    aday = []
    for noks, s in ((b, 1), (t, -1)):
        for i in range(len(noks)):
            for j in range(i + 1, len(noks)):
                p, q = noks[i], noks[j]
                if s * (q[1] - p[1]) <= 0 or q[0] - p[0] < 10:
                    continue
                x = np.arange(p[0], n)
                cz = p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0])
                fark = s * (c[p[0]:] - cz)
                if (fark[:-5] < -0.5 * a).any() or cz[-1] <= 0:
                    continue
                temas = sum(1 for k, f in noks if k >= p[0] and abs(f - _dogru(p, q, k)) <= 0.5 * a)
                aday.append((temas, q[0] - p[0], s, p, q, float(cz[-1])))
    if not aday:
        return None
    temas, _, s, p, q, simdi = max(aday, key=lambda z: (z[0], z[1]))
    if abs(son - simdi) > 15 * a:
        return None
    karsi = gor["High"].values if s > 0 else gor["Low"].values
    x = np.arange(p[0], n)
    kayma = s * (karsi[p[0]:] - (p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0])))
    kirik = s * (son - simdi) < -0.5 * a
    return {"yukselen": s > 0, "temas": temas, "simdi": simdi, "i0": p[0], "p0": p[1], "e": (q[1] - p[1]) / (q[0] - p[0]), "kayma": s * float(kayma.max()), "kanal": simdi + s * float(kayma.max()), "bas": gor.index[p[0]], "kirik": bool(kirik), "yon": -s if kirik else s}


# ------------------------------------------------------------------ 3. grafik ve mum formasyonlari
def formasyonlar(gor, nok, a):
    """OBO / ters OBO, kama, ucgen, bayrak / flama, fincan-kulp. Cift tepe / dip eski ozette ('Son Durum') zaten var. Bulunanlarin listesi (en cok 2)."""
    out = []
    c, n = gor["Close"].values, len(gor)
    son = float(c[-1])
    if a <= 0:
        return out
    # omuz-bas-omuz: 5 ardisik donus noktasi, bas iki omuzdan da belirgin (bas yuksekliginin en az %20'si), omuzlar birbirine yakin
    for bas in range(max(len(nok) - 7, 0), len(nok) - 4):
        p = nok[bas:bas + 5]
        s = p[0][2]
        so, b1, h, b2, sg = p
        boyun_h = _dogru(b1, b2, h[0])
        boy = s * (h[1] - boyun_h)
        if boy < 2 * a:
            continue
        o1, o2 = s * (so[1] - _dogru(b1, b2, so[0])), s * (sg[1] - _dogru(b1, b2, sg[0]))
        if min(o1, o2) < 0.25 * boy or max(o1, o2) > 0.8 * boy or abs(o1 - o2) > 0.35 * boy or abs(b1[1] - b2[1]) > 0.5 * boy:
            continue
        if n - 1 - sg[0] > 40:
            continue
        boyun = _dogru(b1, b2, n - 1)
        if s * (son - h[1]) > 0 or boyun <= 0:           # fiyat basi gecti: formasyon bozuldu
            continue
        hedef = boyun - s * boy
        kirik = s * (son - boyun) < 0
        if hedef <= 0 or (kirik and s * (son - hedef) < 0):    # hedef zaten gerceklesti
            continue
        out.append({"ad": "obo" if s > 0 else "ters_obo", "nokta": p, "boyun": boyun, "hedef": hedef, "kirik": bool(kirik), "yon": -s if kirik else 0})
        break
    # kama / ucgen: son donus noktalarinin tepeleri ve dipleri daralan iki cizgi
    son6 = nok[-6:]
    tp, dp = [q for q in son6 if q[2] > 0], [q for q in son6 if q[2] < 0]
    if len(tp) >= 2 and len(dp) >= 2 and len(son6) >= 5 and n - 1 - son6[-1][0] <= 15:
        et, kt = np.polyfit([q[0] for q in tp], [q[1] for q in tp], 1)
        ed, kd = np.polyfit([q[0] for q in dp], [q[1] for q in dp], 1)
        x0, x1 = son6[0][0], n - 1
        g0, g1 = (et * x0 + kt) - (ed * x0 + kd), (et * x1 + kt) - (ed * x1 + kd)
        ust, alt = et * x1 + kt, ed * x1 + kd
        sapma = max([abs(q[1] - (et * q[0] + kt)) for q in tp] + [abs(q[1] - (ed * q[0] + kd)) for q in dp])
        if g0 > 0 and 0 < g1 <= 0.7 * g0 and sapma <= 1.0 * a and alt > 0:
            mt, md = et * (x1 - x0) / g0, ed * (x1 - x0) / g0
            dt, dd = abs(mt) < 0.15, abs(md) < 0.15
            ad = ("yukselen_ucgen" if dt and md > 0 else "alcalan_ucgen" if dd and mt < 0 else "simetrik_ucgen" if mt < 0 < md else
                  "yukselen_kama" if mt > 0 and md > 0 else "alcalan_kama" if mt < 0 and md < 0 else None)
            if ad:
                y = 1 if son > ust else -1 if son < alt else 0
                out.append({"ad": ad, "i0": x0, "ust0": float(et * x0 + kt), "alt0": float(ed * x0 + kd), "ust": float(ust), "alt": float(alt), "kirik": y, "yon": y})
    # bayrak / flama: en cok 10 mumda en az 5 ATR'lik hareket (direk), ardindan 5-15 mumluk dar mola
    y_, d_ = gor["High"].values, gor["Low"].values
    for k in range(15, 4, -1):
        if n < k + 11:
            continue
        direk = c[n - 1 - k] - c[n - 11 - k]
        m_y, m_d = y_[n - k:].max(), d_[n - k:].min()
        egim = np.polyfit(np.arange(k), c[n - k:], 1)[0] * k
        s = 1 if direk > 0 else -1
        if abs(direk) >= 5 * a and (m_y - m_d) <= 0.4 * abs(direk) and s * egim <= 0.05 * abs(direk) and s * (son - c[n - 1 - k]) > -0.4 * abs(direk):
            yari = k // 2
            daralan = (y_[n - yari:].max() - d_[n - yari:].min()) < 0.6 * (y_[n - k:n - yari].max() - d_[n - k:n - yari].min())
            hedef = son + direk
            out.append({"ad": "flama" if daralan else "bayrak", "yukari": s > 0, "k": k, "direk": ((n - 11 - k, float(c[n - 11 - k])), (n - 1 - k, float(c[n - 1 - k]))), "ust": float(m_y), "alt": float(m_d), "hedef": float(hedef) if hedef > 0 else None, "yon": s})
            break
    # fincan-kulp: iki kenar birbirine yakin (%5), yuvarlak dip, sag kenardan sonra sig bir geri cekilme
    t, _b = _yerel(gor)
    for j in range(len(t) - 1, 0, -1):
        i2, k2 = t[j]
        kulp = n - 1 - i2
        if not 5 <= kulp <= 25:
            continue
        bul = None
        for i1, k1 in t[:j]:
            if i2 - i1 < 30 or abs(k1 - k2) / max(k1, k2) > 0.05:
                continue
            ic = gor["Low"].values[i1:i2 + 1]
            dip_i, dip = int(np.argmin(ic)), float(ic.min())
            derin = (min(k1, k2) - dip) / min(k1, k2)
            if not 0.10 <= derin <= 0.40 or not 0.25 <= dip_i / (i2 - i1) <= 0.75 or y_[i1:i2 + 1].max() > max(k1, k2) * 1.02:
                continue
            xx = np.linspace(-1, 1, i2 - i1 + 1)
            kk = c[i1:i2 + 1]
            pf = np.polyfit(xx, kk, 2)
            r2 = 1 - np.sum((kk - np.polyval(pf, xx)) ** 2) / np.sum((kk - kk.mean()) ** 2)
            if pf[0] <= 0 or r2 < 0.7 or (k2 - d_[i2:].min()) > 0.5 * (min(k1, k2) - dip):
                continue
            kenar = max(k1, k2)
            bul = {"ad": "fincan", "i1": i1, "i2": i2, "egri": [float(v) for v in np.polyval(pf, xx)], "kenar": float(kenar), "hedef": float(kenar + (min(k1, k2) - dip)), "kirik": bool(son > kenar), "yon": 1 if son > kenar else 0}
            break
        if bul:
            out.append(bul)
            break
    return out[:2]


def mumlar(tum, bugun=None):
    """Tamamlanmis son 3 mumda gorulen en guncel mum formasyonu. Bugunun mumu gun bitmeden degisebilecegi icin sayilmaz."""
    if "Open" not in tum.columns:
        return None
    h = tum
    if bugun is not None and h.index[-1].normalize() >= pd.Timestamp(bugun).normalize():
        h = h.iloc[:-1]
    h = h.dropna(subset=["Open"])
    if len(h) < 30 or not (h["High"] > h["Low"]).tail(10).all():
        return None
    o, y, d, c = (h[k].values for k in ("Open", "High", "Low", "Close"))
    ort_g = pd.Series(abs(c - o)).rolling(14).mean().shift(1).values
    a = atr(h)

    def bak(i):
        g, ar = abs(c[i] - o[i]), y[i] - d[i]
        ust, alt = y[i] - max(c[i], o[i]), min(c[i], o[i]) - d[i]
        art = c[i] > o[i]
        onc = lambda k: c[i - k] - c[i - k - 7]           # formasyondan onceki 7 mumluk hareket
        uzun = lambda k: abs(c[k] - o[k]) > 1.0 * ort_g[k]
        yon1, yon2, yon3 = onc(1), onc(2), onc(3)
        if all(c[i - k] > o[i - k] and uzun(i - k) for k in range(3)) and c[i] > c[i - 1] > c[i - 2] and o[i] < c[i - 1] and o[i - 1] < c[i - 2] and yon3 < 0:
            return "uc_asker", 1
        if all(c[i - k] < o[i - k] and uzun(i - k) for k in range(3)) and c[i] < c[i - 1] < c[i - 2] and o[i] > c[i - 1] and o[i - 1] > c[i - 2] and yon3 > 0:
            return "uc_karga", -1
        g1, g2 = abs(c[i - 1] - o[i - 1]), abs(c[i - 2] - o[i - 2])
        if c[i - 2] < o[i - 2] and uzun(i - 2) and g1 < 0.4 * g2 and max(c[i - 1], o[i - 1]) <= (c[i - 2] + o[i - 2]) / 2 and art and c[i] > (c[i - 2] + o[i - 2]) / 2 and yon3 < -a:
            return "sabah", 1
        if c[i - 2] > o[i - 2] and uzun(i - 2) and g1 < 0.4 * g2 and min(c[i - 1], o[i - 1]) >= (c[i - 2] + o[i - 2]) / 2 and not art and c[i] < (c[i - 2] + o[i - 2]) / 2 and yon3 > a:
            return "aksam", -1
        if c[i - 1] < o[i - 1] and art and o[i] <= c[i - 1] and c[i] >= o[i - 1] and uzun(i) and yon2 < -a:
            return "yutan_boga", 1
        if c[i - 1] > o[i - 1] and not art and o[i] >= c[i - 1] and c[i] <= o[i - 1] and uzun(i) and yon2 > a:
            return "yutan_ayi", -1
        if ar >= 0.6 * a:
            if g <= 0.35 * ar and alt >= 2 * g and ust <= 0.15 * ar and g > 0.05 * ar:
                if yon1 < -a:
                    return "cekic", 1
                if yon1 > a:
                    return "asili_adam", -1
            if g <= 0.35 * ar and ust >= 2 * g and alt <= 0.15 * ar and g > 0.05 * ar:
                if yon1 < -a:
                    return "ters_cekic", 1
                if yon1 > a:
                    return "kayan_yildiz", -1
            if g <= 0.05 * ar:
                return "doji", 0
        return None
    for i in range(len(h) - 1, len(h) - 4, -1):
        b = bak(i)
        if b:
            return {"ad": b[0], "tarih": h.index[i], "yon": b[1]}
    return {"ad": None, "tarih": h.index[-1], "yon": 0}


# ------------------------------------------------------------------ 4. dinamik araclar ve hacim profili
def ma200(tum):
    c = tum["Close"].dropna()
    if len(c) < 200:
        return None
    m = float(c.tail(200).mean())
    return {"deger": m, "ustunde": bool(c.iloc[-1] > m), "yon": 1 if c.iloc[-1] > m else -1}


def bollinger(tum):
    c = tum["Close"].dropna()
    if len(c) < 40:
        return None
    m, s = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    ust, alt = m + 2 * s, m - 2 * s
    gen = (4 * s / m).dropna().tail(120)
    f, u, l = float(c.iloc[-1]), float(ust.iloc[-1]), float(alt.iloc[-1])
    if not u > l:
        return None
    return {"ust": u, "alt": l, "orta": float(m.iloc[-1]), "yer": (f - l) / (u - l), "dar": bool((gen <= gen.iloc[-1]).mean() <= 0.20), "yon": 1 if f > u else -1 if f < l else 0}


def ichimoku(tum):
    if len(tum) < 78 or not (tum["High"] > tum["Low"]).tail(78).mean() > 0.9:
        return None
    orta = lambda n: (tum["High"].rolling(n).max() + tum["Low"].rolling(n).min()) / 2
    tk, kj = orta(9), orta(26)
    a, b = (tk + kj) / 2, orta(52)
    A, B = float(a.iloc[-27]), float(b.iloc[-27])         # bulut 26 mum ileri cizilir: bugunun bulutu 26 mum onceki degerler
    c = tum["Close"].values
    f, ust, alt = float(c[-1]), max(A, B), min(A, B)
    yer = 1 if f > ust else -1 if f < alt else 0
    return {"ust": ust, "alt": alt, "yer": yer, "tenkan": float(tk.iloc[-1]), "kijun": float(kj.iloc[-1]), "chikou": bool(f > c[-27]), "ileri": 1 if float(a.iloc[-1]) >= float(b.iloc[-1]) else -1, "yon": yer}


def hacim_profili(gor):
    v = gor["Volume"].fillna(0).values.astype(float)
    if v.sum() <= 0 or len(gor) < 20:
        return None
    d, y = gor["Low"].values.astype(float), gor["High"].values.astype(float)
    alt, ust = d.min(), y.max()
    if not ust > alt:
        return None
    kenar = np.linspace(alt, ust, PROFIL_KUTU + 1)
    gen = kenar[1] - kenar[0]
    kutu = np.zeros(PROFIL_KUTU)
    for lo, hi, w in zip(d, y, v):                        # gunluk hacim, gunun fiyat araligina esit dagitilir (gun ici dagilim bilinmez)
        if hi - lo < 1e-12:
            kutu[min(int((lo - alt) / gen), PROFIL_KUTU - 1)] += w
        else:
            kutu += w * np.clip(np.minimum(kenar[1:], hi) - np.maximum(kenar[:-1], lo), 0, None) / (hi - lo)
    p = int(np.argmax(kutu))
    lo = hi = p
    while kutu[lo:hi + 1].sum() < 0.70 * kutu.sum():
        s_alt, s_ust = kutu[lo - 1] if lo > 0 else -1, kutu[hi + 1] if hi < PROFIL_KUTU - 1 else -1
        if s_ust >= s_alt:
            hi += 1
        else:
            lo -= 1
    f, poc = float(gor["Close"].iloc[-1]), float(kenar[p] + gen / 2)
    dal, dust = float(kenar[lo]), float(kenar[hi + 1])
    return {"poc": poc, "kenar": kenar.tolist(), "kutu": kutu.tolist(), "alt": dal, "ust": dust, "az_islem": bool((v == 0).mean() > 0.10), "yon": 1 if f > dust else -1 if f < dal else 0}


def momentum(tum):
    c = tum["Close"].dropna()
    if len(c) < 40:
        return None
    import teknik_gosterge as TG
    r = float(TG.rsi_serisi(c).iloc[-1])
    m, s, _h = TG.macd_serisi(c)
    m, s = float(m.iloc[-1]), float(s.iloc[-1])
    if not (r == r and m == m and s == s):
        return None
    return {"rsi": r, "macd_ust": m > s, "yon": 1 if m > s and r > 50 else -1 if m < s and r < 50 else 0}


# ------------------------------------------------------------------ kesisim (konfluans)
def kesisim(s, son, a, ma50=None):
    """Farkli yontemlerin seviyeleri yarim ATR icinde ust uste geliyorsa bolge. Her yontem bir kez sayilir, en az 3 yontem; fiyatin 5 ATR cevresi."""
    if a <= 0:
        return {"alt": None, "ust": None}
    sev = []
    ekle = lambda y, v: sev.append((float(v), y)) if v is not None and v == v and v > 0 else None
    if s.get("fibonacci"):
        for o, v in s["fibonacci"]["seviyeler"].items():
            ekle("fib%g" % (o * 100), v)
    if s.get("pivot"):
        for k, v in s["pivot"]["s"].items():
            ekle("pivot" + k, v)
    for k, alan, ad in (("gann", None, None), ("dirgen", "medyan", "dirgen"), ("trend", "simdi", "trend"), ("ma200", "deger", "ma200"), ("hacim", "poc", "poc"),
                        ("bollinger", "ust", "bb_ust"), ("bollinger", "alt", "bb_alt"), ("ichimoku", "ust", "bulut"), ("ichimoku", "alt", "bulut")):
        if s.get(k):
            ekle(ad, s[k][alan]) if alan else ekle("gann", s[k]["acilar"]["1x1"])
    ekle("ma50", ma50)
    if s.get("destek_direnc"):
        for k in ("alt", "ust"):
            if s["destek_direnc"][k]:
                ekle("yatay", s["destek_direnc"][k][0])
    grup = lambda y: "fib" if y.startswith("fib") else "pivot" if y.startswith("pivot") else "bb" if y.startswith("bb") else y

    def en_iyi(taraf):
        lst = sorted(x for x in sev if (x[0] <= son if taraf < 0 else x[0] > son) and abs(x[0] - son) <= 5 * a)
        en = None
        for i in range(len(lst)):
            kume = {}
            for v, y in lst[i:]:
                if v - lst[i][0] > 0.5 * a:
                    break
                kume.setdefault(grup(y), (v, y))
            if len(kume) >= 3:
                d = [v for v, _ in kume.values()]
                aday = (len(kume), -abs(np.mean(d) - son), {"alt": min(d), "ust": max(d), "yontem": [y for _, y in kume.values()]})
                if en is None or aday[:2] > en[:2]:
                    en = aday
        return en[2] if en else None
    return {"alt": en_iyi(-1), "ust": en_iyi(1)}


def hesapla(tum, gor, bugun=None, gun=90):
    """Butun yontemler. gor: gorunen aralik; tum: tam gecmis (gor'un sonundan sonrasi burada kesilir). 20 mumdan kisa gorunumde None."""
    if gor is None or len(gor) < 20 or tum is None or tum.empty:
        return None
    gor = gor[gor["Close"].notna()]
    tum = tum.loc[:gor.index[-1]]
    tum = tum[tum["Close"].notna()]
    if len(gor) < 20:
        return None
    a, son = atr(tum), float(gor["Close"].iloc[-1])
    nok = zigzag(gor["High"].values, gor["Low"].values, ZIGZAG_KAT * a)
    dolu = bool((gor["High"] > gor["Low"]).mean() > 0.5)      # yalniz kapanis varsa yuksek/dusuk isteyen yontemler atlanir
    s = {"son": son, "atr": a, "dolu": dolu, "index": gor.index,
         "fibonacci": fibonacci(gor), "harmonik": harmonik(nok, son), "gann": gann(gor), "dirgen": dirgen(nok, len(gor), son), "elliott": elliott(nok),
         "pivot": pivot_noktalari(tum, gun) if dolu else None, "destek_direnc": destek_direnc(gor, a), "trend": trend_cizgisi(gor, a),
         "formasyon": formasyonlar(gor, nok, a), "mum": mumlar(tum, bugun) if dolu else None,
         "ma200": ma200(tum), "bollinger": bollinger(tum), "ichimoku": ichimoku(tum), "hacim": hacim_profili(gor), "momentum": momentum(tum)}
    ma50 = float(tum["Close"].tail(50).mean()) if len(tum) >= 50 else None
    s["kesisim"] = kesisim(s, son, a, ma50)
    return s


def yonler(s):
    """(yukari, asagi, notr) yontem sayilari; sonuc vermeyen yontemler sayilmaz."""
    y = [s[k]["yon"] for k in ("fibonacci", "harmonik", "gann", "dirgen", "elliott", "pivot", "destek_direnc", "trend", "ma200", "bollinger", "ichimoku", "hacim", "momentum") if s.get(k)]
    if s.get("mum") and s["mum"]["ad"]:
        y.append(s["mum"]["yon"])
    y += [f["yon"] for f in s["formasyon"][:1]]
    return sum(v > 0 for v in y), sum(v < 0 for v in y), sum(v == 0 for v in y)

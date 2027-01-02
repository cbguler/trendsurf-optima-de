# -*- coding: utf-8 -*-
"""AL VE TUT calismasi (GitHub Actions, gercek veriyi YALNIZ OKUR): "Onerilen Dagilim" listesini alip satmadan tutan yatirimci icin hangi strateji en cok kazandiriyor?
Neden (Bahri, 2.01.2027): amac, uygulamanin ilk acilisinda en karli yontemin onermesi. 1.01.2027 calismasi yontemleri %1-%5 zarar-kes kuraliyla sinadi; ekrandaki oneride oyle bir kural yok.

SONUCLAR GORULMEDEN SABITLENENLER:
  * Strateji: 8 secim yontemi (2.01.2027'den beri hepsi yalniz AL), Dengeli Sepet (ekrandaki kural), Dunya Endeksi ve para piyasasi fonu (XEON; yalniz kiyas).
  * Satis yok (stop yok). Karar ayin ilk islem gununun kapanisiyla, alim ertesi islem gununun kapanisindan. Liste dolmazsa bos yerler sonraki gunlerde ayni kuralla doldurulur.
  * Donem: her ay baslayan 6 aylik ve 12 aylik pencereler, Mayis 2023'ten (verinin izin verdigi en erken) Aralik 2026 sonuna.
  * Ana ayar: Orta risk, 5 varlik, 10.000 EUR. Saglamlik: Yuksek risk 10 varlik (eski calismanin ayari) ve Orta risk 5 varlik 1.000 EUR (ekranin varsayilani).
  * Maliyet: emir basi 1 EUR + taraf basi %0,25; donem sonunda kapanisla degerleme (satis masrafi yok, hepsinde ayni).
  * KARAR KURALI: varsayilan cok varlikli olmak zorunda (Bahri, 2.01.2027). Bir yontem Dengeli Sepet'in yerine ancak ANA AYARDA su DORT kosulun hepsiyle gecer: (1) 6 ayda ve (2) 12 ayda ortalama
    getirisi Dengeli Sepet'ten yuksek, (3) 12 aylik pencerelerin en az %60'inda Dengeli Sepet'i gecmis, (4) 12 ayda en cok kazandiran varligin katkisi cikarilinca da ortalamasi pozitif.
    Birden cok yontem gecerse 12 aylik ortalamasi en yuksek olan. Hicbiri gecmezse Dengeli Sepet kalir.
Sinirlar: pencereler ust uste biner (12 ayda yaklasik 3-4 bagimsiz donem); donem cogunlukla yukselen piyasa; evren bugun listelenen varliklardan olusur (listeden cikanlar yok: secim yontemleri lehine).
Baglanti dizesi asla yazdirilmaz. Ortam: NEON_DB_URL; TUT_PENCERE (deneme icin)."""
import datetime as dt
import json
import multiprocessing
import os
import time

import numpy as np
import pandas as pd

import de_optimizasyon as O
import de_sim_veri as SV
import de_simulasyon as SM
import sepet_gecmis as SG
import simulasyon_karar as K

URL = os.environ.get("NEON_DB_URL", "")
BAS = dt.date.fromisoformat(os.environ.get("KARAR_BAS", "2023-05-01"))
BIT = dt.date.fromisoformat(os.environ.get("KARAR_BIT", "2026-12-31"))
AYARLAR = {"ana": ("Orta", 5, 10000.0), "yuksek10": ("Yüksek", 10, 10000.0), "ekran1000": ("Orta", 5, 1000.0)}
YONTEMLER = list(O.SIM_YONTEMLER)
ORTAM, _satirlar = {}, []


def yaz(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    _satirlar.append(s)


def pencereler(ay):
    c, y, m = [], BAS.year, BAS.month
    while True:
        t = y * 12 + m - 1 + ay
        bit = dt.date(t // 12, t % 12 + 1, 1) - dt.timedelta(days=1)
        if bit > BIT:
            break
        c.append((ay, f"{y}-{m:02d}", dt.date(y, m, 1), bit))
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    n = int(os.environ.get("TUT_PENCERE", "0") or 0)
    return c[:n] if n else c


def sepet_fiyat(v):
    """Dengeli Sepet fonlarinin kapanis tablosu (kod sutunlu) ve AL sinyali."""
    isin = {str(x): int(i) for x, i in zip(v.meta["isin"], v.meta["instrument_id"])}
    yok = [k for k, f in O.DENGELI_FON.items() if f[0] not in isin]
    if yok:
        raise SystemExit(f"Dengeli Sepet fonu evrende yok: {yok}")      # kiyas olmadan calisma anlamsiz; uzun hesaptan once dur
    P = pd.DataFrame({k: v.C[:, v.kolon[isin[f[0]]]] for k, f in O.DENGELI_FON.items()}, index=pd.DatetimeIndex(v.dates)).ffill()
    return P, SG.sinyal_al(P)


def _gunler(v, bas, bit):
    return [i for i, d in enumerate(v.dates) if bas <= d.date() <= bit]


def _tut(f, g0, g1, sermaye):
    """Tek fon al-tut (%); alim ikinci gunun kapanisinda, yontemlerle ayni maliyet."""
    return ((sermaye - K.UCRET) / (1 + K.SPREAD) * f[g1] / f[g0] / sermaye - 1) * 100


def hucre(isim):
    ayar_adi, (ay, etiket, bas, bit) = isim
    risk, mv, sermaye = AYARLAR[ayar_adi]
    v = ORTAM["v"]
    ortak = {"ayar": ayar_adi, "ay": ay, "pencere": etiket}
    gun = _gunler(v, bas, bit)
    r = []
    for ad, iid in ((O.ENDEKS, ORTAM["msci"]), ("para_piyasasi", ORTAM["para"])):
        if iid is not None:
            r.append(dict(ortak, yontem=ad, getiri=_tut(pd.Series(v.C[:, v.kolon[iid]]).ffill().values, gun[1], gun[-1], sermaye), haric=np.nan, mdd=np.nan, alim=1))
    deger = SG.deneme(ORTAM["P"], ORTAM["A"], risk, mv, gun[1], gun[-1])
    r.append(dict(ortak, yontem=O.DENGELI, getiri=(deger * (1 - K.UCRET * mv / sermaye) - 1) * 100, haric=np.nan, mdd=np.nan, alim=mv))
    sec = {"stop": None, "max_varlik": mv, "risk": risk, "turler": set(O.KATEGORILER), "ciro_esik": None, "bekleme": 0, "ucret": K.UCRET, "spread": K.SPREAD, "gecikme": 1, "kayma": 0.0}
    for y in YONTEMLER:
        sim = SM.simule_et(v, ORTAM["g"], ORTAM["sk"], y, bas, bit, None, None, sermaye=sermaye, secenek=sec)
        ol = SM.olcutler(sim["egri"], sim["islemler"], sermaye)
        r.append(dict(ortak, yontem=y, getiri=ol["getiri"], haric=ol["getiri"] - K.en_iyi_katki(v, sim, bit) * K.SERMAYE / sermaye, mdd=ol["mdd"], alim=ol["alim"]))
    return r


def karar(df):
    """Onceden sabitlenen kural. Dondurur (secilen strateji, {yontem: [kosullar]})."""
    a = df[df["ayar"] == "ana"]
    t = {ay: a[a["ay"] == ay].pivot_table(index="pencere", columns="yontem", values="getiri") for ay in (6, 12)}
    h = a[a["ay"] == 12].groupby("yontem")["haric"].mean()
    k = {}
    for y in [y for y in YONTEMLER if y in t[12].columns]:
        k[y] = [bool(t[6][y].mean() > t[6][O.DENGELI].mean()), bool(t[12][y].mean() > t[12][O.DENGELI].mean()),
                bool((t[12][y] > t[12][O.DENGELI]).mean() >= .6), bool(h[y] > 0)]
    gecen = [y for y, x in k.items() if all(x)]
    return (max(gecen, key=lambda y: t[12][y].mean()) if gecen else O.DENGELI), k


def rapor(df):
    for ad, (risk, mv, ser) in AYARLAR.items():
        for ay in (6, 12):
            d = df[(df["ayar"] == ad) & (df["ay"] == ay)]
            if d.empty:
                continue
            t = d.pivot_table(index="pencere", columns="yontem", values="getiri")
            yaz("=" * 110)
            yaz(f"{ad}: {risk} risk, {mv} varlik, {ser:.0f} EUR, {ay} ay, {len(t)} pencere ({t.index[0]} .. {t.index[-1]})")
            yaz(f"  {'strateji':20s} {'ort%':>7s} {'ortanca%':>9s} {'zarar%':>7s} {'en kotu%':>9s} {'endeksi gecme%':>15s} {'sepeti gecme%':>14s} {'en iyi haric%':>14s} {'ort dusus%':>11s}")
            for y in t.mean().sort_values(ascending=False).index:
                x, e = t[y], d[d["yontem"] == y]
                yaz(f"  {y:20s} {x.mean():7.1f} {x.median():9.1f} {(x < 0).mean() * 100:7.0f} {x.min():9.1f} {(x > t[O.ENDEKS]).mean() * 100 if O.ENDEKS in t else np.nan:15.0f} "
                    f"{(x > t[O.DENGELI]).mean() * 100 if O.DENGELI in t else np.nan:14.0f} {e['haric'].mean():14.1f} {e['mdd'].mean():11.1f}")
            if ad == "ana":
                yil = t.groupby(t.index.str[:4]).mean().round(1)
                yaz("  baslangic yilina gore ortalama:\n" + yil.T.to_string())


def main():
    t0 = time.time()
    v, g, msci, bilgi = SV.yukle(URL, BAS, BIT, list(O.KATEGORILER))
    yaz(f"yukleme: {time.time() - t0:.0f} sn, {bilgi}")
    P, A = sepet_fiyat(v)
    yaz("sepet fonlari (gun sayisi):", P.notna().sum().to_dict())
    sk = SV.skorlar(v, g, BAS, BIT)
    yaz(f"skor bitti: {time.time() - t0:.0f} sn")
    para = v.meta.loc[v.meta["isin"] == K.ISIN_PARA, "instrument_id"]
    ORTAM.update(v=v, g=g, sk=sk, msci=msci, para=int(para.iloc[0]) if len(para) else None, P=P, A=A)
    isler = [(a, p) for a in AYARLAR for ay in (6, 12) for p in pencereler(ay)]
    yaz(f"{len(isler)} hucre x {len(YONTEMLER)} yontem")
    tum, n = [], os.cpu_count() or 1
    with multiprocessing.get_context("fork").Pool(n) as havuz:
        for i, r in enumerate(havuz.imap(hucre, isler, chunksize=1), 1):
            tum += r
            if i % 20 == 0:
                print(f"  {i}/{len(isler)} ({time.time() - t0:.0f} sn)", flush=True)
    df = pd.DataFrame(tum)
    df.to_csv("tut_ham.csv", index=False)
    rapor(df)
    s, k = karar(df)
    yaz("=" * 110)
    yaz("KARAR KURALI (ana ayar): 6 ay ort > sepet | 12 ay ort > sepet | 12 ay pencerelerin >= %60'inda gecti | en iyi varlik haric 12 ay ort > 0")
    for y, x in k.items():
        yaz(f"  {y:20s} " + " ".join("evet " if z else "HAYIR" for z in x))
    yaz("SONUC: varsayilan strateji =", s)
    json.dump({"secilen": s, "kosullar": k}, open("tut_sonuc.json", "w"))
    open("tut_rapor.txt", "w", encoding="utf-8").write("\n".join(_satirlar))


if __name__ == "__main__":
    main()

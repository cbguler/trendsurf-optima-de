# -*- coding: utf-8 -*-
"""Karar calismasi (GitHub Actions, gercek veriyi YALNIZ OKUR, muhasebe kaydi yok): hangi Butce Dagilim Stratejisi en cok kazanc getiriyor?
Veri bir kez yuklenir, Optima skoru bir kez hesaplanir. Kayan 6 aylik pencereler (2 ay adim) x stop %1/%2/%3/%5 x iki satis senaryosu x 8 yontem.
Senaryolar (Bahri, 21.12.2026): "gecikme" = karar kapanisa gore verilir, alim ve satis ertesi islem gunu kapanisinda (esik fiyati ayricaligi yok);
"gunici_kayma1" = gun ici en yuksek/en dusuk ile esik fiyatindan satis, satis fiyati %1 asagida gerceklesmis sayilir.
Siralama olcutu (Bahri, 21.12.2026): ortalama getiri; yalniz stop %1 ve %2 hucrelerinin ortalamasi (stop %3 ve %5 bilgi olarak raporlanir).
Islem maliyeti (Bahri, 21.12.2026): ana siralamadaki tum hucrelerde emir basi 1 EUR (Trade Republic resmi fiyat listesi) + taraf basi %0,25 spread (Bahri'nin secimi, kaynakli degil); acik pozisyonlar donem sonunda kapanisla degerlenir.
Ek (siralamaya girmez): likit evren (100.000 EUR) duyarlilik ve stop %1/%2 icin maliyetsiz referans (maliyetin her yontemi ne kadar dusurdugunu gostermek icin).
Dunya Endeksi adayi (Bahri, 26.12.2026): MSCI World ETF'ini pencerenin ilk gunu alip beklemek, sekiz yontemle AYNI siralamaya girer (tek alim: 1 EUR + %0,25 spread; stop ve senaryodan etkilenmez).
SECIM / SINAMA: YURUYEN (Bahri'nin istegi, 26.12.2026: secim donemi buyusun; sonuclar gorulmeden sabitlendi). Pencereler Mayis 2023'ten baslar (saklanan verinin izin verdigi en erken).
 Her pencere icin yontem, YALNIZ o pencere baslamadan BITMIS pencerelerin ortalama getirisine gore secilir (en az EN_AZ_GECMIS pencere) ve o pencerede Dunya Endeksi ile karsilastirilir.
 KARAR KURALI: son aday = butun pencerelerde ortalama getirisi en yuksek yontem. Varsayilan olmasi icin UC kosul: (1) yuruyen secimin sinama ortalamasi endeksten yuksek, (2) sinama pencerelerinin
 en az yarisinda endeksi gecmis, (3) son adayin butun pencerelerdeki ortalamasi endeksten yuksek. Biri bile saglanmazsa oneri Dunya Endeksi'dir.
 Ek rapor: en cok kazandiran varligin katkisi cikarilinca getiri (yeniden simulasyon degil, katki cikarma), para piyasasi ETF'i (XEON) kiyasi, donem yarilari arasinda sira korelasyonu.
Ortak ayar: 10.000 EUR, risk Yuksek, 10 varlik, tum varlik turleri, stop sonrasi bekleme 1 gun.
Baglanti dizesi asla yazdirilmaz. Ortam: NEON_DB_URL; KARAR_BAS, KARAR_BIT, KARAR_PENCERE (deneme icin)."""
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

URL = os.environ.get("NEON_DB_URL", "")
BAS = dt.date.fromisoformat(os.environ.get("KARAR_BAS", "2023-05-01"))
BIT = dt.date.fromisoformat(os.environ.get("KARAR_BIT", "2026-12-31"))
SERMAYE = 10000.0
YONTEMLER = list(O.STRATEJILER)
STOPLAR = (0.01, 0.02, 0.03, 0.05)
SIRALAMA_STOPLARI = (0.01, 0.02)
ENDEKS = "dunya_endeksi"
EN_AZ_GECMIS = 4           # yuruyen secim icin en az bitmis pencere sayisi
ISIN_PARA = "LU0290358497"  # Xtrackers II EUR Overnight Rate Swap (XEON): para piyasasi kiyasi, siralamaya girmez
UCRET = 1.0                # EUR, emir basina
SPREAD = 0.0025            # taraf basina oran
SENARYOLAR = {"gecikme": {"gecikme": 1, "kayma": 0.0}, "gunici_kayma1": {"gecikme": 0, "kayma": 0.01}}
CIKTI = "karar_rapor.txt"
_satirlar = []


def yaz(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    _satirlar.append(s)


def ayar(stop, senaryo, likit, maliyetli=True):
    d = {"stop": stop, "max_varlik": 10, "risk": "Yüksek", "turler": set(O.KATEGORILER), "ciro_esik": 100000.0 if likit else None, "bekleme": 1,
         "ucret": UCRET if maliyetli else 0.0, "spread": SPREAD if maliyetli else 0.0}
    d.update(SENARYOLAR[senaryo])
    return d


def pencereler():
    cikti = []
    y, m = BAS.year, BAS.month
    while True:
        bas = dt.date(y, m, 1)
        ym = y * 12 + (m - 1) + 6
        bit = dt.date(ym // 12, ym % 12 + 1, 1) - dt.timedelta(days=1)
        if bit > BIT:
            break
        cikti.append((f"{y}-{m:02d}", bas, bit))
        m += 2
        if m > 12:
            y, m = y + 1, m - 12
    n = int(os.environ.get("KARAR_PENCERE", "0") or 0)
    return cikti[:n] if n else cikti


def al_tut(v, bas, bit, iid, maliyetli):
    """Ilk gun alip tutma: olcutler sozlugu ya da None. Maliyet yontemlerle ayni: tek alimda ucret + spread, donem sonunda kapanisla degerleme."""
    if iid is None or iid not in v.kolon:
        return None
    net = (SERMAYE - UCRET) / (1.0 + SPREAD) if maliyetli else SERMAYE
    e = SM.referans_al_tut(v, bas, bit, iid, net)
    if e is None:
        return None
    ol = SM.olcutler(e, [], net)
    return dict(ol, getiri=(float(e.iloc[-1]) / SERMAYE - 1.0) * 100.0, alim=1, devir=100.0)


def en_iyi_katki(v, sim, bit):
    """En cok kazandiran varligin sermayeye orani (%): satislar - alimlar + donem sonunda elde kalanin degeri."""
    k, elde = {}, {}
    for x in sim["islemler"]:
        i, isaret = int(x["iid"]), (1 if x["yon"] == "SAT" else -1)
        k[i] = k.get(i, 0.0) + isaret * x["adet"] * x["fiyat"]
        elde[i] = elde.get(i, 0.0) - isaret * x["adet"]
    son = max(i for i, d in enumerate(v.dates) if d.date() <= bit)
    for i, a in elde.items():
        if a > 1e-9:
            f = pd.Series(v.C[:son + 1, v.kolon[i]]).dropna()
            k[i] += a * float(f.iloc[-1]) if len(f) else 0.0
    return max([0.0] + list(k.values())) / SERMAYE * 100.0


def yuruyen(ana):
    """Her pencere icin gecmisten secilen yontem ve o penceredeki sonucu. Dondurur DataFrame (pencere, gecmis, secilen, getiri, haric, endeks, para)."""
    p = ana.drop_duplicates("pencere").sort_values("bas")
    t = ana.pivot_table(index="pencere", columns="yontem", values="getiri", aggfunc="mean")
    h = ana.pivot_table(index="pencere", columns="yontem", values="getiri_haric", aggfunc="mean")
    yontem = [y for y in YONTEMLER if y in t.columns]
    r = []
    for x in p.itertuples():
        gecmis = list(p.loc[p["bit"] < x.bas, "pencere"])      # yalniz bu pencere baslamadan bitmis olanlar
        if len(gecmis) < EN_AZ_GECMIS:
            continue
        aday = t.loc[gecmis, yontem].mean().idxmax()
        r.append({"pencere": x.pencere, "gecmis": len(gecmis), "secilen": aday, "getiri": t.loc[x.pencere, aday], "haric": h.loc[x.pencere, aday], "endeks": t.loc[x.pencere, ENDEKS], "para": x.para})
    return pd.DataFrame(r)


def hukum(ana):
    """Yuruyen secim/sinama raporu ve karar kurali. ana: siralama hucreleri (stop %1 ve %2, iki senaryo, maliyetli)."""
    if ENDEKS not in set(ana["yontem"]):
        return None
    w = yuruyen(ana)
    if w.empty:
        return None
    yaz(f"YURUYEN SECIM / SINAMA (6 aylik getiri %; {ana['pencere'].nunique()} pencere, {len(w)} sinama; pencereler 2 ay arayla ortusur, bagimsiz donem sayisi bunun yaklasik ucte biridir)")
    yaz("  pencere  gecmis  secilen                getiri  en_iyi_varliksiz  endeks   fark")
    for x in w.itertuples():
        yaz(f"  {x.pencere}  {x.gecmis:6d}  {x.secilen:20s} {x.getiri:8.2f} {x.haric:17.2f} {x.endeks:7.2f} {x.getiri - x.endeks:+6.2f}")
    sg, se, ustu = float(w["getiri"].mean()), float(w["endeks"].mean()), int((w["getiri"] > w["endeks"]).sum())
    yaz(f"  ORTALAMA: secilen {sg:.2f} (en iyi varliksiz {w['haric'].mean():.2f}), Dunya Endeksi {se:.2f}, para piyasasi {w['para'].mean():.2f}; endeksi gectigi pencere {ustu}/{len(w)}")
    t = ana.pivot_table(index="pencere", columns="yontem", values="getiri", aggfunc="mean")
    sirali = list(ana.drop_duplicates("pencere").sort_values("bas")["pencere"])
    yontem = [y for y in YONTEMLER if y in t.columns]
    yari = len(sirali) // 2
    kor = float(t.loc[sirali[:yari], yontem].mean().rank().corr(t.loc[sirali[yari:], yontem].mean().rank()))
    ort = t[yontem].mean().sort_values(ascending=False)
    aday, endeks = ort.index[0], float(t[ENDEKS].mean())
    kosul = {"yuruyen_ortalama": sg > se, "en_az_yarisi": ustu * 2 >= len(w), "butun_donem": float(ort.iloc[0]) > endeks}
    oneri = aday if all(kosul.values()) else ENDEKS
    yaz(f"  yontemlerin ilk ve ikinci yaridaki sira korelasyonu: {kor:.2f}")
    yaz(f"  SON ADAY (butun {len(sirali)} pencere): {aday} {ort.iloc[0]:.2f}, Dunya Endeksi {endeks:.2f}")
    yaz("  KOSULLAR: " + ", ".join(f"{k}={'EVET' if x else 'HAYIR'}" for k, x in kosul.items()) + f" -> ONERI: {oneri}")
    return {"oneri": oneri, "son_aday": aday, "kosullar": {k: bool(x) for k, x in kosul.items()}, "yuruyen_ortalama": sg, "endeks_ortalama": se, "ustu": ustu, "sinama": len(w), "korelasyon": kor,
            "para_piyasasi": float(w["para"].mean()), "secimler": w[["pencere", "secilen"]].values.tolist()}


ORTAM = {}


def _hucre(isim):
    """Tek (kosul, senaryo, pencere) hucresi: Dunya Endeksi + sekiz yontem satirlari."""
    (likit, maliyetli, stop), senaryo, (etiket, bas, bit) = isim
    v, msci = ORTAM["v"], ORTAM["msci"]
    ref = al_tut(v, bas, bit, msci, False)
    pp = al_tut(v, bas, bit, ORTAM["para"], maliyetli)
    ortak = {"likit": likit, "maliyetli": maliyetli, "senaryo": senaryo, "stop": stop, "pencere": etiket, "bas": bas, "bit": bit,
             "msci": ref["getiri"] if ref else np.nan, "para": pp["getiri"] if pp else np.nan}
    r = []
    en = al_tut(v, bas, bit, msci, maliyetli)
    if en:
        r.append(dict(ortak, yontem=ENDEKS, getiri=en["getiri"], getiri_haric=np.nan, mdd=en["mdd"], sharpe=en["sharpe"], alim=1, devir=en["devir"]))
    for y in YONTEMLER:
        sim = SM.simule_et(v, ORTAM["g"], ORTAM["sk"], y, bas, bit, None, None, sermaye=SERMAYE, secenek=ayar(stop, senaryo, likit, maliyetli))
        ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
        r.append(dict(ortak, yontem=y, getiri=ol["getiri"], getiri_haric=ol["getiri"] - en_iyi_katki(v, sim, bit), mdd=ol["mdd"], sharpe=ol["sharpe"], alim=ol["alim"], devir=ol["devir"]))
    return r


def main():
    t0 = time.time()
    v, g, msci, bilgi = SV.yukle(URL, BAS, BIT, list(O.KATEGORILER))
    yaz(f"yukleme: {time.time() - t0:.0f} sn, {bilgi}")
    t1 = time.time()
    sk = SV.skorlar(v, g, BAS, BIT)
    yaz(f"skor: {time.time() - t1:.0f} sn")
    pen = pencereler()
    m = getattr(v, "meta", None)
    para = m.loc[m["isin"] == ISIN_PARA] if m is not None and "isin" in m.columns else []
    para_iid = int(para["instrument_id"].iloc[0]) if len(para) else None
    yaz(f"para piyasasi kiyasi: {para['name'].iloc[0] if len(para) else 'evrende YOK'}; pencereler: {pen[0][0]} .. {pen[-1][0]} ({len(pen)})")
    yaz("=" * 100)
    yaz(f"KARAR CALISMASI: {len(pen)} pencere (6 ay, 2 ay adim) x {len(STOPLAR)} stop x {len(SENARYOLAR)} senaryo x {len(YONTEMLER)} yontem + Dunya Endeksi, emir basi {UCRET:g} EUR + taraf basi %{SPREAD * 100:g} spread (+ likit evren ve maliyetsiz referans); sermaye {SERMAYE:.0f}")
    tum = []
    kosullar = [(False, True, st_) for st_ in STOPLAR] + [(True, True, st_) for st_ in STOPLAR] + [(False, False, st_) for st_ in SIRALAMA_STOPLARI]      # (likit, maliyetli, stop)
    isler = [(k, sen, p) for k in kosullar for sen in SENARYOLAR for p in pen]
    ORTAM.update(v=v, g=g, sk=sk, msci=msci, para=para_iid)
    surec = max(1, min(int(os.environ.get("KARAR_SUREC", "0") or 0) or (os.cpu_count() or 1), len(isler)))
    yaz(f"{len(isler) * len(YONTEMLER)} simulasyon, {surec} surec")
    if surec == 1:
        gelen = map(_hucre, isler)
    else:                                                       # Linux 'fork': fiyat matrisi kopyalanmadan paylasilir
        havuz = multiprocessing.get_context("fork").Pool(surec)
        gelen = havuz.imap(_hucre, isler, chunksize=1)          # sira korunur: sonuc surec sayisindan bagimsiz
    for n, satirlar in enumerate(gelen, 1):
        tum += satirlar
        if n % 20 == 0 or n == len(isler):
            print(f"  {n}/{len(isler)} hucre bitti ({time.time() - t0:.0f} sn)", flush=True)
    if surec > 1:
        havuz.close(); havuz.join()
    df = pd.DataFrame(tum)
    df.to_csv("karar_ham.csv", index=False)
    tum_stop = df[(~df["likit"]) & df["maliyetli"]]
    ana = tum_stop[tum_stop["stop"].isin(SIRALAMA_STOPLARI)]
    yaz("=" * 100)
    yaz("ANA SIRALAMA (siralama olcutu: ortalama getiri %; tum pencere x stop (%1,%2) x senaryo hucrelerinin ortalamasi)")
    genel = ana.groupby("yontem")["getiri"].mean().sort_values(ascending=False)
    ref_ort = ana.drop_duplicates(["pencere"])["msci"].mean()
    yaz("  sira yontem               ort_getiri  gecikme  gunici_kayma1  MSCI_ustu%  en_kotu_hucre  ort_devir%")
    msci_sut = ana.drop_duplicates(["pencere"]).set_index("pencere")["msci"]
    for i, (y, ort) in enumerate(genel.items(), 1):
        d = ana[ana["yontem"] == y]
        s1 = d[d["senaryo"] == "gecikme"]["getiri"].mean()
        s2 = d[d["senaryo"] == "gunici_kayma1"]["getiri"].mean()
        ustu = float((d["getiri"].values > d["msci"].values).mean() * 100.0)
        yaz(f"  {i:4d} {y:20s} {ort:9.2f} {s1:9.2f} {s2:14.2f} {ustu:10.0f} {d['getiri'].min():14.2f} {d['devir'].mean():11.0f}")
    yaz(f"  MSCI World al-tut ortalama getiri (ayni pencereler, maliyetsiz): {ref_ort:.2f}")
    yaz("")
    h = hukum(ana)
    yaz("")
    yaz("SENARYO BAZINDA SIRALAMA (ortalama getiri %, stop %1 ve %2 ortalamasi):")
    for sen in SENARYOLAR:
        o = ana[ana["senaryo"] == sen].groupby("yontem")["getiri"].mean().sort_values(ascending=False)
        yaz(f"  {sen}: " + " > ".join(f"{y}({v_:.1f})" for y, v_ in o.items()))
    yaz("")
    yaz("STOP BAZINDA SIRALAMA (ortalama getiri %, iki senaryo ortalamasi; %3 ve %5 yalniz bilgi):")
    for stop in STOPLAR:
        o = tum_stop[tum_stop["stop"] == stop].groupby("yontem")["getiri"].mean().sort_values(ascending=False)
        yaz(f"  stop %{stop * 100:.0f}: " + " > ".join(f"{y}({v_:.1f})" for y, v_ in o.items()))
    yaz("")
    yaz("TUTARLILIK: her (senaryo, stop) hucresinde yontemin sirasi (1=en iyi); ort_sira ve en_iyi_sayisi")
    hucre = ana.groupby(["senaryo", "stop", "yontem"])["getiri"].mean().unstack("yontem")
    sira = hucre.rank(axis=1, ascending=False)
    for y in genel.index:
        yaz(f"  {y:20s} ort_sira={sira[y].mean():.2f} en_iyi={int((sira[y] == 1).sum())}/{len(sira)} en_kotu_sira={int(sira[y].max())}")
    yaz("")
    yaz("DUYARLILIK (siralamaya girmez): likit evren (20 gunluk ort. ciro >= 100.000 EUR) ortalama getiri %")
    lk = df[df["likit"] & df["maliyetli"]].groupby("yontem")["getiri"].mean().sort_values(ascending=False)
    yaz("  " + " > ".join(f"{y}({v_:.1f})" for y, v_ in lk.items()))
    yaz("")
    yaz("MALIYETIN ETKISI (siralamaya girmez): stop %1 ve %2, iki senaryo, ortalama getiri % (maliyetsiz -> maliyetli, fark)")
    mt = df[(~df["likit"]) & df["stop"].isin(SIRALAMA_STOPLARI)].groupby(["yontem", "maliyetli"])["getiri"].mean().unstack("maliyetli")
    for y in genel.index:
        mz, ml = float(mt.loc[y, False]), float(mt.loc[y, True])
        yaz(f"  {y:20s} {mz:8.2f} -> {ml:8.2f}  ({ml - mz:+.2f})")
    sonuc = {"siralama": list(genel.index), "ortalama_getiri": {k: float(x) for k, x in genel.items()}, "msci_ortalama": float(ref_ort), "hukum": h}
    with open("karar_sonuc.json", "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
    yaz(f"toplam sure: {time.time() - t0:.0f} sn")
    with open(CIKTI, "w", encoding="utf-8") as f:
        f.write("\n".join(_satirlar))


if __name__ == "__main__":
    main()

# Calistirma: 1.01.2027, veri 30.12.2026 kapanisina kadar tam (kural 26.12.2026 tarihinde sabitlendi, degismedi)

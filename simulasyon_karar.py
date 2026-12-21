# -*- coding: utf-8 -*-
"""Karar calismasi (GitHub Actions, gercek veriyi YALNIZ OKUR, muhasebe kaydi yok): hangi Butce Dagilim Stratejisi en cok kazanc getiriyor?
Veri bir kez yuklenir, Optima skoru bir kez hesaplanir. Kayan 6 aylik pencereler (2 ay adim) x stop %1/%2/%3/%5 x iki satis senaryosu x 8 yontem.
Senaryolar (Bahri, 21.12.2026): "gecikme" = karar kapanisa gore verilir, alim ve satis ertesi islem gunu kapanisinda (esik fiyati ayricaligi yok);
"gunici_kayma1" = gun ici en yuksek/en dusuk ile esik fiyatindan satis, satis fiyati %1 asagida gerceklesmis sayilir.
Siralama olcutu (Bahri, 21.12.2026): ortalama getiri; yalniz stop %1 ve %2 hucrelerinin ortalamasi (stop %3 ve %5 bilgi olarak raporlanir).
Islem maliyeti (Bahri, 21.12.2026): ana siralamadaki tum hucrelerde emir basi 1 EUR (Trade Republic resmi fiyat listesi) + taraf basi %0,25 spread (Bahri'nin secimi, kaynakli degil); acik pozisyonlar donem sonunda kapanisla degerlenir.
Ek (siralamaya girmez): likit evren (100.000 EUR) duyarlilik ve stop %1/%2 icin maliyetsiz referans (maliyetin her yontemi ne kadar dusurdugunu gostermek icin).
Ortak ayar: 10.000 EUR, risk Yuksek, 10 varlik, tum varlik turleri, stop sonrasi bekleme 1 gun.
Baglanti dizesi asla yazdirilmaz. Ortam: NEON_DB_URL; KARAR_BAS, KARAR_BIT, KARAR_PENCERE (deneme icin)."""
import datetime as dt
import json
import os
import time

import numpy as np
import pandas as pd

import de_optimizasyon as O
import de_sim_veri as SV
import de_simulasyon as SM

URL = os.environ.get("NEON_DB_URL", "")
BAS = dt.date.fromisoformat(os.environ.get("KARAR_BAS", "2024-01-01"))
BIT = dt.date.fromisoformat(os.environ.get("KARAR_BIT", "2026-12-19"))
SERMAYE = 10000.0
YONTEMLER = list(O.STRATEJILER)
STOPLAR = (0.01, 0.02, 0.03, 0.05)
SIRALAMA_STOPLARI = (0.01, 0.02)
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


def main():
    t0 = time.time()
    v, g, msci, bilgi = SV.yukle(URL, BAS, BIT, list(O.KATEGORILER))
    yaz(f"yukleme: {time.time() - t0:.0f} sn, {bilgi}")
    t1 = time.time()
    sk = SV.skorlar(v, g, BAS, BIT)
    yaz(f"skor: {time.time() - t1:.0f} sn")
    pen = pencereler()
    yaz("=" * 100)
    yaz(f"KARAR CALISMASI: {len(pen)} pencere (6 ay, 2 ay adim) x {len(STOPLAR)} stop x {len(SENARYOLAR)} senaryo x {len(YONTEMLER)} yontem, emir basi {UCRET:g} EUR + taraf basi %{SPREAD * 100:g} spread (+ likit evren ve maliyetsiz referans); sermaye {SERMAYE:.0f}")
    tum = []
    kosullar = [(False, True, st_) for st_ in STOPLAR] + [(True, True, st_) for st_ in STOPLAR] + [(False, False, st_) for st_ in SIRALAMA_STOPLARI]      # (likit, maliyetli, stop)
    for likit, maliyetli, stop in kosullar:
        for senaryo in SENARYOLAR:
            for etiket, bas, bit in pen:
                ref = SM.referans_al_tut(v, bas, bit, msci, SERMAYE) if msci is not None and msci in v.kolon else None
                ref_getiri = (float(ref.iloc[-1]) / SERMAYE - 1.0) * 100.0 if ref is not None else np.nan
                for y in YONTEMLER:
                    sim = SM.simule_et(v, g, sk, y, bas, bit, None, None, sermaye=SERMAYE, secenek=ayar(stop, senaryo, likit, maliyetli))
                    ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
                    tum.append({"likit": likit, "maliyetli": maliyetli, "senaryo": senaryo, "stop": stop, "pencere": etiket, "yontem": y, "getiri": ol["getiri"], "mdd": ol["mdd"], "sharpe": ol["sharpe"], "alim": ol["alim"], "devir": ol["devir"], "msci": ref_getiri})
            print(f"  likit={likit} maliyetli={maliyetli} {senaryo} stop={stop} bitti ({time.time() - t0:.0f} sn)", flush=True)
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
    yaz(f"  MSCI World al-tut ortalama getiri (ayni pencereler): {ref_ort:.2f}")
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
    sonuc = {"siralama": list(genel.index), "ortalama_getiri": {k: float(x) for k, x in genel.items()}, "msci_ortalama": float(ref_ort)}
    with open("karar_sonuc.json", "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
    yaz(f"toplam sure: {time.time() - t0:.0f} sn")
    with open(CIKTI, "w", encoding="utf-8") as f:
        f.write("\n".join(_satirlar))


if __name__ == "__main__":
    main()

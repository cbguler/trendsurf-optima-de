# -*- coding: utf-8 -*-
"""Esit Agirlik yonteminin gercekten daha karli olup olmadigini sinar (GitHub Actions, gercek veriyi YALNIZ OKUR; muhasebe kaydi yok).
Veri bir kez yuklenir (Neon ag trafigi: tum donem icin tek yukleme), Optima skoru bir kez hesaplanir.
Bolum A: 2026 tum yil, stop %2 -- Esit Agirlik ve Saf Optima Skoru icin satislarin dokumu: satis fiyati o gunun kapanisindan ne kadar yuksek, kar kac islemden geliyor.
Bolum B: kayan 6 aylik pencereler (2 ay adim) x varyantlar (stop %1/%2/%5, gun ici veri acik/kapali, likit evren) x 8 yontem.
Baglanti dizesi asla yazdirilmaz. Ortam: NEON_DB_URL; ESIT_BAS, ESIT_BIT, ESIT_PENCERE (deneme icin)."""
import datetime as dt
import os
import time

import numpy as np
import pandas as pd

import de_optimizasyon as O
import de_sim_veri as SV
import de_simulasyon as SM

URL = os.environ.get("NEON_DB_URL", "")
BAS = dt.date.fromisoformat(os.environ.get("ESIT_BAS", "2024-01-01"))
BIT = dt.date.fromisoformat(os.environ.get("ESIT_BIT", "2026-12-19"))
SERMAYE = 10000.0
YONTEMLER = list(O.STRATEJILER)
ESIT = "esit_agirlik"
CIKTI = "esit_rapor.txt"
_satirlar = []


def yaz(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    _satirlar.append(s)


def ayar(stop, likit=False):
    return {"stop": stop, "max_varlik": 10, "risk": "Yüksek", "turler": set(O.KATEGORILER), "ciro_esik": 100000.0 if likit else None, "gecikme": 0, "bekleme": 1}


def pencereler():
    """6 aylik pencereler, 2 ay adimla: (etiket, bas, bit); bit <= BIT."""
    cikti = []
    y, m = BAS.year, BAS.month
    while True:
        bas = dt.date(y, m, 1)
        ym = y * 12 + (m - 1) + 6
        bit = dt.date(ym // 12, ym % 12 + 1, 1) - dt.timedelta(days=1)
        if bit > BIT:
            break
        if bas >= BAS:
            cikti.append((f"{y}-{m:02d}", bas, bit))
        m += 2
        if m > 12:
            y, m = y + 1, m - 12
    n = int(os.environ.get("ESIT_PENCERE", "0") or 0)
    return cikti[:n] if n else cikti


def gunici_kapat(v):
    """Gun ici matrislerini gecici olarak kaldirir; dondurur eski degerler."""
    eski = (v.A, v.H, v.L)
    v.A = v.H = v.L = None
    return eski


def bolum_a(v, g, sk):
    bas = max(BAS, dt.date(BIT.year, 1, 1))
    yaz("=" * 100)
    yaz(f"BOLUM A: satis dokumu, {bas} .. {BIT}, stop %2, sermaye {SERMAYE:.0f}, gun ici veri ACIK")
    for y in (ESIT, "optima_skor", "maks_sharpe"):
        sim = SM.simule_et(v, g, sk, y, bas, BIT, None, None, sermaye=SERMAYE, secenek=ayar(0.02))
        ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
        satir = []
        for x in sim["islemler"]:
            if x["yon"] != "SAT":
                continue
            j = v.kolon[x["iid"]]
            i = v.dates.get_loc(pd.Timestamp(x["gun"]))
            kap = float(v.C[i, j])
            h = float(v.H[i, j]) if v.H is not None else np.nan
            l = float(v.L[i, j]) if v.L is not None else np.nan
            satir.append({"gun": x["gun"], "alis_gun": x["alis_gun"], "kod": v.ticker[j], "tur": v.kat[j], "ad": v.ad[j][:28], "adet": x["adet"], "alis": x["alis_fiyat"], "satis": x["fiyat"],
                          "kapanis": kap, "yuksek": h, "dusuk": l, "kar": x["adet"] * (x["fiyat"] - x["alis_fiyat"]), "kapanisa_gore_kazanc": x["adet"] * (x["fiyat"] - kap),
                          "gunici_var": bool(np.isfinite(h)), "elde_tutma": (pd.Timestamp(x["gun"]) - pd.Timestamp(x["alis_gun"])).days})
        df = pd.DataFrame(satir)
        yaz("-" * 100)
        yaz(f"{y}: son={ol['son']:.2f} getiri={ol['getiri']:.2f}% alim={ol['alim']} satis={ol['satis']} devir={ol['devir']:.0f}%")
        if df.empty:
            continue
        top = float(df["kar"].sum())
        kg = float(df["kapanisa_gore_kazanc"].sum())
        yaz(f"  satislardan toplam kar (EUR): {top:.2f}; satis fiyatinin o gunun KAPANISINA gore farki toplam: {kg:.2f} (kapanista satilsaydi bu kadar eksik olurdu)")
        yaz(f"  gun ici veri olan satis orani: {df['gunici_var'].mean() * 100:.1f}%; satis fiyati kapanistan >%2 yuksek olan satis: {(df['satis'] > df['kapanis'] * 1.02).sum()} / {len(df)}; >%10 yuksek: {(df['satis'] > df['kapanis'] * 1.10).sum()}")
        yaz(f"  ortalama elde tutma (takvim gunu): {df['elde_tutma'].mean():.1f}; ayni gun sat (0 gun): {(df['elde_tutma'] == 0).sum()}")
        en = df.sort_values("kar", ascending=False)
        yaz(f"  en karli 10 satisin payi: {en['kar'].head(10).sum():.2f} EUR (toplam kar {top:.2f})")
        yaz("  tur bazinda kar (EUR) ve satis sayisi:")
        for tur, grp in df.groupby("tur"):
            yaz(f"    {tur:22s} kar={grp['kar'].sum():10.2f} satis={len(grp):4d} kapanisa_gore_kazanc={grp['kapanisa_gore_kazanc'].sum():10.2f}")
        yaz("  en karli 15 satis:")
        yaz("    satis_gunu   alis_gunu   kod      tur                   adet      alis     satis   kapanis   yuksek    dusuk      kar")
        for r in en.head(15).itertuples():
            yaz(f"    {r.gun} {r.alis_gun} {r.kod:8s} {r.tur:20s} {r.adet:9.2f} {r.alis:9.4f} {r.satis:9.4f} {r.kapanis:9.4f} {r.yuksek:9.4f} {r.dusuk:9.4f} {r.kar:9.2f}")
    # ayni ayarlarla gun ici veri KAPALI
    yaz("-" * 100)
    yaz("Ayni donem, stop %2, gun ici veri KAPALI (kapanis mantigi):")
    eski = gunici_kapat(v)
    try:
        for y in YONTEMLER:
            sim = SM.simule_et(v, g, sk, y, bas, BIT, None, None, sermaye=SERMAYE, secenek=ayar(0.02))
            ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
            yaz(f"  {y:20s} getiri={ol['getiri']:8.2f}% alim={ol['alim']:4d} satis={ol['satis']:4d} devir={ol['devir']:8.0f}%")
    finally:
        v.A, v.H, v.L = eski


def bolum_b(v, g, sk, msci):
    pen = pencereler()
    varyantlar = [("stop1_gunici", 0.01, False, True), ("stop2_gunici", 0.02, False, True), ("stop5_gunici", 0.05, False, True),
                  ("stop1_kapanis", 0.01, False, False), ("stop2_kapanis", 0.02, False, False), ("stop5_kapanis", 0.05, False, False),
                  ("stop2_likit_gunici", 0.02, True, True), ("stop2_likit_kapanis", 0.02, True, False)]
    yaz("=" * 100)
    yaz(f"BOLUM B: {len(pen)} pencere (6 ay, 2 ay adim) x {len(varyantlar)} varyant x {len(YONTEMLER)} yontem; sermaye {SERMAYE:.0f}")
    tum = []
    ilk = (v.A, v.H, v.L)
    t0 = time.time()
    for ad, stop, likit, gunici in varyantlar:
        if gunici:
            v.A, v.H, v.L = ilk
        else:
            v.A = v.H = v.L = None
        for etiket, bas, bit in pen:
            ref = SM.referans_al_tut(v, bas, bit, msci, SERMAYE) if msci is not None and msci in v.kolon else None
            ref_getiri = (float(ref.iloc[-1]) / SERMAYE - 1.0) * 100.0 if ref is not None else np.nan
            for y in YONTEMLER:
                sim = SM.simule_et(v, g, sk, y, bas, bit, None, None, sermaye=SERMAYE, secenek=ayar(stop, likit))
                ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
                tum.append({"varyant": ad, "pencere": etiket, "yontem": y, "getiri": ol["getiri"], "mdd": ol["mdd"], "sharpe": ol["sharpe"], "alim": ol["alim"], "devir": ol["devir"], "msci": ref_getiri})
        print(f"  {ad} bitti ({time.time() - t0:.0f} sn)", flush=True)
    v.A, v.H, v.L = ilk
    df = pd.DataFrame(tum)
    df.to_csv("esit_ham.csv", index=False)
    for ad, *_ in varyantlar:
        d = df[df["varyant"] == ad]
        yaz("-" * 100)
        yaz(f"Varyant {ad}: {d['pencere'].nunique()} pencere")
        piv = d.pivot(index="pencere", columns="yontem", values="getiri")
        sira = piv.rank(axis=1, ascending=False)
        en_iyi = piv.idxmax(axis=1).value_counts()
        yaz("  yontem               ort_getiri  medyan  min     max     MSCI_ustu%  ort_sira  en_iyi_pencere  ort_devir%")
        for y in sorted(YONTEMLER, key=lambda k: -piv[k].mean()):
            msci_ustu = float((piv[y] > d.drop_duplicates("pencere").set_index("pencere")["msci"].reindex(piv.index)).mean() * 100.0)
            yaz(f"  {y:20s} {piv[y].mean():9.2f} {piv[y].median():8.2f} {piv[y].min():7.2f} {piv[y].max():7.2f} {msci_ustu:10.0f} {sira[y].mean():9.2f} {int(en_iyi.get(y, 0)):14d} {d[d['yontem'] == y]['devir'].mean():12.0f}")
        yaz(f"  MSCI ort. getiri: {d.drop_duplicates('pencere')['msci'].mean():.2f}")
        diger = piv.drop(columns=[ESIT]).max(axis=1)
        yaz(f"  Esit Agirlik - (diger yontemlerin en iyisi): ort {float((piv[ESIT] - diger).mean()):.2f} puan; Esit Agirlik tum yontemlerden iyi olan pencere: {int((piv[ESIT] > diger).sum())} / {len(piv)}")
    # gun ici etkisi (ayni stop, ayni pencere)
    yaz("=" * 100)
    yaz("GUN ICI VERI ETKISI: ayni stop ve pencere icin getiri(gun ici) - getiri(kapanis), ortalama puan")
    for s in ("stop1", "stop2", "stop5", "stop2_likit"):
        a = df[df["varyant"] == s + "_gunici"].set_index(["pencere", "yontem"])["getiri"]
        b = df[df["varyant"] == s + "_kapanis"].set_index(["pencere", "yontem"])["getiri"]
        fark = (a - b).groupby(level="yontem").mean()
        yaz(f"  {s:12s} " + "  ".join(f"{y}:{fark[y]:+.2f}" for y in YONTEMLER))


def main():
    t0 = time.time()
    v, g, msci, bilgi = SV.yukle(URL, BAS, BIT, list(O.KATEGORILER))
    yaz(f"yukleme: {time.time() - t0:.0f} sn, {bilgi}")
    t1 = time.time()
    sk = SV.skorlar(v, g, BAS, BIT)
    yaz(f"skor: {time.time() - t1:.0f} sn")
    bolum_a(v, g, sk)
    bolum_b(v, g, sk, msci)
    yaz(f"toplam sure: {time.time() - t0:.0f} sn")
    with open(CIKTI, "w", encoding="utf-8") as f:
        f.write("\n".join(_satirlar))


if __name__ == "__main__":
    main()

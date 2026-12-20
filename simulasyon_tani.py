# -*- coding: utf-8 -*-
"""Gecici tani (GitHub Actions, YALNIZ OKUR): uygulamadaki Simulasyon sayfasinin ayarlarini birebir tekrarlar ve her yontem icin ayrintili dokum basar.
Baglanti dizesi asla yazdirilmaz. Kullanim: python simulasyon_tani.py"""
import datetime as dt
import os
import resource
import time

import numpy as np
import pandas as pd

import de_optimizasyon as O
import de_sim_veri as SV
import de_simulasyon as SM

URL = os.environ.get("NEON_DB_URL", "")
BAS, BIT = dt.date(2024, 1, 1), dt.date(2024, 12, 31)
SERMAYE = 1000.0
AYAR = {"stop": 0.05, "max_varlik": 10, "risk": "Yüksek", "turler": set(O.KATEGORILER), "ciro_esik": None, "gecikme": 0, "bekleme": 1}
TUM = ["maks_sharpe", "risk_paritesi", "min_varyans", "kuresel", "esit_agirlik", "trend_risk", "kategori_guvenceli", "optima_skor"]


def bellek_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def main():
    print("KATEGORILER:", list(O.KATEGORILER))
    t0 = time.time()
    v, g, msci, bilgi = SV.yukle(URL, BAS, BIT, list(AYAR["turler"]))
    print(f"yukleme: {time.time() - t0:.1f} sn, bilgi={bilgi}, bellek tepe={bellek_mb():.0f} MB, matris={v.C.shape}")
    t1 = time.time()
    sk = SV.skorlar(v, g, BAS, BIT)
    print(f"skor: {time.time() - t1:.1f} sn, bellek tepe={bellek_mb():.0f} MB")
    gunler = [i for i, d in enumerate(v.dates) if BAS <= d.date() <= BIT]
    print(f"donem gun sayisi: {len(gunler)}; ilk gun {v.dates[gunler[0]].date()}, son gun {v.dates[gunler[-1]].date()}")
    for y in TUM:
        t2 = time.time()
        sim = SM.simule_et(v, g, sk, y, BAS, BIT, None, None, sermaye=SERMAYE, secenek=AYAR)
        ol = SM.olcutler(sim["egri"], sim["islemler"], SERMAYE)
        print("\n" + "=" * 100)
        print(f"{y}: son={ol['son']:.2f} getiri={ol['getiri']:.2f}% alim={ol['alim']} satis={ol['satis']} devir={ol['devir']:.0f}% sure={time.time() - t2:.1f} sn")
        isl = sim["islemler"]
        print("ILK ISLEM GUNU / SON ISLEM GUNU:", isl[0]["gun"] if isl else None, isl[-1]["gun"] if isl else None)
        # nakit payi ornekleri: aylik
        egri = sim["egri"]
        print("islem listesi (tum):")
        for x in isl:
            j = v.kolon[x["iid"]]
            print(f"  {x['gun']} {x['yon']:4s} {v.ticker[j]:8s} {v.kat[j]:18s} adet={x['adet']:.4f} fiyat={x['fiyat']:.4f} tutar={x['adet'] * x['fiyat']:.2f} {v.ad[j][:30]}")
        son = sim["son"]
        print(f"SON DURUM: nakit_hazir={son['nakit_hazir']:.2f} bekleyen={son['bekleyen']:.2f} acik_deger={son['acik_deger']:.2f}")
        for iid, (adet, fiy) in son["acik"].items():
            j = v.kolon[iid]
            print(f"  acik: {v.ticker[j]:8s} {v.kat[j]:18s} adet={adet:.4f} deger={adet * fiy:.2f}")
    # gunluk nakit payi (ilk yontem icin ayrintili): gun_sonu geri cagrisiyla
    for y in ("maks_sharpe", "min_varyans", "esit_agirlik"):
        nak = []

        def gs(i, gun, d):
            nak.append((gun, d["hazir"] + sum(x[1] for x in d["bekleyen"]), d["toplam"], len(d["pozlar"])))
        SM.simule_et(v, g, sk, y, BAS, BIT, None, None, sermaye=SERMAYE, secenek=AYAR, gun_sonu=gs)
        df = pd.DataFrame(nak, columns=["gun", "nakit", "toplam", "n_poz"])
        df["pay"] = df["nakit"] / df["toplam"] * 100
        print(f"\nNAKIT PAYI {y}: ort={df['pay'].mean():.1f}% ilk gun={df['pay'].iloc[0]:.1f}% son gun={df['pay'].iloc[-1]:.1f}% ort pozisyon={df['n_poz'].mean():.1f}")
        print(df.iloc[::21].to_string(index=False))
    # MSCI
    ref = SM.referans_al_tut(v, BAS, BIT, msci)
    print("\nMSCI al-tut:", None if ref is None else f"{ref.iloc[-1]:.2f}")
    print(f"toplam sure {time.time() - t0:.1f} sn, bellek tepe={bellek_mb():.0f} MB")


if __name__ == "__main__":
    main()

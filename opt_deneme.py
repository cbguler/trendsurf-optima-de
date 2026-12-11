# -*- coding: utf-8 -*-
"""Gercek Neon verisiyle butce optimizasyonu denemesi (YALNIZ OKUR, hicbir sey yazmaz). Ciktisi Actions gunlugundedir."""
import os
import de_opt_veri as V
import de_optimizasyon as O

ham = V.evren_oku(os.environ["NEON_DB_URL"])
d = O.evren_hazirla(ham)
g = O.en_yeni_gun(d)
print("evren:", len(ham), "| en yeni fiyat gunu:", g)
print("kategori sayilari:", d["Kategori"].value_counts(dropna=False).to_dict())
on = d[d["Kategori"].notna()]
gecen = {c: len(O._on_suz(on, c, g)) for c in ["Hisse", "ETF", "Tahvil", "Nakit", "ETC", "Kripto"]}
print("on suzgeci gecen:", gecen)
print("ciro bilgisi olmayan:", on[on["ort_ciro"].isna()]["Kategori"].value_counts().to_dict())
print("ciro < %d EUR:" % O.MIN_CIRO_EUR, on[on["ort_ciro"].notna() & (on["ort_ciro"] < O.MIN_CIRO_EUR)]["Kategori"].value_counts().to_dict())

for profil, butce, n in [("Orta", 5000.0, 10), ("Cok Dusuk", 5000.0, 10), ("Cok Yuksek", 5000.0, 10), ("Orta", 100000.0, 15)]:
    ad = {"Cok Dusuk": "Çok Düşük", "Cok Yuksek": "Çok Yüksek"}.get(profil, profil)
    s = O.optimize(d, butce, O.RISK_AGIRLIK[ad], n, g)
    print("\n=== %s | %.0f EUR | %d varlik ===" % (ad, butce, n))
    print("yer:", s["yer_sayilari"], "| havuz:", s["havuz_sayilari"])
    for r in s["secilenler"]:
        print("  %-7s %-10s %-34s skor %5.1f  fiyat %10.4f  miktar %-12s tutar %9.2f  TR %5.1f%s" % (
            r["cat"], r["ticker"], str(r["ad"])[:34], r["skor"], r["fiyat"], r["miktar"], r["gercek"], r["tr_puan"], " (nakit yedegi)" if r.get("yedek_nakit") else ""))
    print("kalan:", s["kalan_butce"], "| karsilanamayan:", s["karsilanamayan"], "| uyari:", s["uyarilar"])

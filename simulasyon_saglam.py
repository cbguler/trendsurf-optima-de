# -*- coding: utf-8 -*-
"""Simulasyonun saglamlastirilmasi (GitHub Actions): 30 kayan 6 aylik pencere (her ayin 1'inde baslar, 2024-01 ... 2026-06) x 5 varyant x 8 yontem.
Varyantlar: temel | likit (20 gunluk ort. ciro >= 100.000 EUR) | gecikme (karar bir gun, islem ertesi gun kapanisi) | bekleme (stop satisindan sonra ayni varligi 10 islem gunu alma) | sert (uc kisit birlikte).
Gercek fiyat verisi NEON_DB_URL'den YALNIZ OKUNUR; tum islemler SIM_DB_URL'deki ayri gecici veritabaninda de_portfoy ile tutulur.
Kullanim: python simulasyon_saglam.py   (SIM_YONTEMLER, SIM_VARYANTLAR, SIM_PENCERE_SAYISI ile kisitlanabilir; deneme icindir)"""
import csv
import datetime as dt
import math
import multiprocessing as mp
import os
import time

import numpy as np
import pandas as pd

import de_auth as A
import de_simulasyon as SM
import simulasyon_calistir as SC

SIM = os.environ.get("SIM_DB_URL", "")
CIKTI = "simulasyon_saglam_rapor"
CIRO_ESIK = 100000.0
BEKLEME = 10
BLOK = 6            # blok bootstrap blok uzunlugu (pencereler 6 ay ust uste biner: aylik adimla 6 pencere ayni gunleri paylasir)

VARYANTLAR = {
    "temel": ({}, "Temel kurallar (ilk simülasyonla aynı)"),
    "likit": ({"ciro_esik": CIRO_ESIK}, f"Likit evren: 20 günlük ortalama ciro en az {int(CIRO_ESIK):,} EUR".replace(",", ".") + " (küçük ve ince işlem gören hisse/kripto elenir)"),
    "gecikme": ({"gecikme": 1}, "Gecikmeli işlem: karar gün sonunda, alım ve satış ertesi işlem günü kapanışında"),
    "bekleme": ({"bekleme": BEKLEME}, f"Yeniden alım beklemesi: stop satışından sonra aynı varlık {BEKLEME} işlem günü alınmaz"),
    "sert": ({"ciro_esik": CIRO_ESIK, "gecikme": 1, "bekleme": BEKLEME}, "Sert koşullar: likit evren + gecikmeli işlem + yeniden alım beklemesi birlikte"),
}


def pencereler(n=None):
    """Her ayin 1'inde baslayan 6 aylik pencereler: (etiket, bas, bit). Son pencere 2026-06-01 .. 2026-11-30."""
    cikti = []
    y, m = 2024, 1
    while (y, m) <= (2026, 6):
        bas = dt.date(y, m, 1)
        ym = y * 12 + (m - 1) + 6
        bit = dt.date(ym // 12, ym % 12 + 1, 1) - dt.timedelta(days=1)
        cikti.append((f"{y}-{m:02d}", bas, bit))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return cikti[:n] if n else cikti


_G = {}


def _gorev(args):
    varyant, etiket, bas, bit, y = args
    v, g, sk = _G["v"], _G["g"], _G["sk"]
    e = f"s-{varyant}-{etiket}-{y}@ornek.test".lower()
    A._calistir(SIM, "delete from app_users where email = %s", (e,))
    A.kayit(SIM, e, "Gizli1234", f"S {varyant} {etiket} {y}")
    uid = int(A._calistir(SIM, "select id from app_users where email = %s", (e,), "bir")["id"])
    sim = SM.simule_et(v, g, sk, y, bas, bit, SIM, uid, secenek=VARYANTLAR[varyant][0])
    if sim is None:
        return None
    t = SM.tutarlilik(SIM, uid, sim, v, bit)
    o = SM.olcutler(sim["egri"], sim["islemler"])
    A._calistir(SIM, "delete from app_users where id = %s", (uid,))
    return {"varyant": varyant, "pencere": etiket, "yontem": y, "getiri": o["getiri"], "mdd": o["mdd"], "vol": o["vol"], "sharpe": o["sharpe"], "alim": o["alim"], "satis": o["satis"],
            "devir": o["devir"], "kazanan_oran": o["kazanan_oran"] if o["kazanan_oran"] is not None else float("nan"), "fark": t["fark"]}


# ------------------------------------------------------------------ istatistik ve rapor
def bilesik_siralama(df, yontemler):
    """df: bir varyantin satirlari. Dort olcutte siralarin ortalamasi: medyan getiri, pozitif pencere orani, ortalama en buyuk dusus, en kotu pencere getirisi. Kucuk iyi."""
    tab = {}
    for y in yontemler:
        x = df[df["yontem"] == y]
        tab[y] = {"ort": x["getiri"].mean(), "med": x["getiri"].median(), "poz": (x["getiri"] > 0).mean() * 100, "en_kotu": x["getiri"].min(), "mdd": x["mdd"].mean(), "en_kotu_mdd": x["mdd"].min(),
                  "vol": x["vol"].mean(), "alim": x["alim"].mean(), "devir": x["devir"].mean(), "n": len(x)}
    t = pd.DataFrame(tab).T
    r = pd.DataFrame({"med": t["med"].rank(ascending=False, method="min"), "poz": t["poz"].rank(ascending=False, method="min"),
                      "mdd": t["mdd"].rank(ascending=False, method="min"), "en_kotu": t["en_kotu"].rank(ascending=False, method="min")})
    t["bilesik"] = r.mean(axis=1)
    return t.sort_values(["bilesik", "med"], ascending=[True, False]), r


def blok_bootstrap(df, yontemler, ref, tekrar=5000, seed=7):
    """Kayan pencerelerin ardisik BLOK'luk parcalari yeniden orneklenir (ust uste binmeyi korur). Dondurur her yontem icin
    {'p_en_yuksek_getiri', 'p_pozitif', 'p_msci_ustu', 'p_en_dusuk_dusus', 'ort_ci': (5., 95. yuzdelik)}."""
    pencereler_ = sorted(df["pencere"].unique())
    n = len(pencereler_)
    R = np.array([[df[(df["pencere"] == w) & (df["yontem"] == y)]["getiri"].mean() for y in yontemler] for w in pencereler_])
    D = np.array([[df[(df["pencere"] == w) & (df["yontem"] == y)]["mdd"].mean() for y in yontemler] for w in pencereler_])
    M = np.array([ref.get(w, np.nan) for w in pencereler_])
    rng = np.random.default_rng(seed)
    blok = min(BLOK, n)
    ort_r, ort_d, ort_m = [], [], []
    for _ in range(tekrar):
        idx = []
        while len(idx) < n:
            b = int(rng.integers(0, n - blok + 1))
            idx.extend(range(b, b + blok))
        idx = idx[:n]
        ort_r.append(R[idx].mean(axis=0))
        ort_d.append(D[idx].mean(axis=0))
        ort_m.append(np.nanmean(M[idx]))
    ort_r, ort_d, ort_m = np.array(ort_r), np.array(ort_d), np.array(ort_m)
    sonuc = {}
    en_yuksek = ort_r.argmax(axis=1)
    en_az = ort_d.argmax(axis=1)
    for k, y in enumerate(yontemler):
        sonuc[y] = {"p_en_yuksek_getiri": float((en_yuksek == k).mean() * 100), "p_en_dusuk_dusus": float((en_az == k).mean() * 100), "p_pozitif": float((ort_r[:, k] > 0).mean() * 100),
                    "p_msci_ustu": float((ort_r[:, k] > ort_m).mean() * 100), "ci": (float(np.percentile(ort_r[:, k], 5)), float(np.percentile(ort_r[:, k], 95)))}
    return sonuc


def rapor(df, ref, ref_mdd, yontemler, varyantlar, hata_max, sure):
    m = ["# Sağlamlık simülasyonu: 30 kayan 6 aylık pencere, 5 varyant, 8 yöntem", "",
         f"Pencereler: her ayın 1'inde başlayan 6 aylık dönemler, {df['pencere'].min()} ile {df['pencere'].max()} arası, toplam {df['pencere'].nunique()} pencere. Her koşul 1.000 EUR ile başlar; Orta risk, en fazla 5 varlık; zirveden %2 düşünce sat; takas 2 iş günü (kripto/döviz aynı gün); komisyon ve vergi yok.",
         f"Toplam {len(df)} koşul, hepsi Portföyüm muhasebe modülü ile kaydedildi; modül ile simülasyon arasındaki en büyük fark {SC.tr(hata_max)} EUR. Çalışma süresi {sure / 60:.0f} dk.", "",
         "Önemli: pencereler aylık adımla kaydığı için birbirine çok benzer (ardışık 6 pencere aynı günleri paylaşır). 30 pencere 30 bağımsız örnek değildir; fiilen yaklaşık 5-6 bağımsız 6 aylık dönem vardır. Bu yüzden olasılıklar blok bootstrap ile (6'lık ardışık pencere blokları yeniden örneklenerek) hesaplandı.", "",
         "## Varyantlar", ""]
    m += [f"- {a}: {VARYANTLAR[a][1]}" for a in varyantlar] + [""]
    genel = {}
    for var in varyantlar:
        x = df[df["varyant"] == var]
        t, r = bilesik_siralama(x, yontemler)
        bb = blok_bootstrap(x, yontemler, ref)
        genel[var] = (t, r, bb)
        m += [f"## Varyant: {var}", "", VARYANTLAR[var][1], ""]
        satir = []
        for k, y in enumerate(t.index, 1):
            s = t.loc[y]
            satir.append([k, SM.YONTEMLER[y], SC.tr(s["ort"]) + "%", SC.tr(s["med"]) + "%", SC.tr(s["poz"], 0) + "%", SC.tr(s["en_kotu"]) + "%", SC.tr(s["mdd"]) + "%", SC.tr(s["en_kotu_mdd"]) + "%",
                          SC.tr(s["vol"]) + "%", SC.tr(s["alim"], 0), SC.tr(s["bilesik"], 2)])
        rg = np.array([v_ for v_ in ref.values() if not np.isnan(v_)])
        rd = np.array([v_ for v_ in ref_mdd.values() if not np.isnan(v_)])
        satir.append(["-", "Referans: MSCI World ETF al-tut (yöntem değil)", SC.tr(rg.mean()) + "%", SC.tr(float(np.median(rg))) + "%", SC.tr((rg > 0).mean() * 100, 0) + "%", SC.tr(rg.min()) + "%", SC.tr(rd.mean()) + "%", SC.tr(rd.min()) + "%", "-", "1", "-"])
        m.append(SC.tablo(["Sıra", "Yöntem", "Ortalama getiri", "Medyan getiri", "Pozitif pencere", "En kötü pencere", "Ortalama en büyük düşüş", "En kötü düşüş", "Oynaklık", "Alım/pencere", "Bileşik sıra"], satir))
        m.append("Sıralama bileşik sıraya göredir: medyan getiri, pozitif pencere oranı, ortalama en büyük düşüş ve en kötü pencere getirisi sıralarının ortalaması (küçük iyi). Ortalama getiri tek büyük işlemlerden etkilenebildiği için sıralamaya girmez.\n")
        satir = []
        for y in t.index:
            b = bb[y]
            satir.append([SM.YONTEMLER[y], f"{SC.tr(b['ci'][0])}% ... {SC.tr(b['ci'][1])}%", SC.tr(b["p_pozitif"], 0) + "%", SC.tr(b["p_msci_ustu"], 0) + "%", SC.tr(b["p_en_yuksek_getiri"], 0) + "%", SC.tr(b["p_en_dusuk_dusus"], 0) + "%"])
        m.append("Blok bootstrap (5.000 tekrar): yöntemin ortalama getirisi için %90 aralık ve olasılıklar.\n")
        m.append(SC.tablo(["Yöntem", "Ortalama getiri %90 aralığı", "Ortalama getiri pozitif olasılığı", "MSCI al-tut'u geçme olasılığı", "En yüksek ortalama getiri olasılığı", "En az düşüş olasılığı"], satir))
    # varyantlar arasi
    m += ["## Varyantlar arası özet: en verimli model", ""]
    tablo_sira = {y: [genel[var][0].index.get_loc(y) + 1 for var in varyantlar] for y in yontemler}
    ozet = []
    for y in yontemler:
        s = tablo_sira[y]
        ort_bil = np.mean([genel[var][0].loc[y, "bilesik"] for var in varyantlar])
        ozet.append((y, np.mean(s), max(s), sum(1 for z in s if z == 1), ort_bil, np.mean([genel[var][0].loc[y, "med"] for var in varyantlar]), np.mean([genel[var][0].loc[y, "mdd"] for var in varyantlar]),
                     np.mean([genel[var][2][y]["p_msci_ustu"] for var in varyantlar]), np.mean([genel[var][0].loc[y, "devir"] for var in varyantlar])))
    ozet.sort(key=lambda z: (z[1], z[4]))
    satir = [[k, SM.YONTEMLER[z[0]], " / ".join(str(q) for q in tablo_sira[z[0]]), SC.tr(z[1], 2), z[2], z[3], SC.tr(z[5]) + "%", SC.tr(z[6]) + "%", SC.tr(z[7], 0) + "%", SC.tr(z[8], 0) + "%"] for k, z in enumerate(ozet, 1)]
    m.append(SC.tablo(["Genel sıra", "Yöntem", "Varyantlardaki sıra (" + " / ".join(varyantlar) + ")", "Ortalama sıra", "En kötü sıra", "Birincilik (varyant)", "Ortalama medyan getiri", "Ortalama en büyük düşüş", "MSCI'yi geçme olasılığı (ort.)", "Devir (ort. işlem hacmi / sermaye)"], satir))
    # maliyet duyarliligi
    m += ["## Maliyet duyarlılığı (yalnız gösterge)", "",
          "Komisyon ayarı henüz yapılmadı. Aşağıdaki tablo, her alım ve satışa sabit bir oran uygulansaydı temel varyantta pencere başına ortalama getirinin yaklaşık ne olacağını gösterir (devir x oran düşülür; vergi yok). Oranlar örnektir, sizin kararınız değildir.", ""]
    t0 = genel["temel"][0] if "temel" in genel else genel[varyantlar[0]][0]
    satir = [[SM.YONTEMLER[y], SC.tr(t0.loc[y, "ort"]) + "%", SC.tr(t0.loc[y, "devir"], 0) + "%"] + [SC.tr(t0.loc[y, "ort"] - t0.loc[y, "devir"] * o / 100.0) + "%" for o in (0.05, 0.10, 0.25)] for y in t0.index]
    m.append(SC.tablo(["Yöntem", "Maliyetsiz ort. getiri", "Devir", "Net (%0,05 / işlem)", "Net (%0,10 / işlem)", "Net (%0,25 / işlem)"], satir))
    m += ["## Sınırlar", "",
          "- Pencereler çakışır; bağımsız örnek sayısı 30 değil yaklaşık 5-6'dır. Olasılıklar bu belirsizliği tam yansıtmaz; yalnız göreli güveni gösterir.",
          "- Yalnız 2024-2026 dönemi var (2023 skor ısınması için kullanıldı); tek bir piyasa rejimi dizisi.",
          "- Bugün listelenmiş varlıklar kullanıldı (sağkalım yanlılığı). Skor yalnız fiyat/hacim bazlı ve haftalık. Komisyon, vergi, spread yok. Fiyatlar temettüye göre düzeltilmemiş.",
          "- Klasik yöntemlerin parametreleri (20'lik havuz, %40 tavan, 3 aylık getiri x 4, 60 günlük kovaryans) benim seçimimdir; başka değerler başka sıra verebilir.",
          "- Likit varyantın eşiği (100.000 EUR) ve bekleme süresi (10 işlem günü) benim seçimimdir; kararınıza göre değiştirilebilir.", ""]
    return "\n".join(m)


def main():
    t0 = time.time()
    yontemler = [y for y in SM.YONTEMLER if not os.environ.get("SIM_YONTEMLER") or y in os.environ["SIM_YONTEMLER"].split(",")]
    varyantlar = [a for a in VARYANTLAR if not os.environ.get("SIM_VARYANTLAR") or a in os.environ["SIM_VARYANTLAR"].split(",")]
    pen = pencereler(int(os.environ["SIM_PENCERE_SAYISI"]) if os.environ.get("SIM_PENCERE_SAYISI") else None)
    fiyat, meta, onceki, n_bol, n_duz = SC.veri_oku()
    v = SM.veri_hazirla(fiyat, meta, onceki)
    del fiyat
    g = SM.gostergeler(v)
    gun_idx = [i for i, d in enumerate(v.dates) if pen[0][1] <= d.date() <= pen[-1][2]]
    sk = SM.skorlari_hesapla(v, g, gun_idx, islem=max(1, os.cpu_count() or 1))
    print(f"skorlar hazir ({time.time() - t0:.0f} sn); {len(pen)} pencere x {len(varyantlar)} varyant x {len(yontemler)} yontem", flush=True)
    A.sema_kur(SIM)
    msci = meta.loc[meta["isin"] == SC.ISIN_MSCI, "instrument_id"]
    ref, ref_mdd = {}, {}
    for etiket, bas, bit in pen:
        rs = SM.referans_al_tut(v, bas, bit, int(msci.iloc[0])) if len(msci) else None
        o = SM.olcutler(rs, []) if rs is not None else None
        ref[etiket] = o["getiri"] if o else float("nan")
        ref_mdd[etiket] = o["mdd"] if o else float("nan")
    _G.update(v=v, g=g, sk=sk)
    gorevler = [(a, e, b, c, y) for a in varyantlar for (e, b, c) in pen for y in yontemler]
    sonuc = []
    with mp.get_context("fork").Pool(max(1, os.cpu_count() or 1)) as pool:
        for k, r in enumerate(pool.imap_unordered(_gorev, gorevler, chunksize=4), 1):
            if r is not None:
                sonuc.append(r)
            if k % 50 == 0:
                print(f"{k}/{len(gorevler)} kosu ({time.time() - t0:.0f} sn)", flush=True)
    df = pd.DataFrame(sonuc)
    os.makedirs(CIKTI, exist_ok=True)
    df.sort_values(["varyant", "pencere", "yontem"]).to_csv(os.path.join(CIKTI, "sonuclar.csv"), index=False, encoding="utf-8")
    hata = float(df["fark"].abs().max())
    r = rapor(df, ref, ref_mdd, yontemler, varyantlar, hata, time.time() - t0)
    with open(os.path.join(CIKTI, "rapor_saglam.md"), "w", encoding="utf-8") as f:
        f.write(r)
    print(r, flush=True)
    print(f"bitti: {time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()

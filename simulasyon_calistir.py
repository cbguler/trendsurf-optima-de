# -*- coding: utf-8 -*-
"""Optimizasyon yontemi simulasyonu kosucusu (GitHub Actions). Gercek fiyat verisi NEON_DB_URL'den YALNIZ OKUNUR (salt okunur oturum); simulasyon muhasebesi
SIM_DB_URL'deki AYRI gecici veritabaninda de_portfoy ile tutulur. Her donem icin rapor `simulasyon_rapor/` altina yazilir ve ekrana basilir.
Kullanim: python simulasyon_calistir.py [donem_etiketi ...]   (bos: 6 donemin hepsi); SIM_YONTEMLER=trend_risk,kuresel ile yontem kisitlanabilir."""
import datetime as dt
import os
import sys
import time

import numpy as np
import pandas as pd

import de_auth as A
import de_kategori as K
import de_simulasyon as SM

URL = os.environ.get("NEON_DB_URL", "")
SIM = os.environ.get("SIM_DB_URL", "")
VERI_BASI = dt.date(2023, 1, 1)
ISIN_MSCI = "IE00B4L5Y983"
CIKTI = "simulasyon_rapor"

DONEMLER = [
    ("2024-H1", "2024 ilk 6 ay", dt.date(2024, 1, 1), dt.date(2024, 6, 30)),
    ("2024-H2", "2024 son 6 ay", dt.date(2024, 7, 1), dt.date(2024, 12, 31)),
    ("2025-H1", "2025 ilk 6 ay", dt.date(2025, 1, 1), dt.date(2025, 6, 30)),
    ("2025-H2", "2025 son 6 ay", dt.date(2025, 7, 1), dt.date(2025, 12, 31)),
    ("2026-H1", "2026 ilk 6 ay", dt.date(2026, 1, 1), dt.date(2026, 6, 30)),
    ("2026-H2", "2026 son 6 ay (veri sonuna kadar)", dt.date(2026, 7, 1), dt.date(2026, 12, 31)),
]


def tr(x, n=2):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tarih(d):
    return d.strftime("%d.%m.%Y")


def veri_oku():
    import psycopg2
    conn = psycopg2.connect(URL, connect_timeout=30)
    conn.set_session(readonly=True, autocommit=False)   # salt okunur islem; isimli imlec islem icinde calisir
    cur = conn.cursor()
    cur.execute("""select i.instrument_id, i.mnemonic, i.name, i.isin, i.instrument_type, i.product_group_desc, i.currency,
                          (case when i.instrument_type = 'CS' then coalesce(v.reliable, false) else true end) as guvenilir
                   from instruments i left join valuation_current v on v.instrument_id = i.instrument_id where i.listed""")
    meta = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    meta["kat"] = [K.kategori(t, g, a, p)[0] for t, g, a, p in zip(meta["instrument_type"], meta["product_group_desc"], meta["name"], meta["currency"])]
    meta = meta[meta["kat"].notna()].drop(columns="kat").reset_index(drop=True)
    ids = [int(i) for i in meta["instrument_id"]]
    print(f"evren: {len(ids)} kategorili enstruman", flush=True)
    cur.execute("select instrument_id, count(*) from prices where d < %s and instrument_id = any(%s) group by 1", (VERI_BASI, ids))
    onceki = {int(i): int(n) for i, n in cur.fetchall()}
    cur.execute("select instrument_id, d, numerator::float8, denominator::float8 from corporate_actions where kind = 'split' and d >= %s and instrument_id = any(%s)", (VERI_BASI, ids))
    bolunme = [(int(a), b, c, d_) for a, b, c, d_ in cur.fetchall()]
    cur2 = conn.cursor(name="sim_fiyat")
    cur2.itersize = 200000
    cur2.execute("select instrument_id, d, close::float8, volume::float8 from prices where d >= %s and instrument_id = any(%s) and close > 0", (VERI_BASI, ids))
    parcalar = []
    while True:
        k = cur2.fetchmany(200000)
        if not k:
            break
        parcalar.append(pd.DataFrame(k, columns=["instrument_id", "d", "close", "volume"]))
    fiyat = pd.concat(parcalar, ignore_index=True)
    conn.close()
    print(f"fiyat: {len(fiyat)} satir, {fiyat['d'].min()} - {fiyat['d'].max()}", flush=True)
    fiyat, duz = SM.bolunme_duzelt(fiyat, bolunme)
    print(f"bolunme: {len(bolunme)} kayit, {len(duz)} tanesinde seri duzeltilmemisti ve oranla duzeltildi: {duz[:40]}", flush=True)
    return fiyat, meta, onceki, len(bolunme), len(duz)


def tablo(basliklar, satirlar):
    s = "| " + " | ".join(basliklar) + " |\n|" + "|".join(["---"] * len(basliklar)) + "|\n"
    for r in satirlar:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def donem_raporu(etiket, ad, bas, bit, sonuc, ref, v):
    """sonuc: {yontem: (sim, tutarlilik, olcut)}; ref: (Series | None, olcut | None). Markdown metni dondurur."""
    gunler = sorted({d for s, _, _ in sonuc.values() for d in s["egri"].index})
    fiili_bas, fiili_bit = gunler[0].date(), gunler[-1].date()
    sirali = sorted(sonuc.items(), key=lambda kv: -kv[1][2]["getiri"])
    m = [f"# Simülasyon raporu: {ad}", "", f"Dönem: {tarih(fiili_bas)} - {tarih(fiili_bit)} ({len(gunler)} işlem günü). Başlangıç sermayesi 1.000,00 EUR. Orta risk profili, en fazla 5 varlık.", ""]
    m += ["## 1. Yöntem sıralaması (en verimliden en verimsize, dönem getirisine göre)", ""]
    satirlar = []
    for k, (y, (s, t, o)) in enumerate(sirali, 1):
        satirlar.append([k, SM.YONTEMLER[y], tr(o["son"]), tr(o["getiri"]) + "%", tr(o["mdd"]) + "%", tr(o["vol"]) + "%", tr(o["sharpe"]), o["alim"], o["satis"],
                         "-" if o["kazanan_oran"] is None else tr(o["kazanan_oran"], 0) + "%"])
    m.append(tablo(["Sıra", "Yöntem", "Son değer (EUR)", "Getiri", "En büyük düşüş", "Yıllık oynaklık", "Getiri/risk", "Alım", "Satış", "Kazanan satış"], satirlar))
    if ref and ref[1]:
        o = ref[1]
        m.append(f"Referans (yöntem değil): MSCI World ETF'ini ilk gün 1.000 EUR ile alıp dönem sonuna kadar tutmak: son değer {tr(o['son'])} EUR, getiri {tr(o['getiri'])}%, en büyük düşüş {tr(o['mdd'])}%, yıllık oynaklık {tr(o['vol'])}%.\n")
    m += ["## 2. Risk sıralaması (en az riskliden en çok riskliye, en büyük düşüşe göre)", ""]
    risk = sorted(sonuc.items(), key=lambda kv: -kv[1][2]["mdd"])
    m.append(tablo(["Sıra", "Yöntem", "En büyük düşüş", "Yıllık oynaklık", "Getiri"], [[k, SM.YONTEMLER[y], tr(o["mdd"]) + "%", tr(o["vol"]) + "%", tr(o["getiri"]) + "%"] for k, (y, (s, t, o)) in enumerate(risk, 1)]))
    gr = {y: k for k, (y, _) in enumerate(sirali, 1)}
    rr = {y: k for k, (y, _) in enumerate(risk, 1)}
    bilesik = sorted(sonuc, key=lambda y: (gr[y] + rr[y], gr[y]))
    m += ["## 3. Hem daha az riskli hem daha karlı (getiri sırası + risk sırası toplamı, küçük iyi)", ""]
    m.append(tablo(["Sıra", "Yöntem", "Getiri sırası", "Risk sırası", "Toplam"], [[k, SM.YONTEMLER[y], gr[y], rr[y], gr[y] + rr[y]] for k, y in enumerate(bilesik, 1)]))
    m += ["## 4. Denenen yöntemler", ""] + [f"- {SM.YONTEMLER[y]}" for y in SM.YONTEMLER if y in sonuc] + [""]
    m += ["## 5. Muhasebe modülü doğrulaması", ""]
    satir = [[SM.YONTEMLER[y], tr(t["sim_toplam"]), tr(t["muhasebe_toplam"]), tr(t["fark"]), t["satis_sayisi"], tr(t["gerceklesen_net"]), t["acik_pozisyon"]] for y, (s, t, o) in sirali]
    m.append(tablo(["Yöntem", "Simülasyon toplamı", "Muhasebe toplamı (nakit + açık pozisyon)", "Fark", "Kayıtlı satış", "Gerçekleşmiş net K/Z", "Açık pozisyon"], satir))
    en_fark = max(abs(t["fark"]) for _, t, _ in sonuc.values())
    m.append(f"Tüm alım, satış ve sermaye hareketleri Portföyüm'ün muhasebe modülü kodu (ekle / sat / sermaye_ekle) ile kaydedildi. En büyük fark {tr(en_fark)} EUR: " + ("muhasebe ile simülasyon örtüşüyor.\n" if en_fark < 0.05 else "DİKKAT: tutarsızlık var, incelenmeli.\n"))
    m += ["## 6. Dönem sonu açık pozisyonlar ve tek işlem katkıları", ""]
    satir6 = []
    for y, (s, t, o) in sirali:
        acik = ", ".join(f"{v.ticker[v.kolon[i]]} ({v.kat[v.kolon[i]]})" for i in s["son"]["acik"]) or "-"
        kapali = [(x["fiyat"] / x["alis_fiyat"] - 1.0) * 100.0 for x in s["islemler"] if x["yon"] == "SAT"]
        iyi = max((x for x in s["islemler"] if x["yon"] == "SAT"), key=lambda x: x["fiyat"] / x["alis_fiyat"], default=None)
        kotu = min((x for x in s["islemler"] if x["yon"] == "SAT"), key=lambda x: x["fiyat"] / x["alis_fiyat"], default=None)
        f = lambda x: "-" if x is None else f"{v.ticker[v.kolon[x['iid']]]} {tarih(x['alis_gun'])}-{tarih(x['gun'])} {tr((x['fiyat'] / x['alis_fiyat'] - 1) * 100)}%"
        satir6.append([SM.YONTEMLER[y], acik, f(iyi), f(kotu)])
    m.append(tablo(["Yöntem", "Dönem sonunda tutulanlar", "En iyi kapanan işlem", "En kötü kapanan işlem"], satir6))
    m += ["## 7. Varsayımlar ve sınırlar", "",
          "- Her gün değerlendirme: alınan varlık, alıştan sonraki zirve kapanışından %2 düşünce o günün kapanışından satılır; ardından bekleme yok, ayrı yeniden alım kuralı yok (aynı gün satılan aynı gün alınmaz).",
          "- Satış bedeli: hisse, ETF, ETC, tahvil ve nakit ETF için 2 iş günü sonra kullanılabilir; kripto ve döviz için aynı gün. Takas bekleyen para yeni alımda kullanılmaz. (Portföyüm muhasebe modülü takas gecikmesini modellemez; satış işlem gününe yazılır, toplam değere bekleyen bedel de dahildir.)",
          "- Komisyon ve vergi yok (sonraki adımda eklenecek); sık al-sat nedeniyle gerçek sonuçlar bu rakamlardan düşük olur.",
          "- Karar ve işlem aynı günün kapanışıyla yapılır; sonraki gün fiyatı kullanılmaz ama işlem tam kapanış fiyatından varsayılır.",
          "- Göstergeler (3 aylık getiri, oynaklık, 20/60 günlük ortalama) her gün yalnız o güne kadarki fiyatlardan hesaplandı. Optima skoru tarihsel olarak yalnız fiyattan (temel veri yok) ve haftada bir hesaplandı; canlıdaki skordan bu yüzden farklıdır.",
          "- Evren: bugün listelenmiş, EUR işlem gören ve kategorisi olan enstrümanlar; sonradan listeden çıkanlar yok (sağkalım yanlılığı, sonuçları iyimser yapar). Hissede 'güvenilir' bayrağı bugünkü değerleme verisinden alındı.",
          "- Her dönem 1.000 EUR ile sıfırdan başlar; dönem sonunda açık pozisyonlar o günün kapanışıyla değerlenir (zorla satılmaz).",
          "- Klasik yöntemler (eşit ağırlık, minimum varyans, risk paritesi, maksimum Sharpe) Trend-Risk havuzunun en iyi 20'si üzerinde 60 günlük kovaryansla ağırlık bulur, en yüksek 5 ağırlık alınır, tek varlık en çok %40. Beklenen getiri olarak 3 aylık getiri x 4 kullanıldı.",
          "- Tek bir 6 aylık dönem istatistiksel olarak sınırlı kanıttır; yöntemler arası farkların bir kısmı şans olabilir.",
          "- Fiyatlar Yahoo'da bölünmeye göre düzeltilmiş, temettüye göre düzeltilmemiş kapanışlardır (temettü getiriye dahil değil). Bölünme sonrası düzeltilmemiş kalan seri parçaları kayıtlı bölünme oranıyla düzeltildi.", ""]
    return "\n".join(m)


def ozet_raporu(tum):
    """tum: {etiket: (ad, sonuc) ya da (ad, sonuc, referans_olcut)} -> markdown."""
    yontemler = list(SM.YONTEMLER)
    m = ["# Simülasyon özeti: 6 dönem boyunca yöntem karşılaştırması", "",
         "Her dönem 1.000 EUR ile başlar; Orta risk, en fazla 5 varlık; zirveden %2 düşünce sat; takas 2 iş günü (kripto/döviz aynı gün); komisyon ve vergi yok.", ""]
    etiketler = list(tum)
    sonuc = {e: tum[e][1] for e in etiketler}
    ref = {e: (tum[e][2] if len(tum[e]) > 2 else None) for e in etiketler}
    ort = {}
    for y in yontemler:
        g = [sonuc[e][y][2]["getiri"] for e in etiketler if y in sonuc[e]]
        d = [sonuc[e][y][2]["mdd"] for e in etiketler if y in sonuc[e]]
        sira = [sorted(sonuc[e], key=lambda z: -sonuc[e][z][2]["getiri"]).index(y) + 1 for e in etiketler if y in sonuc[e]]
        ort[y] = {"ort": np.mean(g) if g else np.nan, "med": float(np.median(g)) if g else np.nan, "poz": sum(1 for x in g if x > 0), "n": len(g),
                  "mdd": np.mean(d) if d else np.nan, "sira": np.mean(sira) if sira else np.nan, "bir": sum(1 for x in sira if x == 1)}
    m += ["## Dönem getirileri (%)", ""]
    satirlar = [[SM.YONTEMLER[y]] + [(tr(sonuc[e][y][2]["getiri"]) if y in sonuc[e] else "-") for e in etiketler]
                + [tr(ort[y]["ort"]), tr(ort[y]["med"]), f"{ort[y]['poz']}/{ort[y]['n']}", tr(ort[y]["sira"]), ort[y]["bir"]] for y in sorted(yontemler, key=lambda z: ort[z]["sira"])]
    if any(ref.values()):
        rg = [ref[e]["getiri"] for e in etiketler if ref[e]]
        satirlar.append(["Referans: MSCI World ETF al-tut (yöntem değil)"] + [(tr(ref[e]["getiri"]) if ref[e] else "-") for e in etiketler]
                        + [tr(np.mean(rg)), tr(float(np.median(rg))), f"{sum(1 for x in rg if x > 0)}/{len(rg)}", "-", "-"])
    m.append(tablo(["Yöntem"] + etiketler + ["Ortalama", "Medyan", "Pozitif dönem", "Ortalama sıra", "Birincilik"], satirlar))
    m += ["## En büyük düşüş (%)", ""]
    satirlar = [[SM.YONTEMLER[y]] + [(tr(sonuc[e][y][2]["mdd"]) if y in sonuc[e] else "-") for e in etiketler] + [tr(ort[y]["mdd"])] for y in sorted(yontemler, key=lambda z: -ort[z]["mdd"])]
    if any(ref.values()):
        satirlar.append(["Referans: MSCI World ETF al-tut (yöntem değil)"] + [(tr(ref[e]["mdd"]) if ref[e] else "-") for e in etiketler] + [tr(np.mean([ref[e]["mdd"] for e in etiketler if ref[e]]))])
    m.append(tablo(["Yöntem"] + etiketler + ["Ortalama"], satirlar))
    m += ["## Genel sıralama (ortalama dönem sırasına göre, en verimliden en verimsize)", ""]
    m.append(tablo(["Sıra", "Yöntem", "Ortalama getiri", "Medyan getiri", "Ortalama dönem sırası", "Ortalama en büyük düşüş", "Birincilik"],
                   [[k, SM.YONTEMLER[y], tr(ort[y]["ort"]) + "%", tr(ort[y]["med"]) + "%", tr(ort[y]["sira"]), tr(ort[y]["mdd"]) + "%", ort[y]["bir"]]
                    for k, y in enumerate(sorted(yontemler, key=lambda z: ort[z]["sira"]), 1)]))
    m.append("Ortalama getiri tek bir dönemdeki büyük bir işlemden çok etkilenebilir; medyan ve pozitif dönem sayısı bunu dengelemek için eklendi. Dönem ayrıntıları ve varsayımlar için her dönemin kendi raporuna bakın.\n")
    return "\n".join(m)


def main():
    secilen = set(sys.argv[1:])
    yontemler = [y for y in SM.YONTEMLER if not os.environ.get("SIM_YONTEMLER") or y in os.environ["SIM_YONTEMLER"].split(",")]
    donemler = [d for d in DONEMLER if not secilen or d[0] in secilen]
    t0 = time.time()
    fiyat, meta, onceki, n_bol, n_duz = veri_oku()
    v = SM.veri_hazirla(fiyat, meta, onceki)
    del fiyat
    print(f"takvim: {len(v.dates)} gun, {len(v.ids)} enstruman, {time.time() - t0:.0f} sn", flush=True)
    g = SM.gostergeler(v)
    ilk, son = min(d[2] for d in donemler), max(d[3] for d in donemler)
    gun_idx = [i for i, d in enumerate(v.dates) if ilk <= d.date() <= son]
    sk = SM.skorlari_hesapla(v, g, gun_idx, islem=max(1, os.cpu_count() or 1))
    print(f"skorlar hazir: {np.isfinite(sk).sum()} deger, {time.time() - t0:.0f} sn", flush=True)
    A.sema_kur(SIM)
    msci = meta.loc[meta["isin"] == ISIN_MSCI, "instrument_id"]
    os.makedirs(CIKTI, exist_ok=True)
    tum = {}
    for etiket, ad, bas, bit in donemler:
        sonuc = {}
        for k, y in enumerate(yontemler):
            e = f"sim-{etiket}-{y}@ornek.test".lower()
            A._calistir(SIM, "delete from app_users where email = %s", (e,))
            A.kayit(SIM, e, "Gizli1234", f"Simulasyon {etiket} {y}")
            uid = int(A._calistir(SIM, "select id from app_users where email = %s", (e,), "bir")["id"])
            sim = SM.simule_et(v, g, sk, y, bas, bit, SIM, uid)
            if sim is None:
                print(f"{etiket} {y}: veri yok"); continue
            t = SM.tutarlilik(SIM, uid, sim, v, bit)
            o = SM.olcutler(sim["egri"], sim["islemler"])
            sonuc[y] = (sim, t, o)
            print(f"{etiket} {y}: son {o['son']:.2f} getiri {o['getiri']:.2f}% mdd {o['mdd']:.2f}% alim {o['alim']} satis {o['satis']} fark {t['fark']} ({time.time() - t0:.0f} sn)", flush=True)
        if not sonuc:
            continue
        rs = SM.referans_al_tut(v, bas, bit, int(msci.iloc[0])) if len(msci) else None
        ro = SM.olcutler(rs, []) if rs is not None else None
        rapor = donem_raporu(etiket, ad, bas, bit, sonuc, (rs, ro), v)
        with open(os.path.join(CIKTI, f"rapor_{etiket}.md"), "w", encoding="utf-8") as f:
            f.write(rapor)
        print("\n" + rapor, flush=True)
        tum[etiket] = (ad, sonuc, ro)
    if tum:
        oz = ozet_raporu(tum)
        with open(os.path.join(CIKTI, "ozet.md"), "w", encoding="utf-8") as f:
            f.write(oz)
        print("\n" + oz, flush=True)
    print(f"bitti: {time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()

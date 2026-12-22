"""de_uyari.py + bafin_izleme.saatlik testleri: ad eslestirme, etki kurallari; EKRAN_TEST_DSN varsa yerel Postgres ve Streamlit ekrani (ag yok)."""
import datetime as dt
import os

import pandas as pd

import bafin_izleme as BI
import bafin_motoru as B
import de_i18n as I
import de_uyari as U

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


UTC = dt.timezone.utc
simdi = dt.datetime.now(UTC)
# ---- ad eslestirme ----
P = {"MICROSOFT    DL-,00000625": ["microsoft"], "DEUTSCHE BANK AG NA O.N.": ["deutsche bank"], "INFINEON TECH.AG NA O.N.": ["infineon"], "E.ON SE NA O.N.": ["e.on"], "SIEMENS ENERGY AG NA O.N.": ["siemens energy"], "LINDE PLC EO -,001": [],
     "AMAZON.COM INC.  DL-,01": ["amazon"], "3M CO. DL-,01": [], "VOLKSWAGEN AG VZO O.N.": ["volkswagen", "VW"]}
kontrol(all(U.ad_kaliplari(a) == b for a, b in P.items()), "Xetra adindan aranacak ad; siradan sozcuk olan adlar aranmaz")
E = [("SAP hebt Prognose an", "SAP SE O.N.", True), ("Der Baum hat sap", "SAP SE O.N.", False), ("Bundesbank warnt", "DEUTSCHE BANK AG NA O.N.", False), ("Nvidia's chips", "NVIDIA CORP.      DL-,001", True), ("Pineapple", "APPLE INC.", False),
     ("Münchener Rück steigt", "MUENCH.RUECKVERS.VNA O.N.", True), ("BMW verkauft", "BAY.MOTOREN WERKE AG ST", True), ("K+S senkt", "K+S AG NA O.N.", True), ("apple pie", "APPLE INC.", False), ("", "APPLE INC.", False)]
kontrol(all(U.adi_geciyor(b, a) is s for b, a, s in E), "baslikta tam sozcuk ve buyuk harf kosulu")
# ---- tur adlari ----
turler = {B.tur_anahtari(k) for k in B.AGIR_KALIPLARI + B.ORTA_KALIPLARI} | {B.tur_anahtari(x) for x in ("tuketici_uyarisi", "pruefung_eingeleitet", "diger", None)}
kontrol(all(I.t("ba_tur_" + k, d) != "ba_tur_" + k for k in turler for d in ("tr", "de", "en")), f"her kuralin 3 dilde adi var ({len(turler)})")
kontrol([B.tur_anahtari(B.siniflandir(b)[1]) for b in ("X SE: Bafin stellt Fehler im Konzernabschluss fest", "X AG: Bafin setzt Geldbußen fest", "X AG: Bafin prüft Abschlüsse und Lageberichte", "X AG: Bafin ordnet Mängelbeseitigung an")]
        == ["bilanco_hatasi", "para_cezasi", "inceleme", "onlem"], "gercek basliklarin tur adi")


# ---- etki ----
def uy(sid, idler, karar="onaylandi", gun=1):
    y = simdi - dt.timedelta(days=gun)
    return {"siddet": sid, "idler": idler, "karar": karar, "yayin": y, "bitis": y + dt.timedelta(days=U.GECERLILIK_GUN[sid]), "hisseler": [(i, "K", "A") for i in idler]}


kontrol(U.etki([uy("ORTA", [1, 2]), uy("AGIR", [2]), uy("ORTA", [2]), uy("AGIR", [3], None), uy("AGIR", [4], "reddedildi"), uy("ORTA", [5], gun=91), uy("BILGI", [6])]) == {1: "ORTA", 2: "AGIR"},
        "etki: en agiri; onaysiz, reddedilen, suresi dolan ve bilgi duzeyi uygulanmaz")
d0 = pd.DataFrame({"instrument_id": [1, 2, 3, 4], "skor": [70.0, 61.5, 50.0, None], "sinyal": ["AL", "AL", "SAT", None]})
d1 = U.skor_uygula(d0, {1: "ORTA", 2: "AGIR", 4: "ORTA"})
kontrol(d1["skor"].tolist()[:3] == [35.0, 0.0, 50.0] and pd.isna(d1["skor"][3]) and d1["sinyal"].tolist()[:3] == ["BAFIN_ORTA", "BAFIN_AGIR", "SAT"] and d1["uyari_etki"].tolist()[:3] == [-35.0, -61.5, 0.0] and d0["skor"][0] == 70.0, "skor: orta yari, agir 0, digerleri ve kaynak tablo ayni")
kontrol(U.skor_uygula(d0, {})["uyari_etki"].eq(0).all() and [a["siddet"] for a in U.bekleyen([uy("BILGI", [1], None), uy("ORTA", [1], None), uy("ORTA", [1], None, 95), uy("AGIR", [], None)])] == ["ORTA"], "etki yoksa ayni; pencereye yalniz gecerli AGIR/ORTA")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
else:
    os.environ["NEON_DB_URL"] = DSN; os.environ["EKRAN_DEMO"] = "1"
    import psycopg2
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    import de_auth as A
    import sirket_bildirim as SB
    c = psycopg2.connect(DSN); c.autocommit = True
    k = c.cursor()
    TEMIZ = "drop table if exists uyari_karar, regulatory_alerts, sirket_bildirim cascade"
    k.execute(TEMIZ); A.sema_kur(DSN)
    k.execute("delete from app_users where email in ('uyari1@ornek.de', 'uyari2@ornek.de')")
    k.execute("insert into app_users (email, pw_hash, full_name, is_active, is_admin) values ('uyari1@ornek.de', 'x', 'A', true, true), ('uyari2@ornek.de', 'x', 'B', true, false) returning id")
    u1, u2 = [r[0] for r in k.fetchall()]
    k.execute("select i.instrument_id, i.mnemonic, s.skor from instruments i join scores s on s.instrument_id = i.instrument_id where i.instrument_type = 'CS' and i.currency = 'EUR' and s.skor > 20 and s.durum = 'ok' order by s.skor desc limit 3")
    (i1, m1, s1), (i2, m2, s2), (i3, m3, s3) = [(a, b, float(x)) for a, b, x in k.fetchall()]
    eski_ad = {}
    for i, ad in ((i1, "HYPOBEISPIEL SE O.N."), (i2, "GRUENMUSTER AG O.N."), (i3, "KONTORBEISPIEL AG")):
        k.execute("select name from instruments where instrument_id = %s", (i,)); eski_ad[i] = k.fetchone()[0]
        k.execute("update instruments set name = %s where instrument_id = %s", (ad, i))
    k.execute("select coalesce(max(cik), 0) from edgar_map"); k.execute("insert into edgar_map (instrument_id, cik, resolved_on) values (%s, 320193, current_date) on conflict (instrument_id) do update set cik = 320193", (i1,))
    for i in (i1, i3):
        k.execute("insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date) values (%s, %s, 5, 10, '2026-01-05')", (u1, i))
    try:
        def ac(uid, dil="tr", sayfa=None):
            st.cache_data.clear()
            at = AppTest.from_file("app.py", default_timeout=120)
            at.session_state["kullanici"] = {"id": uid, "email": "t@ornek.de", "full_name": "T", "phone": None, "plan": "premium", "is_active": True, "is_admin": False, "lang": dil, "strategy": "trend_risk", "ayar": {}}
            at.session_state["dil"] = dil
            at.run()
            if sayfa:
                at.sidebar.radio[0].set_value(sayfa).run()
            return at

        dugme = lambda at, onek: [b for b in at.button if b.key and b.key.startswith(onek)]
        metin = lambda at: " ".join(m.value for m in at.markdown)
        at = ac(u1)
        kontrol(not at.exception and not dugme(at, "bap_"), "tablolar yokken uygulama normal acilir")

        # BaFin hatti: sahte RSS
        def kayit(i, baslik, gun, ozet=""):
            return {"alert_id": f"a{i}", "kaynak": "BaFin Massnahmen", "yayin": simdi - dt.timedelta(days=gun), "baslik": baslik, "baglanti": f"https://www.bafin.de/x{i}.html", "ozet": ozet}
        akis = [kayit(1, "Hypobeispiel SE: Bafin stellt Fehler im Konzernabschluss fest", 2), kayit(2, "Gruenmuster AG: Zins- und Kapitalrückzahlungen stark gefährdet", 1), kayit(3, "Kontorbeispiel AG: Bafin prüft Abschlüsse und Lageberichte", 3),
                kayit(4, "sahte(.)org: Bafin warnt vor Website", 1), kayit(5, "Volksbank Yok eG: Bafin setzt Bußgeld fest", 1), kayit(6, "Bafin untersagt Leerverkäufe", 20)]
        BI.topla = lambda: ([dict(x) for x in akis], [])
        m = BI.guvenli_saatlik(k, simdi)
        kontrol([x[0][-7:-5] for x in m] == ["x1", "x2", "x3", "x5"] and all(x[1] == "BaFin Massnahmen" and len(x) == 6 for x in m), "haber kaliplarina: sahte site ve eski duyuru gitmez")
        k.execute("select alert_id, siddet, esles_durum, instrument_ids from regulatory_alerts order by 1"); r = k.fetchall()
        kontrol(r[:3] == [("a1", "ORTA", "tek", [i1]), ("a2", "AGIR", "tek", [i2]), ("a3", "BILGI", "tek", [i3])] and all(x[3] == [] for x in r[3:]), f"siniflandirma ve eslesme {r[:3]}")
        k.execute("update regulatory_alerts set firma = 'dokunma' where alert_id = 'a1'"); BI.guvenli_saatlik(k, simdi); k.execute("select firma from regulatory_alerts where alert_id = 'a1'")
        kontrol(k.fetchone()[0] == "dokunma", "bilinen duyuru yeniden islenmez")
        BI.topla = lambda: 1 / 0
        kontrol(BI.guvenli_saatlik(k, simdi) == [], "BaFin hatasi akisi durdurmaz")
        k.execute(SB.SEMA_SQL)
        k.execute("insert into sirket_bildirim values (%s, 'n1', '8-K', '{tablo_guvenilmez,yonetim}', current_date, now(), 'https://www.sec.gov/x.htm'), (%s, 'n2', '10-Q', '{ceyrek}', current_date - 20, null, 'https://www.sec.gov/y.htm')", (i1, i1))
        k.execute("insert into news_feed (url, source, lang, published, fetched_at, title, summary) values ('https://ornek.de/uy1', 'NZZ Wirtschaft', 'de', now(), now(), 'Kontorbeispiel hebt <Prognose> an', ''), ('https://ornek.de/uy2', 'NZZ Wirtschaft', 'de', now(), now(), 'Kontorbeispielhaft', '') on conflict do nothing")

        v = U.oku(DSN, u1)
        kontrol([a["alert_id"] for a in v["uyarilar"]] == ["a2", "a1", "a3"] and len(v["portfoy"]) == 2 and len(v["bildirimler"]) == 1 and [h["url"][-3:] for h in v["haberler"]] == ["uy1"], "okuma: eslesen uyarilar, son 7 gunun bildirimi, adi gecen haber")
        at = ac(u1)
        kontrol(not at.exception and [b.key for b in dugme(at, "bap_")] == ["bap_onaylandi_a2", "bap_reddedildi_a2", "bap_sonra_a2"] and "1 / 2" in [x.value for x in at.caption] and "Geri ödemeler tehlikede" in metin(at), f"pencere: en yeni karar, 2 bekleyen ({[b.key for b in dugme(at, 'bap_')]}) {at.exception}")
        kontrol(m2 in metin(at) and "https://www.bafin.de/x2.html" in metin(at) and any("**0**" in x.value for x in at.markdown), "pencere: hisse, duyuru baglantisi ve etki aciklamasi")
        kontrol(any("1 resmi bildirim, 1 haber" in e.label for e in at.expander) and "Kontorbeispiel hebt &lt;Prognose&gt; an" in metin(at), "her sayfada portfoy kutusu; baslik HTML'i kacisli")
        dugme(at, "bap_onaylandi_a2")[0].click().run()
        kontrol(not at.exception and [b.key for b in dugme(at, "bap_")][:1] == ["bap_onaylandi_a1"] and any(m2 in x.value and "BaFin" in x.value for x in at.info), "onaydan sonra siradaki karar ve ustte uygulanan etki notu")
        dugme(at, "bap_onaylandi_a1")[0].click().run()
        k.execute("select user_id, alert_id, karar from uyari_karar order by 2")
        kontrol(k.fetchall() == [(u1, "a1", "onaylandi"), (u1, "a2", "onaylandi")] and not dugme(at, "bap_"), "kararlar kullaniciya yazildi, pencere kapandi")

        def tablo(at, mn):
            for x in at.dataframe:
                d = x.value
                kol = [q for q in d.columns if q == I.t("col_ticker", "tr")]
                if kol and (d[kol[0]] == mn).any() and I.t("col_signal", "tr") in d.columns:
                    return d[d[kol[0]] == mn].iloc[0]
        at = ac(u1, sayfa="stocks")
        a, b_ = tablo(at, m1), tablo(at, m2)
        skol = I.t("bud_col_opt", "tr")
        skol = skol if a is not None and skol in a.index else I.t("col_score", "tr")
        kontrol(a is not None and abs(float(a[skol]) - round(s1 / 2, 1)) < 0.11 and a[I.t("col_signal", "tr")] == "BaFin DİKKAT" and float(b_[skol]) == 0 and b_[I.t("col_signal", "tr")] == "BaFin UYARISI", f"Hisseler: skor {s1} -> {None if a is None else a[skol]}, {s2} -> {None if b_ is None else b_[skol]}, etiketler")
        at2 = ac(u2, sayfa="stocks")
        kontrol(dugme(at2, "bap_") and abs(float(tablo(at2, m2)[skol]) - round(s2, 1)) < 0.11 and not any("resmi bildirim" in e.label for e in at2.expander), "baska kullanici etkilenmez, portfoyu bossa kutu yok")
        at = ac(u1, sayfa="portfolio")
        kontrol(not at.exception and "Alman şirketlerinin" in " ".join(x.value for x in at.caption) and U.BAFIN_YONETICI in metin(at) and "CIK=0000320193" in metin(at) and "color:#b71c1c" in metin(at), "Portfoyum: resmi baglantilar ve risk rengi")
        at = ac(u1, sayfa="news")
        kontrol(not at.exception and len(dugme(at, "bal_onaylandi")) == 2 and dugme(at, "bal_onaylandi")[0].disabled and any("(3)" in e.label for e in at.expander), "Haberler: BaFin listesi (bilgi kaydi dugmesiz)")
        [b for b in dugme(at, "bal_reddedildi") if b.key.endswith("a2")][0].click().run()
        k.execute("select karar from uyari_karar where alert_id = 'a2'")
        kontrol(k.fetchone()[0] == "reddedildi" and not any(m2 in x.value for x in at.info), "karar degistirilebilir, etki hemen kalkar")
        k.execute("delete from uyari_karar")
        for d in ("de", "en"):
            at = ac(u1, d)
            kontrol(not at.exception and dugme(at, "bap_")[0].label == I.t("ev_ok", d) and I.t("ba_tur_odeme_riski", d) in metin(at), f"pencere {d}")
        dugme(at, "bap_sonra")[0].click().run()
        kontrol(not dugme(at, "bap_"), "'Daha sonra' bu oturumda susturur")
        # onayli hisse butce evreninden cikar
        src = open("app.py", encoding="utf-8").read()
        kontrol('d["instrument_id"].isin(list(haric))' in src and "tuple(sorted(UYARI_ETKI)))" in src and src.index("UY.pencere(") < src.index("TS.pencere("), "onerilerden cikarma ve pencere onceligi bagli")
    finally:
        k.execute(TEMIZ)
        k.execute("delete from news_feed where url like 'https://ornek.de/uy%'"); k.execute("delete from edgar_map where instrument_id = %s", (i1,))
        k.execute("delete from app_users where id in (%s, %s)", (u1, u2))
        for i, ad in eski_ad.items():
            k.execute("update instruments set name = %s where instrument_id = %s", (ad, i))
        c.close()
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

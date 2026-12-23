"""de_alarm.py: Uyari Ayarlari ekrani ve yeni uyari kutusu (yerel Postgres kopyasi + Streamlit; ag yok)."""
import os

import de_i18n as I
import uyari_motoru as M

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil"); raise SystemExit(0)
import psycopg2
from psycopg2.extras import Json

ADRES, ANA = DSN.rsplit("/", 1); KOPYA = ADRES + "/alarm_test"
assert "localhost" in DSN
os.environ["NEON_DB_URL"] = KOPYA; os.environ["EKRAN_DEMO"] = "1"
import streamlit as st
from streamlit.testing.v1 import AppTest

import de_alarm as AL
import de_auth
import haber_dogrula as HD
import haber_kalip as HK

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


def yonet(*q):
    c = psycopg2.connect(ADRES + "/postgres"); c.autocommit = True
    for x in q: c.cursor().execute(x)
    c.close()


yonet("drop database if exists alarm_test with (force)", f"create database alarm_test template {ANA}")
de_auth.sema_kur(KOPYA)
c = psycopg2.connect(KOPYA); c.autocommit = True; k = c.cursor()
k.execute("insert into app_users (email, pw_hash, full_name, is_active) values ('al1@ornek.de', 'x', 'A', true), ('al2@ornek.de', 'x', 'B', true) returning id"); u1, u2 = [r[0] for r in k.fetchall()]
k.execute(HK.SEMA_SQL); HK.tohumla(k); k.execute(HD.SEMA_SQL)
k.execute("select instrument_id, mnemonic from instruments where instrument_type = 'CS' and currency = 'EUR' order by 1 limit 1"); iid, kod = k.fetchone()
k.execute("insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date) values (%s, %s, 5, 10, '2026-01-05')", (u1, iid))


def ac(uid, dil="tr", sayfa="portfolio"):
    st.cache_data.clear()
    at = AppTest.from_file("app.py", default_timeout=120)
    at.session_state["kullanici"] = {"id": uid, "email": "t@ornek.de", "full_name": "T", "phone": None, "plan": "premium", "is_active": True, "is_admin": False, "lang": dil, "strategy": "trend_risk", "ayar": {}}
    at.session_state["dil"] = dil
    at.run()
    return at.sidebar.radio[0].set_value(sayfa).run() if sayfa != "home" else at


w = lambda liste, key: next(x for x in liste if x.key == key)
metin = lambda at: " ".join(m.value for m in at.markdown)
for dil in ("tr", "de", "en"):
    at = ac(u1, dil)
    kontrol(not at.exception and any(e.label == I.t("ua_title", dil) for e in at.expander) and any(I.t("ua_notyet", dil) == x.value for x in at.info), f"tablolar yokken bolum acilir ({dil}) {at.exception}")
at = ac(u1)
w(at.radio, "ua_esik_sec").set_value(0.0).run()
w(at.slider, "ua_esik_ozel").set_value(4.5); w(at.checkbox, "ua_kar").set_value(False); w(at.checkbox, "ua_haber").set_value(True).run()
w(at.multiselect, "ua_kalip").set_value(["ezb_faiz"]); w(at.radio, "ua_siklik").set_value(10)
w(at.button, "ua_save").click().run()
v = AL.oku(KOPYA, u1)["ayar"]
kontrol(not at.exception and (v["esik_pct"], v["kar_only"], v["haber_acik"], v["haber_kaliplar"], v["siklik_dk"]) == (4.5, False, True, ["ezb_faiz"], 10) and any(I.t("ua_saved", "tr") == x.value for x in at.success), f"ayarlar kaydedildi {v}")
at = ac(u1)
kontrol(w(at.slider, "ua_esik_ozel").value == 4.5 and w(at.multiselect, "ua_kalip").value == ["ezb_faiz"] and not w(at.checkbox, "ua_kar").value, "kayitli ayarlar geri gelir")
w(at.button, "ua_test").click().run()
kontrol(any(I.t("ua_test_wait", "tr") == x.value for x in at.caption), "deneme e-postasi siraya girer")
w(at.button, "ua_f_ekle").click().run()
kontrol(any(I.t("ua_bad", "tr") == x.value for x in at.error), "eksik fiyat esigi reddedilir")
w(at.selectbox, "ua_f_varlik").set_value(iid); w(at.selectbox, "ua_f_yon").set_value("alt"); w(at.text_input, "ua_f_fiyat").set_value("1.234,5"); w(at.button, "ua_f_ekle").click().run()
e = AL.oku(KOPYA, u1)["esikler"]
kontrol(not at.exception and len(e) == 1 and (e[0]["iid"], e[0]["yon"], e[0]["esik"], e[0]["aktif"]) == (iid, "alt", 1234.5, True) and "1.234,50 EUR" in metin(at), "fiyat esigi eklendi ve listelendi")
kontrol(not AL.esik_sil(KOPYA, u2, e[0]["id"]) or len(AL.oku(KOPYA, u1)["esikler"]) == 1, "baska kullanici silemez")
k.execute("insert into uyari_kayit (user_id, anahtar, tur, instrument_id, veri) values (%s, 'z1', 'zirve', %s, %s), (%s, 'h1', 'haber', null, %s)",
          (u1, iid, Json({**M.ORNEK[0][1], "ad": "<b>X</b>"}), u1, Json({"kalip": "ezb_faiz", "kalip_ad": "y", "cumle_tr": "Faiz cumlesi"})))
at = ac(u1, sayfa="home")
kontrol(not at.exception and any(x.label == I.t("ua_new", "tr", n=2) for x in at.expander) and "Faiz cumlesi" in metin(at) and "&lt;b&gt;X" in metin(at) and "%3,6" in metin(at), "her sayfada yeni uyari kutusu, metin kacisli")
kontrol(not any(I.t("ua_new", "tr", n=2) == x.label for x in ac(u2, sayfa="home").expander), "baska kullanici gormez")
w(at.button, "ua_okundu").click().run()
kontrol(not at.exception and not any("Yeni uyar" in x.label for x in at.expander), "okundu sayilinca kutu kalkar")
at = ac(u1); kontrol("Faiz cumlesi" in metin(at), "Portfoyum'da son uyarilar listesi")
w(at.button, f"ua_f_sil_{e[0]['id']}").click().run()
kontrol(AL.oku(KOPYA, u1)["esikler"] == [], "fiyat esigi silindi")
k.execute("insert into uyari_zirve (user_id, instrument_id, zirve, zirve_zaman) values (%s, %s, 9, now()), (%s, %s, 9, now())", (u1, iid, u2, iid))
w(at.button, "ua_reset").click().run(); k.execute("select user_id from uyari_zirve"); kontrol(k.fetchall() == [(u2,)], "zirve sifirlama yalniz kendi kayitlarini siler")
c.close(); yonet("drop database alarm_test with (force)")
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

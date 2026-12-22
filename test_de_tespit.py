"""de_tespit.py testleri: metinler (ag/veritabani yok) + gercek uygulama ekraninda onay penceresi (AppTest, yerel Postgres). EKRAN_TEST_DSN yoksa ekran kismi ATLANIR.
Ekran kismi ekran_test_verisi.py ile doldurulmus veritabani ister ve kendi tablolarini sonunda siler."""
import datetime as dt
import os

import de_i18n as I
import de_tespit as T
import haber_kalip as K

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


def olay(**k):
    return {"id": 1, "kalip_key": "ezb_faiz", "kalip_ad": "X", "cumle_tr": "AMB faizi artırdı.", "cumle_de": None, "cumle_en": "", "yon": "belirsiz", "siddet": "yuksek", "bagimsiz": 3, "resmi": False,
            "karar": None, "kaynaklar": [("ZDF <b>", 'EZB "erhöht" <script>', "https://ex.de/a?b=1&c=\"2"), ("SRF", "Leitzins", "javascript:alert(1)")], **k}


anahtarlar = {k["kalip_key"] for k in K.TOHUM}
for d in I.DILLER:
    kontrol(all(T.kalip_adi(olay(kalip_key=k), d) != "X" for k in anahtarlar), f"{d}: her kalibin ekran adi var")
    kontrol(all(T.bilim(olay(kalip_key=k), d)[0] and not T.bilim(olay(kalip_key=k), d)[0].startswith("ev_") for k in anahtarlar), f"{d}: her kalibin bilimsel metni var")
kontrol(T.bilim(olay(kalip_key="yonetici_alim", yon="olumlu"), "tr")[3] and "3,60" in T.bilim(olay(kalip_key="yonetici_alim", yon="olumlu"), "tr")[0], "bilim: olculmus deger kaynagiyla gelir")
kontrol(not T.bilim(olay(), "tr")[3] and not T.bilim(olay(kalip_key="enerji_petrol"), "tr")[3] and T.bilim(olay(kalip_key="enerji_petrol"), "tr")[2] is None, "bilim: olcum yoksa oran onerilmez")
kontrol(T.bilim(olay(kalip_key="jeopolitik", yon="belirsiz"), "tr")[0] == I.t("ev_sci_none", "tr") and "ABD" in T.bilim(olay(kalip_key="jeopolitik", yon="olumsuz"), "tr")[0], "bilim: ters olayda (ateskes) yonlu bulgu gosterilmez")
kontrol(T.olay_cumlesi(olay(), "tr") == "AMB faizi artırdı." and T.olay_cumlesi(olay(), "de").startswith("EZB") and T.olay_cumlesi(olay(), "en").startswith("EZB"), "cumle: eksik dilde kaynagin basligi")
h = T.kaynak_html(olay())
kontrol("<script>" not in h and "&lt;script&gt;" in h and "javascript:" not in h and h.count("<a ") == 1, "kaynak listesi: HTML kacisli, http disi adres baglanti olmaz")
kontrol([o["id"] for o in T.pencere_bekleyen([olay(id=1), olay(id=2, karar="reddedildi"), olay(id=3, siddet="orta"), olay(id=4)])] == [1, 4], "pencere: yalniz karar verilmemis yuksek siddet")
kontrol(T.olaylar("postgresql://x:y@127.0.0.1:1/yok", 1) == [] and T.karar_yaz("postgresql://x:y@127.0.0.1:1/yok", 1, 1, "onaylandi") is False, "veritabani yok: bos liste / False, istisna yok")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil (ekran testleri)")
else:
    os.environ["NEON_DB_URL"] = DSN
    os.environ["EKRAN_DEMO"] = "1"
    import psycopg2
    from streamlit.testing.v1 import AppTest
    import de_auth as A
    import haber_dogrula as D
    TEMIZ = "drop table if exists haber_olay_karar, haber_tespit, haber_olay, haber_kalip_kelime, haber_kaliplari, haber_ai_sayac cascade"
    c = psycopg2.connect(DSN); c.autocommit = True
    cur = c.cursor()
    cur.execute(TEMIZ)
    A.sema_kur(DSN)
    cur.execute("delete from app_users where email in ('tespit1@ornek.de', 'tespit2@ornek.de')")
    cur.execute("insert into app_users (email, pw_hash, full_name, is_active, is_admin) values ('tespit1@ornek.de', 'x', 'A', true, true), ('tespit2@ornek.de', 'x', 'B', true, true) returning id")
    u1, u2 = [r[0] for r in cur.fetchall()]

    def ac(uid, admin=True, dil="tr", sayfa=None):
        at = AppTest.from_file("app.py", default_timeout=90)
        at.session_state["kullanici"] = {"id": uid, "email": "t@ornek.de", "full_name": "T", "phone": None, "plan": "premium", "is_active": True, "is_admin": admin, "lang": dil, "strategy": "trend_risk", "ayar": {}}
        at.session_state["dil"] = dil
        at.run()
        if sayfa:
            at.sidebar.radio[0].set_value(sayfa).run()
        return at

    def dugme(at, onek):
        return [b for b in at.button if b.key and b.key.startswith(onek)]

    at = ac(u1)
    kontrol(not at.exception and not dugme(at, "evp_"), "tablolar yokken uygulama normal acilir, pencere yok")
    cur.execute(K.SEMA_SQL); K.tohumla(cur); cur.execute(D.SEMA_SQL)
    simdi = dt.datetime.now(dt.timezone.utc)

    def olay_ekle(kalip, siddet, dogru, saat, cumle):
        cur.execute("""insert into haber_olay (kalip_key, tanim, cumle_tr, cumle_de, cumle_en, yon, siddet, ilk_yayin, son_yayin, bagimsiz, resmi, dogrulandi) values (%s, 'x', %s, %s, %s, 'belirsiz', %s, %s, %s, 3, true, %s) returning id""",
                    (kalip, cumle, cumle + " DE", cumle + " EN", siddet, simdi - dt.timedelta(hours=saat), simdi - dt.timedelta(hours=saat), dogru))
        i = cur.fetchone()[0]
        cur.execute("insert into haber_tespit (kalip_key, haber_url, haber_kaynak, baslik, yayin, ai_durum, olay_id) values (%s, %s, 'ZDF heute Wirtschaft', 'Demo Leitzins', %s, 'uygun', %s)", (kalip, f"https://example.invalid/{i}", simdi, i))
        return i

    a = olay_ekle("ezb_faiz", "yuksek", True, 1, "Demo olay A")
    b = olay_ekle("ezb_faiz", "orta", True, 2, "Demo olay B")
    olay_ekle("ezb_faiz", "yuksek", False, 1, "Demo dogrulanmamis")
    olay_ekle("ezb_faiz", "yuksek", True, 60, "Demo eski")
    import streamlit as st
    st.cache_data.clear()
    at = ac(u1)
    metin = " ".join(m.value for m in at.markdown)
    kontrol(not at.exception and [x.key for x in dugme(at, "evp_")] == [f"evp_onaylandi_{a}", f"evp_reddedildi_{a}", f"evp_sonra_{a}"], f"pencere: yalniz dogrulanmis, yuksek siddetli, taze olay ({[x.key for x in dugme(at, 'evp_')]})")
    kontrol("Demo olay A" in metin and "Demo Leitzins" in metin and I.t("ev_sci_ecb", "tr") in metin and any(I.t("ev_note", "tr") in x.value for x in at.caption), "pencere: cumle, kaynak, bilimsel bulgu ve skora etkisiz notu")
    [x for x in at.button if x.key == f"evp_sonra_{a}"][0].click().run()
    kontrol(not at.exception and not dugme(at, "evp_"), "'Daha sonra': bu oturumda pencere kapanir")
    at.sidebar.radio[0].set_value("news").run()
    kontrol(not at.exception and len(dugme(at, "evl_")) == 4 and not dugme(at, "evp_"), "ertelenen olay Haberler listesinde durur (2 olay, 4 dugme)")
    st.cache_data.clear()
    at = ac(u1)
    [x for x in at.button if x.key == f"evp_onaylandi_{a}"][0].click().run()
    cur.execute("select user_id, olay_id, karar from haber_olay_karar")
    kontrol(not at.exception and cur.fetchall() == [(u1, a, "onaylandi")] and not dugme(at, "evp_"), "onay: kisiye ozel yazilir, pencere yeniden acilmaz")
    at = ac(u2)
    kontrol(len(dugme(at, "evp_")) == 3, "baska kullanici ayni olayi hala gorur (karar kisiye ozel)")
    at = ac(u1, sayfa="news")
    [x for x in at.button if x.key == f"evl_reddedildi_{a}"][0].click().run()
    cur.execute("select karar from haber_olay_karar where user_id = %s and olay_id = %s", (u1, a))
    kontrol(cur.fetchone() == ("reddedildi",) and any(I.t("ev_st_no", "tr") == x.value for x in at.caption), "liste: karar sonradan degistirilebilir ve gorunur")
    at = ac(u2, admin=False, sayfa="news")
    kontrol(not at.exception and not dugme(at, "ev"), "yonetici olmayan kullanici pencereyi ve listeyi gormez (D2'ye kadar)")
    for d in ("de", "en"):
        st.cache_data.clear()
        at = ac(u2, dil=d)
        kontrol(not at.exception and any(f"Demo olay A {d.upper()}" in m.value for m in at.markdown) and dugme(at, "evp_")[0].label == I.t("ev_ok", d), f"pencere {d}: metinler secili dilde")
    cur.execute("delete from app_users where id = %s", (u1,))
    cur.execute("select count(*) from haber_olay_karar")
    kontrol(cur.fetchone()[0] == 0, "kullanici silinince kararlari da silinir")
    cur.execute(TEMIZ)
    A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

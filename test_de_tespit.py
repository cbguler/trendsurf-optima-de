"""de_tespit.py ve de_kalip_ayar.py testleri: metinler (ag/veritabani yok) + gercek uygulama ekraninda onay penceresi (AppTest, yerel Postgres). EKRAN_TEST_DSN yoksa ekran kismi ATLANIR.
Ekran kismi ekran_test_verisi.py ile doldurulmus veritabani ister ve kendi tablolarini sonunda siler."""
import datetime as dt
import os

import de_i18n as I
import de_kalip_ayar as KA
import de_tespit as T
import haber_kalip as K

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


SIMDI = dt.datetime(2026, 12, 22, 9, 0, tzinfo=dt.timezone.utc)


def olay(**k):
    return {"id": 1, "kalip_key": "ezb_faiz", "kalip_ad": "X", "cumle_tr": "AMB faizi artırdı.", "cumle_de": None, "cumle_en": "", "yon": "belirsiz", "siddet": "yuksek", "bagimsiz": 3, "resmi": False,
            "karar": None, "guc": None, "k_yon": None, "karar_zamani": None, "bitis": SIMDI + dt.timedelta(hours=5), "kaynaklar": [("ZDF <b>", 'EZB "erhöht" <script>', "https://ex.de/a?b=1&c=\"2"), ("SRF", "Leitzins", "javascript:alert(1)")], **k}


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
kontrol(T.durum("postgresql://x:y@127.0.0.1:1/yok", 1) == ([], {}) and KA.kelimeler("postgresql://x:y@127.0.0.1:1/yok") == {} and T.karar_yaz("postgresql://x:y@127.0.0.1:1/yok", 1, 1, "onaylandi") is False, "veritabani yok: bos liste / False, istisna yok")

# ---- skor etkisi (saf) ----
KAL = {k["kalip_key"]: {"ad": k["ad"], "aciklama": "", "yon_ipucu": k["yon_ipucu"], "tarama": True, "aktif": True, "ozel": False, "puan": T.puan_temizle(T.VARSAYILAN_PUAN.get(k["kalip_key"]))} for k in K.TOHUM}
kontrol(set(T.VARSAYILAN_PUAN) <= anahtarlar and set(T.FIRMA_KALIPLARI) <= anahtarlar and not set(T.VARSAYILAN_PUAN) & set(T.FIRMA_KALIPLARI) and all("Döviz" not in v for v in T.VARSAYILAN_PUAN.values()), "varsayilan puanlar: bilinen kaliplar, sirket kaliplari ve doviz puansiz")
kontrol(T.olay_puani(olay(kalip_key="jeopolitik", yon="olumsuz", guc="cok"), KAL["jeopolitik"]) == {"Hisse": -9.0, "ETF": -9.0, "ETC": 12.0}, "puan: guc carpani (cok = 1,5), yon literaturden")
kontrol(T.olay_puani(olay(kalip_key="jeopolitik", yon="belirsiz", guc="orta", k_yon="olumlu"), KAL["jeopolitik"]) == {"Hisse": 6.0, "ETF": 6.0, "ETC": -8.0}, "puan: ters olay (ateskes) 'olumlu' secilince isaret doner")
kontrol(T.olay_puani(olay(guc="az", k_yon="olumsuz"), KAL["ezb_faiz"]) == {"Hisse": -2.5, "ETF": -2.5, "ETC": -2.5} and T.olay_puani(olay(guc="az", k_yon="olumlu"), KAL["ezb_faiz"])["Hisse"] == 2.5, "puan: yonu belirsiz kalipta kullanicinin yonu")
kontrol(T.olay_puani(olay(guc="orta"), KAL["ezb_faiz"]) == {} and T.olay_puani(olay(k_yon="olumlu"), KAL["ezb_faiz"]) == {} and T.olay_puani(olay(kalip_key="yonetici_alim", yon="olumlu", guc="orta"), {**KAL["yonetici_alim"], "puan": {"Hisse": 5.0}}) == {}, "puan: yon ya da guc secilmemisse ve tek sirketlik kalipta etki yok")
on = dict(karar="onaylandi", karar_zamani=SIMDI)
L1 = [olay(id=1, guc="az", k_yon="olumsuz", **on), olay(id=2, guc="cok", k_yon="olumsuz", **on), olay(id=3, kalip_key="jeopolitik", yon="olumsuz", guc="orta", **on)]
e, u = T.etki(L1, KAL, SIMDI)
kontrol(e == {"Hisse": -13.5, "ETF": -13.5, "ETC": 0.5} and sorted(o["id"] for o in u) == [2, 3], f"etki: ayni kaliptan yalniz en guclu, farkli kaliplar toplanir ({e})")
kontrol(T.etki([olay(guc="cok", k_yon="olumsuz", **{**on, "karar": "reddedildi"}), olay(guc="cok", k_yon="olumsuz", bitis=SIMDI, **on), olay(guc="cok", k_yon="olumsuz")], KAL, SIMDI) == ({}, []), "etki: reddedilen, suresi biten ve kararsiz olay sayilmaz")
import pandas as pd
y, f = T.skor_uygula(pd.Series([50.0, 97.0, None, 3.0]), pd.Series(["Hisse", "ETC", "Hisse", "Hisse"]), {"Hisse": -9.0, "ETC": 12.0})
kontrol(y.tolist()[:2] == [41.0, 100.0] and pd.isna(y[2]) and y[3] == 0.0 and f.tolist()[:2] == [-9.0, 3.0], "skor: 0-100 sinirinda kalir, bos skor bos kalir, fark gercekte uygulanandir")
kontrol(T.puan_temizle({"Hisse": 99, "ETF": "x", "Uydurma": 3, "Kripto": 0, "Döviz": -2.5}) == {"Hisse": 20.0, "Döviz": -2.5}, "puan temizleme: sinir, bozuk deger, bilinmeyen kategori")
kontrol(KA.kelime_duzelt("  Neue   KRISE ") == "neue krise" and KA.kelime_duzelt("=Krieg") == "=krieg" and KA.kelime_duzelt("ab") is None and KA.kelime_duzelt("=12 3") is None, "kelime: bicim duzeltme ve gecersiz kelime")
import de_optimizasyon as O
kontrol(set(O.STRATEJI_GETIRI) == set(O.STRATEJILER) and [O.strateji_puani(k) for k in O.STRATEJILER] == sorted((O.strateji_puani(k) for k in O.STRATEJILER), reverse=True) and O.strateji_puani("maks_sharpe") == 10.0 and O.strateji_puani("optima_skor") == 0.0,
        "strateji puani: 8 yontem, menu sirasiyla uyumlu, 0-10")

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
    TEMIZ = "drop table if exists haber_kalip_ayar, haber_olay_karar, haber_tespit, haber_olay, haber_kalip_kelime, haber_kaliplari, haber_ai_sayac cascade"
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

    def olay_ekle(kalip, siddet, dogru, saat, cumle, yon="belirsiz"):
        cur.execute("""insert into haber_olay (kalip_key, tanim, cumle_tr, cumle_de, cumle_en, yon, siddet, ilk_yayin, son_yayin, bagimsiz, resmi, dogrulandi, dogrulama_zamani) values (%s, 'x', %s, %s, %s, %s, %s, %s, %s, 3, true, %s, %s) returning id""",
                    (kalip, cumle, cumle + " DE", cumle + " EN", yon, siddet, simdi - dt.timedelta(hours=saat), simdi - dt.timedelta(hours=saat), dogru, simdi - dt.timedelta(hours=saat)))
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
    kontrol("Demo olay A" in metin and "Demo Leitzins" in metin and I.t("ev_sci_ecb", "tr") in metin and any(I.t("ev_note", "tr") in x.value for x in at.caption), "pencere: cumle, kaynak, bilimsel bulgu ve kisiye ozel notu")
    [x for x in at.button if x.key == f"evp_sonra_{a}"][0].click().run()
    kontrol(not at.exception and not dugme(at, "evp_"), "'Daha sonra': bu oturumda pencere kapanir")
    at.sidebar.radio[0].set_value("news").run()
    kontrol(not at.exception and len(dugme(at, "evl_")) == 4 and not dugme(at, "evp_"), "ertelenen olay Haberler listesinde durur (2 olay, 4 dugme)")
    def d_(at, k): return [x for x in at.button if x.key == k][0]
    def skorlar(at):
        """Hisseler sayfasindaki Optima sutunu."""
        for x in at.dataframe:
            if I.t("bud_col_opt", "tr") in x.value.columns:
                return pd.to_numeric(x.value[I.t("bud_col_opt", "tr")], errors="coerce")
    st.cache_data.clear()
    ham = skorlar(ac(u2, sayfa="stocks"))
    at = ac(u1)
    kontrol(d_(at, f"evp_onaylandi_{a}").disabled and any(I.t("ev_eff_pick", "tr") == x.value for x in at.caption), "pencere: yonu belirsiz olayda yon secilmeden onaylanamaz")
    at.radio(key=f"evp_yon_{a}").set_value("olumsuz").run()
    at.radio(key=f"evp_guc_{a}").set_value("cok").run()
    kontrol(any("Hisse -7,5" in x.value for x in at.caption) and not d_(at, f"evp_onaylandi_{a}").disabled, "pencere: secilen gucle puan onizlemesi (-5 x 1,5)")
    d_(at, f"evp_onaylandi_{a}").click().run()
    cur.execute("select user_id, olay_id, karar, guc, yon from haber_olay_karar")
    kontrol(not at.exception and cur.fetchall() == [(u1, a, "onaylandi", "cok", "olumsuz")] and not dugme(at, "evp_"), "onay: guc ve yon ile kisiye ozel yazilir, pencere kapanir")
    kontrol(any("Hisse -7,5" in x.value for x in at.info), "serit: uygulanan etki her sayfada gorunur")
    at = ac(u1, sayfa="stocks")
    yeni = skorlar(at)
    kontrol(not at.exception and len(yeni) == len(ham) and sorted(yeni.dropna().round(1)) == sorted((ham.dropna() - 7.5).clip(0, 100).round(1)), f"skor: onaylayan kullanicinin tum hisse skorlari 7,5 puan duser ({ham.max()} -> {yeni.max()})")
    at = ac(u2, admin=False, sayfa="stocks")
    kontrol(skorlar(at).tolist() == ham.tolist() and not any("Hisse" in x.value and "-7,5" in x.value for x in at.info) and len(dugme(at, "evp_")) == 3, "kisiye ozel: diger kullanicinin skoru degismez, olay ona ayrica sorulur; yonetici olmayana da acik")
    at = ac(u1, sayfa="news")
    d_(at, f"evl_reddedildi_{a}").click().run()
    cur.execute("select karar, guc, yon from haber_olay_karar where user_id = %s and olay_id = %s", (u1, a))
    kontrol(cur.fetchone() == ("reddedildi", None, None) and any(I.t("ev_st_no", "tr") == x.value for x in at.caption) and not any("-7,5" in x.value for x in at.info), "liste: karar degistirilebilir, etki hemen kalkar")

    # ---- Abonelik Ayarlari > Kalip Yonetimi ----
    at = ac(u2, admin=False, sayfa="settings")
    anah = [b.key for b in at.button if b.key]
    kontrol(not at.exception and any(I.t("kp_title", "tr") == x.value for x in at.subheader) and len([x for x in at.toggle if x.key.startswith("kp_aktif_")]) == 9, "ayarlar: Kalip Yonetimi tum kullanicilara acik, 9 kalip")
    kontrol(not [k for k in anah if k.startswith(("kp_ksil_", "kp_kbtn_", "kp_tarama_", "kp_sil_", "kp_yeni"))], "ayarlar: yonetici olmayan ortak ayarlari (kelime, silme, tarama, yeni kalip) goremez")
    at.number_input(key="kp_p_ezb_faiz_Hisse").set_value(-2.0)
    at.number_input(key="kp_p_ezb_faiz_Döviz").set_value(4.0)
    d_(at, "kp_kaydet_ezb_faiz").click().run()
    kontrol(not at.exception and T.durum(DSN, u2)[1]["ezb_faiz"]["puan"] == {"Hisse": -2.0, "ETF": -5.0, "ETC": -5.0, "Döviz": 4.0} and T.durum(DSN, u1)[1]["ezb_faiz"]["puan"] == {"Hisse": -5.0, "ETF": -5.0, "ETC": -5.0}, "ayarlar: puanlar kisiye ozel kaydedilir, digerinde varsayilan kalir")
    d_(at, "kp_sifirla_ezb_faiz").click().run()
    kontrol(not at.exception and T.durum(DSN, u2)[1]["ezb_faiz"]["puan"]["Hisse"] == -5.0 and at.number_input(key="kp_p_ezb_faiz_Hisse").value == -5.0, "ayarlar: baslangic puanlarina donus")
    at.toggle(key="kp_aktif_ezb_faiz").set_value(False).run()
    kontrol(not at.exception and T.durum(DSN, u2)[0] == [] and len(T.durum(DSN, u1)[0]) == 2 and not dugme(at, "evp_"), "ayarlar: kalibi kapatan kullaniciya olay sorulmaz, digerini etkilemez")
    T.ayar_yaz(DSN, u2, "ezb_faiz", aktif=True)
    at = ac(u1, sayfa="settings")
    at.text_input(key="kp_kyeni_ezb_faiz_de").set_value("Zinsüberraschung")
    d_(at, "kp_kbtn_ezb_faiz_de").click().run()
    kontrol(not at.exception and "zinsüberraschung" in KA.kelimeler(DSN)["ezb_faiz"]["de"], "yonetici: anahtar kelime ekler")
    d_(at, "kp_ksil_ezb_faiz_de_zinsüberraschung").click().run()
    kontrol(not at.exception and "zinsüberraschung" not in KA.kelimeler(DSN)["ezb_faiz"]["de"], "yonetici: anahtar kelime siler")
    kontrol((KA.kalip_ekle(DSN, "Doviz Krizi", "Döviz krizi", "", "olumsuz"), KA.kalip_ekle(DSN, "doviz_krizi", "x", "", "olumsuz"), KA.kalip_ekle(DSN, "1x", "x", "", "olumsuz")) == ("ok", "var", "gecersiz"), "yonetici: yeni kalip, tekrar ve gecersiz anahtar")
    st.cache_data.clear()
    at = ac(u1, sayfa="settings")
    d_(at, "kp_sil_doviz_krizi").click().run()
    kontrol("doviz_krizi" in T.durum(DSN, u1)[1], "yonetici: silme once onay ister")
    d_(at, "kp_sil_evet_doviz_krizi").click().run()
    kontrol(not at.exception and "doviz_krizi" not in T.durum(DSN, u1)[1], "yonetici: onaydan sonra kalip silinir")
    rad = ac(u1).sidebar.radio(key="strateji_v")
    kontrol(rad is not None, "sol menu: strateji secimi duruyor")
    for d in ("de", "en"):
        st.cache_data.clear()
        at = ac(u2, dil=d)
        kontrol(not at.exception and any(f"Demo olay A {d.upper()}" in m.value for m in at.markdown) and dugme(at, "evp_")[0].label == I.t("ev_ok", d), f"pencere {d}: metinler secili dilde")
    T.ayar_yaz(DSN, u1, "ezb_faiz", aktif=True)
    cur.execute("delete from app_users where id = %s", (u1,))
    cur.execute("select (select count(*) from haber_olay_karar where user_id = %s) + (select count(*) from haber_kalip_ayar where user_id = %s)", (u1, u1))
    kontrol(cur.fetchone()[0] == 0, "kullanici silinince kararlari da silinir")
    cur.execute(TEMIZ)
    A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

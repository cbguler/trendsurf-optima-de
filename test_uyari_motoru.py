"""uyari_motoru.py testleri (ag ve e-posta yok); EKRAN_TEST_DSN varsa yerel Postgres kopyasinda tam akis."""
import datetime as dt
import os

import de_i18n as I
import uyari_motoru as M

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 23, 12, 0, tzinfo=UTC)          # Carsamba 13:00 Berlin
dk = lambda x: T0 + dt.timedelta(minutes=x)
A = M.ayar_duzelt({"kar_only": True, "esik_pct": 3})
kontrol(M.ayar_duzelt({"esik_pct": 99, "siklik_dk": 7, "tekrar": "x", "emir_formul": None})["esik_pct"] == 20 and M.ayar_duzelt({"siklik_dk": 7})["siklik_dk"] == 20, "gecersiz ayar duzeltilir")
kontrol([M.ayar_duzelt({"siklik_dk": x})["siklik_dk"] for x in (10, 20, 30, 40, 60)] == [20, 20, 20, 40, 60], "eski siklik kayitlari yeni araliga cekilir")
kontrol(M.zamani_geldi(40, None, T0) and M.zamani_geldi(40, dk(-37), T0) and not M.zamani_geldi(40, dk(-20), T0) and M.zamani_geldi(20, dk(-20), T0) and M.zamani_geldi(20, dk(-17), T0), "kontrol sikligi")
kontrol(M.birlestir([(1, 2, 10), (1, 6, 14), (2, 1, 5)]) == {1: (8.0, 13.0), 2: (1.0, 5.0)}, "ayni varligin alimlari tek pozisyon")
k, u, _ = M.zirve_karari(None, 100.0, 90, A, T0)
kontrol(k["zirve"] == 100 and not u, "ilk gorulen fiyat zirvedir, uyarmaz")
k2, u2, d2 = M.zirve_karari(k, 97.0, 90, A, dk(30)); k3, u3, _ = M.zirve_karari(k2, 95.0, 90, A, dk(60))
kontrol(u2 and abs(d2 - 3) < 1e-9 and not u3, "esikte uyarir, ayni zirvede yinelemez")
k4, u4, _ = M.zirve_karari(k3, 101.0, 90, A, dk(90)); _, u5, _ = M.zirve_karari(k4, 97.5, 90, A, dk(120))
kontrol(k4["zirve"] == 101 and not u4 and u5, "yeni zirve uyari hakkini yeniler")
kontrol(not M.zirve_karari(k, 89.0, 90, A, dk(30))[1] and M.zirve_karari(k, 89.0, 90, {**A, "kar_only": False}, dk(30))[1], "yalniz kardayken kurali")
kontrol(not M.zirve_karari(k4, 97.0, 90, {**A, "tekrar": "once"}, dk(120))[1] and not M.zirve_karari(k2, 96.0, 90, {**A, "tekrar": "hourly"}, dk(60))[1] and M.zirve_karari(k2, 96.0, 90, {**A, "tekrar": "hourly"}, dk(90))[1], "bir kez ve saatlik kurallari")
kontrol(M.tavsiye(100, 96, 3, "peak_minus_threshold") == 97 and M.tavsiye(100, 96, 3, "current_price") == 96 and M.tavsiye(100, 96, 3, "info_only") is None, "emir fiyati")
kontrol(M.esik_asildi("ust", 50, 50) and not M.esik_asildi("ust", 50, 49.9) and M.esik_asildi("alt", 50, 50) and not M.esik_asildi("alt", 50, 50.1), "fiyat esigi")
kontrol(M.borsa_acik(T0) and not M.borsa_acik(dt.datetime(2026, 12, 26, 12, tzinfo=UTC)) and not M.borsa_acik(dt.datetime(2026, 12, 23, 18, tzinfo=UTC)), "Xetra saatleri")

# anlik fiyat: (iid, tur, mnemonic, isin, para, sembol, yerel, EUR)
V = [(1, "CS", "AAA", "DE1", "EUR", "AAA.DE", 10.0, 10.0), (2, "ETF", "BBB", "IE1", "USD", "BBB.DE", 20.0, 16.0), (3, "FX", "USDEUR", "FXUSDEUR", "EUR", None, 0.80, 0.80), (4, "CS", "CCC", "DE2", "EUR", "CCC.DE", 5.0, 5.0),
     (5, "CS", "DDD", "DE3", "EUR", "DDD.DE", 5.0, 5.0), (6, "CS", "EEE", "DE4", "EUR", "EEE.DE", 5.0, 5.0)]
Z = int(T0.timestamp())
Y = {"AAA.DE": {"fiyat": 10.5, "para": "EUR", "zaman": Z - 900}, "BBB.DE": {"fiyat": 22.0, "para": "USD", "zaman": Z - 900}, "EURUSD=X": {"fiyat": 1.2, "para": "USD", "zaman": Z - 60},
     "CCC.DE": {"fiyat": 5.1, "para": "EUR", "zaman": Z - 86400}, "DDD.DE": {"fiyat": 5.1, "para": "GBP", "zaman": Z}}
f = M.fiyatlar(V, T0, Y.get, dict)
kontrol(set(f) == {1, 2, 3} and abs(f[1] - 10.5) < 1e-9 and abs(f[2] - 17.6) < 1e-9 and abs(f[3] - 1 / 1.2) < 1e-9, "anlik fiyat EUR'a cevrilir; bayat, birimi farkli ve yanitsiz varlik atlanir")
kontrol(M.fiyatlar(V, dt.datetime(2026, 12, 26, 12, tzinfo=UTC), lambda s: 1 / 0, dict) == {}, "hafta sonu borsa fiyati istenmez")

anahtarlar = ["ua_kind_" + x for x in ("zirve", "fiyat", "haber")] + ["ua_rep_" + x for x in M.TEKRARLAR] + ["ua_ord_" + x for x in M.FORMULLER] + ["ua_test_" + x for x in ("gonderildi", "hata", "smtp_yok")]
kontrol(all(I.t(x, d, z="", n=1) != x for x in anahtarlar for d in ("tr", "de", "en")), "butun secenek metinleri 3 dilde var")
h = M.eposta_html([("haber", {"kalip": "yok_kalip", "kalip_ad": "<b>Ad</b>", "cumle_de": "Satz & <script>"}), *M.ORNEK], "de", True)
kontrol("<script>" not in h and "&lt;b&gt;Ad" in h and "105,00 EUR" in h and I.t("ua_mail_test", "de") in h, "e-posta govdesi kacisli ve ornek ibareli")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    import psycopg2
    import de_auth
    ADRES, ANA = DSN.rsplit("/", 1); KOPYA = ADRES + "/uyari_test"
    assert "localhost" in DSN

    def yonet(*q):
        c = psycopg2.connect(ADRES + "/postgres"); c.autocommit = True
        for x in q: c.cursor().execute(x)
        c.close()
    yonet("drop database if exists uyari_test with (force)", f"create database uyari_test template {ANA}")
    de_auth.sema_kur(KOPYA)
    c = psycopg2.connect(KOPYA); c.autocommit = True; k = c.cursor()
    k.execute("delete from app_users")
    k.execute("insert into app_users (email, pw_hash, full_name, is_active, lang) values ('u1@ornek.de', 'x', 'A', true, 'tr'), ('u2@ornek.de', 'x', 'B', true, 'de'), ('u3@ornek.de', 'x', 'C', false, 'tr') returning id")
    u1, u2, u3 = [r[0] for r in k.fetchall()]
    k.execute("select instrument_id from instruments where instrument_type = 'CS' and currency = 'EUR' order by 1 limit 2"); i1, i2 = [r[0] for r in k.fetchall()]
    for u in (u1, u3):
        k.execute("insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date) values (%s, %s, 2, 90, '2026-01-05'), (%s, %s, 2, 80, '2026-01-06')", (u, i1, u, i1))
    r = M.calistir(KOPYA, T0, lambda v, s: 1 / 0, None, True)
    kontrol(r["kullanici"] == 0, "ayar yokken kimse kontrol edilmez")
    import haber_kalip as HK
    import haber_dogrula as HD
    k.execute("drop table if exists haber_olay_karar, haber_tespit, haber_olay, haber_kalip_kelime, haber_kaliplari cascade"); k.execute(HK.SEMA_SQL); HK.tohumla(k); k.execute(HD.SEMA_SQL)
    for u in (u1, u3):
        k.execute("insert into uyari_ayar (user_id, zirve_acik, esik_pct, kar_only, siklik_dk, tekrar, emir_formul, haber_acik, haber_kaliplar, eposta_acik) values (%s, true, 3, true, 30, 'peak_break', 'peak_minus_threshold', true, '{ezb_faiz}', true)", (u,))
    k.execute("insert into uyari_fiyat (user_id, instrument_id, yon, esik) values (%s, %s, 'alt', 50)", (u2, i2))
    P, posta = {i1: 100.0, i2: 60.0}, []
    al = lambda v, s: {x[0]: P[x[0]] for x in v}
    gon = lambda *a: posta.append(a)
    r = M.calistir(KOPYA, T0, al, gon, True)
    kontrol((r["kullanici"], r["varlik"], r["zirve"], r["esik"]) == (2, 2, 0, 0) and not posta, f"ilk kontrol: zirve kurulur, pasif kullanici sayilmaz {r}")
    P.update({i1: 96.5, i2: 49.0})
    kontrol(M.calistir(KOPYA, dk(10), al, gon, True)["kullanici"] == 1, "siklik dolmadan yalniz ayar kaydi olmayan (esik) kullanicisi kontrol edilir")
    k.execute("select user_id, tur from uyari_kayit"); kontrol(k.fetchall() == [(u2, "fiyat")] and len(posta) == 1 and posta[0][0] == "u2@ornek.de" and "Kursschwelle" in posta[0][2], "fiyat esigi: kendi dilinde e-posta")
    olay = "insert into haber_olay (kalip_key, tanim, cumle_tr, cumle_de, cumle_en, yon, siddet, ilk_yayin, son_yayin, bagimsiz, resmi, dogrulandi, dogrulama_zamani) values (%s, 'x', %s, 'D', 'E', 'belirsiz', 'orta', %s, %s, 3, false, %s, %s)"
    k.execute(olay, ("ezb_faiz", "Faiz karari", dk(20), dk(20), True, dk(20))); k.execute(olay, ("ezb_faiz", "Dogrulanmamis", dk(20), dk(20), False, None)); k.execute(olay, ("ezb_faiz", "Eski", dk(-3000), dk(-3000), True, dk(-3000)))
    k.execute("select kalip_key from haber_kaliplari where kalip_key <> 'ezb_faiz' limit 1"); k.execute(olay, (k.fetchone()[0], "Secilmemis", dk(20), dk(20), True, dk(20)))
    posta.clear(); r = M.calistir(KOPYA, dk(30), al, gon, True)
    kontrol((r["zirve"], r["haber"], r["eposta"]) == (1, 1, 1) and len(posta) == 1 and "%3,5" in posta[0][3] and "Faiz karari" in posta[0][3] and "97,00 EUR" in posta[0][3] and "85,00 EUR" in posta[0][3], f"zirve ve haber tek e-postada; agirlikli maliyet {r}")
    k.execute("select count(*) from uyari_kayit where user_id = %s", (u3,)); kontrol(k.fetchone()[0] == 0, "pasif kullaniciya uyari yok")
    posta.clear(); r = M.calistir(KOPYA, dk(60), al, gon, True)
    kontrol((r["zirve"], r["haber"], r["esik"]) == (0, 0, 0) and not posta, "ayni olaylar yinelenmez")
    P[i1] = 110.0; M.calistir(KOPYA, dk(90), al, gon, True); P[i1] = 105.0

    def bozuk(*a): raise OSError("x")
    r = M.calistir(KOPYA, dk(120), al, bozuk, True); k.execute("select eposta from uyari_kayit where user_id = %s order by id desc limit 1", (u1,))
    kontrol(r["zirve"] == 1 and r["eposta_hata"] == 1 and k.fetchone()[0] == "hata", "e-posta hatasi: uyari uygulamada kalir")
    r = M.calistir(KOPYA, dk(130), al, gon, True); kontrol(r["eposta"] == 1 and len(posta) == 1, "sonraki calismada yeniden gonderilir")
    k.execute("update uyari_ayar set deneme_istek = now() where user_id = %s", (u1,)); posta.clear()
    r = M.calistir(KOPYA, dk(140), al, gon, False); k.execute("select deneme_istek, deneme_sonuc from uyari_ayar where user_id = %s", (u1,)); x = k.fetchone()
    kontrol(not posta and x[0] is None and x[1].startswith("smtp_yok|"), "SMTP yoksa deneme bunu bildirir")
    k.execute("update uyari_ayar set deneme_istek = now() where user_id = %s", (u1,)); M.calistir(KOPYA, dk(150), al, gon, True)
    kontrol(len(posta) == 1 and "deneme" in posta[0][1] and "Beispiel AG" in posta[0][2], "deneme e-postasi ornek veriyle gider")
    k.execute("delete from app_portfolio where user_id = %s", (u1,)); M.calistir(KOPYA, dk(180), al, gon, True)
    k.execute("select count(*) from uyari_zirve where user_id = %s", (u1,)); kontrol(k.fetchone()[0] == 0, "satilan varligin zirvesi silinir")
    k.execute("select bool_and(relrowsecurity) from pg_class where relname in ('uyari_ayar', 'uyari_zirve', 'uyari_fiyat', 'uyari_kayit')"); kontrol(k.fetchone()[0], "RLS acik")
    c.close(); yonet("drop database uyari_test with (force)")
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

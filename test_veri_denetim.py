"""veri_denetim.py testleri: saf kurallar (ag yok); EKRAN_TEST_DSN varsa yerel Postgres kopyasinda akis ve ekran."""
import datetime as dt
import os

import veri_denetim as VD

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


D = dt.date
G = [D(2026, 12, x) for x in (14, 15, 16, 17, 18, 21, 22)]
say = {(g, t): a for g in G for t, a in (("ETF", 3000), ("ETC", 100), ("ETN", 10))}
say[(D(2026, 12, 24), "ETF")] = 12
kontrol(VD.islem_gunleri(say) == G and VD.islem_gunleri({}) == [], "tatil gunu (az fiyat) islem gunu sayilmaz")
kontrol(VD.alarmlar(say, G) == [], "olagan kapsamda alarm yok")
s2 = {**say, (G[-1], "ETC"): 84, (G[-1], "ETF"): 2560, (G[-1], "ETN"): 0}
kontrol(VD.alarmlar(s2, G) == [("ETC", 84, 100)], "%85'in altinda alarm; az urunlu tur ve sinirin ustu alarm vermez")
kontrol(VD.alarmlar(s2, G[-3:]) == [], "karsilastirma icin yeterli gun yoksa alarm yok")
b = {G[4]: (G[4], 44.3, 10)}
kontrol(VD.degerlendir([G[4], G[5], G[6]], b, {G[5]}) == ([(G[4], 44.3, 10)], {G[5]: "yahoo_bos", G[6]: "islem_yok"}), "karar: gercek kapanis yazilir, saatlik islem varsa yahoo_bos, yoksa islem_yok")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    import psycopg2
    ADRES, ANA = DSN.rsplit("/", 1)
    KOPYA = ADRES + "/denetim_test"
    assert "localhost" in DSN

    def yonet(*q):
        c = psycopg2.connect(ADRES + "/postgres"); c.autocommit = True
        for x in q: c.cursor().execute(x)
        c.close()
    yonet("drop database if exists denetim_test", f"create database denetim_test template {ANA}")
    c = psycopg2.connect(KOPYA); c.autocommit = True; k = c.cursor()
    k.execute("select max(d) from prices p join instruments i using (instrument_id) where i.instrument_type not in ('CRYPTO', 'FX')"); son = k.fetchone()[0]
    k.execute("select distinct p.d from prices p join instruments i using (instrument_id) where i.instrument_type = 'CS' order by 1 desc limit 6"); g = [r[0] for r in k.fetchall()]
    k.execute("select s.instrument_id from price_status s join instruments i using (instrument_id) where s.status = 'ok' and i.listed and i.instrument_type = 'CS' order by 1 limit 2"); a, b_ = [r[0] for r in k.fetchall()]
    k.execute("update price_status s set first_date = x.a, last_date = x.b from (select instrument_id, min(d) a, max(d) b from prices group by 1) x where x.instrument_id = s.instrument_id")
    k.execute("delete from prices where (instrument_id = %s and d = any(%s)) or (instrument_id = %s and d = %s)", (a, [g[1], g[2], g[3]], b_, g[1]))
    gun1 = son + dt.timedelta(days=1); cagri = []

    def sor(x):
        cagri.append((x[0], x[3]))
        if x[0] == b_: return x[0], None, {}, []
        yaz, durum = VD.degerlendir(x[3], {g[1]: (g[1], 12.5, 7)} if len(cagri) < 5 else {g[2]: (g[2], 13.5, 8)}, {g[2]})
        return x[0], yaz, durum, []
    r = VD.calistir(KOPYA, gun1, sor, 1)
    kontrol(sorted(cagri) == sorted([(a, sorted([g[1], g[2], g[3]])), (b_, [g[1]])]) and (r["eksik"], r["tamamlanan"], r["yahoo_bos"], r["islem_yok"]) == (4, 1, 1, 1), f"yalniz eksikler sorulur ve siniflanir {r}")
    k.execute("select close from prices where instrument_id = %s and d = %s", (a, g[1])); kontrol(abs(k.fetchone()[0] - 12.5) < 1e-6, "gercek kapanis yazildi")
    cagri.clear(); VD.calistir(KOPYA, gun1, sor, 1)
    kontrol(cagri == [(b_, [g[1]])], "ayni gun ikinci calisma: sorulmus eksik yinelenmez, sorulamayan yeniden denenir")
    cagri[:] = [None] * 5; r = VD.calistir(KOPYA, gun1 + dt.timedelta(days=1), sor, 1)
    k.execute("select count(*) from veri_bosluk where instrument_id = %s", (a,)); kalan = k.fetchone()[0]
    kontrol((a, [g[2]]) in cagri and r["tamamlanan"] == 1 and r["yahoo_bos"] == 0 and kalan == 1, "ertesi gun: Yahoo'nun bos gunu yeniden denenir ve tamamlaninca listeden duser; islem_yok yeniden sorulmaz")
    k.execute("select relrowsecurity from pg_class where relname in ('veri_bosluk', 'veri_denetim')"); kontrol(all(x[0] for x in k.fetchall()), "RLS acik")

    import streamlit as st
    from streamlit.testing.v1 import AppTest
    os.environ["NEON_DB_URL"] = KOPYA; os.environ["EKRAN_DEMO"] = "1"
    import de_auth as A
    A.sema_kur(KOPYA)
    k.execute("insert into app_users (email, pw_hash, full_name, is_active, is_admin) values ('denetim@ornek.de', 'x', 'D', true, true)")

    def ac(admin, dil="tr", panel=False):
        st.cache_data.clear()
        at = AppTest.from_file("app.py", default_timeout=120)
        at.session_state["kullanici"] = {"id": 1, "email": "t@ornek.de", "full_name": "T", "phone": None, "plan": "premium", "is_active": True, "is_admin": admin, "lang": dil, "strategy": "trend_risk", "ayar": {}}
        at.session_state["dil"] = dil
        at.run()
        return at.sidebar.button(key="admin_ac_btn").click().run() if panel else at
    at = ac(True, panel=True)
    kontrol(not at.exception and any("Otomatik fiyat denetimi" in x.value for x in at.subheader) and any("olağan sayıda" in x.value for x in at.success), f"Admin: sonuc gorunur {at.exception} {[x.value[:40] for x in at.subheader]}")
    k.execute("update veri_denetim set alarm = 'ETF:12:3000;bozuk'")
    for dil in ("tr", "de", "en"):
        at = ac(True, dil)
        kontrol(not at.exception and sum("3.000" in x.value or "3,000" in x.value for x in at.warning) == 1, f"alarm yoneticiye her sayfada gorunur ({dil})")
    kontrol(not any("3.000" in x.value for x in ac(False).warning), "diger kullanicilara gosterilmez")
    k.execute("update veri_denetim set alarm = '', zaman = zaman - interval '6 days'")
    kontrol(any("çalışmadı" in x.value for x in ac(True).warning), "denetim gecikirse uyari")
    k.execute("drop table veri_denetim")
    at = ac(True, panel=True); kontrol(not at.exception and any("henüz çalışmadı" in x.value for x in at.info), "tablo yokken sayfa cokmez")
    c.close(); yonet("drop database denetim_test with (force)")
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

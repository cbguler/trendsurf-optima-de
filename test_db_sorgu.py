"""db_sorgu testi: koruma kurallari (veritabani gerekmez) + (EKRAN_TEST_DSN varsa) gercek salt okunur calistirma."""
import os
import sys
import tempfile

import db_sorgu as D

S = []


def ok(kosul, ad):
    S.append(bool(kosul)); print(("TAMAM " if kosul else "HATA  ") + ad)


ok(D.parcala("-- yorum\nselect 1;\n\nselect 2 -- son\n;") == ["select 1", "select 2"], "parcala: yorum ve bos deyimler atilir")
ok(D.denetle("select 1") is None and D.denetle("WITH a as (select 1) select * from a") is None and D.denetle("explain select 1") is None and D.denetle("(select 1)") is None, "denetle: select/with/explain/parantez izinli")
for kotu in ("delete from instruments", "update instruments set name='x'", "drop table prices", "insert into prices values (1)", "create table x(a int)", "truncate prices", "call p()"):
    ok(D.denetle(kotu) is not None, f"denetle: reddedilir -> {kotu.split()[0]}")
ok(D.denetle("select email from app_users") is not None and D.denetle("select * from app_sessions") is not None and D.denetle("select pw_hash from x") is not None and D.denetle("select token_hash from x") is not None, "denetle: kullanici/oturum/sir sutunlari yasak")
ok(D.denetle("select * from app_portfolio") is None, "denetle: portfoy tablosu izinli (sir yok)")
url = "postgresql://kullanici:gizlisifre@ep-cool-host-123.eu-central-1.aws.neon.tech/neondb?sslmode=require"
t = D.temizle("could not connect to ep-cool-host-123.eu-central-1.aws.neon.tech user kullanici pass gizlisifre " + url, url)
ok("gizlisifre" not in t and "ep-cool-host-123" not in t and "kullanici" not in t and url not in t, "temizle: dize, kullanici, sifre, host ayiklanir")
ok(D.temizle("hata", "") == "hata", "temizle: bos url guvenli")
ok(D.tablo_yaz(["a", "bb"], [(1, None), (22, "x")]).splitlines()[0].startswith("a ") and len(D.tablo_yaz(["a"], [(1,)]).splitlines()) == 3, "tablo_yaz: baslik, cizgi, satirlar")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    cikti = []
    with tempfile.TemporaryDirectory() as dizin:
        f = os.path.join(dizin, "a.sql")
        open(f, "w", encoding="utf-8").write("select count(*) as n from instruments;\ndelete from instruments;\nselect * from app_users;\nselect 1/0;\nselect generate_series(1, 300) as i;")
        sorun = D.calistir(DSN, [f], cikti.append)
    metin = "\n".join(cikti)
    ok(sorun == 3 and "REDDEDILDI" in metin and "HATA" in metin, f"calistir: yasaklilar reddedilir, hata raporlanir (sorun={sorun})")
    ok("(200 satir, sinira takildi)" in metin and DSN not in metin, "calistir: satir siniri, dize yazdirilmaz")
    import psycopg2
    c = psycopg2.connect(DSN); cur = c.cursor(); cur.execute("select count(*) from instruments"); ok(cur.fetchone()[0] > 0, "calistir: delete reddedildi, veri duruyor"); c.close()
print(f"{sum(S)}/{len(S)} TAMAM")
sys.exit(0 if all(S) else 1)

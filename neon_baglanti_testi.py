"""Faz 1 - Neon (Almanya uygulamasi veritabani) baglanti testi.

NEON_DB_URL gizli degiskeni ile baglanir. Parola ya da baglanti dizesi cikti'ya YAZILMAZ; yalniz sunucu adinin
alan adi kismi ve rol adi gosterilir. Tablo olusturma yetkisi gecici tabloyla denenir (kalici bir sey birakmaz).
"""
import os
import sys
from urllib.parse import urlparse

import psycopg2

SONUC = []


def kontrol(ad, ok, ayrinti=""):
    SONUC.append(bool(ok))
    print(("TAMAM " if ok else "HATA  ") + ad + (f": {ayrinti}" if ayrinti else ""))


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    p = urlparse(url)
    ana = (p.hostname or "").split(".")
    kontrol("baglanti dizesi bicimi", p.scheme in ("postgres", "postgresql") and p.hostname and p.username,
            f"sunucu: ...{'.'.join(ana[-3:])}, havuzlu(pooler): {'-pooler' in (p.hostname or '')}")
    try:
        conn = psycopg2.connect(url, connect_timeout=30)
    except Exception as e:
        print("HATA: baglanti kurulamadi:", type(e).__name__, str(e).splitlines()[0][:200])
        return 1
    conn.autocommit = True
    c = conn.cursor()
    c.execute("select version()")
    kontrol("baglanti ve surum", True, c.fetchone()[0][:60])
    c.execute("select current_user, current_database(), current_setting('server_encoding')")
    u, d, enc = c.fetchone()
    kontrol("rol / veritabani / kodlama", True, f"{u} / {d} / {enc}")
    # Havuzlayici (pooler) arkasinda pg_stat_ssl ic baglantiyi gosterir; istemci tarafi SSL'e conn.info'dan bakilir.
    kontrol("SSL (istemci baglantisi)", conn.info.ssl_in_use, str(conn.info.ssl_attribute("protocol")))
    c.execute("select pg_size_pretty(pg_database_size(current_database()))")
    kontrol("veritabani boyutu", True, c.fetchone()[0])
    c.execute("select count(*) from information_schema.tables where table_schema='public'")
    kontrol("public semasindaki tablo sayisi (bos olmali)", True, str(c.fetchone()[0]))
    try:
        c.execute("create temp table _deneme (id bigint primary key, v real)")
        c.execute("insert into _deneme select g, g::real from generate_series(1, 1000) g")
        c.execute("select count(*), sum(v) from _deneme")
        n, s = c.fetchone()
        kontrol("yazma / okuma (gecici tablo)", n == 1000 and float(s) == 500500.0, f"{n} satir")
        c.execute("drop table _deneme")
    except Exception as e:
        kontrol("yazma / okuma (gecici tablo)", False, type(e).__name__ + " " + str(e).splitlines()[0][:150])
    c.execute("select has_schema_privilege(current_user, 'public', 'CREATE')")
    kontrol("public semasinda tablo olusturma yetkisi", c.fetchone()[0])
    conn.close()
    print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
    return 0 if all(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())

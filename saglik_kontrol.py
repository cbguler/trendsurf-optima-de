"""Faz 1 - veri sagligi raporu (salt okunur). Fiyat, kur ve temel veri tablolarinin tazeligini ve tutarliligini yazdirir.
Gereken ortam degiskeni: NEON_DB_URL."""
import os
import sys


def calistir(url):
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute("select d, count(*) from prices where d >= (select max(d) from prices) - 12 group by 1 order by 1 desc")
    print("FIYAT SATIRI / GUN (son 12 gun):", [(str(d), n) for d, n in cur.fetchall()])
    cur.execute("select s.last_date, count(*) from price_status s where s.status = 'ok' group by 1 order by 1 desc limit 8")
    print("OK ENSTRUMAN / SON FIYAT TARIHI:", [(str(d), n) for d, n in cur.fetchall()])
    cur.execute("select fetched_on, count(*) from price_status group by 1 order by 1 desc limit 6")
    print("PRICE_STATUS fetched_on:", [(str(d), n) for d, n in cur.fetchall()])
    cur.execute("select i.instrument_type, count(*) from price_status s join instruments i using (instrument_id) "
                "where s.status='ok' and s.last_date < (select max(d) from prices) group by 1 order by 2 desc")
    print("SON GUNDEN GERI KALAN OK (tur, adet):", cur.fetchall())
    cur.execute("select i.mnemonic, left(i.name,20), i.instrument_type, s.last_date, s.fetched_on, s.after_close, s.note "
                "from price_status s join instruments i using (instrument_id) where s.status='ok' and s.last_date < "
                "(select max(d) from prices) order by random() limit 12")
    for r in cur.fetchall():
        print("   GERI KALAN ORNEK", r)
    cur.execute("select count(*), max(d) from fx_rates")
    print("FX:", cur.fetchone())
    cur.execute("select max(fetched_on), count(*) filter (where status='ok') from fundamentals_status")
    print("TEMEL VERI:", cur.fetchone())
    cur.execute("select pg_database_size(current_database())/1048576.0")
    print("VERITABANI MB:", round(cur.fetchone()[0], 1))
    conn.close()
    return 0


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    return calistir(url)


if __name__ == "__main__":
    sys.exit(main())

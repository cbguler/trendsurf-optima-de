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
    depo_raporu(cur)
    conn.commit()
    conn.close()
    return 0


def depo_raporu(cur):
    """Depo olcumu: tablo boyutlari, fiyat derinligi, satir basina bayt, gunluk buyume projeksiyonu. Her calismada depo_olcum tablosuna
    bir satir yazilir; gercek buyume zaman icinde bu kayitlardan okunur (tek yazma: kucuk log tablosu)."""
    cur.execute("create table if not exists depo_olcum (olculdu timestamptz primary key default now(), db_bayt bigint not null, "
                "fiyat_satir bigint not null, son_fiyat_gunu date)")
    cur.execute("alter table depo_olcum enable row level security")
    cur.execute("select pg_database_size(current_database()), (select count(*) from prices), (select max(d) from prices)")
    db, n, son = cur.fetchone()
    cur.execute("insert into depo_olcum (db_bayt, fiyat_satir, son_fiyat_gunu) values (%s, %s, %s)", (db, n, son))
    print("DEPO TABLO BOYUTLARI (MB, tablo+indeks, satir tahmini):")
    cur.execute("select c.relname, pg_total_relation_size(c.oid)/1048576.0, c.reltuples::bigint from pg_class c join pg_namespace s on s.oid = c.relnamespace "
                "where s.nspname = 'public' and c.relkind = 'r' order by 2 desc limit 12")
    for r in cur.fetchall():
        print("   ", r[0], round(r[1], 1), r[2])
    cur.execute("select pg_total_relation_size('prices'), pg_relation_size('prices'), pg_indexes_size('prices')")
    tot, heap, idx = cur.fetchone()
    print(f"FIYAT: {n} satir, toplam {tot/1048576:.1f} MB (tablo {heap/1048576:.1f} + indeks {idx/1048576:.1f}), satir basina {tot/max(n,1):.1f} bayt")
    cur.execute("select extract(year from d)::int, count(*), count(distinct instrument_id) from prices group by 1 order by 1")
    yil = cur.fetchall()
    print("FIYAT DERINLIGI (yil, satir, enstruman):", yil)
    cur.execute("select min(d), count(distinct d) from prices")
    print("FIYAT ILK GUN, ISLEM GUNU SAYISI:", cur.fetchone())
    cur.execute("select d, count(*) from prices where d >= (select max(d) from prices) - 60 group by 1 order by 1")
    gun = cur.fetchall()
    ort = sum(r[1] for r in gun) / max(len(gun), 1)
    print(f"SON ~60 TAKVIM GUNU: {len(gun)} islem gunu, gunluk ortalama {ort:.0f} yeni satir")
    gunluk = ort * tot / max(n, 1)
    print(f"PROJEKSIYON: gunluk ~{gunluk/1048576:.2f} MB, yillik (252 islem gunu) ~{gunluk*252/1048576:.0f} MB (yalniz fiyat; satir basina ortalama bayt tarihsel agirlikli)")
    cur.execute("select olculdu, round(db_bayt/1048576.0, 1), fiyat_satir, son_fiyat_gunu from depo_olcum order by 1 desc limit 6")
    print("DEPO OLCUM KAYITLARI (en yeni uste):", cur.fetchall())
    for tab, kol in (("fx_rates", "d"), ("edgar_facts", "as_of"), ("fundamentals", "as_of")):
        cur.execute(f"select pg_total_relation_size('{tab}')/1048576.0, min({kol}), count(*) from {tab}")
        print("  ", tab, [str(v) if not isinstance(v, float) else round(v, 1) for v in cur.fetchone()])


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    return calistir(url)


if __name__ == "__main__":
    sys.exit(main())

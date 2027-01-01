import os, psycopg2
c = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30); c.set_session(readonly=True); k = c.cursor()
k.execute("select pg_database_size(current_database())"); print("veritabani bayt", k.fetchone()[0])
k.execute("select sum(pg_database_size(datname)) from pg_database"); print("tum veritabanlari bayt", k.fetchone()[0])
k.execute("""select c.relname, pg_relation_size(c.oid), pg_indexes_size(c.oid), coalesce(pg_total_relation_size(c.reltoastrelid),0), s.n_live_tup, s.n_dead_tup, s.last_autovacuum::date, s.last_vacuum::date
 from pg_class c join pg_stat_user_tables s on s.relid=c.oid order by pg_total_relation_size(c.oid) desc limit 14""")
for r in k.fetchall(): print("TABLO", r)
k.execute("select indexrelname, pg_relation_size(indexrelid) from pg_stat_user_indexes order by 2 desc limit 8")
for r in k.fetchall(): print("INDEKS", r)
k.execute("select relname, reltuples::bigint, relpages from pg_class where relname in ('prices','prices_pkey')"); print(k.fetchall())
k.execute("select sum(avg_width) from pg_stats where tablename='prices'"); print("prices ort satir verisi bayt", k.fetchone()[0])
k.execute("select count(*) filter (where d<'2022-01-01'), count(*), min(d), max(d) from prices"); print("prices eski/toplam/min/max", k.fetchone())
k.execute("select i.type, max(p.d) from prices p join instruments i on i.id=p.instrument_id where p.d>='2026-12-15' group by 1"); print("tur son gun", k.fetchall())
c.close()

import os, psycopg2
c = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30); c.set_session(readonly=True); k = c.cursor()
k.execute("""select p.d, count(*) filter (where i.instrument_type='CS'), count(*) filter (where i.instrument_type='ETF'), count(*) filter (where i.instrument_type in ('ETC','ETN')), count(*) filter (where i.instrument_type='CRYPTO')
 from prices p join instruments i using (instrument_id) where p.d >= '2026-12-16' and i.listed group by 1 order by 1""")
for r in k.fetchall(): print("GUN", *r)
k.execute("select i.mnemonic, max(p.d), count(*) filter (where p.d>='2026-12-28') from prices p join instruments i using (instrument_id) where i.isin in ('IE00B4L5Y983','LU0290358497') group by 1"); print("KIYAS", k.fetchall())
k.execute("select pg_database_size(current_database())/1048576"); print("MB", k.fetchone()[0])
c.close()

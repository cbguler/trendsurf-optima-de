# -*- coding: utf-8 -*-
"""Salt okunur sure olcumu: hisseler sorgusunun nerede yavasladigini bulur. Hicbir sey yazmaz."""
import os
import time
import de_veri as V

U = os.environ["NEON_DB_URL"]


def olc(ad, sql):
    t0 = time.time()
    d = V._sorgu(U, sql)
    print("%-40s %6.2f sn  %d satir" % (ad, time.time() - t0, len(d)))
    return d


olc("valuation_current (yalniz gorunum)", "select * from valuation_current")
olc("valuation_current + yalniz 1G (lateral)", """select v.instrument_id, p1.close from valuation_current v
left join lateral (select close from prices where instrument_id = v.instrument_id and d < v.price_date order by d desc limit 1) p1 on true""")
olc("HISSE_SQL (tam)", V.HISSE_SQL)
d = V._sorgu(U, "explain (analyze, buffers, timing off) " + V.HISSE_SQL)
for r in d.iloc[:, 0].tolist()[:60]:
    print("  " + r[:170])
d = V._sorgu(U, "select indexdef from pg_indexes where tablename = 'prices'")
for r in d.iloc[:, 0].tolist():
    print("INDEX", r)

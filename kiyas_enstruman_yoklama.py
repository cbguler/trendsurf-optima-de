"""Gecici teshis (salt okunur): kiyas olculeri icin MSCI World ve altin enstrumanlari gercek evrende var mi? Baglanti dizesi asla yazdirilmaz."""
import os
import sys

import psycopg2

URL = os.environ.get("NEON_DB_URL", "")
if not URL:
    print("NEON_DB_URL yok"); sys.exit(1)
ISINLER = ("IE00B4L5Y983", "DE000A0S9GB0")
SQL_ISIN = "select instrument_id, isin, mnemonic, name, instrument_type, currency, listed from instruments where isin = any(%s)"
SQL_ADAY = """
select i.instrument_id, i.isin, i.mnemonic, i.name, i.instrument_type as tip, i.currency as para, i.listed,
       (select count(*) from prices p where p.instrument_id = i.instrument_id) as n_fiyat,
       (select min(d) from prices p where p.instrument_id = i.instrument_id) as ilk,
       (select max(d) from prices p where p.instrument_id = i.instrument_id) as son
from instruments i
where i.instrument_type in ('ETF', 'ETC', 'ETN') and (i.name ilike %s or i.name ilike %s or i.name ilike %s)
order by i.listed desc, n_fiyat desc, i.name limit 40
"""
conn = psycopg2.connect(URL, connect_timeout=20)
conn.set_session(readonly=True, autocommit=True)
cur = conn.cursor()
print("== ISIN ile birebir esleme ==")
cur.execute(SQL_ISIN, (list(ISINLER),))
for r in cur.fetchall():
    print(r)
for etiket, kalipler in (("MSCI World", ("%MSCI World%", "%MSCI WORLD%", "%Core MSCI World%")), ("Altin", ("%Xetra-Gold%", "%Xetra Gold%", "%Gold%"))):
    print(f"== Aday: {etiket} ==")
    cur.execute(SQL_ADAY, kalipler)
    for r in cur.fetchall():
        print(r)
cur.execute("select instrument_type, count(*) filter (where listed) from instruments group by 1 order by 1")
print("== tur sayilari (listed) ==", cur.fetchall())

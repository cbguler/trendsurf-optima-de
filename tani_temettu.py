"""GECICI tani (yalniz okur): bir hissenin para birimi, fiyat, temettu kayitlari ve Yahoo'nun temettu para birimi. Gizli bilgi basmaz."""
import json, os, sys, urllib.request
import psycopg2
SEM = os.environ.get("TANI_KOD", "WDP")
c = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30); cur = c.cursor()
cur.execute("select instrument_id, mnemonic, name, currency, instrument_type, isin from instruments where mnemonic = %s", (SEM,))
rows = cur.fetchall(); print("instruments:", rows)
iid = rows[0][0]
cur.execute("select symbol from price_status where instrument_id=%s", (iid,)); sym = cur.fetchone()[0]; print("yahoo sembol:", sym)
cur.execute("select d, close from prices where instrument_id=%s order by d desc limit 3", (iid,)); print("son fiyatlar:", cur.fetchall())
cur.execute("select d, amount, kind from corporate_actions where instrument_id=%s and kind='dividend' order by d desc limit 8", (iid,)); print("temettuler:", cur.fetchall())
cur.execute("select currency, d, rate from fx_rates where currency='USD' order by d desc limit 2"); print("fx USD:", cur.fetchall())
cur.execute("""select i.currency, count(*) from instruments i where i.listed and i.instrument_type in ('CS','ETF')
               and exists (select 1 from corporate_actions a where a.instrument_id=i.instrument_id and a.kind='dividend' and a.d > current_date-400) group by 1 order by 2 desc""")
print("temettu odeyenlerin para birimi dagilimi (DB):", cur.fetchall())
u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=2y&interval=1d&events=div"
j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
r = j["chart"]["result"][0]; m = r["meta"]
print("yahoo meta: para", m.get("currency"), "fiyat", m.get("regularMarketPrice"), "borsa", m.get("exchangeName"))
dv = (r.get("events") or {}).get("dividends") or {}
import datetime as dt
print("yahoo temettuler:", sorted((dt.datetime.fromtimestamp(v["date"], dt.timezone.utc).date().isoformat(), v["amount"]) for v in dv.values())[-8:])

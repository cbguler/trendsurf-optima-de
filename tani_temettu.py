"""GECICI tani (yalniz okur): EUR disi para birimli temettu odeyenlerde DB para birimi / Yahoo meta para birimi / temettu olcegi. Gizli bilgi basmaz."""
import json, os, urllib.request
import psycopg2
c = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30); cur = c.cursor()
cur.execute("""select i.instrument_id, i.mnemonic, i.currency, ps.symbol,
  (select close from prices p where p.instrument_id=i.instrument_id order by d desc limit 1),
  (select amount from corporate_actions a where a.instrument_id=i.instrument_id and a.kind='dividend' order by d desc limit 1)
  from instruments i join price_status ps on ps.instrument_id=i.instrument_id
  where i.listed and i.instrument_type in ('CS','ETF') and i.currency <> 'EUR'
  and exists (select 1 from corporate_actions a where a.instrument_id=i.instrument_id and a.kind='dividend' and a.d > current_date-400)
  order by i.currency, i.mnemonic""")
for iid, mn, cur_, sym, px, dv in cur.fetchall():
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d&events=div", headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
        r = j["chart"]["result"][0]; m = r["meta"]
        d = sorted(((v["date"], v["amount"]) for v in ((r.get("events") or {}).get("dividends") or {}).values()))
        print(f"TANI {mn:8s} db_para={cur_} yahoo_para={m.get('currency')} yahoo_fiyat={m.get('regularMarketPrice')} db_fiyat={px} db_son_temettu={dv} yahoo_son_temettu={d[-1][1] if d else None}")
    except Exception as e:
        print(f"TANI {mn} {sym} hata {type(e).__name__}")

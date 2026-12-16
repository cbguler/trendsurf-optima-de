"""Salt-okunur tani: Yahoo quoteSummary assetProfile'dan evren hisseleri icin sektor/sanayi gelir mi? (Hicbir sey yazmaz.)"""
import collections, os, time
from concurrent.futures import ThreadPoolExecutor
import psycopg2
import temettu_takvim as T

conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
cur = conn.cursor()
cur.execute("""select i.instrument_id, ps.symbol, i.name, i.isin from instruments i
join price_status ps on ps.instrument_id = i.instrument_id and ps.symbol is not null
join fundamentals_status fs on fs.instrument_id = i.instrument_id and fs.status = 'ok'
where i.listed and i.instrument_type = 'CS' order by i.instrument_id""")
adaylar = cur.fetchall()
cur.execute("select isin from ipo_listings where first_day >= current_date - 730")
ipo_isin = {r[0] for r in cur.fetchall()}
print(f"Temel verisi 'ok' olan hisse: {len(adaylar)}; bunlardan son 24 ay halka arz: {sum(1 for a in adaylar if a[3] in ipo_isin)}")
s, crumb = T.oturum_ac()
print("Yahoo oturumu ve crumb alindi")

def al(a):
    iid, sym, ad, isin = a
    for deneme in range(3):
        try:
            r = s.get(T.OZET.format(sym=sym), params={"modules": "assetProfile", "crumb": crumb}, timeout=20)
        except Exception:
            time.sleep(2); continue
        if r.status_code == 200:
            try:
                p = ((r.json().get("quoteSummary") or {}).get("result") or [{}])[0].get("assetProfile") or {}
                return a, "ok", p.get("sector"), p.get("industry")
            except Exception:
                return a, "json", None, None
        if r.status_code in (429, 500, 502, 503):
            time.sleep(3 * (deneme + 1)); continue
        return a, f"http{r.status_code}", None, None
    return a, "tekrar", None, None

t0 = time.time()
with ThreadPoolExecutor(6) as ex:
    sonuc = list(ex.map(al, adaylar))
print(f"Sure {time.time()-t0:.0f} sn")
dur = collections.Counter(r[1] for r in sonuc)
print("Durum:", dict(dur))
dolu = [r for r in sonuc if r[2]]
print(f"Sektoru dolu: {len(dolu)} / {len(sonuc)}")
print("Sektor dagilimi:", dict(collections.Counter(r[2] for r in dolu).most_common()))
print("\nHalka arz sirketleri:")
for a, d, sek, san in sonuc:
    if a[3] in ipo_isin:
        print(f"  {a[2][:32]:32s} {a[1]:10s} {d} sektor={sek} sanayi={san}")

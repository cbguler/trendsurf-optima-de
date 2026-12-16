"""Salt-okunur tani: son 24 ayin halka arzlari icin Graham / Carpan hesabina yetecek temel veri var mi? (Hicbir sey yazmaz, baglanti dizesini basmaz.)"""
import os
import psycopg2

KALEM = ["BasicEPS", "DilutedEPS", "StockholdersEquity", "OrdinarySharesNumber", "ShareIssued", "NormalizedEBITDA", "TotalDebt", "CashAndCashEquivalents", "NetIncome"]
conn = psycopg2.connect(os.environ["NEON_DB_URL"])
cur = conn.cursor()
cur.execute("""
select l.first_day, l.tur, l.company, l.isin, l.sector, l.sub_price, i.instrument_id, i.mnemonic, i.currency
from ipo_listings l
left join lateral (select instrument_id, mnemonic, currency from instruments i where i.isin = l.isin and i.listed and i.instrument_type = 'CS'
                   order by (i.currency = 'EUR') desc, instrument_id limit 1) i on true
where l.first_day >= current_date - 730 order by l.first_day desc""")
satirlar = cur.fetchall()
print(f"IPO kayit: {len(satirlar)}; evrende eslesen: {sum(1 for s in satirlar if s[6])}")
cur.execute("select code, name from fundamental_items")
kod = {n: c for c, n in cur.fetchall()}
for fd, tur, sirket, isin, sektor, arz, iid, mn, para in satirlar:
    print(f"\n== {fd} {tur} {sirket} | {mn} | sektor={sektor} | arz={arz} | evren_id={iid} para={para}")
    if not iid:
        continue
    cur.execute("select status, latest_q, latest_a, currency, n_values, note from fundamentals_status where instrument_id=%s", (iid,))
    print("   durum:", cur.fetchone())
    for k in KALEM:
        cur.execute("select ptype, as_of, currency, value from fundamentals where instrument_id=%s and item=%s order by as_of desc, ptype", (iid, kod[k]))
        r = cur.fetchall()
        if r:
            print(f"   {k:24s}", "; ".join(f"{p}:{a}:{c}:{v:.4g}" for p, a, c, v in r[:5]))
        else:
            print(f"   {k:24s} YOK")

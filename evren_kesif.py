# -*- coding: utf-8 -*-
"""Xetra evreninde tahvil / para piyasasi / gecelik faiz benzeri araclari kesfet (YALNIZ OKUR, hicbir sey yazmaz)."""
import json
import os
import re

import psycopg2

conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
cur = conn.cursor()
cur.execute("select list_date, total, by_type, skipped_types from universe_sync_log order by id desc limit 1")
print("SON EVREN KAYDI:", cur.fetchone())
cur.execute("select instrument_type, product_group_desc, count(*) from instruments where listed and instrument_type in ('ETF','ETC','ETN') group by 1,2 order by 3 desc limit 40")
print("ETF/ETC/ETN urun grubu dagilimi:")
for r in cur.fetchall():
    print("  ", r)
KALIP = {
    "gecelik/para piyasasi": r"overnight|money market|geldmarkt|€STR|ESTR|EONIA|short.?term (euro|eur)|cash",
    "devlet tahvili": r"govt|government|bund|treasury|sovereign|staatsanl|gilt|btp|oat|schatz|euro gov|eurozone gov",
    "kurumsal tahvil": r"corporate|corp\b|unternehmensanl|high yield|investment grade|credit",
    "tahvil genel": r"\bbond|anleihe|aggregate|fixed income|renten",
    "enflasyona endeksli": r"inflation|linker|tips",
}
cur.execute("select instrument_id, mnemonic, name, instrument_type, product_group_desc from instruments where listed and instrument_type in ('ETF','ETC','ETN')")
satirlar = cur.fetchall()
for ad, k in KALIP.items():
    eslesen = [s for s in satirlar if re.search(k, s[2] or "", re.I)]
    print(f"\n== {ad}: {len(eslesen)} enstruman; ornek 12 ==")
    for s in eslesen[:12]:
        print("  ", s[1], "|", (s[2] or "")[:60], "|", s[3], "|", s[4])
# benzersiz urun gruplarinda tahvil ima edenler
cur.execute("select distinct product_group_desc from instruments where listed and instrument_type='ETF' and product_group_desc ~* 'bond|fixed|renten|anleihe|money|geld'")
print("\nTahvil/para ima eden ETF urun gruplari:", cur.fetchall())

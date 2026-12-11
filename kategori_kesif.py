# -*- coding: utf-8 -*-
"""de_kategori siniflandirmasini gercek evrende dene (YALNIZ OKUR): sayilar ve supheli ornekler."""
import os
import random

import psycopg2

import de_kategori as K

cur = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30).cursor()
cur.execute("select instrument_id, mnemonic, name, instrument_type, product_group_desc, currency from instruments where listed")
satirlar = cur.fetchall()
sayim, disarda, ornek = {}, {}, {}
for iid, mn, ad, tur, grup, para in satirlar:
    k, neden = K.kategori(tur, grup, ad, para)
    if k:
        sayim[k] = sayim.get(k, 0) + 1
        ornek.setdefault(k, []).append((mn, ad, grup))
    else:
        disarda[neden] = disarda.get(neden, 0) + 1
        ornek.setdefault("DISARDA:" + neden, []).append((mn, ad, tur, para))
print("KATEGORI SAYILARI:", sayim)
print("OPTIMIZASYON DISI:", disarda)
random.seed(7)
for k, liste in ornek.items():
    n = 40 if k in ("Nakit",) else 14
    print(f"\n== {k}: {len(liste)} ==")
    for x in (liste if len(liste) <= n else random.sample(liste, n)):
        print("  ", " | ".join(str(a)[:42] for a in x))
cur.execute("select currency, count(*) from instruments where listed group by 1 order by 2 desc")
print("\nPARA BIRIMI DAGILIMI:", cur.fetchall())

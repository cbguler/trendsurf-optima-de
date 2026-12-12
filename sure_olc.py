# -*- coding: utf-8 -*-
"""Salt okunur: valuation_current'taki 'son fiyat' alt sorgusunun eski (distinct on, 6,4 milyon satir tarar) ve yeni (kayit basina indeks aramasi) halini
sure ve sonuc esitligi acisindan karsilastirir. Hicbir sey yazmaz."""
import os
import time
import de_veri as V

U = os.environ["NEON_DB_URL"]
ESKI = "select distinct on (instrument_id) instrument_id, d as price_date, close from prices order by instrument_id, d desc"
YENI = """select i.instrument_id, p.d as price_date, p.close
from instruments i cross join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) p"""


def olc(ad, sql):
    t0 = time.time()
    d = V._sorgu(U, sql)
    print("%-26s %6.2f sn  %d satir" % (ad, time.time() - t0, len(d)))
    return d


for tur in (1, 2):
    e = olc("ESKI (tur %d)" % tur, ESKI)
    y = olc("YENI (tur %d)" % tur, YENI)
m = e.merge(y, on="instrument_id", how="outer", suffixes=("_e", "_y"), indicator=True)
print("yalniz eskide:", int((m["_merge"] == "left_only").sum()), " yalniz yenide:", int((m["_merge"] == "right_only").sum()))
ort = m[m["_merge"] == "both"]
print("ortak:", len(ort), " farkli tarih:", int((ort["price_date_e"] != ort["price_date_y"]).sum()), " farkli kapanis:", int((ort["close_e"] != ort["close_y"]).sum()))

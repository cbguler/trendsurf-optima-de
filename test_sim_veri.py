# -*- coding: utf-8 -*-
"""de_sim_veri.fiyat_parcalari testi: dizi tabanli (az bayt) sorgu, eski satir tabanli sorguyla ayni degerleri vermeli. EKRAN_TEST_DSN yoksa atlanir."""
import datetime as dt
import io
import os

import numpy as np
import pandas as pd

S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


DSN = os.environ.get("EKRAN_TEST_DSN")
if not DSN:
    print("ATLANDI (EKRAN_TEST_DSN yok)")
    raise SystemExit(0)
import psycopg2

import de_sim_veri as SV

conn = psycopg2.connect(DSN)
conn.set_session(readonly=True)
cur = conn.cursor()
cur.execute("select min(d), max(d) from prices")
d0, d1 = cur.fetchone()
bas = d0 + dt.timedelta(days=30)
cur.execute("select distinct instrument_id from prices where d >= %s and d <= %s", (bas, d1))
ids = [int(r[0]) for r in cur.fetchall()]
yeni = pd.concat(SV.fiyat_parcalari(conn, bas, d1, ids, grup=7), ignore_index=True)
cur.execute("select instrument_id, d, close::float8, volume::float8 from prices where d >= %s and d <= %s and instrument_id = any(%s) and close > 0", (bas, d1, ids))
eski = pd.DataFrame(cur.fetchall(), columns=["instrument_id", "d", "close", "volume"])
eski["d"] = pd.to_datetime(eski["d"])
a = eski.sort_values(["instrument_id", "d"]).reset_index(drop=True)
b = yeni.sort_values(["instrument_id", "d"]).reset_index(drop=True)
ok(len(a) == len(b) and len(a) > 1000, f"satir sayisi ayni ({len(a)})")
ok((a["instrument_id"].values == b["instrument_id"].values).all() and (a["d"].values == b["d"].values).all(), "enstruman ve tarihler ayni")
ok(np.array_equal(a["close"].values, b["close"].values), "kapanis degerleri BIREBIR ayni (float32 -> float64)")
ok(np.array_equal(a["volume"].values, b["volume"].values, equal_nan=True), "hacim degerleri birebir ayni (bos hacim NaN)")
# bayt kiyasi: COPY metin boyutu + PostgreSQL ag protokolu baslik tahmini (satir basina 23 bayt DataRow; dizi tabanli icin grup basina)
buf = io.StringIO()
cur.copy_expert("copy (select instrument_id, d, close::float8, volume::float8 from prices where d >= '%s' and d <= '%s' and instrument_id = any(ARRAY%s) and close > 0) to stdout" % (bas, d1, ids), buf)
eski_bayt = len(buf.getvalue().encode()) + 23 * len(a)
buf = io.StringIO()
cur.copy_expert("copy (select instrument_id, array_agg((d - date '%s')::int order by d), array_agg(close order by d), array_agg(volume order by d) from prices where d >= '%s' and d <= '%s' and instrument_id = any(ARRAY%s) and close > 0 group by instrument_id) to stdout" % (bas, bas, d1, ids), buf)
yeni_bayt = len(buf.getvalue().encode()) + 18 * len(ids)
print(f"TAHMIN: satir tabanli ~{eski_bayt/1e6:.2f} MB, dizi tabanli ~{yeni_bayt/1e6:.2f} MB ({eski_bayt/yeni_bayt:.1f} kat az)")
ok(yeni_bayt < 0.6 * eski_bayt, "dizi tabanli sorgu belirgin az bayt tasir")
conn.close()
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

# -*- coding: utf-8 -*-
"""Salt okunur veri bakisi: butce havuzundaki asiri getirili varliklar ve SNG fiyat gecmisi. Hicbir sey yazmaz."""
import os
import psycopg2
import de_opt_veri as V
import de_optimizasyon as O

ham = V.evren_oku(os.environ["NEON_DB_URL"])
d = O.evren_hazirla(ham)
g = O.en_yeni_gun(d)
conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=20)
conn.set_session(readonly=True, autocommit=True)
cur = conn.cursor()
for cat in ["Hisse", "ETF", "Tahvil", "Kripto"]:
    h = O.havuz(d, cat, g)
    ust = h.sort_values("Ret3M", ascending=False).head(8)
    print("\n== %s havuzu: %d | Ret3M en yuksek 8" % (cat, len(h)))
    for _, r in ust.iterrows():
        cur.execute("select max(abs(c/nullif(l,0)-1)), count(*) from (select close c, lag(close) over (order by d) l from prices where instrument_id=%s and d >= current_date - 130) z", (int(r["instrument_id"]),))
        mj, nn = cur.fetchone()
        print("  %-8s %-30s Ret3M %8.1f  Ret1M %8.1f  Vol %6.1f  RSI %5.1f  ciro %10.0f  en buyuk gunluk degisim %s  gun %s" % (
            r["Ticker"], str(r["Ad"])[:30], r["Ret3M"], r["Ret1M"], r["Vol"], r["RSI"], r["ort_ciro"] or 0, "-" if mj is None else "%.0f%%" % (mj * 100), nn))
print("\n== SNG son 130 gun (haftalik ornek) ==")
cur.execute("select instrument_id, name from instruments where mnemonic='SNG' and listed")
for iid, ad in cur.fetchall():
    print(iid, ad)
    cur.execute("select d, close, volume from prices where instrument_id=%s and d >= current_date - 130 order by d", (iid,))
    for i, (dd, c, vol) in enumerate(cur.fetchall()):
        if i % 5 == 0:
            print("  ", dd, c, vol)

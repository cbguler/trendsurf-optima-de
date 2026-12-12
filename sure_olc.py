# -*- coding: utf-8 -*-
"""Salt okunur sure olcumu: Ana Sayfa'nin sorgularini Neon'a karsi tek tek zamanlar. Hicbir sey yazmaz."""
import os
import time
import de_veri as V
import de_opt_veri as OV
import de_optimizasyon as O

U = os.environ["NEON_DB_URL"]


def olc(ad, f):
    t0 = time.time()
    r = f()
    print("%-34s %6.2f sn  %s" % (ad, time.time() - t0, ("%d satir" % len(r)) if hasattr(r, "__len__") else ""))
    return r


olc("baglanti (select 1)", lambda: V._sorgu(U, "select 1"))
olc("baglanti (select 1) ikinci", lambda: V._sorgu(U, "select 1"))
olc("ozet", lambda: V.ozet(U) and [1])
olc("skorlar", lambda: V.skorlar(U))
olc("hisseler", lambda: V.hisseler(U))
olc("fonlar", lambda: V.fonlar(U))
ham = olc("evren_oku (butce evreni)", lambda: OV.evren_oku(U))
d = olc("evren_hazirla (kategori)", lambda: O.evren_hazirla(ham))
g = O.en_yeni_gun(d)
olc("optimize Orta 20000 EUR 10", lambda: O.optimize(d, 20000.0, O.RISK_AGIRLIK["Orta"], 10, g)["secilenler"])

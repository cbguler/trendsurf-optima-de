import os, time
import de_veri as V
import de_opt_veri as OV
U = os.environ["NEON_DB_URL"]
for ad, f in (("hisseler", lambda: V.hisseler(U)), ("evren_oku", lambda: OV.evren_oku(U)), ("hisseler 2", lambda: V.hisseler(U))):
    t0 = time.time(); r = f(); print("%-12s %5.2f sn %d satir" % (ad, time.time() - t0, len(r)))

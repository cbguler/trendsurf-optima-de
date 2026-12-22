"""Gecici: SEC ve BaFin hatlarini canli kaynakla dener; veritabanina BAGLANMAZ."""
import datetime as dt
import os

import bafin_izleme as BI
import bafin_motoru as B
import edgar_yukle as E
import sirket_bildirim as S

ua = os.environ["SEC_USER_AGENT"]
bugun = dt.date.today()
for ad, cik in (("Apple", 320193), ("Microsoft", 789019), ("Boeing", 12927), ("Intel", 50863), ("SAP", 1000184)):
    kod, j = E.sec_getir(ua, S.ADRES.format(cik=cik))
    r = S.ayikla(j, cik, bugun - dt.timedelta(days=60)) if kod == 200 else []
    print("SEC", ad, kod, len(r))
    for x in r[:4]:
        print("    ", x[1], x[2], x[3], x[4], x[5])
kayit, hata = BI.topla()
print("BAFIN", len(kayit), hata)
for k in kayit:
    s, t = B.siniflandir(k["baslik"], k["ozet"])
    if t != "tuketici_uyarisi" and (s != "BILGI" or B.firma_adi(k["baslik"])):
        print("    ", s, B.tur_anahtari(t), "|", k["yayin"].date() if k["yayin"] else None, "|", B.firma_adi(k["baslik"]), "|", k["baslik"][:110])

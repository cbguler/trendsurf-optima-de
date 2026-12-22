"""skor_hesapla.seriler(): dizili (az trafikli) okuma, satir satir okumayla AYNI veriyi ve ayni skoru verir. Yerel Postgres ister (EKRAN_TEST_DSN, prices tablosu dolu). Yalniz okur."""
import os

import psycopg2

import de_veri as V
import skor_hesapla as H

DSN = os.environ["EKRAN_TEST_DSN"]
SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def eski(cur, idler):
    cur.execute("""select instrument_id, d, close, volume from (select p.*, row_number() over (partition by instrument_id order by d desc) rn from prices p
                   where instrument_id = any(%s)) z where rn <= %s order by instrument_id, d""", (idler, H.PENCERE))
    cikti = {}
    for i, d, c, v in cur.fetchall():
        x = cikti.setdefault(i, ([], [], []))
        x[0].append(d); x[1].append(c); x[2].append(v)
    return [(i, *x) for i, x in sorted(cikti.items())]


conn = psycopg2.connect(DSN)
cur = conn.cursor()
cur.execute("select instrument_id from instruments where listed order by 1")
idler = [r[0] for r in cur.fetchall()]
a, b = eski(cur, idler), list(H.seriler(cur, idler))
ok(len(a) > 20 and a == b, f"tarih, kapanis ve hacim birebir ayni ({len(a)} enstruman, {sum(len(x[1]) for x in a)} satir)")
ok(any(v is None for x in a for v in x[3]) or all(v is not None for x in b for v in x[3]), "bos hacim korunur")
yeni = H.hesapla_hepsi(cur)
H_seriler, H.seriler = H.seriler, lambda c, i: iter(eski(c, i))
once = H.hesapla_hepsi(cur)
H.seriler = H_seriler
ok(repr(yeni) == repr(once), "butun skorlar ve gostergeler ayni")
s1, s2 = V.veri_surumu(DSN), V.veri_surumu(DSN)
ok(s1 is not None and s1 == s2 and V.veri_surumu("postgresql://yok:yok@127.0.0.1:1/yok") is None, f"veri surumu kararli, ulasilamazsa None {s1}")
src = open("app.py", encoding="utf-8").read()
ok(src.index("\nveri_surumu_denetle()") < src.index("\nOLAYLAR, KALIPLAR") and "ttl=BUYUK_TTL" in src, "uygulama surumu sayfadan once denetler")
conn.rollback()
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

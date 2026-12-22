"""aylik_temizlik gercek Postgres'te: yalniz eski satirlar silinir, silinen gun sayisi korunur, Optima skorlari ve simulasyon girdisi ayni kalir.
Yerel Postgres ister (EKRAN_TEST_DSN); ayri bir kopya veritabani acar, sonunda siler. Neon'da CALISTIRILMAZ."""
import datetime as dt
import os

import psycopg2

import aylik_temizlik as A
import saklama as SK
import skor_hesapla as H

DSN = os.environ["EKRAN_TEST_DSN"]
assert "localhost" in DSN or "127.0.0.1" in DSN, "yalniz yerel veritabani"
KOPYA = DSN.rsplit("/", 1)[0] + "/saklama_test"
BUGUN = dt.date(2026, 12, 22)
SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def yonet(*sql):
    c = psycopg2.connect(DSN.rsplit("/", 1)[0] + "/postgres")
    c.autocommit = True
    for s in sql:
        c.cursor().execute(s)
    c.close()


yonet("drop database if exists saklama_test", f"create database saklama_test template {DSN.rsplit('/', 1)[1]}")
c = psycopg2.connect(KOPYA)
k = c.cursor()
for y in (3, 6, 8):
    k.execute(f"insert into prices (instrument_id, d, close, volume) select instrument_id, (d - interval '{y} years')::date, close, volume from prices where d >= '2023-12-20' on conflict do nothing")
k.execute("select min(instrument_id) from prices")
seyrek = k.fetchone()[0]
k.execute("delete from prices where instrument_id = %s and extract(isodow from d) not in (2, 4)", (seyrek,))      # haftada iki gun islem goren ince varlik: silme sonrasi 780 gunun altina iner
k.execute("create table if not exists prices_intraday (instrument_id integer, yil smallint)")
k.execute("insert into prices_intraday (instrument_id, yil) select 1, y from generate_series(2016, 2026) y")
c.commit()


def skorlar():
    r = H.hesapla_hepsi(c.cursor())
    c.rollback()
    return repr(r[0] if isinstance(r, tuple) else r)


def tek(sql, *p):
    k.execute(sql, p)
    x = k.fetchone()
    c.rollback()
    return x


kesim = SK.kesim_tarihi(BUGUN)
OZ = "select md5(string_agg(p::text, '|' order by instrument_id, d)), count(*) from prices p where d >= %s"
k.execute("select instrument_id, count(*) from prices group by 1"); once_say = dict(k.fetchall())
eski, once, s0 = tek("select count(*) from prices where d < %s", kesim)[0], tek(OZ, kesim), skorlar()
ok(kesim == dt.date(2021, 12, 1) and eski > 20000 and once_say[seyrek] >= 780, f"hazirlik: kesim {kesim}, eski satir {eski}, seyrek varlik {once_say[seyrek]} gun")
ok(A.calistir(KOPYA, False, True, BUGUN) == 0 and tek("select count(*) from prices where d < %s", kesim)[0] == eski, "rapor modu hicbir sey silmez")
ok(A.calistir(KOPYA, True, True, BUGUN) == 0 and tek("select count(*) from prices where d < %s", kesim)[0] == 0, "eski satirlar silindi")
ok(tek(OZ, kesim) == once, "5 yillik pencere birebir ayni kaldi")
ok(tek("select sum(adet) from prices_silinen")[0] == eski, "silinen satir sayisi enstruman bazinda saklandi")
ok(tek("select count(*) from prices where instrument_id = %s", seyrek)[0] < 780 and skorlar() == s0, "butun skorlar ayni (ince varligin yas kademesi dahil)")
ok(tek("select min(yil) from prices_intraday")[0] == 2021, "gun ici tablo kesim yilindan basliyor")
ok(A.calistir(KOPYA, True, False, BUGUN) == 0 and tek("select sum(adet) from prices_silinen")[0] == eski, "ikinci calisma etkisiz")
A.calistir(KOPYA, True, False, dt.date(2027, 2, 3))
k.execute("select instrument_id, count(*) from prices group by 1"); kalan = dict(k.fetchall())
s = SK.silinen_adet(k)
ok({i: n + s.get(i, 0) for i, n in kalan.items()} == once_say, "sonraki aylarda sayac birikir: kalan + silinen = toplam")
ok(tek("select relrowsecurity from pg_class where relname = 'prices_silinen'")[0], "RLS acik")
c.close()
yonet("drop database saklama_test")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

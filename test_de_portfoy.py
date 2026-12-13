"""Portfoyum (pozisyonlar) veri katmani testi. Yerel Postgres gerekir (EKRAN_TEST_DSN, ekran_test_verisi yuklu); yoksa ATLANIR. Yalniz app_ tablolariyla calisir."""
import datetime as dt
import os

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)
import de_auth as A
import de_portfoy as P
import pandas as pd

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# sayi_oku
for metin, dil, beklenen in (("1.234,5", "tr", 1234.5), ("2,5", "de", 2.5), ("2.5", "tr", 2.5), ("3.325", "tr", 3325.0), ("3.325", "de", 3325.0), ("3.325", "en", 3.325), ("0.001", "tr", 0.001), ("1.5000", "tr", 1.5), ("12.345", "tr", 12345.0), ("1234.567", "tr", 1234.567), ("1.234.567", "tr", 1234567.0), ("1,234.5", "en", 1234.5),
                             ("0,00000001", "tr", 1e-8), ("abc", "tr", None), ("-3", "tr", None), ("1e5", "tr", None), ("", "tr", None), (None, "tr", None), ("1,2,3", "tr", None)):
    s = P.sayi_oku(metin, dil)
    ok((s is None and beklenen is None) or (s is not None and beklenen is not None and abs(s - beklenen) < 1e-12), f"sayi_oku({metin!r}, {dil}) = {s}")

# dogrula
bugun = dt.date.today()
ok(P.dogrula(1, 1, bugun) is None and P.dogrula(0.5, 0, bugun) is None, "dogrula: gecerli (maliyet 0 serbest)")
ok(P.dogrula(0, 1, bugun) == "adet" and P.dogrula(None, 1, bugun) == "adet" and P.dogrula(-1, 1, bugun) == "adet", "dogrula: adet sifir/bos/negatif")
ok(P.dogrula(1, -1, bugun) == "maliyet" and P.dogrula(1, None, bugun) == "maliyet", "dogrula: maliyet negatif/bos")
ok(P.dogrula(1, 1, bugun + dt.timedelta(days=1)) == "tarih" and P.dogrula(1, 1, dt.date(1980, 1, 1)) == "tarih", "dogrula: gelecek/cok eski tarih")

A._calistir(DSN, "drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
A.sema_kur(DSN)
A.sema_kur(DSN)
ok(True, "sema (portfoy tablosu dahil) iki kez kurulur")
u1 = A.kayit(DSN, "a@ornek.de", "Gizli1234", "Kisi A")["id"]
u2 = A.kayit(DSN, "b@ornek.de", "Gizli1234", "Kisi B")["id"]

var = P.varliklar(DSN)
ok(not var.empty and var["instrument_id"].is_unique and var["price_eur"].notna().all() and (var["price_eur"] > 0).all(), f"varliklar: {len(var)} fiyatli enstruman, tekil, EUR fiyat > 0")
fx = var[var["tur"] == "FX"]
ok(len(fx) == 11, f"varliklar: 11 doviz ({len(fx)})")
import psycopg2
conn = psycopg2.connect(DSN); cur = conn.cursor()
cur.execute("select p.close from prices p join instruments i on i.instrument_id = p.instrument_id where i.mnemonic = 'USDEUR' order by p.d desc limit 1")
kur = float(cur.fetchone()[0])
ok(abs(float(fx[fx["mnemonic"] == "USDEUR"]["price_eur"].iloc[0]) - kur) < 1e-6, "doviz EUR fiyati = kayitli fiyat (1 birim XXX kac EUR)")
kr = var[var["tur"] == "CRYPTO"]
if not kr.empty:
    cur.execute("select close from prices where instrument_id = %s order by d desc limit 1", (int(kr["instrument_id"].iloc[0]),))
    ok(abs(float(kr["price_eur"].iloc[0]) / float(cur.fetchone()[0]) - 1.0) < 1e-5, "kripto fiyati EUR olarak aynen")
cur.execute("select count(*) from instruments i where i.listed and i.currency <> 'EUR' and i.instrument_type not in ('FX','CRYPTO')")
n_eur_disi = cur.fetchone()[0]
cur.close(); conn.close()

iid = int(var[var["tur"] == "CS"]["instrument_id"].iloc[0]); iid2 = int(fx["instrument_id"].iloc[0])
s1 = P.ekle(DSN, u1, iid, 10, 50.0, bugun - dt.timedelta(days=30), "  ilk alim  ")
s2 = P.ekle(DSN, u1, iid, 2.5, 60.0, bugun - dt.timedelta(days=5))
s3 = P.ekle(DSN, u1, iid2, 3325, 0.6038, bugun)
sb = P.ekle(DSN, u2, iid, 1, 1.0, bugun)
ok(len({s1, s2, s3, sb}) == 4, "ekle: her alim ayri satir")
l1 = P.listele(DSN, u1)
ok(list(l1["id"]) == [s1, s2, s3] and l1["note"].iloc[0] == "ilk alim" and pd.isna(l1["note"].iloc[1]), "listele: yalniz kendi satirlari, tarihe gore sirali, not kirpilir")
ok(len(P.listele(DSN, u2)) == 1, "baska kullanicinin satirlari ayri")
for kotu, h in (((0, 1, bugun), "adet"), ((1, -1, bugun), "maliyet"), ((1, 1, bugun + dt.timedelta(days=2)), "tarih")):
    try:
        P.ekle(DSN, u1, iid, *kotu); ok(False, f"ekle gecersiz {h} reddedilmeli")
    except ValueError as e:
        ok(str(e) == h, f"ekle: gecersiz {h} reddedilir")
ok(len(P.listele(DSN, u1)) == 3, "gecersiz eklemeler satir birakmadi")
# veritabani kisitlari (uygulama kontrolu atlansa da)
try:
    A._calistir(DSN, "insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date) values (%s, %s, 0, 1, %s)", (u1, iid, bugun)); ok(False, "DB kisiti: adet 0")
except Exception:
    ok(True, "DB kisiti: adet > 0 zorunlu")
# guncelle / sil sahiplik
ok(P.guncelle(DSN, u1, s1, 12, 55.5, bugun - dt.timedelta(days=31), "yeni") is True, "guncelle: kendi satiri")
l = P.listele(DSN, u1).set_index("id")
ok(l.loc[s1, "quantity"] == 12 and abs(l.loc[s1, "unit_cost_eur"] - 55.5) < 1e-9 and l.loc[s1, "note"] == "yeni", "guncelle: degerler yazildi")
ok(P.guncelle(DSN, u2, s1, 99, 1.0, bugun) is False and P.listele(DSN, u1).set_index("id").loc[s1, "quantity"] == 12, "guncelle: baska kullanicinin satiri degismez")
ok(P.sil(DSN, u2, s1) is False and len(P.listele(DSN, u1)) == 3, "sil: baska kullanicinin satiri silinmez")
ok(P.sil(DSN, u1, s2) is True and P.sil(DSN, u1, s2) is False and len(P.listele(DSN, u1)) == 2, "sil: kendi satiri bir kez silinir")
# degerleme
d = P.degerle(P.listele(DSN, u1), var).set_index("id")
fiyat = float(var[var["instrument_id"] == iid]["price_eur"].iloc[0])
ok(abs(d.loc[s1, "maliyet"] - 12 * 55.5) < 1e-6 and abs(d.loc[s1, "deger"] - 12 * fiyat) < 1e-6 and abs(d.loc[s1, "kz"] - (12 * fiyat - 12 * 55.5)) < 1e-6
   and abs(d.loc[s1, "kz_pct"] - ((fiyat / 55.5 - 1) * 100)) < 1e-6, "degerle: maliyet, deger, K/Z, K/Z %")
ok(abs(d.loc[s3, "deger"] - 3325 * float(fx["price_eur"].iloc[0])) < 1e-6, "degerle: doviz pozisyonu tam birim x avro fiyati")
# listeden cikmis enstruman: fiyat yok -> NaN, hata yok
P.ekle(DSN, u1, 999999999, 1, 1.0, bugun)
d = P.degerle(P.listele(DSN, u1), var)
ok(d["price_eur"].isna().sum() == 1 and d[d["price_eur"].isna()]["kz"].isna().all(), "degerle: bulunamayan enstrumanda fiyat/K-Z bos, hata yok")
ok(P.degerle(P.listele(DSN, 987654), var).empty, "degerle: bos portfoy")
# kullanici silinince satirlari da silinir
A.kullanici_sil(DSN, u1)
ok(P.listele(DSN, u1).empty and len(P.listele(DSN, u2)) == 1, "kullanici silinince portfoyu da silinir (cascade), digerleri kalir")
A._calistir(DSN, "drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

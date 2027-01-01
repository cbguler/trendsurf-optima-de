"""kripto_yukle saf fonksiyon testleri (ag/veritabani yok)."""
import datetime as dt
import math

import kripto_yukle as K

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def ms(g):
    return int(dt.datetime(g.year, g.month, g.day, tzinfo=dt.timezone.utc).timestamp() * 1000)


# evren filtresi
ok(K.evrene_girer("BTC", "EUR", "trading"), "BTC-EUR girer")
ok(not K.evrene_girer("USDC", "EUR", "trading"), "stabil (USDC) girmez")
ok(not K.evrene_girer("EURC", "EUR", "trading"), "stabil (EURC) girmez")
ok(not any(K.evrene_girer(x, "EUR", "trading") for x in ("EUROP", "EURCV", "USDCV")), "listede olmayan avro/dolar tokenlari da girmez")
ok(not K.evrene_girer("PAXG", "EUR", "trading"), "altin tokeni girmez")
ok(not K.evrene_girer("BTC", "USDT", "trading") and not K.evrene_girer("BTC", "EUR", "halted"), "EUR disi / islemde olmayan girmez")
ok(K.isin_of("BTC-EUR") == "BITVAVO:BTC-EUR", "isin on eki")

# kapanmis gunler
bugun = dt.date(2026, 12, 11)
mum = [[ms(bugun), "10", "11", "9", "10.5", "5"],                       # bugun: yarim mum, atilir
       [ms(bugun - dt.timedelta(days=1)), "10", "12", "9", "11", "2"],
       [ms(bugun - dt.timedelta(days=2)), "9", "10", "8", "0", "1"],    # kapanis 0: atilir
       [ms(bugun - dt.timedelta(days=3)), "9", "10", "8", "9.5", "1.5"],
       [ms(bugun - dt.timedelta(days=3)), "9", "10", "8", "9.5", "1.5"]]  # tekrar: tek satir
k = K.kapali_gunler(mum, bugun)
ok([g for g, _, _ in k] == [bugun - dt.timedelta(days=3), bugun - dt.timedelta(days=1)], "bugunku mum, kapanis 0 ve tekrar elenir; artan sirali")
ok(k[1][1] == 11.0 and k[1][2] == 22, "EUR cirosu = hacim x kapanis (yuvarlanmis)")

# sicramalar
def seri(kapanislar):
    return [(dt.date(2026, 1, 1) + dt.timedelta(days=i), c, 0) for i, c in enumerate(kapanislar)]

ok(K.sicramalar(seri([1, 1.1, 1.2, 1.0])) == [], "normal hareket sicrama sayilmaz")
s = K.sicramalar(seri([1, 1, 5, 1.1, 1.1]))
ok(len(s) == 1 and s[0][2] is True, "+%400 sonra geri donus: ani sicrama")
s = K.sicramalar(seri([1, 1, 5, 5.2, 5.3]))
ok(len(s) == 1 and s[0][2] is False, "+%400 kalici: ani degil")
s = K.sicramalar(seri([10, 10, 1, 1, 1]))
ok(len(s) == 1 and s[0][2] is False and s[0][1] < -0.75, "-%90 kalici dusus: kalici")
s = K.sicramalar(seri([10, 10, 1, 9.5, 9.5]))
ok(len(s) == 1 and s[0][2] is True, "-%90 sonra geri donus: ani")

# kimlik atama
a = K.yeni_idler({}, ["BITVAVO:B-EUR", "BITVAVO:A-EUR"], 0)
ok(a == {"BITVAVO:A-EUR": K.ID_TABAN, "BITVAVO:B-EUR": K.ID_TABAN + 1}, "ilk kimlikler ID_TABAN'dan, isin sirasiyla")
a = K.yeni_idler({"BITVAVO:A-EUR": K.ID_TABAN}, ["BITVAVO:A-EUR", "BITVAVO:C-EUR"], K.ID_TABAN)
ok(a == {"BITVAVO:C-EUR": K.ID_TABAN + 1}, "mevcut isin yeniden atanmaz, yenisi en buyukten devam eder")
ok(K.ID_TABAN + 5000 < 2_147_483_647, "kimlikler integer sinirinda")

print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

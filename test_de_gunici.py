# -*- coding: utf-8 -*-
"""de_gunici (gun ici fiyat deposu), Yahoo/Bitvavo ayristirma ve (EKRAN_TEST_DSN varsa) veritabani gidis-donus testleri."""
import datetime as dt
import os

import de_gunici as GI
import fiyat_yukle as F
import kripto_yukle as KR

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# --- kodla / coz
k = GI.kodla(100.0, 99.0, 103.0, 97.5)
ok(k == (-100, 300, 250), f"kodla: baz puan ({k})")
a, y, d = GI.coz(100.0, *k)
ok(abs(a - 99.0) < 1e-9 and abs(y - 103.0) < 1e-9 and abs(d - 97.5) < 1e-9, "coz: kodla'nin tersi")
ok(GI.kodla(0, 1, 2, 1) is None and GI.kodla(None, 1, 2, 1) is None and GI.kodla(float("nan"), 1, 2, 1) is None, "kapanis gecersiz: None")
ok(GI.kodla(10, None, None, None) is None and GI.kodla(10, 10, None, None) is None, "en az iki ucret yoksa: None")
k2 = GI.kodla(100.0, 100.0, 98.0, 99.0)       # tutarsiz: yuksek < kapanis, dusuk > ...
ok(k2[1] >= 0 and k2[2] >= 0 and k2[1] >= k2[0], f"tutarsiz yuksek/dusuk kapanis ve acilisi kapsayacak sekilde duzeltilir ({k2})")
k3 = GI.kodla(100.0, 100.0, 105.0, None)
ok(k3 == (0, 500, 0), f"eksik dusuk: kapanis/acilisin altina inmis sayilmaz ({k3})")
k4 = GI.kodla(1.0, 1.0, 100.0, 0.5)
ok(k4[1] == 32767, "asiri yuksek oran smallint sinirina kirpilir")
ok(GI.yilin_gunu(dt.date(2024, 12, 30)) == 365 and GI.tarih_ve_yil(2024, 365) == dt.date(2024, 12, 30), "yilin gunu gidis-donus (artik yil)")

# --- birlestir / gruplandir
m = ([1, 2, 3], [1, 2, 3], [4, 5, 6], [7, 8, 9])
g, o, h, l = GI.birlestir(m, {2: (20, 50, 80), 5: (9, 9, 9)})
ok(g == [1, 2, 3, 5] and o == [1, 20, 3, 9] and h == [4, 50, 6, 9] and l == [7, 80, 9, 9], "birlestir: ayni gun yenisiyle degisir, siralidir")
ok(GI.birlestir(None, {3: (1, 2, 3), 1: (4, 5, 6)})[0] == [1, 3], "birlestir: mevcut yoksa yeni")
gr = GI.gruplandir([(dt.date(2023, 12, 29), 1, 2, 3), (dt.date(2024, 1, 2), 4, 5, 6)])
ok(set(gr) == {2023, 2024} and gr[2024] == {2: (4, 5, 6)}, "gruplandir: yila gore")

# --- Yahoo ayristirma
def ts(y, mo, d_, h=8):
    return int(dt.datetime(y, mo, d_, h, tzinfo=dt.timezone.utc).timestamp())


yan = {"chart": {"result": [{"meta": {"currency": "EUR", "fullExchangeName": "XETRA", "exchangeName": "GER", "gmtoffset": 3600},
                             "timestamp": [ts(2026, 12, 3), ts(2026, 12, 4), ts(2026, 12, 7)], "events": {},
                             "indicators": {"quote": [{"close": [100.0, None, 102.0], "open": [99.0, 100.0, 101.0], "high": [101.0, 101.0, 103.0],
                                                       "low": [98.0, 99.0, 100.0], "volume": [10, 0, 20]}]}}], "error": None}}
s = F.yahoo_ayristir(yan, "EUR", dt.date(2026, 12, 7), True)
ok(s["durum"] == "ok" and len(s["bars"]) == 2 and len(s["gunici"]) == 2, "yahoo: kapanisi olan gunler icin gun ici kayit")
ok(s["gunici"][0] == (dt.date(2026, 12, 3), -100, 100, 200), f"yahoo: gun ici kodlama ({s['gunici'][0]})")
yan2 = {"chart": {"result": [{"meta": yan["chart"]["result"][0]["meta"], "timestamp": [ts(2026, 12, 3)], "events": {},
                              "indicators": {"quote": [{"close": [100.0], "volume": [10]}]}}], "error": None}}
s2 = F.yahoo_ayristir(yan2, "EUR", dt.date(2026, 12, 7), True)
ok(s2["durum"] == "ok" and s2["gunici"] == [] and len(s2["bars"]) == 1, "yahoo: acilis/yuksek/dusuk yoksa fiyat yine yazilir, gun ici bos")

# --- Bitvavo
bugun = dt.date(2026, 12, 7)
ms = lambda d_: int(dt.datetime(d_.year, d_.month, d_.day, tzinfo=dt.timezone.utc).timestamp() * 1000)
mum = [[ms(dt.date(2026, 12, 6)), "10", "11", "9", "10.5", "100"], [ms(dt.date(2026, 12, 7)), "10", "12", "8", "9", "50"]]
gg = KR.gunici_gunler(mum, bugun)
ok(len(gg) == 1 and gg[0][0] == dt.date(2026, 12, 6) and gg[0][1:] == GI.kodla(10.5, 10.0, 11.0, 9.0), "bitvavo: yalniz kapanmis gunler, ayni kodlama")

# --- veritabani gidis-donus
dsn = os.environ.get("EKRAN_TEST_DSN")
if dsn:
    import psycopg2
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    cur.execute("drop table if exists prices_intraday")
    cur.execute(GI.SEMA_SQL)
    conn.commit()
    ok(GI.oku(cur, [1], dt.date(2024, 1, 1), dt.date(2024, 12, 31)) == [], "bos tablo: bos liste")
    gunler = [dt.date(2023, 12, 28) + dt.timedelta(days=i) for i in range(10)]
    kay = {1: [(d_, i, 10 + i, 20 + i) for i, d_ in enumerate(gunler)], 2: [(gunler[0], -5, 7, 3)]}
    ok(GI.toplu_yaz(cur, kay) == 3, "toplu_yaz: enstruman x yil satiri (1: 2023+2024, 2: 2023)")
    conn.commit()
    oku = GI.oku(cur, [1, 2], dt.date(2023, 12, 1), dt.date(2024, 12, 31))
    ok(len(oku) == 11 and (1, gunler[3], 3, 13, 23) in oku and (2, gunler[0], -5, 7, 3) in oku, "oku: yazilanlar geri gelir (yil sinirini asar)")
    ok(len(GI.oku(cur, [1], dt.date(2024, 1, 1), dt.date(2024, 1, 2))) == 2, "oku: tarih araligi suzulur")
    # ust uste yazma: mevcut gun degisir, yeni gun eklenir, eskiler korunur
    GI.toplu_yaz(cur, {1: [(gunler[3], 99, 99, 99), (dt.date(2024, 1, 20), 1, 2, 3)]})
    conn.commit()
    oku2 = {(r[0], r[1]): r[2:] for r in GI.oku(cur, [1], dt.date(2023, 12, 1), dt.date(2024, 12, 31))}
    ok(oku2[(1, gunler[3])] == (99, 99, 99) and oku2[(1, dt.date(2024, 1, 20))] == (1, 2, 3) and oku2[(1, gunler[0])] == (0, 10, 20) and len(oku2) == 11, "ust uste yazma: birlestirilir")
    # boyut: 200 enstruman x 252 gun
    import random
    rng = random.Random(3)
    buyuk = {1000 + i: [(dt.date(2025, 1, 1) + dt.timedelta(days=j), rng.randint(-300, 300), rng.randint(0, 400), rng.randint(0, 400)) for j in range(252)] for i in range(200)}
    GI.toplu_yaz(cur, buyuk)
    conn.commit()
    cur.execute("select pg_total_relation_size('prices_intraday'), sum(cardinality(gun)) from prices_intraday where instrument_id >= 1000")
    bayt, gun_say = cur.fetchone()
    k_ = GI.kapsam(cur)
    print(f"  OLCUM: {k_[4]} gun, tablo+indeks {k_[5] * 1048576:.0f} bayt -> {k_[5] * 1048576 / k_[4]:.1f} bayt/gun (tahmin 8)")
    ok(k_[5] * 1048576 / k_[4] < 40, "gun basina yer 40 bayttan az")
    cur.execute("drop table prices_intraday")
    conn.commit()
    conn.close()
else:
    print("(EKRAN_TEST_DSN yok: veritabani testleri atlandi)")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
assert all(SONUC)

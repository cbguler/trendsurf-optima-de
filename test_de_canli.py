"""de_canli testleri (ag cagrisi yok; sahte getirici ile)."""
import datetime as dt
import os
import sys
import time

import pandas as pd

import de_canli as C

sayi = [0, 0]


def ok(kosul, ad):
    sayi[1] += 1
    if kosul:
        sayi[0] += 1
        print("TAMAM", ad)
    else:
        print("HATA ", ad)


os.environ.pop("EKRAN_DEMO", None)
# --- ayristirma
j = {"chart": {"result": [{"meta": {"regularMarketPrice": 12.5, "currency": "EUR", "regularMarketTime": 1765800000, "gmtoffset": 3600}}]}}
v = C.yahoo_ayristir(j)
ok(v and v["fiyat"] == 12.5 and v["para"] == "EUR" and v["zaman"] == 1765800000 and v["gmtoffset"] == 3600, "yahoo: meta fiyat, para, zaman")
ok(C.yahoo_ayristir({"chart": {"result": None}}) is None and C.yahoo_ayristir(None) is None and C.yahoo_ayristir({}) is None, "yahoo: bos yanit None")
ok(C.yahoo_ayristir({"chart": {"result": [{"meta": {"regularMarketPrice": 0}}]}}) is None and C.yahoo_ayristir({"chart": {"result": [{"meta": {"regularMarketPrice": "x"}}]}}) is None, "yahoo: 0 / bozuk fiyat None")
b = C.bitvavo_ayristir([{"market": "BTC-EUR", "open": "100", "last": "110", "timestamp": 1765800000000, "volumeQuote": "5000"},
                        {"market": "BTC-USDT", "open": "1", "last": "1"}, {"market": "X-EUR", "last": "0", "open": "1"}, {"bozuk": 1}, {"market": "ETH-EUR", "last": "5", "open": ""}])
ok(set(b) == {"BTC-EUR", "ETH-EUR"} and abs(b["BTC-EUR"]["d1_kendi"] - 10.0) < 1e-9 and b["BTC-EUR"]["ciro"] == 5000 and b["BTC-EUR"]["zaman"] == 1765800000, "bitvavo: yalniz EUR pazarlari, 24s degisim, ciro")
ok(b["ETH-EUR"]["d1_kendi"] is None and C.bitvavo_ayristir(None) == {}, "bitvavo: open yoksa degisim None; liste degilse bos")

# --- satir_uygula
gun_bugun = dt.datetime.fromtimestamp(1765800000 + 3600, dt.timezone.utc).date()
ver = {"fiyat": 110.0, "para": "EUR", "zaman": 1765800000, "gmtoffset": 3600}
# kapanis dunku tarihli: taban = kapanis
s = C.satir_uygula(100.0, 100.0, 1.0, gun_bugun - dt.timedelta(days=1), "EUR", ver)
ok(s and abs(s[0] - 110) < 1e-9 and abs(s[2] - 10.0) < 1e-9 and s[3] == gun_bugun, "kapanis dunku: fiyat canli, 1G = canli/kapanis")
# kapanis bugunku: taban = onceki kapanis = 100/(1+d1)
s = C.satir_uygula(100.0, 100.0, 2.0, gun_bugun, "EUR", ver)
ok(s and abs(s[2] - (110 / (100 / 1.02) - 1) * 100) < 1e-9, "kapanis bugunku: 1G onceki kapanisa gore")
ok(C.satir_uygula(100.0, 100.0, None, gun_bugun, "EUR", ver)[2] is None, "kapanis bugunku, d1 yok: 1G bilinmiyor (None)")
ok(C.satir_uygula(100.0, 100.0, 1.0, gun_bugun, "USD", ver) is None, "para birimi uyumsuz: canli kullanilmaz")
ok(C.satir_uygula(100.0, 100.0, 1.0, gun_bugun, "USD", ver, kontrol_para=False) is not None, "kontrol_para=False: para kontrolu yok")
ok(C.satir_uygula(100.0, 100.0, 1.0, gun_bugun, "EUR", {"fiyat": 11000.0, "para": "EUR", "zaman": 1, "gmtoffset": 0}) is None, "oran 110x (pence/birim hatasi): reddedilir")
ok(C.satir_uygula(100.0, 100.0, 1.0, gun_bugun, "EUR", {"fiyat": 10.0, "para": "EUR", "zaman": 1, "gmtoffset": 0}) is None, "oran 0.1: reddedilir")
ok(C.satir_uygula(None, None, 1.0, gun_bugun, "EUR", ver) is None and C.satir_uygula(1, 0, 1.0, gun_bugun, "EUR", ver) is None and C.satir_uygula(1, 1, 1, gun_bugun, "EUR", None) is None, "eksik girdi: None")
# doviz: EURUSD=X 1.08 -> USDEUR 0.9259; DB 0.92
s = C.satir_uygula(0.92, 0.92, 0.1, gun_bugun - dt.timedelta(days=1), "EUR", {"fiyat": 1.08, "para": "USD", "zaman": 1765800000, "gmtoffset": 0}, ters=True)
ok(s and abs(s[1] - 1 / 1.08) < 1e-12 and abs(s[0] - 0.92 * (1 / 1.08) / 0.92) < 1e-12, "doviz ters: 1/parite, para kontrolu yok")
# kripto: kendi 24s degisim
s = C.satir_uygula(None, 100.0, 0.0, gun_bugun - dt.timedelta(days=3), "EUR", {"fiyat": 105.0, "para": "EUR", "zaman": 1765800000, "gmtoffset": 0, "d1_kendi": 5.0})
ok(s and s[0] is None and s[1] == 105.0 and s[2] == 5.0, "kripto: 24s degisim kullanilir, price_eur yok")

# --- uygula (DataFrame)
df = pd.DataFrame({"mnemonic": ["A", "B", "C", None], "symbol": ["A.DE", "B.DE", "C.DE", None], "currency": ["EUR", "EUR", "USD", "EUR"], "price_raw": [100.0, 50.0, 10.0, 1.0],
                   "price_eur": [100.0, 50.0, 9.0, 1.0], "price_date": [gun_bugun - dt.timedelta(days=3)] * 4, "d1": [0.5, 0.0, 0.0, 0.0]})
hr = {"A.DE": {"fiyat": 102.0, "para": "EUR", "zaman": 1765800000, "gmtoffset": 0}, "C.DE": {"fiyat": 12.0, "para": "EUR", "zaman": 1765800100, "gmtoffset": 0}}
y, oz = C.uygula(df, hr, "symbol")
ok(oz["n"] == 1 and oz["toplam"] == 4 and oz["en_yeni"] == 1765800000, "uygula: yalniz uygun satir (C para uyumsuz, B veri yok, bos sembol)")
ok(bool(y.at[0, "canli"]) and not y["canli"][1:].any() and y.at[0, "price_eur"] == 102.0 and y.at[1, "price_eur"] == 50.0, "uygula: canli bayragi ve fiyat; digerleri degismez")
ok(df.at[0, "price_eur"] == 100.0, "uygula: orijinal df degismez (kopya)")
ok(y.at[0, "price_date"] > df.at[0, "price_date"], "uygula: tarih canli gune ilerler")
ok(C.saat_metni(None) == "" and len(C.saat_metni(1765800000)) == 5, "saat metni")

# --- toplu getirme + onbellek (sahte ag)
cagri = []


def sahte_getir(s):
    cagri.append(s)
    time.sleep(0.05)
    if s.startswith("HATA"):
        return None
    return {"fiyat": 1.0, "para": "EUR", "zaman": int(time.time()), "gmtoffset": 0}


C.yahoo_getir = sahte_getir
C.temizle()
r = C.yahoo_toplu(["X.DE", "Y.DE", "HATA.DE", "X.DE", ""], sure_siniri=5)
ok(set(r) == {"X.DE", "Y.DE"} and sorted(cagri) == ["HATA.DE", "HATA.DE", "X.DE", "Y.DE"], "toplu: tekrarlar/bos atilir, hatali sembol bir kez yeniden denenir ve sonuca girmez")
n0 = len(cagri)
r = C.yahoo_toplu(["X.DE", "Y.DE", "HATA.DE"], sure_siniri=5)
ok(len(cagri) == n0 and set(r) == {"X.DE", "Y.DE"}, "onbellek: taze veri ve yakin zamanda hata veren sembol yeniden istenmez")
ok(C.bekleyen() == 0, "bekleyen: is bitince 0")
C._ONB["X.DE"] = (time.time() - C.SURE - 1, C._ONB["X.DE"][1])
C.yahoo_toplu(["X.DE"], sure_siniri=5)
ok(len(cagri) == n0 + 1, "onbellek: SURE dolunca yeniden istenir")
# sure siniri: yavas getirici beklenmez, arka planda tamamlanir
C.temizle(); cagri.clear()


def yavas(s):
    time.sleep(1.0)
    return {"fiyat": 2.0, "para": "EUR", "zaman": int(time.time()), "gmtoffset": 0}


C.yahoo_getir = yavas
t0 = time.time()
r = C.yahoo_toplu(["S1", "S2"], sure_siniri=0.2)
ok(time.time() - t0 < 0.8 and r == {}, "sure siniri: yavas istekler beklenmez, eldeki (bos) sonuc donulur")
time.sleep(1.4)
ok(set(C.yahoo_toplu(["S1", "S2"], sure_siniri=0.2)) == {"S1", "S2"}, "arka planda tamamlanan veri sonraki cagrida hazir")
# demo kipi
os.environ["EKRAN_DEMO"] = "1"
r = C.yahoo_toplu(["A.DE"], referans={"A.DE": 100.0})
ok(abs(r["A.DE"]["fiyat"] / 100 - 1) <= 0.011, "demo: referansa yakin deterministik fiyat")
print(f"{sayi[0]}/{sayi[1]} TAMAM")
sys.exit(0 if sayi[0] == sayi[1] else 1)

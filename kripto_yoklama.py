# -*- coding: utf-8 -*-
"""Kripto veri kaynagi yoklamasi (yalniz rapor, veritabanina yazmaz).
Turkiye'de BtcTurk (TL cifti, borsapy) kullaniliyor; Almanya karsiligi icin Bitvavo, Kraken, Coinbase halka acik EUR gunluk mum API'leri sinanir:
EUR cifti sayisi, gecmis derinligi (geriye sayfalama), yanit hizi, hiz siniri basliklari, stabil/altin tokenlar."""
import json
import sys
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE research)"}
STABIL = {"USDT", "USDC", "DAI", "EURC", "EURT", "TUSD", "PYUSD", "USDG", "EUR", "FDUSD", "USDE", "USD1", "RLUSD", "PAXG", "XAUT", "EURQ"}


def get(url, tekrar=3):
    son = None
    for i in range(tekrar):
        try:
            t = time.time()
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read()), r.status, dict(r.headers), time.time() - t
        except Exception as e:
            son = e
            time.sleep(3)
    return None, str(son)[:150], {}, 0


def bitvavo():
    print("\n=== BITVAVO ===")
    m, st, h, sn = get("https://api.bitvavo.com/v2/markets")
    if m is None:
        print("markets hata:", st); return
    eur = [x for x in m if x.get("quote") == "EUR"]
    islem = [x for x in eur if x.get("status") == "trading"]
    print(f"EUR cifti {len(eur)}, islemde {len(islem)}; ornek alanlar: {sorted(m[0].keys())}")
    print("hiz siniri basliklari:", {k: v for k, v in h.items() if "ratelimit" in k.lower()})
    print("stabil/altin EUR ciftleri:", sorted(x["base"] for x in islem if x["base"] in STABIL))
    for mk in ("BTC-EUR", "ETH-EUR", "SOL-EUR"):
        sayfa, toplam, bitis, ilk = 0, 0, None, None
        while sayfa < 12:
            u = f"https://api.bitvavo.com/v2/{mk}/candles?interval=1d&limit=1000" + (f"&end={bitis}" if bitis else "")
            d, st, h, sn = get(u)
            if not d or isinstance(d, dict):
                print(mk, "sayfa", sayfa, "durum/hata:", d if isinstance(d, dict) else st); break
            toplam += len(d); ilk = d[-1][0]; bitis = d[-1][0] - 1; sayfa += 1
            if len(d) < 1000: break
            time.sleep(0.3)
        print(f"{mk}: {toplam} gunluk mum, en eski {time.strftime('%Y-%m-%d', time.gmtime(ilk/1000)) if ilk else '-'}, sayfa {sayfa}")
    d, st, h, sn = get("https://api.bitvavo.com/v2/BTC-EUR/candles?interval=1d&limit=3")
    print("ornek mum [zaman, acilis, yuksek, dusuk, kapanis, hacim]:", d[:1] if d else st)
    print("ratelimit:", {k: v for k, v in h.items() if "ratelimit" in k.lower()})


def kraken():
    print("\n=== KRAKEN ===")
    m, st, h, sn = get("https://api.kraken.com/0/public/AssetPairs")
    if m is None:
        print("hata:", st); return
    r = m.get("result", {})
    eur = {k: v for k, v in r.items() if v.get("quote") in ("ZEUR", "EUR") and v.get("status", "online") == "online" and not k.endswith(".d")}
    print(f"EUR cifti (cevrimici) {len(eur)}")
    for pair in ("XBTEUR", "ETHEUR", "SOLEUR"):
        d, st, h, sn = get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=1440&since=0")
        if not d or d.get("error"):
            print(pair, "hata:", d.get("error") if d else st); continue
        sat = [v for k, v in d["result"].items() if k != "last"][0]
        print(f"{pair}: {len(sat)} gunluk mum, en eski {time.strftime('%Y-%m-%d', time.gmtime(sat[0][0]))}")


def coinbase():
    print("\n=== COINBASE (Exchange) ===")
    m, st, h, sn = get("https://api.exchange.coinbase.com/products")
    if m is None:
        print("hata:", st); return
    eur = [x for x in m if x.get("quote_currency") == "EUR" and x.get("status") == "online"]
    print(f"EUR cifti (online) {len(eur)}")
    for pr in ("BTC-EUR", "ETH-EUR"):
        toplam, bit, ilk = 0, None, None
        for _ in range(12):
            bas = (bit or int(time.time())) - 300 * 86400
            u = f"https://api.exchange.coinbase.com/products/{pr}/candles?granularity=86400&start={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(bas))}&end={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(bit or int(time.time())))}"
            d, st, h, sn = get(u)
            if not d or isinstance(d, dict):
                print(pr, "hata:", d if isinstance(d, dict) else st); break
            if not d: break
            toplam += len(d); ilk = min(x[0] for x in d); bit = ilk - 1
            time.sleep(0.4)
        print(f"{pr}: {toplam} gunluk mum, en eski {time.strftime('%Y-%m-%d', time.gmtime(ilk)) if ilk else '-'}")


if __name__ == "__main__":
    for f in (bitvavo, kraken, coinbase):
        try:
            f()
        except Exception as e:
            print(f.__name__, "beklenmeyen hata:", e)

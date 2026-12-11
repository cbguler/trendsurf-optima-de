# -*- coding: utf-8 -*-
"""Bitvavo EUR gunluk mum verisi: kalite raporu (YALNIZ RAPOR, veritabanina yazmaz).
Amac: 'kripto' kategorisini skor/optimizasyona almadan once veri gercekten kullanilabilir mi gormek:
evren buyuklugu, gecmis derinligi, gunluk bosluklar, hacim dagilimi, stabil tokenlar, bugunku (eksik) mum kurali."""
import datetime as dt
import json
import statistics
import time
import urllib.request

TABAN = "https://api.bitvavo.com/v2"
UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE research)"}
STABIL = {"USDT", "USDC", "DAI", "EURC", "EURT", "TUSD", "PYUSD", "USDG", "FDUSD", "USDE", "USD1", "RLUSD", "EURQ", "EURI", "AEUR"}
ALTIN = {"PAXG", "XAUT"}
GUN_MS = 86_400_000


def get(yol, tekrar=4):
    for i in range(tekrar):
        try:
            with urllib.request.urlopen(urllib.request.Request(TABAN + yol, headers=UA), timeout=30) as r:
                kalan = int(r.headers.get("bitvavo-ratelimit-remaining", "1000"))
                return json.loads(r.read()), kalan
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(20)
            else:
                time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None, 0


def mumlar(market):
    """Tum gunluk mumlar (eskiye dogru sayfalama). [(gun_ms, o, h, l, c, hacim)]"""
    hepsi, bitis = [], None
    for _ in range(8):
        d, kalan = get(f"/{market}/candles?interval=1d&limit=1000" + (f"&end={bitis}" if bitis else ""))
        if kalan < 80:
            time.sleep(30)
        if not d or isinstance(d, dict):
            break
        hepsi += d
        if len(d) < 1000:
            break
        bitis = d[-1][0] - 1
        time.sleep(0.15)
    hepsi.sort(key=lambda x: x[0])
    return hepsi


def main():
    mk, _ = get("/markets")
    ticker, _ = get("/ticker/24h")
    hacim = {t["market"]: float(t.get("volumeQuote") or 0) for t in (ticker or [])}
    eur = [x for x in mk if x["quote"] == "EUR" and x["status"] == "trading"]
    print(f"EUR cifti islemde: {len(eur)}")
    print("stabil:", sorted(x["base"] for x in eur if x["base"] in STABIL), "| altin:", sorted(x["base"] for x in eur if x["base"] in ALTIN))
    adaylar = [x for x in eur if x["base"] not in STABIL and x["base"] not in ALTIN]
    v = sorted(hacim.get(x["market"], 0) for x in adaylar)
    print("24s EUR hacim: medyan %.0f, >=1k: %d, >=10k: %d, >=100k: %d, >=1M: %d" % (
        statistics.median(v), sum(1 for a in v if a >= 1e3), sum(1 for a in v if a >= 1e4), sum(1 for a in v if a >= 1e5), sum(1 for a in v if a >= 1e6)))
    bugun_utc = dt.datetime.now(dt.timezone.utc).date()
    ozet, sorun = [], []
    t0 = time.time()
    for x in adaylar:
        m = x["market"]
        c = mumlar(m)
        if not c:
            sorun.append((m, "mum yok")); continue
        gunler = [dt.datetime.fromtimestamp(r[0] / 1000, dt.timezone.utc).date() for r in c]
        kapali = [(g, r) for g, r in zip(gunler, c) if g < bugun_utc]
        if not kapali:
            sorun.append((m, "yalniz bugunku mum")); continue
        ilk, son = kapali[0][0], kapali[-1][0]
        # son 365 gundeki eksik gun orani (islem olmayan gunler mum uretmez)
        pen = bugun_utc - dt.timedelta(days=365)
        beklenen = max(1, (son - max(ilk, pen)).days + 1)
        var = sum(1 for g, _ in kapali if g >= max(ilk, pen))
        kapanislar = [float(r[4]) for _, r in kapali]
        ozet.append(dict(m=m, gun=len(kapali), ilk=ilk, son=son, bayat=(bugun_utc - son).days, bos=1 - var / beklenen,
                         sifir=sum(1 for k in kapanislar if k <= 0), fiyat=kapanislar[-1], hacim24=hacim.get(m, 0),
                         max_atlama=max((abs(b / a - 1) for a, b in zip(kapanislar, kapanislar[1:]) if a > 0), default=0)))
    print(f"mum cekme suresi: {time.time() - t0:.0f} sn; mumu alinan {len(ozet)}, sorunlu {len(sorun)}: {sorun[:10]}")
    gunler = sorted(o["gun"] for o in ozet)
    nk = lambda p: gunler[int(len(gunler) * p)]
    print(f"gecmis gun sayisi: min {gunler[0]}, p10 {nk(.1)}, medyan {nk(.5)}, p90 {nk(.9)}, max {gunler[-1]}")
    for esik in (60, 90, 260, 365, 520, 780):
        print(f"  >= {esik} gun: {sum(1 for g in gunler if g >= esik)}")
    print("son mum 2+ gun eski (bayat):", sum(1 for o in ozet if o["bayat"] >= 2), "| 7+ gun:", sum(1 for o in ozet if o["bayat"] >= 7))
    print("son 365 gunde eksik gun orani: medyan %.3f, p90 %.3f, >=%%20 eksik: %d" % (
        statistics.median(o["bos"] for o in ozet), sorted(o["bos"] for o in ozet)[int(len(ozet) * .9)], sum(1 for o in ozet if o["bos"] >= .2)))
    print("kapanis <= 0 olan mum iceren pazar:", sum(1 for o in ozet if o["sifir"]))
    print("tek gunde +-%50'den buyuk sicrama iceren pazar:", sum(1 for o in ozet if o["max_atlama"] > .5), [o["m"] for o in ozet if o["max_atlama"] > 2][:10])
    fy = sorted(o["fiyat"] for o in ozet)
    print("son fiyat (EUR): min %g, medyan %g, max %g; < 0,001 EUR: %d" % (fy[0], statistics.median(fy), fy[-1], sum(1 for f in fy if f < 0.001)))
    adayli = [o for o in ozet if o["gun"] >= 260 and o["bayat"] < 2 and o["hacim24"] >= 1e4]
    print(f"Skora girebilecek (>=260 gun, taze, 24s hacim >= 10.000 EUR): {len(adayli)}")
    print("en yuksek hacimli 10:", [(o["m"], round(o["hacim24"])) for o in sorted(ozet, key=lambda o: -o["hacim24"])[:10]])
    print("en yeni 10 pazar:", [(o["m"], o["gun"]) for o in sorted(ozet, key=lambda o: o["gun"])[:10]])


if __name__ == "__main__":
    main()

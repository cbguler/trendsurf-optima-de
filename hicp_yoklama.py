"""Gecici teshis: HICP Almanya verisi neden Aralik 2025'te bitiyor? Aday kaynaklarin SON gozlemlerini yazdirir. Veritabani kullanmaz."""
import json
import time

import requests

ECB = "https://data-api.ecb.europa.eu/service/data/"
ESTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
BBK = "https://api.statistiken.bundesbank.de/rest/data/"
ADAYLAR = [
    ("Bundesbank BBDP1 HVPI DE (mevsimsel arindirilmis)", BBK + "BBDP1/M.DE.Y.HVPI.C.A00000.I.A?startPeriod=2025-06&format=csv", "ham"),
    ("Bundesbank BBDP1 VPI DE (tahmini anahtar I20)", BBK + "BBDP1/M.DE.Y.VPI.C.A00000.I20.A?startPeriod=2025-06&format=csv", "ham"),
    ("Bundesbank BBDP1 VPI DE (tahmini anahtar N)", BBK + "BBDP1/M.DE.N.VPI.C.A00000.I20.A?startPeriod=2025-06&format=csv", "ham"),
    ("Bundesbank BBDP1 HVPI DE (NSA tahmini)", BBK + "BBDP1/M.DE.N.HVPI.C.A00000.I.A?startPeriod=2025-06&format=csv", "ham"),

]


def getir(url):
    son = None
    for k in range(3):
        try:
            t0 = time.time()
            r = requests.get(url, timeout=90, headers={"User-Agent": "trendsurf-diag"})
            return r.status_code, r.text, round(time.time() - t0, 1)
        except Exception as e:
            son = type(e).__name__
            time.sleep(3)
    return None, son, 0


def ecb_son(metin, n=6):
    satirlar = [s for s in metin.splitlines() if s.strip()]
    if len(satirlar) < 2:
        return satirlar
    baslik = satirlar[0].split(",")
    i_t, i_v = baslik.index("TIME_PERIOD"), baslik.index("OBS_VALUE")
    i_s = baslik.index("OBS_STATUS") if "OBS_STATUS" in baslik else None
    cikti = []
    for s in satirlar[1:]:
        h = s.split(",")
        cikti.append((h[i_t], h[i_v], h[i_s] if i_s is not None else ""))
    return cikti[-n:] + [f"toplam {len(cikti)} gozlem"]


def estat_son(metin, n=6):
    d = json.loads(metin)
    zaman = d["dimension"]["time"]["category"]["index"]        # {'2025-06': 0, ...}
    ters = {v: k for k, v in zaman.items()}
    deger = d.get("value", {})
    cikti = [(ters[int(i)], deger[i]) for i in sorted(deger, key=int)]
    return cikti[-n:] + [f"toplam {len(cikti)} gozlem", "updated=" + str(d.get("updated"))]


for ad, url, tur in ADAYLAR:
    kod, metin, sn = getir(url)
    print(f"== {ad} (HTTP {kod}, {sn} sn)")
    if kod != 200:
        print("  basarisiz:", (metin or "")[:200].replace("\n", " ")); continue
    try:
        if tur == "ham":
            for s in [x for x in metin.splitlines() if x.strip()][-8:]:
                print("  ", s[:160])
            continue
        for s in (ecb_son(metin) if tur == "ecb" else estat_son(metin)):
            print("  ", s)
    except Exception as e:
        print("  ayristirilamadi:", type(e).__name__, metin[:200].replace("\n", " "))

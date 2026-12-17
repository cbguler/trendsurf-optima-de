"""Getiri kiyaslamasi icin ucretsiz resmi veri kaynaklarinin GitHub Actions'tan erisim yoklamasi (yalniz okuma, anahtar yok)."""
import requests

UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE research; contact via repo)"}
ADAYLAR = {
    "Eurostat HICP DE since 2025-06": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_midx?geo=DE&coicop=CP00&unit=I15&sinceTimePeriod=2025-06&format=JSON",
    "Eurostat HICP DE since 2026-06 (I25?)": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_midx?geo=DE&coicop=CP00&sinceTimePeriod=2026-06&format=JSON",
    "ECB ICP HICP DE endeks": "https://data-api.ecb.europa.eu/service/data/ICP/M.DE.N.000000.4.INX?lastNObservations=6&format=csvdata",
    "ECB ICP HICP DE yillik": "https://data-api.ecb.europa.eu/service/data/ICP/M.DE.N.000000.4.ANR?lastNObservations=6&format=csvdata",
    "Destatis degil: Bundesbank VPI": "https://api.statistiken.bundesbank.de/rest/data/BBDP1/M.DE.Y.VPI.C.A00000.I15.A?lastNObservations=4&format=csv",
}
import csv, io, json
def ozet(url, metin):
    if "csvdata" in url or "format=csv" in url:
        satirlar = [x for x in metin.strip().splitlines() if x.strip()]
        if "csvdata" in url:
            kol = next(csv.reader([satirlar[0]]))
            ti, ov = kol.index("TIME_PERIOD"), kol.index("OBS_VALUE")
            return "; ".join(f"{r[ti]}={r[ov]}" for r in csv.reader(satirlar[1:]))
        return " | ".join(satirlar[-3:])
    if "eurostat" in url:
        j = json.loads(metin); return "zaman=" + str(j["dimension"]["time"]["category"]["index"]) + " deger=" + str(j["value"])
    j = json.loads(metin); r0 = j["chart"]["result"][0]; c = r0["indicators"]["quote"][0]["close"]
    return f"{r0['meta']['symbol']} para={r0['meta']['currency']} son kapanislar={[round(x,2) for x in c if x]}"
for ad, url in ADAYLAR.items():
    try:
        r = requests.get(url, headers=UA, timeout=60)
        try:
            gov = ozet(url, r.text)[:330]
        except Exception as e:
            gov = "(ayristirilamadi) " + r.text.strip().replace("\n", " | ")[:200]
        print(f"[{r.status_code}] {ad}\n      {gov}\n", flush=True)
    except Exception as e:
        print(f"[HATA] {ad}: {type(e).__name__}: {str(e)[:150]}\n", flush=True)

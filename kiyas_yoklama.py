"""Getiri kiyaslamasi icin ucretsiz resmi veri kaynaklarinin GitHub Actions'tan erisim yoklamasi (yalniz okuma, anahtar yok)."""
import requests

UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE research; contact via repo)"}
ADAYLAR = {
    "ECB EUR-STR (gecelik faiz)": "https://data-api.ecb.europa.eu/service/data/EST/B.EU000A2X2A25.WT?lastNObservations=3&format=csvdata",
    "ECB MIR mevduat DE hanehalki vade<=1y yeni is": "https://data-api.ecb.europa.eu/service/data/MIR/M.DE.B.L22.F.R.A.2250.EUR.N?lastNObservations=3&format=csvdata",
    "ECB MIR mevduat DE hanehalki vade<=1y stok": "https://data-api.ecb.europa.eu/service/data/MIR/M.DE.B.L22.A.R.A.2250.EUR.N?lastNObservations=3&format=csvdata",
    "ECB MIR mevduat DE hanehalki vade 1-2y yeni is": "https://data-api.ecb.europa.eu/service/data/MIR/M.DE.B.L22.F.R.A.2250.EUR.N?lastNObservations=3&format=csvdata",
    "ECB MIR mevduat Euro bolgesi hanehalki vade<=1y yeni is": "https://data-api.ecb.europa.eu/service/data/MIR/M.U2.B.L22.F.R.A.2250.EUR.N?lastNObservations=3&format=csvdata",
    "ECB politika faizi DFR": "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?lastNObservations=3&format=csvdata",
    "Bundesbank 2y Bund (BBSIS)": "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A?lastNObservations=3&format=csv",
    "Bundesbank vadeli mevduat hanehalki (BBIM1)": "https://api.statistiken.bundesbank.de/rest/data/BBIM1/M.DE.B.L22.A.R.A.2250.EUR.N?lastNObservations=3&format=csv",
    "Eurostat HICP DE (prc_hicp_midx)": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_midx?geo=DE&coicop=CP00&unit=I15&lastTimePeriod=4&format=JSON",
    "Yahoo ^GDAXI (DAX)": "https://query1.finance.yahoo.com/v8/finance/chart/%5EGDAXI?range=5d&interval=1d",
    "Yahoo EUNL.DE (MSCI World ETF)": "https://query1.finance.yahoo.com/v8/finance/chart/EUNL.DE?range=5d&interval=1d",
    "Yahoo IWDA.AS (MSCI World ETF)": "https://query1.finance.yahoo.com/v8/finance/chart/IWDA.AS?range=5d&interval=1d",
    "Yahoo ^STOXX50E": "https://query1.finance.yahoo.com/v8/finance/chart/%5ESTOXX50E?range=5d&interval=1d",
    "Yahoo EURUSD=X": "https://query1.finance.yahoo.com/v8/finance/chart/EURUSD%3DX?range=5d&interval=1d",
}
import csv, io, json
ADAYLAR["ECB EUR-STR (tekrar, 60 sn)"] = ADAYLAR["ECB EUR-STR (gecelik faiz)"]
ADAYLAR["ECB MIR mevduat DE hanehalki vade<=1y yeni is (tekrar)"] = ADAYLAR["ECB MIR mevduat DE hanehalki vade<=1y yeni is"].replace("lastNObservations=3", "lastNObservations=4")
ADAYLAR["ECB MIR mevduat DE hanehalki vade<=1y yeni is v2 (KEY .2250 yerine .2250)"] = "https://data-api.ecb.europa.eu/service/data/MIR/M.DE.B.L22.F.R.A.2250.EUR.N?startPeriod=2026-01&format=csvdata"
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

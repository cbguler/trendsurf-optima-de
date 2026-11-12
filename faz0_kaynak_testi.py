"""Faz 0 - Almanya kaynak erisim testi (GitHub calistiricisindan).

Her kaynak icin: HTTP durumu, boyut, sure, icerik beklentisi. Sonuc
faz0_sonuc.json dosyasina ve GitHub ozet sayfasina yazilir.
Hicbir kaynak icin kimlik bilgisi kullanilmaz. SEC icin iletisim bilgisi
SEC_UA ortam degiskeninden okunur (yoksa SEC testleri atlanir).
"""
import json, os, sys, time
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
H = {"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"}
SEC_UA = os.environ.get("SEC_UA", "").strip()
SEC_H = {"User-Agent": SEC_UA} if SEC_UA else None

XETRA = ("https://www.cashmarket.deutsche-boerse.com/resource/blob/1528/cfd30f825b3a8e92b470f8297a093d80/"
         "data/t7-xetr-allTradableInstruments.csv")  # eski www.xetra.com adresi 301 ile buraya yonleniyor
# (grup, ad, url, beklenen_metin, basliklar)
K = [
 ("evren", "xetra_enstruman_listesi", XETRA, "ISIN", H),
 ("fiyat", "yahoo_SAP.DE", "https://query1.finance.yahoo.com/v8/finance/chart/SAP.DE?range=5d&interval=1d", "regularMarketPrice", H),
 ("temel_yahoo", "yahoo_temel_SAP.DE", "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/SAP.DE?type=quarterlyTotalRevenue,quarterlyNetIncome,quarterlyStockholdersEquity,annualTotalRevenue,annualNetIncome&period1=1700000000&period2=1900000000", "reportedValue", H),
 ("temel_yahoo", "yahoo_temel_APC.DE", "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/APC.DE?type=quarterlyTotalRevenue,quarterlyNetIncome&period1=1700000000&period2=1900000000", "reportedValue", H),
 ("fiyat", "boerse_frankfurt_SAP", "https://api.boerse-frankfurt.de/v1/data/price_information?isin=DE0007164600&mic=XETR", "currency", H),
 ("fiyat", "stooq_SAP", "https://stooq.com/q/d/l/?s=sap.de&i=d", "Date", H),
 ("temel_birincil", "gleif_isin_lei", "https://api.gleif.org/api/v1/lei-records?filter[isin]=DE0007164600", "lei-records", H),
 ("temel_birincil", "filings_xbrl_org_de", "https://filings.xbrl.org/api/entities?filter%5Bidentifier%5D=529900D6BF99LW9R2E68", "SAP SE", H),
 ("temel_birincil", "filings_xbrl_org_sap_filings", "https://filings.xbrl.org/api/entities/529900D6BF99LW9R2E68/filings", "attributes", H),
 ("temel_birincil", "unternehmensregister", "https://www.unternehmensregister.de/", "", H),
 ("temel_birincil", "bundesanzeiger", "https://www.bundesanzeiger.de/", "", H),
 ("temel_birincil", "eqs_news", "https://www.eqs-news.com/", "", H),
 ("temel_birincil", "sec_company_tickers", "https://www.sec.gov/files/company_tickers.json", "cik_str", SEC_H),
 ("temel_birincil", "sec_companyfacts_aapl", "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json", "facts", SEC_H),
 ("resmi_duyuru", "bafin_dealings", "https://portal.mvp.bafin.de/database/DealingsInfo/", "", H),
 ("resmi_duyuru", "bafin_anteile_export", "https://portal.mvp.bafin.de/database/AnteileInfo/aktiengesellschaft.do?cmd=zeigeGesamtExport", "", H),
 ("makro", "ecb_bund_10y", "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?lastNObservations=3&format=csvdata", "OBS_VALUE", H),
 ("makro", "ecb_eurusd", "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=3&format=csvdata", "OBS_VALUE", H),
 ("makro", "bundesbank", "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?lastNObservations=3&format=csv", "BBSIS", H),
 ("makro", "eurostat_hicp_de", "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?geo=DE&coicop=CP00&lastTimePeriod=3&format=JSON", "value", H),
 ("makro", "destatis_genesis", "https://www-genesis.destatis.de/genesis/online", "", H),
 ("haber", "handelsblatt", "https://feeds.cms.handelsblatt.com/finanzen", "<rss", H),
 ("haber", "sueddeutsche", "https://rss.sueddeutsche.de/rss/Wirtschaft", "<rss", H),
 ("haber", "zeit", "https://newsfeed.zeit.de/wirtschaft/index", "<rss", H),
 ("haber", "spiegel", "https://www.spiegel.de/wirtschaft/index.rss", "<rss", H),
 ("haber", "tagesschau", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "<rss", H),
 ("haber", "dw_wirtschaft", "https://rss.dw.com/xml/rss-de-eco", "<rss", H),
 ("kripto", "kraken_btceur", "https://api.kraken.com/0/public/Ticker?pair=XBTEUR", "XXBTZEUR", H),
 ("kripto", "bitvavo_btceur", "https://api.bitvavo.com/v2/ticker/price?market=BTC-EUR", "BTC-EUR", H),
]

def dene(grup, ad, url, beklenen, basliklar):
    if basliklar is None:
        return dict(grup=grup, ad=ad, url=url, durum="ATLANDI", not_="SEC_UA tanimli degil")
    t0 = time.time()
    try:
        r = requests.get(url, headers=basliklar, timeout=(10, 20), stream=True)
        parcalar, n = [], 0
        for c in r.iter_content(65536):          # akis (SSE) kaynaklari bitmez: sinirla
            parcalar.append(c); n += len(c)
            if n >= 2_000_000 or time.time() - t0 > 25:
                break
        r.close()
        sure = round(time.time() - t0, 2)
        govde = b"".join(parcalar).decode("utf-8", "replace")
        ok = r.status_code == 200 and (beklenen in govde if beklenen else True)
        return dict(grup=grup, ad=ad, url=url, http=r.status_code, bayt=n,
                    sure_sn=sure, icerik_beklenen=bool(beklenen), icerik_tamam=ok,
                    durum="TAMAM" if ok else "SORUN", ornek=govde[:100].replace("\n", " "))
    except Exception as e:
        return dict(grup=grup, ad=ad, url=url, durum="HATA",
                    ornek=f"{type(e).__name__}: {str(e)[:100]}")

def dene_tekrarli(*a):
    """5xx veya baglanti hatasinda bir kez daha dener (gecici kesinti ayrimi icin)."""
    s = dene(*a)
    if s.get("durum") == "HATA" or (s.get("http") or 0) >= 500:
        time.sleep(5)
        s2 = dene(*a)
        s2["ilk_deneme"] = s.get("http") or s.get("durum")
        return s2
    return s

def main():
    sonuc = [dene_tekrarli(*k) for k in K]
    with open("faz0_sonuc.json", "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=1)
    satirlar = ["| Grup | Kaynak | Durum | HTTP | Bayt | Sure (sn) |", "|---|---|---|---|---|---|"]
    for s in sonuc:
        satirlar.append(f"| {s['grup']} | {s['ad']} | {s['durum']} | {s.get('http','-')} | {s.get('bayt','-')} | {s.get('sure_sn','-')} |")
    ozet = "\n".join(satirlar)
    print(ozet)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write("## Faz 0 kaynak testi\n\n" + ozet + "\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())

"""Salt-okunur tani: aday haber RSS kaynaklari GitHub Actions'tan erisilebilir mi, kac madde, en yeni tarih, ozet var mi, dil? (DB'ye dokunmaz.)"""
import time
import feedparser
import requests

ADAYLAR = [
    ("Handelsblatt Finanzen", "https://feeds.cms.handelsblatt.com/finanzen"),
    ("Tagesschau Wirtschaft", "https://www.tagesschau.de/wirtschaft/index~rss2.xml"),
    ("FAZ Finanzen", "https://www.faz.net/rss/aktuell/finanzen/"),
    ("Sueddeutsche Wirtschaft", "https://rss.sueddeutsche.de/rss/Wirtschaft"),
    ("Spiegel Wirtschaft", "https://www.spiegel.de/wirtschaft/index.rss"),
    ("Zeit Wirtschaft", "https://newsfeed.zeit.de/wirtschaft/index"),
    ("Investing.com DE", "https://de.investing.com/rss/news.rss"),
    ("Boerse.de", "https://www.boerse.de/rss/nachrichten/"),
    ("finanzen.net", "https://www.finanzen.net/rss/news"),
    ("ECB Pressemitteilungen", "https://www.ecb.europa.eu/rss/press.html"),
    ("Bundesbank", "https://www.bundesbank.de/service/rss/de/633288/feed.rss"),
    ("BaFin Pressemitteilungen", "https://www.bafin.de/SiteGlobals/Functions/RSSFeed/DE/Meldungen/RSSNewsletterPresse_node.html"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Euronews Business", "https://www.euronews.com/rss?level=theme&name=business"),
    ("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml"),
    ("NPR Business", "https://feeds.npr.org/1006/rss.xml"),
    ("Yahoo Finance SAP.DE", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SAP.DE&region=DE&lang=de-DE"),
    ("Yahoo Finance Genel", "https://finance.yahoo.com/news/rssindex"),
    ("MarketWatch Top", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("CNBC Finance", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),
]
UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaDE/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
for ad, url in ADAYLAR:
    t0 = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=20)
    except Exception as e:
        print(f"{ad:26s} HATA {type(e).__name__}"); continue
    if r.status_code != 200:
        print(f"{ad:26s} HTTP {r.status_code}"); continue
    f = feedparser.parse(r.content)
    e = f.entries
    if not e:
        print(f"{ad:26s} HTTP 200 ama madde yok ({len(r.content)} bayt)"); continue
    tarih = [x.get("published_parsed") or x.get("updated_parsed") for x in e]
    tarih = [t for t in tarih if t]
    yeni = time.strftime("%Y-%m-%d %H:%M", max(tarih)) if tarih else "tarih yok"
    ozet = sum(1 for x in e if (x.get("summary") or "").strip())
    print(f"{ad:26s} 200 madde={len(e):3d} en_yeni={yeni} ozetli={ozet} dil={f.feed.get('language','?')} {time.time()-t0:.1f}sn | {e[0].get('title','')[:70]}")

"""Faz 1 - kaynak yoklamasi (SALT OKUNUR, veritabani yok). GitHub Actions kosucusundan (uretimde isi yapacak ortam) adaylari dener:
resmi kaynaklar (BaFin RSS, Bundesanzeiger, Bundesbank API) ve gazete RSS adresleri. Turkiye'deki haber_izleme.py ile ayni yontem:
'canli test edildi' + robots.txt + HTTP durumu; bulut IP'sini engelleyen kaynaklar (403/429/JS duvari) dururstce elenir.
Bu betik YALNIZ okur ve rapor basar; hicbir kaynagi sisteme eklemez (ekleme karari Bahri'nindir; Turkiye ilkeleri uygulanir)."""
import re
import sys
import urllib.robotparser
from urllib.parse import urlparse

import feedparser
import requests

UA = "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"
H = {"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"}

# (ad, url, not). Adresler bellekten/aramadan: DOGRULANMAMISTIR, amac bunlari denemek.
ADAYLAR = [
    # --- resmi kaynaklar
    ("BaFin Alle Veroeffentlichungen", "https://www.bafin.de/DE/service/rss/_function/rssnewsfeed.xml?nn=150166", "resmi"),
    ("BaFin Presse", "https://www.bafin.de/DE/service/rss/_function/RSS_Presse.xml?nn=150166", "resmi"),
    ("BaFin Aufsichtsrecht", "https://www.bafin.de/DE/service/rss/_function/RSS_Aufsicht.xml?nn=150166", "resmi"),
    ("BaFin Massnahmen", "https://www.bafin.de/DE/service/rss/_function/RSS_Massnahmen.xml?nn=150166", "resmi"),
    ("BaFin Rundschreiben", "https://www.bafin.de/DE/service/rss/_function/RSS_Rundschreiben.xml?nn=150166", "resmi"),
    ("EZB Basin duyurulari", "https://www.ecb.europa.eu/rss/press.xml", "resmi (TCMB karsiligi)"),
    ("Bundesbank Pressemitteilungen", "https://www.bundesbank.de/service/rss/de/633306/feed.rss", "resmi, adres belirsiz"),
    ("ESMA Haberler", "https://www.esma.europa.eu/rss.xml", "resmi, adres belirsiz"),
    ("Destatis Pressemitteilungen", "https://www.destatis.de/SiteGlobals/Functions/RSSFeed/DE/RSSNewsfeed/Pressemitteilungen.xml", "resmi, adres belirsiz"),
    # --- Turkiye'deki listeden (ayni kosucuda tekrar sinanir)
    ("TR: Handelsblatt Finanzen", "https://feeds.cms.handelsblatt.com/finanzen", "Turkiye listesinde"),
    ("TR: BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "Turkiye listesinde"),
    ("TR: Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "Turkiye listesinde"),
    ("TR: NPR Business", "https://feeds.npr.org/1006/rss.xml", "Turkiye listesinde"),
    ("TR: Euronews", "https://www.euronews.com/rss", "Turkiye listesinde"),
    ("TR: RTE Business", "https://www.rte.ie/feeds/rss/?index=/news/business/", "Turkiye listesinde"),
    ("TR: CBC Business", "https://www.cbc.ca/webfeed/rss/rss-business", "Turkiye listesinde"),
    ("TR: Yle News", "https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS", "Turkiye listesinde"),
    # --- Almanca adaylar
    ("Tagesschau Wirtschaft", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "ARD kamu yayincisi"),
    ("Deutschlandfunk Wirtschaft", "https://www.deutschlandfunk.de/wirtschaft-100.rss", "kamu yayincisi"),
    ("DW Wirtschaft", "https://rss.dw.com/xml/rss-de-eco", "Turkiye'de 403 almisti"),
    ("FAZ Wirtschaft", "https://www.faz.net/rss/aktuell/wirtschaft/", ""),
    ("Sueddeutsche Wirtschaft", "https://rss.sueddeutsche.de/rss/Wirtschaft", ""),
    ("Zeit Wirtschaft", "https://newsfeed.zeit.de/wirtschaft/index", ""),
    ("Spiegel Wirtschaft", "https://www.spiegel.de/wirtschaft/index.rss", "Turkiye'de Spiegel International 403 almisti"),
    ("Welt Wirtschaft", "https://www.welt.de/feeds/section/wirtschaft.rss", ""),
    ("Bild Geld", "https://www.bild.de/rssfeeds/vw-geld/vw-geld-16725492,sort=1,view=rss2.xml", "Bahri'nin andigi Bild; Turkiye kodunda YOK"),
    ("n-tv Wirtschaft", "https://www.n-tv.de/wirtschaft/rss", ""),
    ("Focus Finanzen", "https://rss.focus.de/finanzen/", ""),
    ("Manager Magazin Finanzen", "https://www.manager-magazin.de/finanzen/index.rss", ""),
    ("Tagesspiegel Wirtschaft", "https://www.tagesspiegel.de/wirtschaft/rss", ""),
    ("finanzen.net Nachrichten", "https://www.finanzen.net/rss/news", ""),
    # --- Fransiz
    ("Le Figaro Economie", "https://www.lefigaro.fr/rss/figaro_economie.xml", "Turkiye'de Fransiz kaynaklarin hepsi elenmisti"),
    ("Le Monde Economie", "https://www.lemonde.fr/economie/rss_full.xml", ""),
    ("Les Echos", "https://www.lesechos.fr/rss/rss_finance-marches.xml", "ucretli olabilir"),
    ("France 24 Eco", "https://www.france24.com/fr/eco-tech/rss", ""),
    ("Franceinfo Economie", "https://www.francetvinfo.fr/economie.rss", "Turkiye'de 403"),
    ("BFM Business", "https://www.bfmtv.com/rss/economie/", ""),
    # --- ABD / Ingiltere
    ("CNBC Markets", "https://www.cnbc.com/id/10000664/device/rss/rss.html", ""),
    ("MarketWatch Top Stories", "https://feeds.content.dowjones.io/public/rss/mw_topstories", ""),
    ("Yahoo Finance", "https://finance.yahoo.com/news/rssindex", ""),
    ("Guardian Business", "https://www.theguardian.com/uk/business/rss", "Turkiye'de 403"),
]


def robots_izin(url):
    p = urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = requests.get(f"{p.scheme}://{p.netloc}/robots.txt", headers=H, timeout=10)
        if r.status_code != 200:
            return f"robots {r.status_code}"
        rp.parse(r.text.splitlines())
        return "robots izin" if rp.can_fetch(UA, url) else "ROBOTS YASAK"
    except Exception as e:
        return f"robots hata {type(e).__name__}"


def yokla(ad, url, not_):
    try:
        r = requests.get(url, headers=H, timeout=20)
    except Exception as e:
        return f"HATA   {ad}: {type(e).__name__}: {str(e)[:80]}"
    durum = r.status_code
    if durum != 200:
        return f"HTTP {durum} {ad}  [{robots_izin(url)}]  {not_}"
    d = feedparser.parse(r.content)
    n = len(d.entries)
    if n == 0:
        govde = r.text[:80].replace("\n", " ")
        return f"BOS    {ad}: 200 ama 0 kayit (icerik: {govde!r}) [{robots_izin(url)}]"
    en_yeni = max((e.get("published_parsed") or e.get("updated_parsed") or (0,)) for e in d.entries)
    tarih = "-".join(f"{x:02d}" if i else str(x) for i, x in enumerate(en_yeni[:3])) if len(en_yeni) >= 3 else "tarih yok"
    ilk = (d.entries[0].get("title") or "")[:70].replace("\n", " ")
    return f"TAMAM  {ad}: {n} kayit, en yeni {tarih} [{robots_izin(url)}] ilk baslik: {ilk}"


def bolum(b):
    print(f"\n===== {b}")


def metin_kesit(metin, anahtar, uzunluk=170, en_cok=14):
    n = 0
    for m in re.finditer(anahtar, metin, flags=re.I):
        a = max(0, m.start() - uzunluk // 2)
        print("   ...", re.sub(r"\s+", " ", metin[a:a + uzunluk]), "...")
        n += 1
        if n >= en_cok:
            break
    if n == 0:
        print("   (eslesme yok)")


def bundesanzeiger():
    bolum("BUNDESANZEIGER: robots.txt")
    r = requests.get("https://www.bundesanzeiger.de/robots.txt", headers=H, timeout=20)
    print("HTTP", r.status_code)
    print("\n".join(r.text.splitlines()[:70]))
    for yol in ("/pub/en/nlp", "/pub/de/nlp", "/pub/en/nlp_history"):
        bolum(f"BUNDESANZEIGER {yol}")
        r = requests.get("https://www.bundesanzeiger.de" + yol, headers=H, timeout=20)
        print("HTTP", r.status_code, "bayt", len(r.content))
        if r.status_code != 200:
            continue
        linkler = re.findall(r'href="([^"#][^"]*)"', r.text)
        ilgili = sorted({l for l in linkler if re.search(r"csv|download|api|agb|nutzung|recht|terms|legal", l, re.I)})
        print("ilgili baglantilar:", ilgili[:25])
        print("sayfada 'CSV' gecen yerler:")
        metin_kesit(re.sub(r"<[^>]+>", " ", r.text), r"csv|robot|automat|crawl", 200, 8)
    # AGB / Nutzungsbedingungen
    r = requests.get("https://www.bundesanzeiger.de/pub/en/nlp", headers=H, timeout=20)
    adaylar = sorted({l for l in re.findall(r'href="([^"#][^"]*)"', r.text) if re.search(r"agb|nutzung|terms|rechtliches|legal", l, re.I)})
    for l in adaylar[:3]:
        url = l if l.startswith("http") else "https://www.bundesanzeiger.de" + l
        bolum(f"BUNDESANZEIGER kosullar: {url}")
        try:
            t = requests.get(url, headers=H, timeout=20)
            print("HTTP", t.status_code, "bayt", len(t.content))
            duz = re.sub(r"<[^>]+>", " ", t.text)
            metin_kesit(duz, r"automat|roboter|robot|crawl|spider|bot\b|maschinell|scrap|Datenbank|gewerblich|Vervielf", 260, 16)
        except Exception as e:
            print("HATA", e)


def bafin_kosullar():
    bolum("BAFIN: robots.txt ve kullanim kosullari")
    try:
        r = requests.get("https://www.bafin.de/robots.txt", headers=H, timeout=20)
        print("robots HTTP", r.status_code)
        print("\n".join(r.text.splitlines()[:40]))
    except Exception as e:
        print("robots HATA", e)
    for url in ("https://www.bafin.de/DE/Service/Topnavi/Nutzungsbedingungen/nutzungsbedingungen_node.html",
                "https://www.bafin.de/EN/Service/TopNavigation/TermsConditions/termsconditions_node_en.html"):
        try:
            t = requests.get(url, headers=H, timeout=20)
            print("\n", url, "HTTP", t.status_code, "bayt", len(t.content))
            if t.status_code == 200:
                metin_kesit(re.sub(r"<[^>]+>", " ", t.text), r"automat|roboter|robot|crawl|RSS|Weiterverwend|reuse|re-use|Vervielf|reproduc|commercial|gewerblich", 260, 14)
        except Exception as e:
            print("HATA", e)


def bundesbank():
    bolum("BUNDESBANK SDMX API")
    url = "https://api.statistiken.bundesbank.de/rest/data/BBDE1/W.DE.Y.WAI.A2N400000.A.N.R00.A?format=bbk_csv&startPeriod=2025-W45"
    try:
        r = requests.get(url, headers=H, timeout=30)
        print("HTTP", r.status_code, "bayt", len(r.content))
        print("\n".join(r.text.splitlines()[:8]))
    except Exception as e:
        print("HATA", e)


def main():
    bolum("RSS ADAYLARI (GitHub kosucusundan)")
    for ad, url, n in ADAYLAR:
        print(yokla(ad, url, n), flush=True)
    bafin_kosullar()
    bundesanzeiger()
    bundesbank()
    return 0


if __name__ == "__main__":
    sys.exit(main())

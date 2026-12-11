"""Kaynak yoklamasi 2 (salt okunur): ilk turda belirsiz kalanlar. Bundesanzeiger yasal sayfasi tam metin, BaFin RSS yeniden deneme,
BaFin kullanim kosullari baglantisi, Bild RSS adresi kesfi, Bundesbank RSS adresi kesfi."""
import re
import time

import feedparser
import requests

UA = "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"
H = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "de,en;q=0.8"}


def duz(html):
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def al(url, timeout=40):
    try:
        return requests.get(url, headers=H, timeout=timeout)
    except Exception as e:
        print("  HATA", type(e).__name__, str(e)[:100])
        return None


print("===== BUNDESANZEIGER yasal sayfa (en)")
r = al("https://www.bundesanzeiger.de/pub/en/legal")
if r is not None:
    t = duz(r.text)
    print("HTTP", r.status_code, "karakter", len(t))
    print(t[:6000])
    ba = sorted({l for l in re.findall(r'href="([^"#][^"]*)"', r.text) if re.search(r"agb|terms|nutzung|conditions|datenschutz|privacy", l, re.I)})
    print("kosul baglantilari:", ba)
    for l in ba[:4]:
        u = l if l.startswith("http") else "https://www.bundesanzeiger.de" + l
        x = al(u)
        if x is not None and x.status_code == 200:
            tt = duz(x.text)
            print("\n--- ", u, "karakter", len(tt))
            for m in re.finditer(r"(?i)automat|robot|crawl|scrap|bot\b|maschinell|database|datenbank|reproduc|vervielf|commercial|gewerblich|download", tt):
                a = max(0, m.start() - 200)
                print("   ...", tt[a:a + 420])
                print()

print("\n===== BAFIN RSS yeniden deneme (3 tur, 45 sn zaman asimi)")
FEEDS = {
    "alle": "https://www.bafin.de/DE/service/rss/_function/rssnewsfeed.xml?nn=150166",
    "presse": "https://www.bafin.de/DE/service/rss/_function/RSS_Presse.xml?nn=150166",
    "aufsicht": "https://www.bafin.de/DE/service/rss/_function/RSS_Aufsicht.xml?nn=150166",
    "massnahmen": "https://www.bafin.de/DE/service/rss/_function/RSS_Massnahmen.xml?nn=150166",
    "rundschreiben": "https://www.bafin.de/DE/service/rss/_function/RSS_Rundschreiben.xml?nn=150166",
}
for tur in range(3):
    for ad, u in FEEDS.items():
        x = al(u, 45)
        if x is None:
            continue
        n = len(feedparser.parse(x.content).entries) if x.status_code == 200 else -1
        print(f"  tur{tur + 1} {ad}: HTTP {x.status_code} kayit {n} tip {x.headers.get('content-type', '')[:40]}")
        if x.status_code == 200 and n > 0 and tur == 0:
            for e in feedparser.parse(x.content).entries[:3]:
                print("      ", (e.get("published") or "")[:25], "|", (e.get("title") or "")[:90])
    time.sleep(8)

print("\n===== BAFIN ana sayfa: kullanim kosullari ve Datenbanken baglantilari")
x = al("https://www.bafin.de/DE/Homepage/homepage_node.html")
if x is not None:
    print("HTTP", x.status_code)
    ls = sorted({l for l in re.findall(r'href="([^"#][^"]*)"', x.text) if re.search(r"nutzung|rss|daten|open|api|schnittstelle|impressum", l, re.I)})
    print(ls[:30])
    for l in ls:
        if re.search(r"nutzungsbedingungen", l, re.I):
            u = l if l.startswith("http") else "https://www.bafin.de" + l
            y = al(u)
            if y is not None and y.status_code == 200:
                tt = duz(y.text)
                print("\n--- ", u, len(tt))
                for m in re.finditer(r"(?i)automat|roboter|crawl|RSS|Weiterverwend|Vervielf|kommerz|gewerblich|Quellenangabe", tt):
                    a = max(0, m.start() - 150)
                    print("   ...", tt[a:a + 380])
                break

print("\n===== BILD RSS kesfi")
for u in ("https://www.bild.de/service/rss/rss-feeds-16725492.bild.html", "https://www.bild.de/rss-feeds/rss-16725492.bild.html",
          "https://www.bild.de/feed/alles.xml", "https://www.bild.de/rssfeeds/vw-alles/vw-alles-26970192,sort=1,view=rss2.xml",
          "https://www.bild.de/rssfeeds/vw-geld/vw-geld-16725492,sort=1,view=rss2.xml", "https://www.bild.de/rssfeeds/rss3-20726664,feed=alles.bild.html"):
    x = al(u, 25)
    if x is not None:
        n = len(feedparser.parse(x.content).entries) if x.status_code == 200 else -1
        print(f"  {u[:100]} -> HTTP {x.status_code} kayit {n}")
x = al("https://www.bild.de/robots.txt", 25)
if x is not None:
    print("bild robots HTTP", x.status_code)
    print("\n".join(x.text.splitlines()[:25]))

print("\n===== BUNDESBANK RSS kesfi")
x = al("https://www.bundesbank.de/de/service/rss", 30)
if x is not None:
    print("HTTP", x.status_code)
    ls = sorted({l for l in re.findall(r'href="([^"#]*(?:rss|feed)[^"]*)"', x.text, re.I)})
    print(ls[:30])
    for l in ls[:6]:
        u = l if l.startswith("http") else "https://www.bundesbank.de" + l
        y = al(u, 25)
        if y is not None and y.status_code == 200:
            e = feedparser.parse(y.content).entries
            print("   ", u[:100], "kayit", len(e), (e[0].get("title") if e else ""))

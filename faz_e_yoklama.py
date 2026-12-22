"""Gecici yoklama (Faz E): BaFin yonetici islemleri veritabani ve ESMA/BaFin RSS. Veritabanina dokunmaz; yalniz birkac istek."""
import re
import time

import feedparser
import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
B = "https://portal.mvp.bafin.de"
s = requests.Session(); s.headers.update(H)


def al(u, n=1500, **k):
    try:
        r = s.get(u, timeout=45, **k)
        print("=" * 20, r.status_code, r.headers.get("content-type"), len(r.content), r.url)
        return r
    except Exception as e:
        print("=" * 20, "HATA", type(e).__name__, u)


for u in (B + "/robots.txt",):
    r = al(u)
    if r is not None:
        print(r.text[:1200])
r = al(B + "/database/DealingsInfo/")
if r is not None:
    t = r.text
    print("BAGLANTILAR", sorted(set(re.findall(r'(?:href|action)="([^"]+)"', t)))[:60])
    print("ALANLAR", re.findall(r"<(?:input|select)[^>]+>", t)[:40])
    print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t)))[:2500])
time.sleep(3)
for ad, u in (("Massnahmen", "https://www.bafin.de/DE/service/rss/_function/RSS_Massnahmen.xml?nn=150166"), ("Presse", "https://www.bafin.de/DE/service/rss/_function/RSS_Presse.xml?nn=150166"),
              ("ESMA", "https://www.esma.europa.eu/rss.xml")):
    r = al(u)
    if r is not None:
        for x in feedparser.parse(r.content).entries[:25]:
            print(ad, "|", x.get("published", "")[:16], "|", x.get("title", "")[:150])
    time.sleep(2)

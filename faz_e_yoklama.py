"""Gecici yoklama 2 (Faz E): sirket bildirimi kaynaklarinin robots.txt ve kullanim kosullari. Veritabanina dokunmaz. BaFin MVP portali robots.txt ile kapali: BIR DAHA CAGRILMAZ."""
import re
import time
import urllib.robotparser as R

import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
s = requests.Session(); s.headers.update(H)


def al(u):
    try:
        r = s.get(u, timeout=40)
        print("=" * 15, r.status_code, r.headers.get("content-type"), len(r.content), r.url)
        return r
    except Exception as e:
        print("=" * 15, "HATA", type(e).__name__, u)


def metin(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", h)))


for kok in ("https://www.eqs-news.com", "https://www.unternehmensregister.de", "https://www.globenewswire.com", "https://www.boerse-frankfurt.de", "https://www.finanznachrichten.de", "https://www.pressetext.com"):
    r = al(kok + "/robots.txt")
    if r is not None and r.ok:
        print(r.text[:1500])
    time.sleep(1)
rp = R.RobotFileParser(); 
r = s.get("https://www.eqs-news.com/robots.txt", timeout=40)
rp.parse(r.text.splitlines())
if r.ok and rp.can_fetch(H["User-Agent"], "https://www.eqs-news.com/"):
    r = al("https://www.eqs-news.com/")
    if r is not None:
        l = sorted(set(re.findall(r'href="([^"]+)"', r.text)))
        print("RSS/KOSUL BAGLANTILARI", [x for x in l if re.search(r"rss|feed|terms|nutzung|impress|imprint|legal|agb|disclaimer", x, re.I)][:40])
        for u in [x for x in l if re.search(r"terms|nutzung|agb|disclaimer|imprint|impressum|legal", x, re.I)][:4]:
            u = u if u.startswith("http") else "https://www.eqs-news.com" + u
            if "eqs" in u:
                q = al(u)
                if q is not None:
                    m = metin(q.text)
                    for k in re.finditer(r"(?i)automat|scrap|crawl|vervielf|reproduc|kommerziel|commercial|private use|privaten|copyright|urheber|text and data|robot", m):
                        print("   ...", m[max(0, k.start() - 160):k.end() + 220])

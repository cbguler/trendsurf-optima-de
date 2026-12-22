"""Kaynak yoklamasi 4 (salt okunur): haber_kaynaklari.py'deki her alan adi icin yapay zeka kullanim isaretleri.
Bakilanlar: /rsl.xml (prohibits ai-input/ai-train), robots.txt'te 'User-agent: *' icin Disallow: / ve Google-Extended satiri.
Not: bu bir HUKUKI GORUS DEGILDIR; yalniz sitelerin makine tarafindan okunabilir isaretlerini listeler."""
import re
from collections import Counter
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import feedparser
import requests

from haber_kaynaklari import KAYNAKLAR

H = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)", "Accept": "*/*"}


def al(u):
    try:
        return requests.get(u, headers=H, timeout=30)
    except Exception as e:
        return None


def robots_ozet(metin):
    """Gruplari ayristirir: {ua: [kurallar]}"""
    gruplar, uas, kur = {}, [], []
    onceki_ua = False
    for s in metin.splitlines():
        s = s.split("#")[0].strip()
        if not s or ":" not in s:
            continue
        k, v = [x.strip() for x in s.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not onceki_ua:
                uas = []
            uas.append(v)
            onceki_ua = True
            for u in uas:
                gruplar.setdefault(u, [])
        elif k in ("disallow", "allow"):
            onceki_ua = False
            for u in uas:
                gruplar.setdefault(u, []).append((k, v))
    return gruplar


gorulen = {}
print(f"{'KAYNAK':30} {'RSS':14} {'rsl.xml':22} {'robots * tum site':18} Google-Extended")
for ad, url, dil, ulke, tur, mod in KAYNAKLAR:
    host = urlparse(url).netloc
    r = al(url)
    if r is None or r.status_code != 200:
        rss = f"HTTP {r.status_code if r is not None else 'hata'}"
    else:
        rss = f"{len(feedparser.parse(r.content).entries)} kayit"
    if host not in gorulen:
        rsl = al(f"https://{host}/rsl.xml")
        rb = al(f"https://{host}/robots.txt")
        rsl_s = "yok"
        if rsl is not None and rsl.status_code == 200 and "<rsl" in rsl.text:
            m = re.findall(r"<prohibits[^>]*>([^<]*)</prohibits>", rsl.text)
            rsl_s = "yasak:" + ",".join(m) if m else "var(yasaksiz)"
        gr = robots_ozet(rb.text) if rb is not None and rb.status_code == 200 else {}
        yildiz_tum = ("disallow", "/") in gr.get("*", [])
        ge = "Google-Extended" in gr
        ge_tum = ("disallow", "/") in gr.get("Google-Extended", [])
        gorulen[host] = (rsl_s, "EVET" if yildiz_tum else "hayir", ("yasak" if ge_tum else "var,kismi") if ge else "yok")
    rsl_s, yt, ge = gorulen[host]
    print(f"{ad:30} {rss:14} {rsl_s:22} {yt:18} {ge}  [{mod}]")

# 22.12.2026: yukaridaki tablo RSS'in alan adina bakar; bircok kaynakta haberler BASKA alan adindadir (ornek: feeds.bbci.co.uk -> www.bbc.co.uk). Asil olcu haber baglantisinin kendisidir.
print()
print(f"{'KAYNAK':30} {'mod':7} {'haber':>5} {'G-Ext yasak':>11}  haber alan adi")
okunan = {}
for ad, url, dil, ulke, tur, mod in KAYNAKLAR:
    r = al(url)
    baglar = [e.get("link", "") for e in feedparser.parse(r.content).entries if e.get("link", "").startswith("http")] if r is not None and r.status_code == 200 else []
    yasak = 0
    for b in baglar:
        h = urlparse(b).netloc
        if h not in okunan:
            rb = al(f"https://{h}/robots.txt")
            okunan[h] = RobotFileParser()
            okunan[h].parse(rb.text.splitlines() if rb is not None and rb.status_code == 200 else [])
        yasak += not okunan[h].can_fetch("Google-Extended", b)
    isaret = "  <-- 'tam' modunda ama yasak var" if yasak and mod == "tam" else ""
    print(f"{ad:30} {mod:7} {len(baglar):5d} {yasak:11d}  {', '.join(h for h, _ in Counter(urlparse(b).netloc for b in baglar).most_common(2))}{isaret}")

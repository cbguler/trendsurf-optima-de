"""GECICI tani (salt-okunur): Deutsche Boerse 'Neue Unternehmen' listesinin makine okunur kaynagini arar. Kalici degil; main'e alinmaz."""
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
SAYFALAR = [
    "https://www.cashmarket.deutsche-boerse.com/cash-en/Data-Tech/statistics/New-Companies",
    "https://www.cashmarket.deutsche-boerse.com/cash-en/Data-Tech/statistics/New-Companies/downloads-primary-market-statistics",
    "https://live.deutsche-boerse.com/aktien/neuemissionen",
]


def metin(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


for u in SAYFALAR:
    print("==", u)
    try:
        r = requests.get(u, headers=UA, timeout=60)
        r.encoding = "utf-8"
        print("  HTTP", r.status_code, len(r.text), r.headers.get("content-type"))
        lnk = re.findall(r'(?:href|src|data-[a-z-]*url)="([^"]+)"', r.text)
        dos = [l for l in lnk if re.search(r"\.(xlsx?|csv|pdf|json|xml)(\?|$)", l, re.I) or "download" in l.lower() or "blob" in l.lower()]
        print("  dosya/indirme baglantilari (ilk 25):")
        for l in dos[:25]:
            print("    ", l[:230])
        t = metin(r.text)
        i = t.find("Results")
        print("  metin ornegi:", t[max(i - 200, 0):i + 900])
        print("  api/json ipuclari:", sorted(set(re.findall(r'["\'](/[^"\']*(?:api|json|search|filter)[^"\']*)["\']', r.text)))[:15])
        print("  ilk liste girisi html:", re.sub(r"\s+", " ", (re.findall(r'<(?:li|article|div)[^>]*class="[^"]*(?:result|item|row)[^"]*"[^>]*>.*?</(?:li|article|div)>', r.text, flags=re.S) or [""])[0])[:700])
    except Exception as e:
        print("  HATA", type(e).__name__, str(e)[:200])

"""GECICI tani (salt-okunur): Deutsche Boerse Primaermarkt CSV'sinin yapisini olcer. Kalici degil; main'e alinmaz."""
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
SAYFA = "https://www.cashmarket.deutsche-boerse.com/cash-en/Data-Tech/statistics/New-Companies/downloads-primary-market-statistics"
r = requests.get(SAYFA, headers=UA, timeout=60)
r.encoding = "utf-8"
csvler = sorted(set(re.findall(r'href="([^"]+\.csv[^"]*)"', r.text, re.I)))
print("csv baglantilari:", csvler)
for u in csvler:
    u = u.replace("&amp;", "&")
    if u.startswith("/"):
        u = "https://www.cashmarket.deutsche-boerse.com" + u
    print("==", u)
    d = requests.get(u, headers=UA, timeout=60)
    print("  HTTP", d.status_code, len(d.content), d.headers.get("content-type"), d.headers.get("last-modified"))
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            t = d.content.decode(enc)
            print("  kodlama:", enc)
            break
        except Exception:
            continue
    satir = t.splitlines()
    print("  satir sayisi:", len(satir))
    for s in satir[:6]:
        print("   ", s[:400])
    print("  ... son 6 satir:")
    for s in satir[-6:]:
        print("   ", s[:400])
    print("  2026'li satirlar:")
    for s in [s for s in satir if "2026" in s][:20]:
        print("   ", s[:400])

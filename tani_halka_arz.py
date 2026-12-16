"""GECICI tani (salt-okunur): Deutsche Boerse web listesi ve sirket detay sayfasi ham HTML'i (ayristirici yazmak icin). main'e alinmaz."""
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
KOK = "https://www.cashmarket.deutsche-boerse.com"
LISTE = KOK + "/cash-en/Data-Tech/statistics/New-Companies"

w = requests.get(LISTE, headers=UA, timeout=60)
w.encoding = "utf-8"
h = w.text
print("== A) hitsPerPage=50 secenegi (option value/href):")
for m in re.findall(r'<option[^>]*value="([^"]*hitsPerPage=50[^"]*)"', h)[:2]:
    print("  ", m[:120], "... uzunluk", len(m))
print("  sayfa 2 baglantisi:", [x[:160] for x in re.findall(r'href="([^"]*(?:page|Page|p=)[^"]*)"', h)[:4]])
bloklar = re.findall(r'<div class="teasable-search-result-container">.*?</div>\s*</div>\s*</div>', h, flags=re.S)
print("  sayfadaki giris sayisi (10/sayfa beklenir):", len(bloklar))
for b in bloklar[:10]:
    ad = re.search(r'search-result-description">([^<]+)<', b)
    tr = re.search(r'search-result-date">([^<]+)<', b)
    ln = re.search(r'href="([^"]+)" class="teasable-search-result-link"', b)
    print("   ", tr.group(1) if tr else None, "|", ad.group(1) if ad else None, "|", ln.group(1) if ln else None)

print("== B) detay sayfasi duz metin (ilgili bolum)")
import html as _h
for ad in ("SMAG", "Turbon", "AMG"):
    m = re.search(r'href="([^"]*New-Companies/[^"]*%s[^"]*)"' % ad, h)
    if not m:
        print("  bulunamadi:", ad)
        continue
    u = m.group(1)
    u = u if u.startswith("http") else KOK + u
    p = requests.get(u, headers=UA, timeout=60)
    p.encoding = "utf-8"
    tx = _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", p.text, flags=re.S))))
    i = tx.find("New Company")
    print("  --", ad, "HTTP", p.status_code, "i=", i)
    print("  ", tx[max(i - 250, 0):i + 2300])

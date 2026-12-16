"""GECICI tani (salt-okunur): Deutsche Boerse Primaermarkt - CSV tam basligi ve web listesinin (guncel) HTML yapisi. main'e alinmaz."""
import csv
import io
import re

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
KOK = "https://www.cashmarket.deutsche-boerse.com"
LISTE = KOK + "/cash-en/Data-Tech/statistics/New-Companies"

print("== A) CSV tam baslik ve ilk 2 satir (uzun alanlar kisaltilmis)")
r = requests.get(LISTE + "/downloads-primary-market-statistics", headers=UA, timeout=60)
u = re.findall(r'href="([^"]+\.csv[^"]*)"', r.text, re.I)[0]
d = requests.get(u, headers=UA, timeout=60)
t = d.content.decode("cp1252")
rows = list(csv.reader(io.StringIO(t)))
print("  sutun sayisi:", len(rows[0]))
for i, h in enumerate(rows[0]):
    print(f"   [{i}] {h}  ->  ornek1={rows[1][i][:60]!r}  ornek2={rows[2][i][:60]!r}  ornek4={rows[4][i][:60]!r}")
tar = [x[13] for x in rows[1:] if len(x) > 13]
print("  en yeni 3 ilk islem gunu (CSV):", tar[:3], " toplam satir:", len(rows) - 1)
print("  tur dagilimi:", {k: sum(1 for x in rows[1:] if len(x) > 8 and x[8] == k) for k in sorted({x[8] for x in rows[1:] if len(x) > 8})})

print("== B) Web listesi (guncel) HTML yapisi")
w = requests.get(LISTE, headers=UA, timeout=60)
w.encoding = "utf-8"
h = w.text
i = h.find("Eurohold")
print("  Eurohold bulundu mu:", i >= 0)
print("  Eurohold cevresi HTML:", re.sub(r"\s+", " ", h[max(i - 1500, 0):i + 1200]))
lnk = re.findall(r'href="([^"]*(?:Companies|company|firma|unternehm)[^"]*)"', h, re.I)
print("  sirket baglantilari (ilk 12):", lnk[:12])
print("  sayfalama/hitsPerPage baglantilari (ilk 3):", re.findall(r'href="([^"]*hitsPerPage=50[^"]*)"', h)[:1])

print("== C) Bir sirket detay sayfasi (ilk sirket baglantisi)")
ilk = [l for l in lnk if "New-Companies/" in l and "downloads" not in l and "!search" not in l]
print("  aday:", ilk[:3])
if ilk:
    u2 = ilk[0].replace("&amp;", "&")
    u2 = u2 if u2.startswith("http") else KOK + u2
    p = requests.get(u2, headers=UA, timeout=60)
    p.encoding = "utf-8"
    tx = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.text))
    print("  detay HTTP", p.status_code, u2)
    print("  ISIN bulundu:", re.findall(r"\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b", tx)[:5])
    j = tx.find("ISIN")
    print("  ISIN cevresi:", tx[max(j - 300, 0):j + 400])

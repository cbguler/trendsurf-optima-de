"""Kaynak yoklamasi 3 (salt okunur): Bild robots.txt + RSL lisansi, Bundesanzeiger Almanca AGB tam metni, Zeit robots yasagi nedeni."""
import re
import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)", "Accept": "*/*"}


def duz(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def al(u):
    try:
        return requests.get(u, headers=H, timeout=40)
    except Exception as e:
        print("HATA", u, e)


print("===== BILD robots.txt (UA satirlari disindaki kurallar)")
r = al("https://www.bild.de/robots.txt")
satirlar = [s for s in r.text.splitlines() if not s.startswith("User-agent")]
print("\n".join(satirlar[:60]))
print("toplam UA satiri:", sum(s.startswith("User-agent") for s in r.text.splitlines()))
print("'User-agent: *' var mi:", "User-agent: *" in r.text)
print("\n===== BILD rsl.xml")
r = al("https://www.bild.de/rsl.xml")
print("HTTP", r.status_code)
print(r.text[:3500])
print("\n===== BUNDESANZEIGER Almanca yasal/AGB")
r = al("https://www.bundesanzeiger.de/pub/de/rechtliches")
print("HTTP", r.status_code)
t = duz(r.text)
print(t[:5000])
print("\n===== ZEIT robots.txt")
r = al("https://newsfeed.zeit.de/robots.txt")
print("HTTP", r.status_code, r.text[:600])
r = al("https://www.zeit.de/robots.txt")
print("zeit.de HTTP", r.status_code)
for s in r.text.splitlines():
    if re.search(r"newsfeed|Disallow: /$|\*", s):
        print(s)

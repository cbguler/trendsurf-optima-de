"""Gecici teshis: Bundesbank NSA HICP (BBDP1.M.DE.N.HVPI.C.A00000.I.A) ile ECB ICP endeksi 2025'te orantili mi? Veritabani yok."""
import requests

H = {"User-Agent": "trendsurf-diag"}
ecb = requests.get("https://data-api.ecb.europa.eu/service/data/ICP/M.DE.N.000000.4.INX?startPeriod=2025-01&format=csvdata", timeout=90, headers=H).text
bbk = requests.get("https://api.statistiken.bundesbank.de/rest/data/BBDP1/M.DE.N.HVPI.C.A00000.I.A?startPeriod=2024-01&format=csv", timeout=90, headers=H).text
print("BBK ham basi:", [x[:120] for x in bbk.splitlines()[:3]])
e = {}
satir = [s for s in ecb.splitlines() if s.strip()]
b = satir[0].split(",")
for s in satir[1:]:
    h = s.split(",")
    e[h[b.index("TIME_PERIOD")]] = float(h[b.index("OBS_VALUE")])
k = {}
for s in bbk.splitlines():
    h = s.split(";")
    if len(h) >= 2 and len(h[0]) == 7 and h[0][4] == "-":
        try:
            k[h[0]] = float(h[1].replace(",", "."))
        except ValueError:
            pass
print("ECB ay sayisi", len(e), "BBK ay sayisi", len(k), "BBK ilk-son", min(k), max(k))
print("ay      ECB(2015=100)  BBK      oran")
oranlar = []
for ay in sorted(e):
    if ay in k:
        o = e[ay] / k[ay]; oranlar.append(o)
        print(f"{ay}  {e[ay]:8.2f}  {k[ay]:8.2f}  {o:.5f}")
print("oran min/maks/ort:", round(min(oranlar), 5), round(max(oranlar), 5), round(sum(oranlar) / len(oranlar), 5))
print("BBK 2025 ortalamasi:", round(sum(v for a, v in k.items() if a.startswith("2025")) / 12, 3))
son = max(e)
print("2026 ay, BBK*oran(son ortak ay), yillik oran %")
oran = e[son] / k[son]
for ay in sorted(k):
    if ay > son:
        gecen = f"{int(ay[:4]) - 1}{ay[4:]}"
        print(ay, round(k[ay] * oran, 2), round((k[ay] / k[gecen] - 1) * 100, 2) if gecen in k else "-")

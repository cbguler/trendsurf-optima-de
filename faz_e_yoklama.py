"""Gecici: Yahoo gunluk mumlarinda 18 ve 21 Aralik 2026 eksik mi? Veritabanina baglanmaz."""
import collections, datetime as dt, time
import requests
import yahoo_ohlc as Y
S = {'CS': ['49Z', 'C43', 'BH3', 'UNP', '2BF', '41L', 'ABL', 'VHY', 'PA9', 'X06', 'AOR', 'CWC', 'DP4B', 'BZ4', 'SLW', 'VAD', 'RF6', 'ERCB', '185', 'AEU', 'CQD', '4AB', 'CDW', 'NRE', 'YO9', 'QIA', 'PNP', '0L8', 'GME'], 'ETC': ['BNQE', '4GLD', 'PPFB', 'B4NU', '42G4', 'BNQR', 'BNQD', 'BNQG', '8PSA', 'XSLR', '42GL', 'FNNA', '0GZG', 'GLDA', '3GLD', '8PSC', 'BNQP', 'SGS2', 'B4NE', 'BNQB', '4OIL', '0GZH', '0GZE', 'B4NL'], 'ETF': ['XDWU', 'UEFF', 'XIFE', 'EUNU', 'CEB6', 'XB0T', 'DX2D', 'VWCE', 'R8T', 'ULDE', 'EMSM', 'QYLE', 'ASRQ', 'MEEQ', 'PAIW', 'DIVE', 'JAGA', 'IS05', 'FLXD', 'XEYX', 'D6RI', 'FLRG', 'AMED', 'ETSZ', 'EIBX', 'IS02', 'VNRA', 'AVEU', 'SPYW'], 'ETN': ['3NFE', 'NXTX', 'FB3S', 'MOAL', 'ABN3', 'ORAI', 'ARMY', 'VGND', 'VRTS', 'TS3E', 'VDOT', '3AKE', 'NXTB', 'SNXE', 'GD3', '3JPN', 'NEAS', '2SCS', 'CILY', 'ETHC', 'URAI', '3TSC', 'XOM3', 'BTNA']}
H = {"User-Agent": Y.UA}
def al(sym, **p):
    r = requests.get(Y.CHART.format(sym=sym), params=p, headers=H, timeout=30)
    return r.json() if r.status_code == 200 else {"kod": r.status_code}
def ham(j):
    res = ((j.get("chart") or {}).get("result") or [None])[0]
    if not res: return None
    off = res["meta"].get("gmtoffset", 0); q = res["indicators"]["quote"][0]
    return {str(dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()): (q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i]) for i, t in enumerate(res.get("timestamp") or []) }
for m in ("5y", "2y", "1mo", "10d"):
    h = ham(al("XDWU.DE", range=m, interval="1d")) or {}
    print("XDWU", m, {k: v for k, v in h.items() if k >= "2026-12-15"})
for iv in ("1h", "15m"):
    h = al("XDWU.DE", range="10d", interval=iv); res = h["chart"]["result"][0]; c = collections.Counter()
    for t, x in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        c[(str(dt.datetime.fromtimestamp(t + 3600, dt.timezone.utc).date()), x is not None)] += 1
    print("XDWU", iv, dict(c))
G = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"]
for tur, L in S.items():
    n = 0; var = collections.Counter(); bos = collections.Counter(); kismi = collections.Counter(); ort = []
    for k in L:
        h = ham(al(k + ".DE", range="1mo", interval="1d")); time.sleep(0.25)
        if not h: continue
        n += 1
        for g in G:
            v = h.get(g)
            if v is None: var[g] += 1
            elif v[3] is None: bos[g] += 1
            elif None in v[:3]: kismi[g] += 1
        if any(h.get(g) is None or h[g][3] is None for g in ("2026-12-18", "2026-12-21")): ort.append(k)
    print(tur, "sembol", n, "| satir yok", dict(var), "| kapanis bos", dict(bos), "| yalniz A/Y/D bos", dict(kismi), "|", ort[:25])

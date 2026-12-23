"""Gecici: saatlikten kurulan gunluk mum, Yahoo'nun gercek gunluk mumuna ne kadar yakin? Veritabanina baglanmaz."""
import datetime as dt, time
import numpy as np, requests
import yahoo_ohlc as Y
S = {'CS': ['49Z', 'C43', 'BH3', 'UNP', '2BF', '41L', 'ABL', 'VHY', 'PA9', 'X06', 'AOR', 'CWC', 'DP4B', 'BZ4', 'SLW', 'VAD', 'RF6', 'ERCB', '185', 'AEU', 'CQD', '4AB', 'CDW', 'NRE', 'YO9', 'QIA', 'PNP', '0L8', 'GME'], 'ETC': ['BNQE', '4GLD', 'PPFB', 'B4NU', '42G4', 'BNQR', 'BNQD', 'BNQG', '8PSA', 'XSLR', '42GL', 'FNNA', '0GZG', 'GLDA', '3GLD', '8PSC', 'BNQP', 'SGS2', 'B4NE', 'BNQB', '4OIL', '0GZH', '0GZE', 'B4NL'], 'ETF': ['XDWU', 'UEFF', 'XIFE', 'EUNU', 'CEB6', 'XB0T', 'DX2D', 'VWCE', 'R8T', 'ULDE', 'EMSM', 'QYLE', 'ASRQ', 'MEEQ', 'PAIW', 'DIVE', 'JAGA', 'IS05', 'FLXD', 'XEYX', 'D6RI', 'FLRG', 'AMED', 'ETSZ', 'EIBX', 'IS02', 'VNRA', 'AVEU', 'SPYW'], 'ETN': ['3NFE', 'NXTX', 'FB3S', 'MOAL', 'ABN3', 'ORAI', 'ARMY', 'VGND', 'VRTS', 'TS3E', 'VDOT', '3AKE', 'NXTB', 'SNXE', 'GD3', '3JPN', 'NEAS', '2SCS', 'CILY', 'ETHC', 'URAI', '3TSC', 'XOM3', 'BTNA']}
H = {"User-Agent": Y.UA}
def al(sym, r, iv): 
    x = requests.get(Y.CHART.format(sym=sym), params={"range": r, "interval": iv}, headers=H, timeout=30); time.sleep(0.2)
    return x.json() if x.status_code == 200 else None
bugun = dt.date.today(); GER = [dt.date(2026, 12, d) for d in (14, 15, 16, 17, 22)]; BOS = [dt.date(2026, 12, 18), dt.date(2026, 12, 21)]
f = {k: [] for k in ("open", "high", "low", "close", "volume")}; dolu = kalan = 0
for tur, L in S.items():
    for k in L:
        j = al(k + ".DE", "1mo", "1d"); d = Y.ayristir(j) if j else None
        if d is None: continue
        h = al(k + ".DE", "3mo", "1h"); e = Y.saatlikten(h, GER)
        b = [x for x in Y.bos_gunler(j, bugun) if x in BOS]; y = Y.saatlikten(h, b)
        dolu += 0 if y is None else len(y); kalan += len(b) - (0 if y is None else len(y))
        if e is not None:
            m = d.merge(e, on="d", suffixes=("", "_s"))
            for c in f:
                if c == "volume": f[c] += [a - b_ for a, b_ in zip(m[c].fillna(0), m[c + "_s"])]
                else: f[c] += list(100 * (m[c + "_s"] / m[c] - 1))
for c, v in f.items():
    v = np.abs(np.array(v, float)); print(c, "n", len(v), "birebir %", round(100 * np.mean(v < (0.005 if c != "volume" else 0.5)), 1), "medyan", round(np.median(v), 4), "%95", round(np.quantile(v, .95), 3), "en cok", round(v.max(), 2))
print("bos gunler: doldurulan", dolu, "saatlik verisi de olmayan", kalan)
x = Y.getir("XDWU.DE", "5y"); print(x.tail(6).to_string())

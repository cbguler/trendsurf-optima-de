"""yahoo_ohlc.py: Yahoo'nun bos gonderdigi gunluk mumlarin saatlik veriden tamamlanmasi (ag yok)."""
import datetime as dt

import yahoo_ohlc as Y

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


D = dt.date


def ts(g, saat):
    return int(dt.datetime(g.year, g.month, g.day, saat, tzinfo=dt.timezone.utc).timestamp())


def yanit(satirlar):
    """[(zaman, o, h, l, c, v)] -> Yahoo bicimi (gmtoffset 3600)."""
    return {"chart": {"result": [{"meta": {"gmtoffset": 3600}, "timestamp": [x[0] for x in satirlar],
                                  "indicators": {"quote": [{k: [x[i + 1] for x in satirlar] for i, k in enumerate(("open", "high", "low", "close", "volume"))}]}}]}}


g17, g18, g19, g21, g22 = (D(2026, 12, x) for x in (17, 18, 19, 21, 22))
BOS = (None,) * 5
gunluk = yanit([(ts(g17, 8), 43.4, 43.9, 43.3, 43.8, 100), (ts(g18, 8), *BOS), (ts(g19, 8), *BOS), (ts(g21, 8), *BOS), (ts(g22, 8), 44.6, 44.7, 44.5, 44.7, 50)])
kontrol(Y.bos_gunler(gunluk, D(2026, 12, 23)) == [g18, g21], "bos gunler: hafta sonu ve dolu gun sayilmaz")
kontrol(Y.bos_gunler(gunluk, g21) == [g18] and Y.bos_gunler(gunluk, D(2027, 4, 1)) == [] and Y.bos_gunler(None, g21) == [], "bugun ve eski bosluk aranmaz, bozuk yanit bos")
saatlik = yanit([(ts(g17, 8), 1, 1, 1, 1, 1), (ts(g18, 9), 44.1, 44.4, 44.0, 44.2, 5), (ts(g18, 8), 43.9, 44.15, 43.8, 44.1, 7), (ts(g18, 10), None, None, None, None, None), (ts(g18, 11), 44.2, 44.3, 43.7, 44.25, None)])
ek = Y.saatlikten(saatlik, [g18, g21])
kontrol(ek.values.tolist() == [[g18, 43.9, 44.4, 43.7, 44.25, 12.0]], "saatlikten gunluk mum; saatlik verisi olmayan gun doldurulmaz")
df = Y.birlestir(Y.ayristir(gunluk), ek)
kontrol(df["d"].tolist() == [g17, g18, g22] and df["saatlik"].tolist() == [False, True, False] and df["close"].tolist()[0] == 43.8, "birlestirme: sira dogru, var olan gun degismez")
kontrol(not Y.birlestir(Y.ayristir(gunluk), None)["saatlik"].any(), "ek veri yoksa bosluk oldugu gibi kalir")
o = Y.kapanis_oturt(df, {g18: (44.5, 10265), g17: (1.0, 1)})
kontrol(o.loc[1, ["high", "low", "close", "volume"]].tolist() == [44.5, 43.7, 44.5, 10265.0] and o.loc[0, "close"] == 43.8 and df.loc[1, "close"] == 44.25, "kayitli kapanis yalniz tamamlanan muma islenir, kaynak tablo degismez")
kontrol(Y.kapanis_oturt(df, {}) is df and Y.tersle(df)["saatlik"].tolist() == [False, True, False], "kayit yoksa ayni; ters cevirme sutunu korur")


class R:
    def __init__(self, j, kod=200): self.j, self.status_code = j, kod
    def json(self): return self.j


import requests
istek = []


def sahte(u, params=None, **k):
    istek.append(params["interval"]); return R(gunluk) if params["interval"] == "1d" else S
requests.get = sahte
import os
os.environ.pop("EKRAN_DEMO", None)


class Bugun(dt.datetime):
    @classmethod
    def now(cls, tz=None): return cls(2026, 12, 23, 12, tzinfo=tz)


Y.dt = type("dt", (), {"datetime": Bugun, "date": dt.date, "timezone": dt.timezone})
S = R(saatlik); a = Y.getir("X.DE")
S = R(None, 500); b = Y.getir("X.DE")
kontrol(len(a) == 3 and len(b) == 2 and istek == ["1d", "1h"] * 2, "getir: bosluk varsa tek ek istek; o da olmazsa eski davranis")
# donmus gunluk seri (BBZA.DE, 26.12.2026): sonda ayni kapanis + hacim 0; saatlikte gercek islem varsa mumlar oradan kurulur
G0 = dt.date(2026, 11, 2)
def _seri(kuyruk, hacim=0.0):
    g = [G0 + dt.timedelta(days=i) for i in range(2 + kuyruk)]
    c = [32.0, 33.4] + [33.4] * kuyruk
    return Y.pd.DataFrame({"d": g, "open": c, "high": c, "low": c, "close": c, "volume": [500.0, 700.0] + [hacim] * kuyruk})
def _saat(gunler, hacim):
    ts = [int(dt.datetime(2026, 11, 2, 9, tzinfo=dt.timezone.utc).timestamp()) + 86400 * g + 3600 * s for g in gunler for s in (0, 1)]
    q = {k: [v] * len(ts) for k, v in (("open", 64.0), ("high", 65.0), ("low", 63.0), ("close", 64.5), ("volume", hacim))}
    return {"chart": {"result": [{"meta": {"gmtoffset": 0}, "timestamp": ts, "indicators": {"quote": [q]}}]}}
kontrol(Y.donuk_kuyruk(_seri(12)) == 12 and Y.donuk_kuyruk(_seri(9)) == 0 and Y.donuk_kuyruk(_seri(12, 5.0)) == 0, "donuk_kuyruk: 10+ gun ayni kapanis ve hacim 0; hacmi olan gercek gun sayilmaz")
a = Y.donuk_onar(_seri(12), _saat([2, 3, 13], 100))
kontrol(len(a) == 5 and a["donuk"].tolist() == [False, False, True, True, True] and a["close"].tolist()[1:] == [33.4, 64.5, 64.5, 64.5], "donuk_onar: gercek gunler korunur, saatlik verisi olmayan gun cizilmez")
b = Y.donuk_onar(_seri(12), _saat([2, 3], 0)); c = Y.donuk_onar(_seri(5), _saat([2, 3], 100)); e = Y.donuk_onar(_seri(12), {})
kontrol(all("donuk" not in x for x in (b, c, e)) and len(b) == 14, "donuk_onar: saatlikte islem yoksa / kuyruk kisaysa / yanit bossa seri degismez")
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

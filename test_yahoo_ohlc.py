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
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

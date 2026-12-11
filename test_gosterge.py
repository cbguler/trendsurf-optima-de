"""Faz 1 ekran - gosterge serileri ve Yahoo OHLC ayristirma testleri (ag ve veritabani gerekmez)."""
import datetime as dt

import numpy as np
import pandas as pd

import skor_motoru as S
import teknik_gosterge as TG
import yahoo_ohlc as YO

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


rng = np.random.default_rng(5)
for n in (30, 120, 400):
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.02, n))))
    ok(abs(TG.rsi_serisi(c).iloc[-1] - S.calc_rsi(c)) < 0.051, f"RSI serisinin son degeri skor motoruyla ayni (n={n})")
    m, sg, h = TG.macd_serisi(c)
    ok((round(float(m.iloc[-1]), 4), round(float(sg.iloc[-1]), 4)) == S.calc_macd(c), f"MACD serisinin son degeri skor motoruyla ayni (n={n})")
    a, o, u = TG.bollinger(c)
    ok(abs(float(o.iloc[-1]) - float(c.tail(20).mean())) < 1e-9 and float(a.iloc[-1]) < float(o.iloc[-1]) < float(u.iloc[-1]), f"Bollinger orta = 20 gun ortalamasi, alt < orta < ust (n={n})")
yukari = pd.Series(np.arange(1.0, 40.0))
ok(TG.rsi_serisi(yukari).iloc[-1] == 100.0 and TG.rsi_serisi(yukari).iloc[:13].isna().all(), "yalniz yukselen seride RSI 100; ilk 13 deger bos (Turkiye calc_rsi gibi ilk fark 0 sayilir)")

t0 = int(dt.datetime(2026, 12, 7, 8, 0, tzinfo=dt.timezone.utc).timestamp())
j = {"chart": {"result": [{"meta": {"gmtoffset": 3600}, "timestamp": [t0, t0 + 86400, t0 + 2 * 86400, t0 + 3 * 86400, t0 + 4 * 86400, t0 + 4 * 86400 + 60],
      "indicators": {"quote": [{"open": [10, 11, None, 12, 0, 13], "high": [11, 12, 12, 11, 0, 14], "low": [9, 10, 11, 13, 0, 12],
                                "close": [10.5, 11.5, 11.8, 12.5, 0, 13.5], "volume": [100, None, 300, 400, 0, 600]}]}}]}}
d = YO.ayristir(j)
ok(d is not None and list(d.columns) == YO.KOLONLAR, "ayristir: sutunlar")
ok(len(d) == 3, f"ayristir: bos (None) acilis, yuksek<dusuk ve sifir fiyatli satirlar atilir; kalan {len(d)}")
ok(d["d"].is_monotonic_increasing and d["d"].is_unique, "ayristir: tarihe gore artan ve tekil (ayni gunun tekrarinda sonuncusu)")
ok(float(d.iloc[-1]["close"]) == 13.5 and d.iloc[0]["d"] == dt.date(2026, 12, 7), "ayristir: son satir ve tarih (gmtoffset dikkate alinir)")
ok(pd.isna(d.iloc[1]["volume"]) and d.iloc[0]["volume"] == 100, "ayristir: eksik hacim NaN")
ok(YO.ayristir({}) is None and YO.ayristir({"chart": {"result": None, "error": {"code": "Not Found"}}}) is None, "ayristir: sonuc yoksa None")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

"""temettu_takvim saf fonksiyon testleri (ag/DB yok)."""
import datetime as dt
import sys

import temettu_takvim as T

s = [0, 0]


def ok(c, ad):
    s[1] += 1
    s[0] += bool(c)
    print("TAMAM" if c else "HATA ", ad)


def yanit(ex=None, pay=None, sd_ex=None):
    r = {"calendarEvents": {}, "summaryDetail": {}}
    if ex: r["calendarEvents"]["exDividendDate"] = ex
    if pay: r["calendarEvents"]["dividendDate"] = pay
    if sd_ex: r["summaryDetail"]["exDividendDate"] = sd_ex
    return {"quoteSummary": {"result": [r]}}


ok(T.ayristir(yanit({"raw": 1, "fmt": "2026-12-22"}, {"raw": 1, "fmt": "2027-01-10"})) == (dt.date(2026, 12, 22), dt.date(2027, 1, 10)), "ayristir: calendarEvents ex ve odeme (fmt)")
ok(T.ayristir(yanit(sd_ex={"raw": 1767225600, "fmt": "2026-01-05"})) == (dt.date(2026, 1, 5), None), "ayristir: summaryDetail yedeginden ex")
ok(T.ayristir(yanit({"raw": 1798761600}))[0] == dt.date(2026, 12, 31) or T.ayristir(yanit({"raw": 1798761600}))[0] == dt.date(2027, 1, 1), "ayristir: fmt yoksa epoch (UTC)")
ok(T.ayristir(yanit()) == (None, None), "ayristir: tarih yoksa (None, None)")
ok(T.ayristir({"quoteSummary": {"result": None}}) is None and T.ayristir(None) is None and T.ayristir({}) is None, "ayristir: bos yanit None")
b = dt.date(2026, 12, 15)
ok(T.secilecek(dt.date(2026, 12, 15), None, b) == (dt.date(2026, 12, 15), None), "secilecek: bugunku ex gelecek sayilir")
ok(T.secilecek(dt.date(2026, 12, 14), dt.date(2026, 12, 30), b) is None and T.secilecek(None, None, b) is None, "secilecek: gecmis/bos ex -> gelecek bilgisi yok")
ok(T.secilecek(dt.date(2026, 12, 20), dt.date(2026, 12, 10), b) == (dt.date(2026, 12, 20), None), "secilecek: ex'ten once odeme gunu atilir")
print(f"{s[0]}/{s[1]} TAMAM"); sys.exit(0 if s[0] == s[1] else 1)

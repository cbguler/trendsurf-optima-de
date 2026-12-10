"""Faz 1 - edgar_yukle ayristirma testleri (ag ve veritabani yok)."""
import datetime as dt
import edgar_yukle as E

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def f(end, val, form="10-Q", filed="2026-11-01", start=None):
    d = {"end": end, "val": val, "form": form, "filed": filed, "accn": "x", "fy": 2026, "fp": "Q3"}
    if start:
        d["start"] = start
    return d


j = {"facts": {
    "us-gaap": {
        "StockholdersEquity": {"units": {"USD": [f("2026-09-30", 100.0), f("2026-09-30", 100.0), f("2026-06-30", 90.0, "8-K"),
                                                 f("2010-12-31", 5.0, "10-K"), f("2026-12-31", None), f("2026-03-31", 80.0, "10-K", "2026-04-30")]}},
        "NetIncomeLoss": {"units": {"USD": [f("2026-09-30", 7.0, start="2026-07-01"), f("2025-12-31", 20.0, "10-K", "2026-02-01", "2025-01-01"),
                                            f("2026-09-30", 9.0)]}},
        "Revenues": {"units": {"USD": [f("2026-09-30", 1.0)]}},
    },
    "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [f("2026-10-20", 1000), f("2026-10-20", 500)]}}},
}}
s = E.ayikla(j, dt.date(2026, 12, 10))
ok(len(s) == 6, f"gecerli kayit sayisi 6 (ozkaynak 2 + net kar 2 + hisse 2; tekrar, 8-K, eski, bos, sureci olmayan net kar, yabanci kavram atilir), gelen {len(s)}")
ok(sum(1 for x in s if x[0] == 0) == 2, "ozkaynak: tekrar tekillesir, 8-K ve 2010 tarihli atilir")
ok(any(x[0] == 1 and x[2] == dt.date(2025, 1, 1) and x[3] == 20.0 for x in s), "net kar sureli deger baslangicla okunur")
ok(not any(x[0] == 1 and x[2] == E.SIFIR_TARIH for x in s), "baslangici olmayan net kar atilir")
ok(sorted(x[3] for x in s if x[0] == 2) == [500.0, 1000.0], "kapak hisse sayisi: iki sinif ayri satir")
ok(E.ayikla({}, dt.date(2026, 12, 10)) == [] and E.ayikla({"facts": None}, dt.date(2026, 12, 10)) == [], "bos / bozuk yanit bos liste")

h = E.cik_haritasi({"0": {"cik_str": 789019, "ticker": "MSFT", "title": "MICROSOFT CORP"},
                    "1": {"cik_str": 1067983, "ticker": "BRK-B", "title": "BERKSHIRE HATHAWAY INC"}, "2": {"x": 1}})
ok(h["MSFT"] == (789019, "MICROSOFT CORP") and len(h) == 2, "ticker haritasi okunur, bozuk kayit atlanir")
ok(E.cik_bul(h, "BRK.B")[0] == 1067983 and E.cik_bul(h, "msft")[0] == 789019 and E.cik_bul(h, "YOK") is None and E.cik_bul(h, None) is None,
   "ticker yazim varyantlari (BRK.B / BRK-B) bulunur")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

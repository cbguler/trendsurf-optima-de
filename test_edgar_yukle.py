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

import temel_yukle as T
bas = [(1652044, "Alphabet Inc.", T._norm("Alphabet Inc.")), (1067983, "BERKSHIRE HATHAWAY INC", T._norm("BERKSHIRE HATHAWAY INC")),
       (5, "Berkshire Hathaway Energy Co", T._norm("Berkshire Hathaway Energy Co")), (7, "Apple Inc.", T._norm("Apple Inc."))]
a = E.ad_adaylari("ALPHABET INC.CL.A DL-,00", bas)
ok([c[0] for c in a] == [1652044], "ad adaylari: ilk anlamli sozcukle bulunur")
ok([c[0] for c in E.ad_adaylari("BERKSHIRE HATHAWAY A DL", bas)] == [1067983, 5] and E.ad_adaylari("", bas) == [] and E.ad_adaylari("XQZ CORP", bas) == [],
   "ad adaylari: birden cok aday, bos ad ve bulunamayan ad")

ref = {"eq": {dt.date(2026, 9, 30): 100.0}, "ni": {dt.date(2025, 12, 31): [20.0, 19.0]}}
dv = [(0, dt.date(2026, 9, 30), E.SIFIR_TARIH, 100.2, dt.date(2026, 11, 1), "10-Q"),
      (0, dt.date(2026, 6, 30), E.SIFIR_TARIH, 100.0, dt.date(2026, 8, 1), "10-Q"),
      (1, dt.date(2025, 12, 31), dt.date(2025, 1, 1), 19.05, dt.date(2026, 2, 1), "10-K"),
      (1, dt.date(2026, 9, 30), dt.date(2026, 7, 1), 7.0, dt.date(2026, 11, 1), "10-Q")]
ok(E.eslesme_say(dv, ref) == 2, "finansal eslesme: ozkaynak (%0,5 icinde) + yillik net kar (iki Yahoo degerinden biri); ceyreklik net kar ve farkli tarih sayilmaz")
ok(E.eslesme_say(dv, {"eq": {dt.date(2026, 9, 30): 150.0}, "ni": {}}) == 0, "farkli degerler eslesme saymaz")

D = dt.date
q = [(D(2025, 12, 31), D(2025, 1, 1), 400.0, D(2026, 2, 10)), (D(2026, 9, 30), D(2026, 1, 1), 330.0, D(2026, 11, 5)),
     (D(2025, 9, 30), D(2025, 1, 1), 280.0, D(2025, 11, 5)), (D(2026, 9, 30), D(2026, 7, 1), 120.0, D(2026, 11, 5)),
     (D(2026, 6, 30), D(2026, 1, 1), 210.0, D(2026, 8, 5)), (D(2025, 12, 31), D(2025, 1, 1), 401.0, D(2026, 3, 1))]
r = E.ttm_hesapla(q)
ok(r is not None and r[0] == D(2026, 9, 30) and r[1] == 401.0 + 330.0 - 280.0 and r[2] == D(2026, 11, 5) and r[3] == "FY+YTD-YTDpy",
   f"TTM = son FY (yeniden bildirilen son deger) + YTD - onceki yil YTD; ilk bildirim tarihi: {r}")
ok(E.ttm_hesapla([(D(2025, 12, 31), D(2025, 1, 1), 400.0, D(2026, 2, 10))]) == (D(2025, 12, 31), 400.0, D(2026, 2, 10), "FY"),
   "son donem yillikse TTM = yillik deger")
ok(E.ttm_hesapla([(D(2026, 9, 30), D(2026, 1, 1), 330.0, D(2026, 11, 5))]) is None, "onceki yil YTD / onceki FY yoksa TTM yok")
ok(E.ttm_hesapla([]) is None and E.ttm_hesapla([(D(2026, 9, 30), D(2026, 6, 1), 5.0, D(2026, 11, 5))]) is None, "bos ya da tanimsiz sure: TTM yok")
q52 = [(D(2025, 9, 27), D(2024, 9, 29), 100.0, D(2025, 11, 1)), (D(2026, 6, 27), D(2025, 9, 28), 80.0, D(2026, 8, 1)),
       (D(2025, 6, 28), D(2024, 9, 29), 70.0, D(2025, 8, 1))]
r2 = E.ttm_hesapla(q52)
ok(r2 is not None and r2[1] == 100.0 + 80.0 - 70.0, f"52/53 haftalik takvim (birkac gun kayma) toleransi: {r2}")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

"""Faz 1 - temel_yukle.ayristir testleri (ag ve veritabani yok)."""
import datetime as dt
import temel_yukle as T

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def seri(tip, kayitlar):
    return {"meta": {"symbol": ["SAP.DE"], "type": [tip]}, tip: kayitlar}


def kayit(tarih, deger, span="12M", para="EUR"):
    return {"dataId": 1, "asOfDate": tarih, "periodType": span, "currencyCode": para, "reportedValue": {"raw": deger, "fmt": "x"}}


j = {"timeseries": {"result": [
    seri("annualNetIncome", [kayit("2024-12-31", 3.5e9), kayit("2025-12-31", 7.161e9)]),
    seri("quarterlyNetIncome", [kayit("2026-06-30", 1.0e9, "3M"), kayit("2026-09-30", 2.249e9, "3M"), kayit("2026-09-30", 2.249e9, "3M")]),
    seri("trailingNetIncome", [kayit("2026-09-30", 8.04e9, "TTM")]),
    seri("annualTotalAssets", [kayit("2025-12-31", None), kayit("2024-12-31", 6.0e10), {"asOfDate": "2023-12-31"}]),
    seri("annualFooBar", [kayit("2025-12-31", 1.0)]),
    {"meta": {"symbol": ["SAP.DE"], "type": ["annualGrossProfit"]}},
    seri("quarterlyStockholdersEquity", [kayit("2026-09-30", float("nan"), "3M")]),
]}}
s = T.ayristir(j)
anahtar = {(x[0], x[1], x[2]): x for x in s}
ni = T.KOD["NetIncome"]
ok(len(s) == 6, f"gecerli kayit sayisi 6 (yillik 2 + ceyreklik 2 tekil + TTM 1 + TotalAssets 2024; bos/NaN/bilinmeyen atilir), gelen {len(s)}")
ok(anahtar[(ni, "A", dt.date(2025, 12, 31))][5] == 7.161e9 and anahtar[(ni, "A", dt.date(2025, 12, 31))][4] == "EUR", "yillik deger ve para birimi")
ok((ni, "Q", dt.date(2026, 9, 30)) in anahtar and sum(1 for x in s if x[0] == ni and x[1] == "Q") == 2, "ayni donem tekrari tekillestirilir")
ok(anahtar[(ni, "T", dt.date(2026, 9, 30))][3] == "TTM", "TTM kaydi ptype=T, span=TTM")
ok((T.KOD["TotalAssets"], "A", dt.date(2024, 12, 31)) in anahtar and (T.KOD["TotalAssets"], "A", dt.date(2025, 12, 31)) not in anahtar,
   "reportedValue bos olan kayit atlanir, digeri alinir")
ok(not any(x[0] == T.KOD["StockholdersEquity"] for x in s), "NaN deger atlanir")
ok(T.ayristir({}) == [] and T.ayristir({"timeseries": {"result": None}}) == [], "bos / bozuk yanit bos liste verir")
ok(len(set(T.KALEMLER)) == len(T.KALEMLER) and T.KALEMLER[0] == "TotalRevenue" and T.KALEMLER[3] == "GrossProfit",
   "kalem kodlari tekil ve sira korunmus (yalniz sona eklenir)")
# --- ana borsa eslestirme yardimcilari
ok(T.isim_uyumlu("SIKA AG  NAM.     SF 0,01", "SIKA N") and T.isim_uyumlu("THE VITA COCO CO.INC.-,01", "The Vita Coco Company, Inc."),
   "isim uyumu: Sika / Vita Coco")
ok(T.isim_uyumlu("M+T BANK           DL-,50", "M&T Bank Corporation") and T.isim_uyumlu("GARTNER INC. DL -,0005", "Gartner, Inc."),
   "isim uyumu: M+T Bank, Gartner")
ok(not T.isim_uyumlu("PRIMORIS SERVICES CORP.", "Apple Inc.") and not T.isim_uyumlu("", "Apple Inc."), "isim uyumsuzsa reddedilir")
adaylar = T.aday_sec([{"symbol": "NL0015435975.SG", "exchange": "STU", "quoteType": "EQUITY"},
                      {"symbol": "CPR.MI", "exchange": "MIL", "quoteType": "EQUITY"},
                      {"symbol": "CPR.DE", "exchange": "GER", "quoteType": "EQUITY"},
                      {"symbol": "CPR.F", "exchange": "FRA", "quoteType": "EQUITY"},
                      {"symbol": "XYZ", "exchange": "NMS", "quoteType": "ETF"}, {"exchange": "NMS", "quoteType": "EQUITY"}])
ok([q["symbol"] for q in adaylar] == ["CPR.MI"], "adaylar: Alman borsalari, ETF ve sembolsuz kayit elenir")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
assert all(SONUC)

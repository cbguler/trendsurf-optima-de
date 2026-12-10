"""Faz 1 - edgar_gecmis testleri (ag ve veritabani yok)."""
import datetime as dt
import edgar_gecmis as G

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


D = dt.date
eq = [(D(2026, 6, 30), 100.0, D(2026, 8, 5)), (D(2026, 6, 30), 101.0, D(2026, 11, 5)),   # sonraki bildirimde yeniden belirtilmis
      (D(2026, 9, 30), 110.0, D(2026, 11, 5)), (D(2026, 3, 31), 90.0, D(2026, 5, 6))]
h = G.ozkaynak_gecmisi(eq)
ok(h == [(D(2026, 3, 31), 90.0, D(2026, 5, 6)), (D(2026, 6, 30), 100.0, D(2026, 8, 5)), (D(2026, 9, 30), 110.0, D(2026, 11, 5))],
   "ozkaynak gecmisi: ilk bildirilen deger ve tarih, donem sonuna gore sirali")

# net kar: FY2025 (ilk bildirim 2026-02-10, sonradan duzeltilmis), 9M 2025, 9M 2026
ni = [(D(2025, 12, 31), D(2025, 1, 1), 400.0, D(2026, 2, 10)), (D(2025, 12, 31), D(2025, 1, 1), 420.0, D(2026, 11, 5)),
      (D(2025, 9, 30), D(2025, 1, 1), 280.0, D(2025, 11, 5)), (D(2026, 9, 30), D(2026, 1, 1), 330.0, D(2026, 11, 5)),
      (D(2024, 12, 31), D(2024, 1, 1), 350.0, D(2025, 2, 10)), (D(2024, 9, 30), D(2024, 1, 1), 250.0, D(2024, 11, 5))]
g = G.ttm_gecmisi(ni)
d = {x[0]: x for x in g}
ok(D(2025, 12, 31) in d and d[D(2025, 12, 31)][1] == 400.0 and d[D(2025, 12, 31)][2] == D(2026, 2, 10) and d[D(2025, 12, 31)][3] == "FY",
   f"FY donemi: ilk bildirimde bilinen deger (sonraki duzeltme 420 gorunmez): {d.get(D(2025, 12, 31))}")
ok(D(2025, 9, 30) in d and d[D(2025, 9, 30)][1] == 350.0 + 280.0 - 250.0 and d[D(2025, 9, 30)][3] == "FY+YTD-YTDpy",
   f"9 aylik donem: FY2024 + 9M2025 - 9M2024 = 380: {d.get(D(2025, 9, 30))}")
ok(D(2026, 9, 30) in d and d[D(2026, 9, 30)][1] == 420.0 + 330.0 - 280.0,
   f"2026 9 ay: o tarihte bilinen son FY (420, 05.11.2026'da duzeltilmis ayni gun bildirildi) + 330 - 280: {d.get(D(2026, 9, 30))}")
ok(all(x[2] >= x[0] for x in g), "yayim tarihi her zaman donem sonundan sonra")

# look-ahead: ilk donemin TTM'i sonraki doneme ait veriyi kullanmamali
ni2 = [(D(2025, 12, 31), D(2025, 1, 1), 400.0, D(2026, 2, 10)), (D(2024, 12, 31), D(2024, 1, 1), 350.0, D(2025, 2, 10)),
       (D(2025, 9, 30), D(2025, 1, 1), 280.0, D(2025, 11, 5)), (D(2024, 9, 30), D(2024, 1, 1), 250.0, D(2024, 11, 5))]
g2 = {x[0]: x for x in G.ttm_gecmisi(ni2)}
ni3 = ni2 + [(D(2026, 9, 30), D(2026, 1, 1), 999.0, D(2026, 11, 5))]
g3 = {x[0]: x for x in G.ttm_gecmisi(ni3)}
ok(all(g2[k] == g3[k] for k in g2), "look-ahead yok: sonradan eklenen veri onceki donemlerin TTM'ini degistirmez")
ok(G.ttm_gecmisi([]) == [] and G.ozkaynak_gecmisi([]) == [], "bos girdi bos cikti")

# veri hatasi: yayim tarihi donem sonundan once
ok(G.ozkaynak_gecmisi([(D(2021, 9, 30), 5.0, D(2021, 8, 9)), (D(2021, 6, 30), 4.0, D(2021, 8, 9))]) == [(D(2021, 6, 30), 4.0, D(2021, 8, 9))],
   "ozkaynak: yayim tarihi donem sonundan once olan satir atilir")
ok(G.ttm_gecmisi([(D(2021, 9, 30), D(2021, 1, 1), 5.0, D(2021, 8, 9))]) == [], "ttm: yayim tarihi donem sonundan once olan satir atilir")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

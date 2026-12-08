"""Faz 1 - fx_yukle.ayristir testleri (ag ve veritabani yok)."""
import datetime as dt
import fx_yukle as F

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


m = ("Date,USD,JPY,CYP,GBP,\n"
     "2026-12-07,1.0865,174.31,N/A,0.8367,\n"
     "2026-12-04,1.1,,N/A,0.84,\n"
     "1999-01-04,1.1789,133.73,0.58231,0.7111\n"
     "\n"
     "bozuk-tarih,1,2,3,4\n"
     "2026-12-03,abc,-5,0,0.85\n")
s, gun = F.ayristir(m)
k = {(x[0], x[1]): x[2] for x in s}
ok(gun == 4, f"gecerli tarihli satir sayisi 4 (bozuk tarih ve bos satir sayilmaz), gelen {gun}")
ok(k[(dt.date(2026, 12, 7), "USD")] == 1.0865 and k[(dt.date(2026, 12, 7), "GBP")] == 0.8367, "kur degerleri dogru okunur")
ok((dt.date(2026, 12, 7), "CYP") not in k and (dt.date(2026, 12, 4), "JPY") not in k, "N/A ve bos hucre atlanir")
ok((dt.date(1999, 1, 4), "CYP") in k, "eski tarih ve para birimi okunur")
ok((dt.date(2026, 12, 3), "USD") not in k and (dt.date(2026, 12, 3), "JPY") not in k and (dt.date(2026, 12, 3), "CYP") not in k
   and k[(dt.date(2026, 12, 3), "GBP")] == 0.85, "sayi olmayan, negatif ve sifir kur atlanir")
ok(len(s) == 10, f"toplam kur sayisi 10 (3+2+4+1), gelen {len(s)}")
for kotu in ("", "Tarih,USD\n2026-01-01,1\n", "Date,JPY\n2026-01-01,1\n"):
    try:
        F.ayristir(kotu)
        ok(False, "bozuk baslik ValueError vermeli")
    except ValueError:
        ok(True, f"bozuk baslik reddedilir ({kotu[:12]!r})")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

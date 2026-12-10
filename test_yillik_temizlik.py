"""Faz 1 - saklama kurali ve yillik temizlik testleri (ag ve veritabani yok)."""
import datetime as dt
import saklama as S
import yillik_temizlik as T

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


D = dt.date
ok(S.kesim_tarihi(D(2026, 12, 10)) == D(2016, 1, 1), "2026'da kesim 2016-01-01")
ok(S.kesim_tarihi(D(2027, 1, 1)) == D(2017, 1, 1), "yeni yilin ilk gunu: 2016 silinir, kesim 2017-01-01")
ok(S.kesim_tarihi(D(2026, 12, 31)) == D(2016, 1, 1), "yil sonunda hala 2016 (pencere 11 takvim yili)")
ok(S.kesim_tarihi(D(2028, 2, 29)) == D(2018, 1, 1), "artik yil gunu sorun cikarmaz")
ok(T.guvenli_mi(100, 1000) and T.guvenli_mi(400, 1000) and not T.guvenli_mi(401, 1000), "guvenlik siniri %40")
ok(T.guvenli_mi(0, 0), "bos tablo guvenli")
ar = T.yil_araliklari(D(1995, 3, 24), D(2016, 1, 1))
ok(len(ar) == 21 and ar[0] == (D(1995, 3, 24), D(1996, 1, 1)) and ar[-1] == (D(2015, 1, 1), D(2016, 1, 1)), "yil araliklari: 1995-2015, bosluk ve ust uste binme yok")
ok(all(ar[i][1] == ar[i + 1][0] for i in range(len(ar) - 1)), "ardisik araliklar bitisik")
ok(T.yil_araliklari(D(2016, 5, 1), D(2016, 1, 1)) == [], "silinecek yoksa aralik yok")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

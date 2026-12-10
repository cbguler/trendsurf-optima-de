"""Faz 1 - saklama kurali ve aylik temizlik testleri (ag ve veritabani yok)."""
import datetime as dt
import saklama as S
import aylik_temizlik as T

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


D = dt.date
ok(S.kesim_tarihi(D(2026, 12, 10)) == D(2016, 12, 1), "10.12.2026: kesim 2016-12-01 (Ocak-Kasim 2016 silinir)")
ok(S.kesim_tarihi(D(2027, 1, 1)) == D(2017, 1, 1), "01.01.2027: kesim 2017-01-01 (Aralik 2016 silinir)")
ok(S.kesim_tarihi(D(2027, 2, 1)) == D(2017, 2, 1), "01.02.2027: kesim 2017-02-01 (Ocak 2017 silinir)")
ok(S.kesim_tarihi(D(2027, 2, 1)) == S.kesim_tarihi(D(2027, 2, 2)) == S.kesim_tarihi(D(2027, 2, 28)), "ayni ay icinde kesim ayni (gecikmeli calisma sonucu degistirmez)")
ok(S.kesim_tarihi(D(2028, 2, 29)) == D(2018, 2, 1), "artik yil gunu sorun cikarmaz")
# ardisik aylar: kesim her ay tam bir ay ilerler
ok(all((S.kesim_tarihi(D(2027, m + 1, 1)) - S.kesim_tarihi(D(2027, m, 1))).days in (28, 29, 30, 31) for m in range(1, 12)), "kesim her ay tam bir ay ilerler")
ok(T.guvenli_mi(100, 1000) and T.guvenli_mi(400, 1000) and not T.guvenli_mi(401, 1000), "guvenlik siniri %40")
ok(T.guvenli_mi(0, 0), "bos tablo guvenli")
ar = T.yil_araliklari(D(1995, 3, 24), D(2016, 1, 1))
ok(len(ar) == 21 and ar[0] == (D(1995, 3, 24), D(1996, 1, 1)) and ar[-1] == (D(2015, 1, 1), D(2016, 1, 1)), "yil araliklari: 1995-2015, bosluk ve ust uste binme yok")
ok(all(ar[i][1] == ar[i + 1][0] for i in range(len(ar) - 1)), "ardisik araliklar bitisik")
ok(T.yil_araliklari(D(2016, 5, 1), D(2016, 1, 1)) == [], "silinecek yoksa aralik yok")
ok(T.yil_araliklari(D(2016, 1, 1), D(2016, 12, 1)) == [(D(2016, 1, 1), D(2016, 12, 1))], "kesim ayni yil icindeyse tek aralik (Ocak-Kasim 2016 silinir)")
ok(T.yil_araliklari(D(2016, 12, 1), D(2017, 1, 1)) == [(D(2016, 12, 1), D(2017, 1, 1))], "tek aylik silme (Aralik 2016)")
ok(T.yil_araliklari(D(2017, 1, 1), D(2017, 1, 1)) == [], "en eski = kesim: silinecek yok")
ar2 = T.yil_araliklari(D(2014, 3, 5), D(2016, 12, 1))
ok(ar2 == [(D(2014, 3, 5), D(2015, 1, 1)), (D(2015, 1, 1), D(2016, 1, 1)), (D(2016, 1, 1), D(2016, 12, 1))], "yillar arasi + yil ici kesim birlikte dogru bolunur")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

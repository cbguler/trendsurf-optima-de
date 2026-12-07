"""Faz 1 - fiyat_yukle.yahoo_ayristir ve ornekle testleri (ag ve veritabani yok)."""
import datetime as dt
import fiyat_yukle as F

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def ts(y, m, d, h=8):    # Xetra gunluk mum: yerel 09:00 (kis) = 08:00 UTC
    return int(dt.datetime(y, m, d, h, tzinfo=dt.timezone.utc).timestamp())


def yanit(para="EUR", borsa="XETRA", kapanis=None, hacim=None, zamanlar=None, olaylar=None):
    zamanlar = zamanlar or [ts(2026, 12, 3), ts(2026, 12, 4), ts(2026, 12, 7)]
    return {"chart": {"result": [{"meta": {"currency": para, "fullExchangeName": borsa, "exchangeName": "GER", "gmtoffset": 3600},
                                  "timestamp": zamanlar, "events": olaylar or {},
                                  "indicators": {"quote": [{"close": kapanis or [100.123456, None, 101.5],
                                                            "volume": hacim or [1000, 0, 2500]}]}}], "error": None}}


BUGUN = dt.date(2026, 12, 7)
s = F.yahoo_ayristir(yanit(), "EUR", BUGUN, True)
ok(s["durum"] == "ok" and [b[0] for b in s["bars"]] == [dt.date(2026, 12, 3), dt.date(2026, 12, 7)], "bos kapanis atlanir, tarihler dogru")
ok(s["bars"][0][1] == 100.1235 and s["bars"][0][2] == 1000, "kapanis 4 haneye yuvarlanir, hacim tamsayi")
s = F.yahoo_ayristir(yanit(), "EUR", BUGUN, False)
ok([b[0] for b in s["bars"]] == [dt.date(2026, 12, 3)], "kapanistan once bugunun yarim mumu atilir")
ok(F.yahoo_ayristir(yanit(para="USD"), "EUR", BUGUN, True)["durum"] == "mismatch", "para birimi farkli: yazilmaz")
ok(F.yahoo_ayristir(yanit(borsa="London"), "EUR", BUGUN, True)["durum"] == "mismatch", "borsa Xetra degil: yazilmaz")
ok(F.yahoo_ayristir({"chart": {"result": None, "error": {"code": "Not Found"}}}, "EUR", BUGUN, True)["durum"] == "no_data", "sonuc yok: no_data")
ok(F.yahoo_ayristir(yanit(kapanis=[None, None, None]), "EUR", BUGUN, True)["durum"] == "no_data", "tum kapanislar bos: no_data")
o = {"dividends": {"1": {"amount": 2.2, "date": ts(2026, 5, 20)}}, "splits": {"2": {"date": ts(2026, 6, 1), "numerator": 2, "denominator": 1}}}
s = F.yahoo_ayristir(yanit(olaylar=o), "EUR", BUGUN, True)
ok(s["dividends"] == [(dt.date(2026, 5, 20), 2.2)] and s["splits"] == [(dt.date(2026, 6, 1), 2.0, 1.0)], "temettu ve bolunme okunur")
ok(F.yahoo_ayristir(yanit(zamanlar=[ts(2026, 12, 3), ts(2026, 12, 4), ts(2026, 12, 8)]), "EUR", BUGUN, True)["bars"][-1][0] == dt.date(2026, 12, 3),
   "gelecek tarihli mum atilir")
ok(len(F.ornekle(list(range(1000)), 100)) == 100 and F.ornekle(list(range(10)), 0) == list(range(10)), "ornekleme: istenen adet / hepsi")
ok(F.ornekle(list(range(1000)), 4) == [0, 250, 500, 750], "ornekleme duzenli aralikli")

# --- hedef_mi: hangi enstruman bu calismada cekilir
D=dt.date
bu, dun = D(2026, 12, 7), D(2026, 12, 4)
ok(F.hedef_mi(None, bu, True, False), "durumu olmayan enstruman cekilir")
ok(not F.hedef_mi(("ok", dun, bu, True), bu, True, False), "bugun kapanistan sonra cekilmis ok: atlanir")
ok(F.hedef_mi(("ok", dun, bu, False), bu, True, False), "bugun kapanistan ONCE cekilmis, simdi kapanis sonrasi: tekrar cekilir")
ok(not F.hedef_mi(("ok", dun, bu, False), bu, False, False), "bugun cekilmis, kapanis henuz olmamis: atlanir")
ok(F.hedef_mi(("ok", dun, dun, True), bu, False, False), "onceki gun cekilmis ok: cekilir")
ok(not F.hedef_mi(("no_data", None, dun, True), bu, True, False), "no_data pazartesi disinda yeniden denenmez")
ok(F.hedef_mi(("no_data", None, dun, True), bu, True, True), "no_data pazartesi yeniden denenir")
ok(F.hedef_mi(("no_data", None, dun, True), bu, True, False, zorla=True), "FORCE_RETRY ile no_data her gun denenir")
ok(not F.hedef_mi(("mismatch", None, bu, True), bu, True, True), "mismatch ayni gun ikinci kez denenmez")
ok(F.hedef_mi(("rate_limited", None, bu, True), bu, True, False) and F.hedef_mi(("error", None, bu, True), bu, True, False),
   "error / rate_limited her zaman yeniden denenir")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
assert all(SONUC)

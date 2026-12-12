"""bitvavo_ohlc.ayristir ve pazar_adi birim testleri (ag gerekmez)."""
import bitvavo_ohlc as B

sayac = [0, 0]


def kontrol(ad, kosul):
    sayac[0 if kosul else 1] += 1
    print(("TAMAM " if kosul else "HATA  ") + ad)


kontrol("pazar_adi BITVAVO:BTC-EUR", B.pazar_adi("BITVAVO:BTC-EUR") == "BTC-EUR")
kontrol("pazar_adi borsa isini None", B.pazar_adi("DE0007164600") is None and B.pazar_adi(None) is None and B.pazar_adi("BITVAVO:") is None)
kontrol("bos/bozuk girdi None", B.ayristir([]) is None and B.ayristir("x") is None and B.ayristir(None) is None)
d = B.ayristir([[1797033600000, "10", "12", "9", "11", "2"], [1796947200000, "10", "8", "9", "11", "2"], [1796860800000, "1", "2", "0.5", "1.5", "3"], ["x"]])
kontrol("bozuk satirlar (yuksek<dusuk, hatali) atilir", d is not None and len(d) == 2)
kontrol("eskiden yeniye siralanir", list(d["d"]) == sorted(d["d"]))
kontrol("hacim EUR cirosuna cevrilir (adet x kapanis)", abs(float(d["volume"].iloc[-1]) - 22.0) < 1e-9)
kontrol("kolonlar", list(d.columns) == B.KOLONLAR)
print("\n%d/%d TAMAM" % (sayac[0], sum(sayac)))
raise SystemExit(1 if sayac[1] else 0)

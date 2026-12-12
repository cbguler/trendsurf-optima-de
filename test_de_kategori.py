"""de_kategori saf siniflandirma testleri."""
import de_kategori as K

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def kat(tur, grup, ad, para="EUR"):
    return K.kategori(tur, grup, ad, para)[0]


ok(kat("CS", None, "SAP SE O.N.") == "Hisse", "hisse")
ok(kat("CS", None, "ULTRA CLEAN HLDGS DL-,001") == "Hisse", "adinda 'ULTRA' gecen hisse kaldiracli sayilmaz")
ok(kat("CS", None, "SAP SE", "USD") is None, "EUR disi hisse alinmaz")
ok(kat("CRYPTO", None, "Bitcoin") == "Kripto", "kripto")
ok(kat("ETN", "X", "21SHARES BTC ETP") is None, "ETN alinmaz")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - PASSIV", "XTR.MSCI TAIWAN 1C") == "ETF", "hisse ETF'i")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - RENTEN", "ISHS CORP HGDEOA") == "Tahvil", "tahvil ETF'i (urun grubu RENTEN)")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - AKTIV", "JPM-EUR HY BD UE EOA") == "Tahvil", "aktif yonetilen tahvil ETF'i (ad kalibi)")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - AKTIV", "ACATIS EURO SHORT DURAT.") == "Tahvil", "'short duration' kaldiracli sayilmaz, tahvil")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - AKTIV", "ISHS3-EO CASH U.ETF EOA") == "Nakit", "EUR nakit ETF'i")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - RENTEN", "BNPPE-EUR OVERNIGHT EOA") == "Nakit", "EUR gecelik ETF'i (grup RENTEN olsa da Nakit)")
ok(K.kategori("ETF", "EXCHANGE TRADED FUNDS - RENTEN", "XTR.II USD OV.RATE SW. 1C")[0] is None, "USD gecelik ETF alinmaz")
ok(kat("ETF", "P", "XTR.SHORTDAX X2 DA.SW. 1C") is None and kat("ETF", "P", "AM.GRM.BD DLY(-2X)INV.UEA") is None, "kaldiracli/ters ETF alinmaz")
ok(kat("ETF", "P", "MUF-AMU.EOSTXX50 2XLEV.AC") is None, "2XLEV alinmaz")
ok(kat("ETC", "E", "WITR MET.SEC.Z07/UN.XAU") == "ETC" and kat("ETC", "E", "XTR P SILVER EUR 60") == "ETC", "altin ve gumus ETC'si")
ok(kat("ETC", "E", "WITR COM.SEC.Z06/UN.CORN") is None and kat("ETC", "E", "SGIS O.E. ETC WTI OIL") is None, "tarim/enerji ETC'si alinmaz")
ok(kat("ETF", "P", "ISHS-FOO", "USD") is None, "USD ETF alinmaz")
ok(kat("ETC", "E", "LEVERAGE SHARES -3GOLDETP") is None and kat("ETC", "E", "LEVERAGE SHARES 2XWTI ETP") is None, "kaldiracli altin/petrol ETC'si alinmaz")
ok(kat("ETF", "EXCHANGE TRADED FUNDS - RENTEN", "ISHS ULTRA EOA") == "Tahvil", "'ULTRA' (ultra kisa vadeli tahvil ETF'i) kaldiracli sayilmaz")
ok(K.maden_turu("DEUTSCHE BOERSE XETRA-GOLD") == "gold" and K.maden_turu("ISHARES PHYSICAL SILVER ETC") == "silver", "maden turu: altin, gumus")
ok(K.maden_turu("WISDOMTREE PHYSICAL PLATINUM") == "platinum" and K.maden_turu("XPD PALLADIUM ETC") == "palladium", "maden turu: platin, paladyum")
ok(K.maden_turu("WT PHYSICAL PRECIOUS METALS") == "basket" and K.maden_turu("GOLD/SILVER BASKET ETC") == "basket", "maden turu: karma sepet")
ok(K.maden_turu("WTI CRUDE OIL ETC") is None and K.maden_turu(None) is None, "degerli maden degilse None")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

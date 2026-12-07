"""Faz 1 - evren_yukle.ayristir testleri (veritabani ve ag yok)."""
import evren_yukle as E

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


SUTUNLAR = list(E.GEREKLI_SUTUNLAR)


def satir(**kw):
    v = dict.fromkeys(SUTUNLAR, "")
    v.update(kw)
    return ";".join(v[s] for s in SUTUNLAR)


def dosya(*satirlar, tarih="07.12.2026"):
    return "\n".join(["Market:;XETR", f"Date Last Update:;{tarih}", ";".join(SUTUNLAR), *satirlar]) + "\n"


sap = satir(**{"Instrument": "SAP SE O.N.", "ISIN": "DE0007164600", "Instrument ID": "100", "WKN": "716460", "Mnemonic": "SAP",
               "Instrument Type": "CS", "Instrument Status": "Active", "Product Assignment Group": "DAX1",
               "Product Assignment Group Description": "DAX", "Currency": "EUR", "Primary Market MIC Code": "XETR",
               "Liquidity Class": "1", "Regulatory Liquid Instrument": "Y", "First Trading Date": "1990-01-02"})
etf = satir(**{"Instrument": "ISHARES CORE MSCI WORLD", "ISIN": "IE00B4L5Y983", "Instrument ID": "200", "WKN": "A0RPWH",
               "Mnemonic": "EUNL", "Instrument Type": "ETF", "Instrument Status": "Active", "Currency": "EUR"})
etf_usd = satir(**{"Instrument": "ISHARES CORE MSCI WORLD", "ISIN": "IE00B4L5Y983", "Instrument ID": "201", "WKN": "A0RPWH",
                   "Mnemonic": "SPPW", "Instrument Type": "ETF", "Instrument Status": "Active", "Currency": "USD"})
tahvil = satir(**{"Instrument": "BUND 2030", "ISIN": "DE0001102500", "Instrument ID": "300", "Instrument Type": "BOND",
                  "Instrument Status": "Active", "Currency": "EUR"})
kimliksiz = satir(**{"Instrument": "X", "ISIN": "", "Instrument ID": "400", "Instrument Type": "CS", "Currency": "EUR"})
silinecek = satir(**{"Instrument": "ESKI AG", "ISIN": "DE000A0000001", "Instrument ID": "500", "Instrument Type": "CS",
                     "Instrument Status": "PendingDeletion", "Currency": "EUR", "Last Trading Date": "2026-12-03"})

tarih, toplam, k, atlanan = E.ayristir(dosya(sap, etf, etf_usd, tahvil, kimliksiz, silinecek))
ok(str(tarih) == "2026-12-07", f"liste tarihi okunur: {tarih}")
ok(toplam == 6, f"dosyadaki toplam kayit: {toplam}")
ok(sorted(k) == [100, 200, 201, 500], f"kapsamdaki kayitlar (hisse, ETF; tahvil ve kimliksiz disarida): {sorted(k)}")
ok(atlanan == {"BOND": 1, "kimliksiz": 1}, f"atlananlar raporlanir: {atlanan}")
ok(k[100]["name"] == "SAP SE O.N." and k[100]["country"] == "DE" and k[100]["regulatory_liquid"] is True
   and k[100]["liquidity_class"] == 1 and k[100]["first_trading_date"] == "1990-01-02", "hisse alanlari dogru")
ok(k[200]["isin"] == k[201]["isin"] and k[200]["currency"] == "EUR" and k[201]["currency"] == "USD",
   "ayni ISIN iki islem satiri: anahtar Instrument ID, para birimi ayri")
ok(k[200]["liquidity_class"] is None and k[200]["regulatory_liquid"] is None, "bos alanlar None")
ok(k[500]["status"] == "PendingDeletion" and k[500]["last_trading_date"] == "2026-12-03", "silinme bekleyen kayit durumuyla gelir")

for kotu, ad in [("Market:;XETR\nbozuk\na\nb\n", "ust bilgi yok"),
                 ("Market:;XETR\nDate Last Update:;07.12.2026\nA;B\n1;2\n", "sutunlar yok"),
                 ("Market:;XETR\nDate Last Update:;bugun\n" + ";".join(SUTUNLAR) + "\n" + sap + "\n", "tarih bozuk")]:
    try:
        E.ayristir(kotu)
        ok(False, f"bozuk dosya reddedilmeli: {ad}")
    except ValueError:
        ok(True, f"bozuk dosya reddedilir: {ad}")

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
assert all(SONUC)

from bafin_motoru import firma_adi, siniflandir, eslestir, norm, ad_jetonlari

# gercek BaFin RSS basliklari (11.12.2026 yoklamasindan)
assert firma_adi("C24 Bank GmbH: Bafin ordnet erneut Beseitigung von Mängeln bei der Geldwäscheprävention an") == "C24 Bank GmbH"
assert firma_adi("„Schneller, höher, stärker“") == ""
assert siniflandir("pellegrincorp(.)com: Bafin warnt vor Website")[0] == "BILGI"
assert siniflandir("C24 Bank GmbH: Bafin ordnet erneut Beseitigung von Mängeln bei der Geldwäscheprävention an")[0] == "ORTA"
assert siniflandir("Grüngold AG: Zins- und Kapitalrückzahlungen von Vermögensanlagen stark gefährdet")[0] == "AGIR"
assert siniflandir("Volksbank BRAWO eG: Bafin ordnet Sicherstellung der ordnungsgemäßen Geschäftsorganisation an")[0] == "ORTA"
assert siniflandir("Online-Banking: Informationsblatt der EBA gibt praktische Tipps")[0] == "BILGI"
assert siniflandir("Haushaltsplan der Bafin 2027")[0] == "BILGI"
assert siniflandir("DEUTZ AG: Bafin verhängt Bußgeld wegen Verstoßes gegen Ad-hoc-Publizität")[0] == "ORTA"
assert siniflandir("Allgemeinverfügung: Verbot von Leerverkäufen in Aktien der X AG")[0] == "AGIR"

assert norm("Müller & Söhne GmbH") == "mueller & soehne gmbh"
assert ad_jetonlari("DEUTZ AG O.N.", hisse_eki_at=True) == ["deutz"]
assert ad_jetonlari("DEUTSCHE BANK AG NA O.N.", hisse_eki_at=True) == ["deutsche", "bank"]
ens = [(1, "DEUTZ AG O.N."), (2, "DEUTSCHE BANK AG NA O.N."), (3, "DEUTSCHE POST AG NA"), (4, "VOLKSWAGEN AG ST O.N."), (5, "VOLKSWAGEN AG VZO O.N.")]
assert eslestir("DEUTZ AG", ens) == {"durum": "tek", "idler": [1]}
assert eslestir("Deutsche Bank AG", ens) == {"durum": "tek", "idler": [2]}
assert eslestir("Volkswagen AG", ens) == {"durum": "coklu", "idler": [4, 5]}
assert eslestir("Deutsche", ens)["durum"] == "coklu"      # kisa ad yine de eslesir ama 'coklu': insan dogrular
assert eslestir("AG", ens)["durum"] == "yok"
assert eslestir("Bank", ens)["durum"] == "yok"            # eslesen enstruman yok
assert eslestir("C24 Bank GmbH", ens)["durum"] == "yok"
print("test_bafin_motoru: tamam")

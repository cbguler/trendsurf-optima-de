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
# gercek veri dersleri (rapor 11.12.2026)
assert siniflandir("Partners Group Holding AG: Bafin warnt vor Anbieter und weist auf Identitätsmissbrauch zu Lasten von Partners Group hin") == ("BILGI", "tuketici_uyarisi")
assert siniflandir("MetLife Investment Management GmbH: Bafin warnt vor Identitätsmissbrauch")[1] == "tuketici_uyarisi"
assert siniflandir("Hypoport SE: Bafin stellt Fehler im Konzernabschluss fest")[0] == "ORTA"
assert siniflandir("Dermapharm Holding SE: Fehlerbekanntmachung für den Konzernabschluss")[0] == "ORTA"
assert siniflandir("Energiekontor AG: Bafin prüft Abschlüsse und Lageberichte") == ("BILGI", "pruefung_eingeleitet")
assert siniflandir("Deutsche Bank Aktiengesellschaft: Bafin setzt Geldbußen fest")[0] == "ORTA"
assert siniflandir("FCR Immobilien Aktiengesellschaft: Bafin setzt Geldbuße fest")[0] == "ORTA"
assert siniflandir("VIVAT Investment GmbH: Bafin ordnet Einstellung und Abwicklung des Einlagengeschäfts an")[0] == "AGIR"
assert firma_adi("Bafin warnt erneut vor Plattformreihe: „Automatisierter Handel mit KI“") == ""
assert firma_adi("Bafin-Aufsichtsmitteilung: Erhöhte Risiken bei Wohnimmobilienfinanzierungen") == ""
assert eslestir("Deutsche Bank Aktiengesellschaft", ens)["durum"] == "tek"
assert firma_adi("Amundi S. A.: Bafin setzt Geldbuße fest") == "Amundi S.A." and eslestir("Amundi S.A.", [(7, "AMUNDI S.A. EO 2,50")]) == {"durum": "tek", "idler": [7]}      # gercek baslik 11.11.2026
print("test_bafin_motoru: tamam")

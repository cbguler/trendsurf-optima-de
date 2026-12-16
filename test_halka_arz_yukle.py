"""halka_arz_yukle.py ayristirici testleri (Deutsche Borse sayfalarindan alinan GERCEK metin/HTML ornekleriyle; ag cagrisi yok)."""
import datetime as dt

import halka_arz_yukle as H

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


SMAG = ("<html><body><h1>SMAG Mobile Antenna Masts AG</h1> Description New Company (Regulated Unofficial Market) Transparency Standard on First Quotation Scale "
        "Transaction Type New Issue Supersector Industrials Sector Industrial Subsector Heavy Machinery Country Germany Symbol 1SMA First Trading Day Jul 13, 2026 "
        "ISIN DE000A42FR12 Class *** without par value Offering Period Jul 02, 2026 - Jul 08, 2026 Issuing Method Bookbuilding Procedure Bookbuilding Range € 46.00 - 54.00 "
        "Subscription Price € 46.00 First Price € 35.00 Leading Underwriter Cantor Fitzgerald Europe Underwriter Sole Global Coordinator &amp; Sole Bookrunner: Cantor Fitzgerald Europe "
        "Placement Volume excl. Greenshoe € 112,700,000.00 Placement Volume in Shares excl. Greenshoe 2,450,000 Placement Volume incl. Greenshoe € 129,605,000.00 "
        "Placement Volume of Executed Greenshoe Placement Volume of New Shares 650,000 Placement Volume of Existing Shares 2,167,500 Greenshoe in Shares 367,500 "
        "Greenshoe Executed in Shares Priority Allocation n/a Allocation friends &amp; family 0.00 % Capital Stock / Shares on First Quotation 5,650,000 "
        "Total Market Cap on First Quotation € 197,750,000.00 Market Cap (Free Float) on First Quotation € 85,744,451.43 Free Float on First Quotation 43.36 % "
        "Change First Price compared to Issuing Price -23.91 % Further Information Number of Shares in Lockup Period Months Shares 6 3,200,000 "
        "Shareholder Structure on First Quotation Name Before IPO After IPO SMAG Group GmbH 100.00 % 56.64 % Free float 0.00 % 43.36 % Company Data Contacts &amp; Hotlines</body></html>")
TURBON = ("<html><body>Turbon AG Description New Company (Regulated Unofficial Market) Transparency Standard on First Quotation Geregelter Markt (SMAX) Transaction Type Listing/Introduction "
          "Supersector Industrials Sector Industrial Subsector Industrial Products &amp; Services Country Germany Symbol TUR First Trading Day Dec 09, 2026 ISIN DE0007504508 "
          "Class *** without par value Offering Period - Issuing Method Bookbuilding Range - Subscription Price First Price € 3.10 Leading Underwriter Underwriter &#160; "
          "Placement Volume excl. Greenshoe Placement Volume in Shares excl. Greenshoe Placement Volume incl. Greenshoe Placement Volume of Executed Greenshoe "
          "Placement Volume of New Shares Placement Volume of Existing Shares Greenshoe in Shares Greenshoe Executed in Shares Priority Allocation &#160; Allocation friends &amp; family "
          "Capital Stock / Shares on First Quotation 3,294,903 Total Market Cap on First Quotation € 10,214,199.30 Market Cap (Free Float) on First Quotation Free Float on First Quotation "
          "Change First Price compared to Issuing Price Further Information Company Data Contacts</body></html>")
AMG = ("<html><body>AMG Critical Materials N.V. Description New Company (Regulated Market) Transparency Standard on First Quotation Prime Standard Transaction Type Dual Listing "
       "Supersector Industrials Sector Industrial Subsector Industrial, Diversified Country Netherlands Symbol ADG First Trading Day Sep 30, 2026 ISIN NL0000888691 "
       "Class Registered shares with a par value Offering Period - Issuing Method Bookbuilding Range - Subscription Price First Price € 29.30 Leading Underwriter Underwriter &#160; "
       "Placement Volume excl. Greenshoe Placement Volume in Shares excl. Greenshoe Placement Volume incl. Greenshoe Placement Volume of Executed Greenshoe Placement Volume of New Shares "
       "Placement Volume of Existing Shares Greenshoe in Shares Greenshoe Executed in Shares Priority Allocation &#160; Allocation friends &amp; family Capital Stock / Shares on First Quotation 36,615,808 "
       "Total Market Cap on First Quotation € 1,072,843,174.40 Market Cap (Free Float) on First Quotation Free Float on First Quotation Change First Price compared to Issuing Price "
       "Further Information AMG is being listed on the Frankfurt Prime Standard via a dual listing; its primary listing in Amsterdam will remain in effect. There will be no capital increase or offering. "
       "Company Data Contacts &amp; Hotlines</body></html>")

d = H.detay_ayristir(SMAG)
kontrol(d["tur"] == "NI" and d["isin"] == "DE000A42FR12" and d["symbol"] == "1SMA" and d["country"] == "Germany", "SMAG: tur, ISIN, sembol, ulke")
kontrol(d["first_day"] == dt.date(2026, 7, 13) and d["offering_start"] == dt.date(2026, 7, 2) and d["offering_end"] == dt.date(2026, 7, 8), "SMAG: tarihler ve talep toplama donemi")
kontrol(d["sub_price"] == 46.0 and d["first_price"] == 35.0 and d["bb_low"] == 46.0 and d["bb_high"] == 54.0, "SMAG: arz fiyati, ilk fiyat, fiyat araligi")
kontrol(d["placement_excl"] == 112700000.0 and d["placement_incl"] == 129605000.0 and d["placement_shares"] == 2450000, "SMAG: arz hacmi")
kontrol(d["new_shares"] == 650000 and d["existing_shares"] == 2167500 and d["shares_first"] == 5650000, "SMAG: yeni/mevcut pay, sermaye")
kontrol(d["mcap_first"] == 197750000.0 and d["mcap_ff"] == 85744451.43 and d["free_float_pct"] == 43.36 and d["chg_vs_issue"] == -23.91, "SMAG: piyasa degeri, fiili dolasim, arza gore degisim")
kontrol(d["sector"] == "Industrial" and d["supersector"] == "Industrials" and d["subsector"] == "Heavy Machinery", "SMAG: sektor/ust sektor/alt sektor karismaz")
d = H.detay_ayristir(TURBON)
kontrol(d["tur"] == "LI" and d["isin"] == "DE0007504508" and d["first_price"] == 3.10 and d["sub_price"] is None and d["placement_excl"] is None, "Turbon: bos alanlar None (uydurma yok)")
kontrol(d["mcap_first"] == 10214199.30 and d["shares_first"] == 3294903 and d["subsector"] == "Industrial Products & Services", "Turbon: piyasa degeri, '&' cozulur")
kontrol(d["offering_start"] is None and d["bb_low"] is None and d["info"] is None, "Turbon: donem ve aralik yok -> None")
d = H.detay_ayristir(AMG)
kontrol(d["tur"] == "DL" and d["isin"] == "NL0000888691" and d["country"] == "Netherlands" and d["first_price"] == 29.30, "AMG: cift kote, yabanci ISIN")
kontrol(d["info"] and d["info"].startswith("AMG is being listed") and "Company Data" not in d["info"], "AMG: ek bilgi metni alinir, alt bilgi kesilir")
kontrol(H.detay_ayristir("<html>bos sayfa</html>") == {}, "ayristirilamayan sayfa -> {} (fail-safe)")
kontrol(H.detay_ayristir(SMAG.replace("DE000A42FR12", "XX")) ["isin"] is None, "gecersiz ISIN -> None")

LISTE = ('<div class="x"><div class="teasable-search-result-container"> <div class="search-result-content"> <div class="search-result-tagline-container"> '
         '<p class="search-result-date">Dec 09, 2026</p> <h2 class="search-result-tagline"> <div class="search-result-tagline"> Scale ( Listing/Introduction ) </div> </h2> </div> '
         '<div> <a href="/cash-en/Data-Tech/statistics/New-Companies/Turbon-AG-5833874" class="teasable-search-result-link"> <h4 class="search-result-description">Turbon AG</h4> </a>'
         '<p class="search-result-name"> Sector Industrial </p><p class="search-result-name"> First Price / Total Market Cap on 1st Quotation: € 3.10 / € 10,214,199.30 </p> </div> </div> </div>'
         '<div class="teasable-search-result-container"> <div class="search-result-content"> <div class="search-result-tagline-container"> '
         '<p class="search-result-date">Oct 28, 2026</p> <h2 class="search-result-tagline"> <div class="search-result-tagline"> Prime Standard ( New Issue ) </div> </h2> </div> '
         '<div> <a href="/cash-en/Data-Tech/statistics/New-Companies/tk-accelis-Group-AG-Co.-KGaA-5667494" class="teasable-search-result-link"> '
         '<h4 class="search-result-description">tk accelis Group AG &amp; Co. KGaA</h4> </a><p class="search-result-name"> Sector Industrial </p> </div> </div> </div></div>')
g = H.liste_ayristir(LISTE)
kontrol(len(g) == 2 and g[0]["ad"] == "Turbon AG" and g[0]["kayit_id"] == "5833874" and g[0]["tarih"] == dt.date(2026, 12, 9), "liste: giris sayisi, ad, kayit no, tarih")
kontrol(g[0]["segment"] == "Scale" and g[0]["tur"] == "LI" and g[1]["segment"] == "Prime Standard" and g[1]["tur"] == "NI", "liste: segment ve islem turu")
kontrol(g[1]["ad"] == "tk accelis Group AG & Co. KGaA" and g[1]["link"].startswith("https://www.cashmarket.deutsche-boerse.com/cash-en/"), "liste: '&amp;' cozulur, tam baglanti")
u = H.sayfa_50_adresi('<option value="/cash-en/Data-Tech/statistics/New-Companies/4090772!search?state=ABC-_&amp;hitsPerPage=50" > 50 </option>')
kontrol(u == "https://www.cashmarket.deutsche-boerse.com/cash-en/Data-Tech/statistics/New-Companies/4090772!search?state=ABC-_&hitsPerPage=50", "50'lik sayfa adresi")
kontrol(H.sayfa_50_adresi("<html></html>") is None, "50'lik secenek yoksa None")
kontrol(H.tarih("Jul 13, 2026") == dt.date(2026, 7, 13) and H.tarih("-") is None and H.tarih("") is None, "tarih ayristirma")
kontrol(H.sayi("€ 1,072,843,174.40") == 1072843174.40 and H.sayi("-23.91 %") == -23.91 and H.sayi("-") is None and H.sayi("") is None and H.sayi(None) is None, "sayi ayristirma")
print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

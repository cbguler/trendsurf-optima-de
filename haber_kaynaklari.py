"""Almanya uygulamasi haber ve duzenleyici kaynak listesi (YALNIZ VERI; bu dosya hicbir sey cekmez).
Yontem Turkiye haber_izleme.py ile ayni: ucretsiz RSS, canli test (GitHub Actions kosucusu, 11.12.2026), olu/engelli kaynak listeye girmez.
Alanlar: ad, url, dil, ulke, tur, mod.
  tur: 'gazete' | 'kamu_yayinci' | 'resmi' (duzenleyici/merkez bankasi)
  mod: 'tam'    -> baslik+ozet yapay zeka dogrulamasina girebilir (lisans/robots ile cakisma yoksa)
       'baslik' -> yalniz baslik ve baglanti gosterilir, yapay zekaya GONDERILMEZ (Bild: rsl.xml ai-input yasagi; Bahri karari 11.12.2026)
Her kaynagin ai-input durumu kaynak_yoklama4.py ile ayrica denetlenir; 'tam' kaynak orada yasak cikarsa 'baslik'a indirilir."""

KAYNAKLAR = [
    # --- Almanya, resmi (SPK/TCMB karsiligi)
    ("BaFin Massnahmen", "https://www.bafin.de/DE/service/rss/_function/RSS_Massnahmen.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("BaFin Presse", "https://www.bafin.de/DE/service/rss/_function/RSS_Presse.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("BaFin Aufsicht", "https://www.bafin.de/DE/service/rss/_function/RSS_Aufsicht.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("Bundesbank Reden und Interviews", "https://www.bundesbank.de/service/rss/de/633282/feed.rss", "de", "DE", "resmi", "tam"),
    ("Bundesbank Statistik Meldungen", "https://www.bundesbank.de/service/rss/de/633286/feed.rss", "de", "DE", "resmi", "tam"),
    ("EZB Basin", "https://www.ecb.europa.eu/rss/press.xml", "en", "EU", "resmi", "tam"),
    ("ESMA Haberler", "https://www.esma.europa.eu/rss.xml", "en", "EU", "resmi", "tam"),
    # --- Almanya, basin
    ("Handelsblatt Finanzen", "https://feeds.cms.handelsblatt.com/finanzen", "de", "DE", "gazete", "tam"),
    ("Tagesschau Wirtschaft", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "de", "DE", "kamu_yayinci", "tam"),
    ("DW Wirtschaft", "https://rss.dw.com/xml/rss-de-eco", "de", "DE", "kamu_yayinci", "tam"),
    ("FAZ Wirtschaft", "https://www.faz.net/rss/aktuell/wirtschaft/", "de", "DE", "gazete", "baslik"),
    ("Sueddeutsche Wirtschaft", "https://rss.sueddeutsche.de/rss/Wirtschaft", "de", "DE", "gazete", "tam"),
    ("Spiegel Wirtschaft", "https://www.spiegel.de/wirtschaft/index.rss", "de", "DE", "gazete", "tam"),
    ("Welt Wirtschaft", "https://www.welt.de/feeds/section/wirtschaft.rss", "de", "DE", "gazete", "baslik"),
    ("n-tv Wirtschaft", "https://www.n-tv.de/wirtschaft/rss", "de", "DE", "gazete", "baslik"),
    ("Focus Finanzen", "https://rss.focus.de/finanzen/", "de", "DE", "gazete", "tam"),
    ("Manager Magazin Finanzen", "https://www.manager-magazin.de/finanzen/index.rss", "de", "DE", "gazete", "tam"),
    ("Bild", "https://www.bild.de/feed/alles.xml", "de", "DE", "gazete", "baslik"),
    # --- Fransa
    ("Le Figaro Economie", "https://www.lefigaro.fr/rss/figaro_economie.xml", "fr", "FR", "gazete", "baslik"),
    ("Le Monde Economie", "https://www.lemonde.fr/economie/rss_full.xml", "fr", "FR", "gazete", "baslik"),
    ("Franceinfo Economie", "https://www.francetvinfo.fr/economie.rss", "fr", "FR", "kamu_yayinci", "baslik"),
    ("BFM Business", "https://www.bfmtv.com/rss/economie/", "fr", "FR", "gazete", "baslik"),
    # --- Ingiltere
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "en", "GB", "kamu_yayinci", "tam"),
    ("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "en", "GB", "gazete", "tam"),
    ("Guardian Business", "https://www.theguardian.com/uk/business/rss", "en", "GB", "gazete", "tam"),
    # --- ABD
    ("NPR Business", "https://feeds.npr.org/1006/rss.xml", "en", "US", "kamu_yayinci", "tam"),
    ("CNBC Markets", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "en", "US", "gazete", "baslik"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "en", "US", "gazete", "tam"),
    # --- Diger Avrupa
    ("Euronews", "https://www.euronews.com/rss", "en", "EU", "gazete", "tam"),
    ("RTE Business", "https://www.rte.ie/feeds/rss/?index=/news/business/", "en", "IE", "kamu_yayinci", "baslik"),
    ("Yle News", "https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS", "en", "FI", "kamu_yayinci", "tam"),
]

# Listeye ALINMAYANLAR (11.12.2026 canli test): Zeit (robots tum botlara yasak), Les Echos/France 24/finanzen.net (403), CBC (zaman asimi),
# Deutschlandfunk/Tagesspiegel/Yahoo Finance (404). Turkiye kurali: Yunanistan ve Israil kokenli kaynaklar kalici dislanir (listede yok).
DISLANAN = {
    "Zeit Wirtschaft": "robots.txt tum botlara yasak",
    "Les Echos": "HTTP 403", "France 24": "HTTP 403", "finanzen.net": "HTTP 403",
    "CBC Business": "zaman asimi", "Deutschlandfunk": "adres 404", "Tagesspiegel": "adres 404", "Yahoo Finance": "adres 404",
}

YASAK_ULKELER = {"GR", "IL"}


def yapay_zekaya_gidebilir(kayit) -> bool:
    return kayit[5] == "tam"

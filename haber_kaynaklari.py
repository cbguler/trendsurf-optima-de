"""Almanya uygulamasi haber ve duzenleyici kaynak listesi (YALNIZ VERI; bu dosya hicbir sey cekmez).
Yontem Turkiye haber_izleme.py ile ayni: ucretsiz RSS, canli test (GitHub Actions kosucusu, 11.12.2026), olu/engelli kaynak listeye girmez.
Alanlar: ad, url, dil, ulke, tur, mod.
  tur: 'gazete' | 'kamu_yayinci' | 'resmi' (duzenleyici/merkez bankasi)
  mod: 'tam'    -> baslik+ozet yapay zeka dogrulamasina girebilir (lisans/robots ile cakisma yoksa)
       'baslik' -> yalniz baslik ve baglanti gosterilir, yapay zekaya GONDERILMEZ (Bild: rsl.xml ai-input yasagi; Bahri karari 11.12.2026)
Her kaynagin ai-input durumu kaynak_yoklama4.py ile ayrica denetlenir; 'tam' kaynak orada yasak cikarsa 'baslik'a indirilir. Olcu HABERIN alan adidir, RSS'inki degil (22.12.2026: 7 kaynak bu yuzden indirildi)."""

KAYNAKLAR = [
    # --- Almanya, resmi (SPK/TCMB karsiligi)
    ("BaFin Massnahmen", "https://www.bafin.de/DE/service/rss/_function/RSS_Massnahmen.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("BaFin Presse", "https://www.bafin.de/DE/service/rss/_function/RSS_Presse.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("BaFin Aufsicht", "https://www.bafin.de/DE/service/rss/_function/RSS_Aufsicht.xml?nn=150166", "de", "DE", "resmi", "tam"),
    ("Bundesbank Reden und Interviews", "https://www.bundesbank.de/service/rss/de/633282/feed.rss", "de", "DE", "resmi", "tam"),
    ("Bundesbank Statistik Meldungen", "https://www.bundesbank.de/service/rss/de/633286/feed.rss", "de", "DE", "resmi", "tam"),
    ("EZB Basin", "https://www.ecb.europa.eu/rss/press.xml", "en", "EU", "resmi", "tam"),
    ("ESMA Haberler", "https://www.esma.europa.eu/rss.xml", "en", "EU", "resmi", "tam"),
    # --- Diger resmi (merkez bankalari ustu kurum ve Ingiltere Merkez Bankasi)
    ("Bank of England", "https://www.bankofengland.co.uk/rss/news", "en", "GB", "resmi", "tam"),
    ("BIS Basin", "https://www.bis.org/doclist/all_pressrels.rss", "en", "INT", "resmi", "tam"),
    # --- Almanya, basin
    ("Handelsblatt Finanzen", "https://feeds.cms.handelsblatt.com/finanzen", "de", "DE", "gazete", "baslik"),
    ("Tagesschau Wirtschaft", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "de", "DE", "kamu_yayinci", "baslik"),
    ("DW Wirtschaft", "https://rss.dw.com/xml/rss-de-eco", "de", "DE", "kamu_yayinci", "baslik"),
    ("FAZ Wirtschaft", "https://www.faz.net/rss/aktuell/wirtschaft/", "de", "DE", "gazete", "baslik"),
    ("Sueddeutsche Wirtschaft", "https://rss.sueddeutsche.de/rss/Wirtschaft", "de", "DE", "gazete", "baslik"),
    ("Spiegel Wirtschaft", "https://www.spiegel.de/wirtschaft/index.rss", "de", "DE", "gazete", "tam"),
    ("Welt Wirtschaft", "https://www.welt.de/feeds/section/wirtschaft.rss", "de", "DE", "gazete", "baslik"),
    ("n-tv Wirtschaft", "https://www.n-tv.de/wirtschaft/rss", "de", "DE", "gazete", "baslik"),
    ("Focus Finanzen", "https://rss.focus.de/finanzen/", "de", "DE", "gazete", "tam"),
    ("Manager Magazin Finanzen", "https://www.manager-magazin.de/finanzen/index.rss", "de", "DE", "gazete", "tam"),
    ("Bild", "https://www.bild.de/feed/alles.xml", "de", "DE", "gazete", "baslik"),
    ("ZDF heute Wirtschaft", "https://www.zdf.de/rss/zdf/nachrichten/wirtschaft", "de", "DE", "kamu_yayinci", "tam"),
    ("Deutschlandfunk Nachrichten", "https://www.deutschlandfunk.de/nachrichten-100.rss", "de", "DE", "kamu_yayinci", "tam"),
    ("WDR Wirtschaft", "https://www1.wdr.de/nachrichten/wirtschaft/uebersicht-wirtschaft-100.feed", "de", "DE", "kamu_yayinci", "baslik"),
    ("taz Oekonomie", "https://taz.de/Oekonomie/!p4610;rss/", "de", "DE", "gazete", "tam"),
    ("Tagesspiegel Wirtschaft", "https://www.tagesspiegel.de/contentexport/feed/wirtschaft", "de", "DE", "gazete", "tam"),
    # --- Isvicre ve Avusturya (Almanca)
    ("SRF Wirtschaft", "https://www.srf.ch/news/bnf/rss/1926", "de", "CH", "kamu_yayinci", "tam"),
    ("NZZ Wirtschaft", "https://www.nzz.ch/wirtschaft.rss", "de", "CH", "gazete", "tam"),
    ("Die Presse Wirtschaft", "https://www.diepresse.com/rss/Wirtschaft", "de", "AT", "gazete", "tam"),
    ("Der Standard Wirtschaft", "https://www.derstandard.at/rss/wirtschaft", "de", "AT", "gazete", "baslik"),
    ("ORF News", "https://rss.orf.at/news.xml", "de", "AT", "kamu_yayinci", "baslik"),
    # --- Fransa
    ("Le Figaro Economie", "https://www.lefigaro.fr/rss/figaro_economie.xml", "fr", "FR", "gazete", "baslik"),
    ("Le Monde Economie", "https://www.lemonde.fr/economie/rss_full.xml", "fr", "FR", "gazete", "baslik"),
    ("Franceinfo Economie", "https://www.francetvinfo.fr/economie.rss", "fr", "FR", "kamu_yayinci", "baslik"),
    ("BFM Business", "https://www.bfmtv.com/rss/economie/", "fr", "FR", "gazete", "baslik"),
    # --- Ingiltere
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "en", "GB", "kamu_yayinci", "baslik"),
    ("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "en", "GB", "gazete", "tam"),
    ("Guardian Business", "https://www.theguardian.com/uk/business/rss", "en", "GB", "gazete", "tam"),
    # --- ABD
    ("NPR Business", "https://feeds.npr.org/1006/rss.xml", "en", "US", "kamu_yayinci", "baslik"),
    ("CNBC Markets", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "en", "US", "gazete", "baslik"),
    # --- Diger Avrupa
    ("Euronews", "https://www.euronews.com/rss", "en", "EU", "gazete", "baslik"),
    ("Rapporteur", "https://www.rapporteur.com/feed/", "en", "EU", "gazete", "tam"),          # eski adi Euractiv (29.09.2026'da degisti)
    ("Irish Times Business", "https://www.irishtimes.com/arc/outboundfeeds/feed-business/?outputType=xml", "en", "IE", "gazete", "tam"),
    ("RTE Business", "https://www.rte.ie/feeds/rss/?index=/news/business/", "en", "IE", "kamu_yayinci", "baslik"),
    ("Yle News", "https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS", "en", "FI", "kamu_yayinci", "baslik"),
]

# Listeye ALINMAYANLAR (11.12.2026 canli test): Zeit (robots tum botlara yasak), Les Echos/France 24/finanzen.net (403), CBC (zaman asimi),
# Yahoo Finance (404). Turkiye kurali: Yunanistan ve Israil kokenli kaynaklar kalici dislanir (listede yok).
DISLANAN = {
    "Zeit Wirtschaft": "robots.txt tum botlara yasak",
    "Les Echos": "HTTP 403", "France 24": "HTTP 403", "finanzen.net": "HTTP 403",
    "MarketWatch": "robots.txt tum botlara yasak (22.12.2026)", "CBC Business": "zaman asimi", "Yahoo Finance": "adres 404",
}

YASAK_ULKELER = {"GR", "IL"}


def yapay_zekaya_gidebilir(kayit) -> bool:
    return kayit[5] == "tam"


# ---- 3 kaynak kurali (Bahri kararlari, 22.12.2026) ----
# Ulke olcutu: Freedom House 'Free' VE RSF 2026 puani >= 70. ABD: RSF 62,61 -> haber olarak listede kalir, dogrulama sayimina girmez.
ULKE_OLCUTU_DISI = {"US"}
# Ulkesi olcutu gecse de sayima girmeyen kaynaklar ve nedeni
SAYIM_DISI = {"Euronews": "editoryal bagimsizlik iddialari (Euractiv sorusturmasi, Subat 2026); iddiadir, kanitlanmis degil"}
# Ayni sahibe ait kaynaklar birlikte TEK dogrulama sayilir. Burada olmayan kaynak kendi basina bir gruptur.
SAHIP = {
    "Handelsblatt Finanzen": "Holtzbrinck Media (DvH)", "Tagesspiegel Wirtschaft": "Holtzbrinck Media (DvH)",
    "Spiegel Wirtschaft": "Spiegel-Gruppe", "Manager Magazin Finanzen": "Spiegel-Gruppe",
    "Welt Wirtschaft": "Axel Springer", "Bild": "Axel Springer",
    "Tagesschau Wirtschaft": "ARD", "WDR Wirtschaft": "ARD",
}
EN_AZ_KAYNAK = 3
# Bu desene uyan haber adresleri hic alinmaz. Tagesspiegel: '/dpa-...' ajans metnidir; robots.txt Google-Extended'a yasaklar ve dpa bagimsiz dogrulama sayilmaz.
# ZDF: akistaki video/belgesel/magazin baglantilari haber metni degildir. WDR: ses/podcast baglantilari.
ATLANAN_ADRES = {"Tagesspiegel Wirtschaft": r"/dpa-[^/]*\.html", "ZDF heute Wirtschaft": r"/video/", "WDR Wirtschaft": r"//www\.ardsounds\.de/"}

_KAYIT = {k[0]: k for k in KAYNAKLAR}


def sayim_turu(ad) -> str:
    """'resmi' (merkez bankasi/denetleyici: tek basina yeter), 'sayilir' (3 kaynaktan biri olabilir) veya 'sayilmaz'. Listede olmayan ad sayilmaz."""
    k = _KAYIT.get(ad)
    if k is None:
        return "sayilmaz"
    if k[4] == "resmi":
        return "resmi"
    if k[5] != "tam" or k[3] in ULKE_OLCUTU_DISI or ad in SAYIM_DISI:
        return "sayilmaz"
    return "sayilir"


def bagimsiz_kaynaklar(adlar) -> set:
    """Sayima giren kaynaklarin sahip gruplari (ayni sahip tek sayilir). Ajans metni ayrimi burada YOKTUR; Faz C2'de madde duzeyinde eklenir."""
    return {SAHIP.get(a, a) for a in adlar if sayim_turu(a) == "sayilir"}


def dogrulandi(adlar) -> bool:
    """Resmi bir kaynak varsa ya da en az EN_AZ_KAYNAK bagimsiz sahip varsa True."""
    adlar = set(adlar)
    return any(sayim_turu(a) == "resmi" for a in adlar) or len(bagimsiz_kaynaklar(adlar)) >= EN_AZ_KAYNAK

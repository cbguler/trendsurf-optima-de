"""Kaynak listesi tutarlilik testi (ag yok)."""
from urllib.parse import urlparse

from haber_kaynaklari import ATLANAN_ADRES, KAYNAKLAR, YASAK_ULKELER, DISLANAN, SAHIP, SAYIM_DISI, bagimsiz_kaynaklar, dogrulandi, sayim_turu, yapay_zekaya_gidebilir

adlar = [k[0] for k in KAYNAKLAR]
assert len(adlar) == len(set(adlar)), "ad tekrari"
assert len({k[1] for k in KAYNAKLAR}) == len(KAYNAKLAR), "adres tekrari"
for ad, url, dil, ulke, tur, mod in KAYNAKLAR:
    assert urlparse(url).scheme == "https", ad
    assert dil in {"de", "en", "fr"}, ad
    assert tur in {"gazete", "kamu_yayinci", "resmi"}, ad
    assert mod in {"tam", "baslik"}, ad
    assert ulke not in YASAK_ULKELER, f"yasak ulke: {ad}"
assert sum(k[4] != "resmi" for k in KAYNAKLAR) == 35 and sum(k[4] == "resmi" for k in KAYNAKLAR) == 9, "kaynak sayisi (35 haber, 9 resmi)"
bild = [k for k in KAYNAKLAR if k[0] == "Bild"][0]
assert not yapay_zekaya_gidebilir(bild), "Bild yapay zekaya gitmemeli"
welt = [k for k in KAYNAKLAR if k[0] == "Welt Wirtschaft"][0]
assert not yapay_zekaya_gidebilir(welt), "Welt rsl.xml ai-input yasagi: yapay zekaya gitmemeli"
assert not any(d.split()[0] in adlar for d in DISLANAN), "dislanan listede"
for ad in ("FAZ Wirtschaft", "n-tv Wirtschaft", "Le Figaro Economie", "Le Monde Economie", "Franceinfo Economie", "BFM Business", "CNBC Markets", "RTE Business",
           "WDR Wirtschaft", "Der Standard Wirtschaft", "ORF News", "Euronews",
           "Handelsblatt Finanzen", "Tagesschau Wirtschaft", "DW Wirtschaft", "Sueddeutsche Wirtschaft", "BBC Business", "NPR Business", "Yle News"):
    k = [x for x in KAYNAKLAR if x[0] == ad][0]
    assert not yapay_zekaya_gidebilir(k), f"{ad} baslik modunda olmali"
assert sum(yapay_zekaya_gidebilir(k) for k in KAYNAKLAR if k[4] != "resmi") == 14, "yapay zekaya gidebilen haber kaynagi sayisi"
import re
assert set(ATLANAN_ADRES) <= set(adlar), "ATLANAN_ADRES listede olmayan ad iceriyor"
zdf = ATLANAN_ADRES["ZDF heute Wirtschaft"]
assert re.search(zdf, "https://www.zdf.de/video/dokus/x-100.html") and not re.search(zdf, "https://www.zdfheute.de/wirtschaft/usa-kongress-100.html"), "ZDF video elemesi"
# 3 kaynak kurali
assert set(SAHIP) <= set(adlar) and set(SAYIM_DISI) <= set(adlar), "SAHIP/SAYIM_DISI listede olmayan ad iceriyor"
assert all(sayim_turu(a) == "resmi" for a in ("EZB Basin", "BaFin Presse", "Bank of England", "BIS Basin", "ESMA Haberler")), "resmi kaynak"
assert all(sayim_turu(a) == "sayilmaz" for a in ("Bild", "NPR Business", "MarketWatch", "Handelsblatt Finanzen", "CNBC Markets", "Euronews", "ORF News", "Bilinmeyen")), "sayilmayanlar"
assert dogrulandi(["EZB Basin"]) and not dogrulandi([]), "resmi kaynak tek basina yeter"
assert not dogrulandi(["Spiegel Wirtschaft", "Manager Magazin Finanzen", "taz Oekonomie"]), "ayni sahip tek sayilir"
assert bagimsiz_kaynaklar(["Handelsblatt Finanzen", "Tagesspiegel Wirtschaft"]) == {"Holtzbrinck Media (DvH)"}, "Holtzbrinck tek grup"
assert len(bagimsiz_kaynaklar(adlar)) == 13, "sayilabilen bagimsiz grup sayisi"
assert dogrulandi(["Spiegel Wirtschaft", "taz Oekonomie", "NZZ Wirtschaft"]), "uc bagimsiz sahip yeter"
assert not dogrulandi(["Spiegel Wirtschaft", "taz Oekonomie", "NPR Business", "Euronews", "Bild"]), "sayilmayanlar esigi doldurmaz"
print(f"haber kaynagi {sum(k[4] != 'resmi' for k in KAYNAKLAR)}, resmi {sum(k[4] == 'resmi' for k in KAYNAKLAR)}: tamam")

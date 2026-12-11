"""Kaynak listesi tutarlilik testi (ag yok)."""
from urllib.parse import urlparse

from haber_kaynaklari import KAYNAKLAR, YASAK_ULKELER, DISLANAN, yapay_zekaya_gidebilir

adlar = [k[0] for k in KAYNAKLAR]
assert len(adlar) == len(set(adlar)), "ad tekrari"
assert len({k[1] for k in KAYNAKLAR}) == len(KAYNAKLAR), "adres tekrari"
for ad, url, dil, ulke, tur, mod in KAYNAKLAR:
    assert urlparse(url).scheme == "https", ad
    assert dil in {"de", "en", "fr"}, ad
    assert tur in {"gazete", "kamu_yayinci", "resmi"}, ad
    assert mod in {"tam", "baslik"}, ad
    assert ulke not in YASAK_ULKELER, f"yasak ulke: {ad}"
assert 20 <= sum(k[4] != "resmi" for k in KAYNAKLAR) <= 30, "haber kaynagi sayisi 20-30 disinda"
bild = [k for k in KAYNAKLAR if k[0] == "Bild"][0]
assert not yapay_zekaya_gidebilir(bild), "Bild yapay zekaya gitmemeli"
welt = [k for k in KAYNAKLAR if k[0] == "Welt Wirtschaft"][0]
assert not yapay_zekaya_gidebilir(welt), "Welt rsl.xml ai-input yasagi: yapay zekaya gitmemeli"
assert not any(d.split()[0] in adlar for d in DISLANAN), "dislanan listede"
for ad in ("FAZ Wirtschaft", "n-tv Wirtschaft", "Le Figaro Economie", "Le Monde Economie", "Franceinfo Economie", "BFM Business", "CNBC Markets", "RTE Business"):
    k = [x for x in KAYNAKLAR if x[0] == ad][0]
    assert not yapay_zekaya_gidebilir(k), f"{ad} Google-Extended yasagi: baslik modunda olmali"
assert sum(yapay_zekaya_gidebilir(k) for k in KAYNAKLAR if k[4] != "resmi") == 14, "yapay zekaya gidebilen haber kaynagi sayisi"
print(f"haber kaynagi {sum(k[4] != 'resmi' for k in KAYNAKLAR)}, resmi {sum(k[4] == 'resmi' for k in KAYNAKLAR)}: tamam")

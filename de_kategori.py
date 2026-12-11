# -*- coding: utf-8 -*-
"""Almanya butce optimizasyonu: enstruman -> kategori (Turkiye'deki BIST/TEFAS/MADEN/KRIPTO karsiligi).

Kategoriler: Hisse (CS), ETF (hisse/karma ETF), Tahvil (tahvil ETF), Nakit (gecelik/nakit ETF; Turkiye'deki para piyasasi fonu karsiligi,
bos kalan dilimlerin gittigi yer), ETC (emtia/altin), Kripto (Bitvavo). ETN ve kaldiracli/ters urunler ile EUR disi islem goren
enstrumanlar optimizasyona ALINMAZ (kur cevrimi/capraz fiyat yasak). Saf fonksiyon: ag/veritabani yok.
Siniflandirma yalniz Xetra urun grubu ve ad kaliplarina dayanir; yanlis sinif ihtimali raporda orneklerle gosterilir."""
import re

KATEGORILER = ("Hisse", "ETF", "Tahvil", "Nakit", "ETC", "Kripto")

NAKIT_KALIBI = re.compile(r"overnight|\bcash\b|money market|geldmarkt|€STR|\bESTR\b|eonia|short[- ]?term (euro|eur)", re.I)
TAHVIL_KALIBI = re.compile(r"\bbond|\bbd\b|\bbds\b|govt|government|treasury|\bbund\b|gilt|schatz|anleihe|corp|aggregate|fixed income|\bhy\b|high yield|tips\b|inflation|iboxx|pfandbrief|covered", re.I)
KALDIRACLI_KALIBI = re.compile(r"\b(2|3|4|5)x\b|x(2|3|4|5)\b|lev(eraged|\.)?\b|\bshort\b|\binverse\b|-\s?[1-5]x|\bbear\b|\bultra\b|daily (short|inverse)", re.I)


def kaldiracli_mi(ad):
    return bool(KALDIRACLI_KALIBI.search(ad or ""))


def kategori(tur, urun_grubu, ad, para_birimi="EUR"):
    """(kategori | None, neden): None ise optimizasyona alinmaz ve neden nedir."""
    if tur == "CRYPTO":
        return "Kripto", ""
    if (para_birimi or "EUR") != "EUR":
        return None, "EUR disi para birimi"
    if tur == "ETN":
        return None, "ETN (karmasik/kaldiracli urunler dahil)"
    if kaldiracli_mi(ad):
        return None, "kaldiracli/ters urun"
    if tur == "CS":
        return "Hisse", ""
    if tur == "ETC":
        return "ETC", ""
    if tur == "ETF":
        g = (urun_grubu or "").upper()
        if NAKIT_KALIBI.search(ad or ""):
            return "Nakit", ""
        if "RENTEN" in g or TAHVIL_KALIBI.search(ad or ""):
            return "Tahvil", ""
        return "ETF", ""
    return None, "bilinmeyen tur"

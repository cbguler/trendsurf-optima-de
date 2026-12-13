# -*- coding: utf-8 -*-
"""Almanya butce optimizasyonu: enstruman -> kategori (Turkiye'deki BIST/TEFAS/MADEN/KRIPTO karsiligi).

Kategoriler: Hisse (CS), ETF (hisse/karma ETF), Tahvil (tahvil ETF), Nakit (gecelik/nakit ETF; Turkiye'deki para piyasasi fonu karsiligi,
bos kalan dilimlerin gittigi yer), ETC (emtia/altin), Kripto (Bitvavo). ETN ve kaldiracli/ters urunler ile EUR disi islem goren
enstrumanlar optimizasyona ALINMAZ (kur cevrimi/capraz fiyat yasak). Saf fonksiyon: ag/veritabani yok.
Siniflandirma yalniz Xetra urun grubu ve ad kaliplarina dayanir; yanlis sinif ihtimali raporda orneklerle gosterilir."""
import re

KATEGORILER = ("Hisse", "ETF", "Tahvil", "Nakit", "ETC", "Kripto", "Döviz")

NAKIT_KALIBI = re.compile(r"overnight|\bov\.?\s?rate|\bcash\b|money market|geldmarkt|€STR|\bESTR\b|eonia", re.I)
EUR_DISI_AD = re.compile(r"\b(DL|USD|GBP|CHF|JPY)\b|\bDL[A-Z]*\b|\bUSD\b", re.I)
DEGERLI_MADEN = re.compile(r"\bXAU\b|\bXAG\b|\bXPT\b|\bXPD\b|gold|silver|platin|pallad|precious|edelmetall|\bgld\b", re.I)
TAHVIL_KALIBI = re.compile(r"\bbond|\bbd\b|\bbds\b|govt|government|treasury|\bbund\b|gilt|schatz|anleihe|corp|aggregate|durat|fixed income|\bhy\b|high yield|tips\b|inflation|iboxx|pfandbrief|covered", re.I)
KALDIRACLI_KALIBI = re.compile(r"(?<![A-Za-z0-9])[2-5]x|(?<![A-Za-z0-9])x[2-5](?![A-Za-z0-9])|\blev(eraged|\.)?\b|\bshort\b(?! dur| term| matur)|short(dax|dow|mdax)|shdax|\binverse\b|-\s?[1-5]x|\bbear\b|leverage ?shares|(?<![A-Za-z0-9])-[1-5](?=[A-Za-z])|daily (short|inverse)", re.I)


MADEN_TURLERI = (
    ("gold", re.compile(r"\bXAU\b|gold|\bgld\b", re.I)),
    ("silver", re.compile(r"\bXAG\b|silver|silber", re.I)),
    ("platinum", re.compile(r"\bXPT\b|platin", re.I)),
    ("palladium", re.compile(r"\bXPD\b|pallad", re.I)),
)


def maden_turu(ad):
    """Degerli maden ETC adindan maden: gold, silver, platinum, palladium; birden cok maden ya da belirsizse basket; degerli maden degilse None."""
    ad = ad or ""
    if not DEGERLI_MADEN.search(ad):
        return None
    bulunan = [k for k, r in MADEN_TURLERI if r.search(ad)]
    return bulunan[0] if len(bulunan) == 1 else "basket"


def kaldiracli_mi(ad):
    return bool(KALDIRACLI_KALIBI.search(ad or ""))


def kategori(tur, urun_grubu, ad, para_birimi="EUR"):
    """(kategori | None, neden): None ise optimizasyona alinmaz ve neden nedir."""
    if tur == "CRYPTO":
        return "Kripto", ""
    if tur == "FX":                                  # EUR/XXX pariteleri: para birimi XXX'tir ama enstruman EUR ile ifade edilir (1 birim XXX = 1/kur EUR)
        return "Döviz", ""
    if (para_birimi or "EUR") != "EUR":
        return None, "EUR disi para birimi"
    if tur == "ETN":
        return None, "ETN (karmasik/kaldiracli urunler dahil)"
    if tur == "CS":
        return "Hisse", ""
    if kaldiracli_mi(ad):
        return None, "kaldiracli/ters urun"
    if tur == "ETC":
        if DEGERLI_MADEN.search(ad or ""):
            return "ETC", ""
        return None, "degerli maden disi emtia (enerji, tarim, endustriyel)"
    if tur == "ETF":
        g = (urun_grubu or "").upper()
        if NAKIT_KALIBI.search(ad or ""):
            if EUR_DISI_AD.search(ad or ""):
                return None, "EUR disi gecelik/nakit ETF"
            return "Nakit", ""
        if "RENTEN" in g or TAHVIL_KALIBI.search(ad or ""):
            return "Tahvil", ""
        return "ETF", ""
    return None, "bilinmeyen tur"

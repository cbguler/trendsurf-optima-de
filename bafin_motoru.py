"""BaFin duyurularinin saf mantigi (ag ve veritabani yok): firma adini basliktan cikarma, ad normallestirme, siddet siniflandirma, evrenle eslestirme.
Turkiye'deki kap_risk/spk_bulten_izleme yontemi: deterministik kural, uc seviye (AGIR/ORTA/BILGI), belirsizse insan onayi, hata durumunda fail-safe.
ONEMLI: kurallar BaFin basliklarindan (RSS) cikarildi ve ilk gercek veride DOGRULANMADI; bafin_izleme.py raporu bu yuzden her kaydi gosterir.
Bu modul skora DOKUNMAZ."""
import re
import unicodedata

# Seviyeler: AGIR (isleme/odeme kisiti, manipulasyon, yasak), ORTA (para cezasi, eksiklik giderme emri, resmi uyari), BILGI (digeri)
AGIR_KALIPLARI = [
    r"handelsaussetzung", r"aussetzung des handels", r"aussetzung der zulassung", r"handel .{0,20}ausgesetzt",
    r"leerverkauf.{0,30}(verbot|untersag)", r"allgemeinverf", r"marktmanipulation", r"insolvenz", r"moratorium",
    r"veraeusserungs- und zahlungsverbot", r"zahlungsverbot", r"abwicklung", r"sonderbeauftragt", r"stark gefaehrdet",
    r"strafanzeige", r"anordnung der aufloesung",
]
ORTA_KALIPLARI = [
    r"bussgeld", r"geldbusse", r"ordnet .{0,60}an", r"beseitigung von maengeln", r"verwarnung", r"ruege",
    r"verstoss", r"fehlerfeststellung", r"sicherstellung", r"untersagt",
    r"stellt fehler", r"fehlerbekanntmachung", r"fehler im (konzern)?abschluss", r"fehler in .{0,40}(abschluss|lagebericht)",
]
# Gercek veri (11.12.2026) dersi: 'Partners Group ...: Bafin warnt vor Anbieter ... Identitaetsmissbrauch' = firmanin ADINA baskasi yatirim sitesi acmis;
# firmaya yonelik onlem DEGIL. Bu tur basliklar BILGI/tuketici_uyarisi sayilir ve evrenle eslestirilmez.
TUKETICI_UYARISI = re.compile(r"warnt (erneut )?vor|identitaetsmissbrauch|identitaetsdiebstahl|jobangebot")
# Tuketici uyarisi: sahte yatirim siteleri. Borsa enstrumani ile ilgisi yok -> BILGI, eslestirme yapilmaz.
SAHTE_SITE = re.compile(r"\(\.\)|\.(com|net|org|io|de|eu|app|xyz|online|trade)\b|bafin warnt vor (website|internetseite|webseite)", re.I)

HUKUKI_SEKIL = {"AG", "SE", "GMBH", "KGAA", "KG", "OHG", "EG", "EV", "AKTIENGESELLSCHAFT", "CO", "&", "UG", "MBH", "PLC", "NV", "N.V.", "S.A.", "SA", "N.V", "S.A", "S.P.A", "SPA",
                "LTD", "INC", "CORP", "HOLDING", "GROUP", "GRUPPE"}
# Xetra enstruman adi son ekleri (hisse cinsi): bunlar firma adinin parcasi degil
HISSE_EKI = {"NA", "O.N.", "ON", "INH", "VZ", "VZO", "VORZ", "AKT", "EO", "DL", "SF", "NAMENS", "INHABER", "O.N", "ST", "STAMM", "RC", "REG", "ADR", "UNSP"}


def norm(metin) -> str:
    """Kucuk harf, umlaut/ß acilimi, aksan atma, noktalama sadelestirme."""
    s = str(metin or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9&\.\- ]+", " ", s).strip()


def firma_adi(baslik) -> str:
    """BaFin basligi 'Firma: aciklama' bicimindedir; ilk ': ' oncesi. Bicim yoksa bos."""
    t = str(baslik or "")
    if ": " not in t:
        return ""
    f = re.sub(r"\b([A-Z])\. (?=[A-Z]\.)", r"\1.", t.split(": ", 1)[0].strip())          # 'Amundi S. A.' -> 'Amundi S.A.'
    # 'Bafin-Aufsichtsmitteilung: ...', 'Bafin warnt erneut vor ...' gibi basliklar firma degildir
    return "" if norm(f).startswith("bafin") else f


def ad_jetonlari(ad, hisse_eki_at=False):
    j = [x for x in re.split(r"\s+", norm(ad)) if x]
    j = [x.strip(".-") for x in j]
    j = [x for x in j if x and x.upper() not in HUKUKI_SEKIL]
    if hisse_eki_at:
        while j and j[-1].upper() in HISSE_EKI:
            j.pop()
    return j


def siniflandir(baslik, ozet="") -> tuple:
    """-> (siddet, tur). Metin: baslik + ozet, norm uygulanmis. Sahte site uyarisi her zaman BILGI/'tuketici_uyarisi'."""
    ham = f"{baslik} {ozet}"
    m = norm(ham)
    if SAHTE_SITE.search(str(baslik)) or TUKETICI_UYARISI.search(norm(baslik)):
        return "BILGI", "tuketici_uyarisi"
    if re.search(r"bafin prueft", norm(baslik)):
        return "BILGI", "pruefung_eingeleitet"
    for k in AGIR_KALIPLARI:
        if re.search(k, m):
            return "AGIR", k
    for k in ORTA_KALIPLARI:
        if re.search(k, m):
            return "ORTA", k
    return "BILGI", "diger"


def eslestir(firma, enstrumanlar, en_cok=5) -> dict:
    """firma: basliktan cikan ad. enstrumanlar: [(instrument_id, name)] (yalniz hisseler).
    Kural: firma jetonlari, enstruman adi jetonlarinin (hukuki sekil ve hisse eki atilmis) BASINDAN eslesmeli ve tam kapsamali.
    Dondurur {'durum': 'yok'|'tek'|'coklu'|'belirsiz', 'idler': [...]}. 'belirsiz': firma tek kisa kelime veya cok fazla eslesme."""
    fj = ad_jetonlari(firma)
    if not fj or (len(fj) == 1 and len(fj[0]) < 4):
        return {"durum": "yok", "idler": []}
    idler = []
    for iid, ad in enstrumanlar:
        ej = ad_jetonlari(ad, hisse_eki_at=True)
        if len(ej) >= len(fj) and ej[:len(fj)] == fj:
            idler.append(iid)
    if not idler:
        return {"durum": "yok", "idler": []}
    if len(idler) > en_cok:
        return {"durum": "belirsiz", "idler": idler[:en_cok]}
    return {"durum": "tek" if len(idler) == 1 else "coklu", "idler": idler}


# siniflandir()'in dondurdugu kural (duzenli ifade) -> ekrandaki tur adi (de_i18n 'ba_tur_...'). Sira onemli: ilk eslesen.
_TUR_ANAHTAR = (("leerverkauf", "aciga_satis"), ("marktmanipulation", "manipulasyon"), ("insolvenz", "iflas"), ("moratorium", "odeme_yasagi"), ("zahlungsverbot", "odeme_yasagi"),
                ("stark_gefaehrdet", "odeme_riski"), ("gefaehrdet", "odeme_riski"), ("sonderbeauftragt", "ozel_gorevli"), ("strafanzeige", "suc_duyurusu"), ("abwicklung", "tasfiye"), ("aufloesung", "tasfiye"),
                ("aussetz", "islem_durdurma"), ("ausgesetzt", "islem_durdurma"), ("allgemeinverf", "genel_karar"), ("bussgeld", "para_cezasi"), ("geldbusse", "para_cezasi"),
                ("fehler", "bilanco_hatasi"), ("pruefung_eingeleitet", "inceleme"), ("verwarnung", "uyari"), ("ruege", "uyari"), ("tuketici", "tuketici_uyarisi"))


def tur_anahtari(tur) -> str:
    """Kayitli kural metni -> 'para_cezasi', 'bilanco_hatasi' ...; bilinmeyen kural 'onlem', kuralsiz duyuru 'diger'."""
    t_ = str(tur or "")
    if t_ in ("", "diger"):
        return "diger"
    return next((v for k, v in _TUR_ANAHTAR if k in t_), "onlem")

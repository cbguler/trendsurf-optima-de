"""Grafigi Yorumla: gorunen tarih araligi icin kurala dayali teknik ozet (Turkiye surumundeki _grafik_teknik_analiz / _grafik_yorumu_sablon'un karsiligi).
Saf pandas, Streamlit/ag/yapay zeka yok. Tum sayilar algoritmik hesaplanir, metin sabit sablondan uretilir (tr / de / en); hicbir sayi uydurulmaz.
Hesap (analiz) Turkiye ile BIREBIR aynidir (test_de_yorum.py ayni veride karsilastirir). Farklar: (1) fiyat bicimi kucuk fiyatlarda (kripto) daha cok ondalik gosterir,
(2) tarihler secilen dilde yazilir,
(3) metin, tepe/dip sirasi ya da ortalamalar kalip cumleyle celisince dogru cumleyi secer (Turkiye metni bu durumlarda yanlis soyluyor; 22.12.2026)."""
import numpy as np
import pandas as pd

AYLAR = {
    "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
}


def hazirla(df):
    """d/open/high/low/close/volume sutunlu DataFrame -> tarih indeksli High, Low, Close, Volume (Turkiye'deki hist bicimi). High/Low/Volume yoksa kapanisa / bosa duser."""
    if df is None or len(df) == 0 or "close" not in df.columns:
        return pd.DataFrame()
    h = pd.DataFrame({"Close": pd.to_numeric(df["close"], errors="coerce").to_numpy()}, index=pd.DatetimeIndex(pd.to_datetime(df["d"])))
    h["High"] = pd.to_numeric(df["high"], errors="coerce").to_numpy() if "high" in df.columns else h["Close"]
    h["Low"] = pd.to_numeric(df["low"], errors="coerce").to_numpy() if "low" in df.columns else h["Close"]
    h["Volume"] = pd.to_numeric(df["volume"], errors="coerce").to_numpy() if "volume" in df.columns else 0.0
    if "open" in df.columns:                 # mum formasyonlari icin (yalniz mum grafiginde var)
        h["Open"] = pd.to_numeric(df["open"], errors="coerce").to_numpy()
    return h.sort_index()


def dilimle(hist, bas=None, bit=None, gun=None):
    """Gorunen araligi secer. bas/bit (tarih) verilmisse o aralik (en az 5 satir), yoksa verinin son `gun` takvim gunu. Dondurur: (dilim, takvim_gunu)."""
    if hist is None or hist.empty:
        return hist, 0
    if bas is not None and bit is not None:
        d = hist.loc[pd.Timestamp(bas).normalize():pd.Timestamp(bit)]
        if len(d) >= 5:
            return d, max(int((pd.Timestamp(bit).normalize() - pd.Timestamp(bas).normalize()).days), 1)
    if gun:
        son = hist.index[-1]
        d = hist.loc[son - pd.Timedelta(days=int(gun)):]
        return d, int(gun)
    return hist, int((hist.index[-1] - hist.index[0]).days)


def analiz(hist):
    """Bir varligin OHLCV gecmisinden teknik analiz icin gereken TUM sayisal degerler. 20 gunden az veri varsa bos sozluk. (Turkiye _grafik_teknik_analiz ile ayni.)"""
    if hist is None or hist.empty or "Close" not in hist.columns:
        return {}
    pr = hist["Close"].dropna()
    if len(pr) < 20:
        return {}
    son_fiyat = float(pr.iloc[-1])
    ma20 = pr.rolling(20).mean()
    ma50 = pr.rolling(50).mean() if len(pr) >= 50 else None
    sonuc = {"son_fiyat": son_fiyat, "ma20": float(ma20.iloc[-1]), "ma50": float(ma50.iloc[-1]) if ma50 is not None and ma50.notna().iloc[-1] else None,
             "donem_gun_sayisi": int((pr.index[-1] - pr.index[0]).days) if len(pr) > 1 else 0}
    if ma50 is not None and ma50.notna().iloc[-1]:
        fark_simdi = ma20.iloc[-1] - ma50.iloc[-1]
        pencere = min(20, len(pr) - 50)
        kesisim_turu = None
        if pencere > 1:
            fark_serisi = (ma20 - ma50).tail(pencere)
            for i in range(1, len(fark_serisi)):
                onceki, simdiki = fark_serisi.iloc[i - 1], fark_serisi.iloc[i]
                if onceki < 0 and simdiki >= 0:
                    kesisim_turu = "golden_cross"
                elif onceki > 0 and simdiki <= 0:
                    kesisim_turu = "death_cross"
        sonuc["ma20_ma50_iliski"] = "MA20_USTUNDE_MA50" if fark_simdi > 0 else "MA20_ALTINDA_MA50"
        sonuc["son_kesisim"] = kesisim_turu
    else:
        sonuc["ma20_ma50_iliski"] = None
        sonuc["son_kesisim"] = None
    sonuc["fiyat_ma_ustunde"] = bool(son_fiyat > ma20.iloc[-1])

    pb = 10
    highs = hist["High"] if "High" in hist.columns else pr
    lows = hist["Low"] if "Low" in hist.columns else pr
    tepeler, dipler = [], []
    for i in range(pb, len(hist) - pb):
        if highs.iloc[i] == highs.iloc[i - pb:i + pb + 1].max():
            tepeler.append((hist.index[i], float(highs.iloc[i])))
        if lows.iloc[i] == lows.iloc[i - pb:i + pb + 1].min():
            dipler.append((hist.index[i], float(lows.iloc[i])))
    ustteki = [t for t in tepeler if t[1] > son_fiyat]
    ana_direnc = min(ustteki, key=lambda t: t[1]) if ustteki else (hist.index[-1], float(highs.max()))
    ikinci_direnc = next((t for t in sorted(tepeler, key=lambda t: -t[1]) if t[1] > ana_direnc[1]), None)
    altteki = [d for d in dipler if d[1] < son_fiyat]
    ana_destek = max(altteki, key=lambda d: d[1]) if altteki else (hist.index[-1], float(lows.min()))
    ikinci_destek = next((d for d in sorted(dipler, key=lambda d: d[1]) if d[1] < ana_destek[1]), None)
    sonuc["ana_direnc"] = {"tarih": str(ana_direnc[0].date()), "fiyat": ana_direnc[1]}
    sonuc["ikinci_direnc"] = {"tarih": str(ikinci_direnc[0].date()), "fiyat": ikinci_direnc[1]} if ikinci_direnc else None
    sonuc["ana_destek"] = {"tarih": str(ana_destek[0].date()), "fiyat": ana_destek[1]}
    sonuc["ikinci_destek"] = {"tarih": str(ikinci_destek[0].date()), "fiyat": ikinci_destek[1]} if ikinci_destek else None

    aralik = max(ana_direnc[1] - ana_destek[1], 0.0)
    if ikinci_direnc is not None:
        sonuc["yukari_kirilim_hedefi"] = {"fiyat": ikinci_direnc[1], "kaynak": "onceki_zirve"}
    elif aralik > 0:
        sonuc["yukari_kirilim_hedefi"] = {"fiyat": ana_direnc[1] + aralik, "kaynak": "olculu_hareket"}
    else:
        sonuc["yukari_kirilim_hedefi"] = None
    donem_dusuk = float(pr.min())
    if ikinci_destek is not None:
        sonuc["asagi_kirilim_hedefi"] = {"fiyat": ikinci_destek[1], "kaynak": "onceki_dip"}
    elif donem_dusuk < ana_destek[1]:
        sonuc["asagi_kirilim_hedefi"] = {"fiyat": donem_dusuk, "kaynak": "donem_dusugu"}
    else:
        sonuc["asagi_kirilim_hedefi"] = None

    def ikili(noktalar, tolerans=0.03):
        if len(noktalar) < 2:
            return None
        for i in range(len(noktalar) - 1, 0, -1):
            for j in range(i - 1, -1, -1):
                p1, p2 = noktalar[i][1], noktalar[j][1]
                if abs(p1 - p2) / max(p1, p2) < tolerans:
                    return (noktalar[j], noktalar[i])
        return None
    sonuc["ikili_dip"] = ikili(dipler)
    sonuc["ikili_tepe"] = ikili(tepeler)

    if "Volume" in hist.columns and hist["Volume"].fillna(0).sum() > 0:
        vol = hist["Volume"].fillna(0)
        ort20 = vol.rolling(20).mean()
        sonuc["hacim_guncel_ort20_orani"] = float(vol.iloc[-1] / ort20.iloc[-1]) if ort20.iloc[-1] > 0 else None
        sonuc["hacim_var"] = True
    else:
        sonuc["hacim_var"] = False
        sonuc["hacim_guncel_ort20_orani"] = None
    sonuc["donem_en_dusuk"] = {"tarih": str(pr.idxmin().date()), "fiyat": float(pr.min())}
    sonuc["donem_en_yuksek"] = {"tarih": str(pr.idxmax().date()), "fiyat": float(pr.max())}
    return sonuc


# ---------------------------------------------------------------- metin (sabit sablon; tr / de / en)
# {x} yer tutuculari .format ile doldurulur. Turkiye surumundeki Turkce metnin ayni yapisi; de/en ceviridir.
M = {
    "tr": dict(
        yetersiz="Bu varlık için yeterli geçmiş veri bulunmuyor (en az 20 günlük veri gerekir).",
        giris=("Teknik analizde kritik destek veya direnç seviyelerinin aşılması durumunda fiyatın izleyebileceği potansiyel hedef noktalarını belirlemek analizin temel unsurlarından biridir. "
               "Direnç kırılımlarında formasyon hedefleri, geçmiş zirveler veya ölçülü hareket (measured move) projeksiyonları yukarı yönlü hedef oluştururken; "
               "destek kırılımlarında ise alt hareketli ortalamalar ve önceki dip seviyeleri aşağı yönlü hedef olarak takip edilir."),
        baslik="**{ad} {gun} Günlük Grafik Analizi**",
        trend_yukari="Yükselen Trend", trend_asagi="Düşen Trend",
        trend_up=("**Trend Yapısı ({tr}):** {t_dip} tarihli ~{p_dip} {b} dip seviyesinden itibaren yükseliş kazanan {ad}, {t_zirve} tarihinde ~{p_zirve} {b} seviyesine kadar ivme kazanmıştır; güncel fiyat ~{p_son} {b}."),
        trend_down=("**Trend Yapısı ({tr}):** {t_zirve} tarihli ~{p_zirve} {b} zirve seviyesinden itibaren gerileyen {ad}, {t_dip} tarihinde ~{p_dip} {b} seviyesine kadar düşüş kaydetmiştir; güncel fiyat ~{p_son} {b}."),
        trend_up2=("**Trend Yapısı ({tr}):** {t_zirve} tarihli ~{p_zirve} {b} zirvesinden {t_dip} tarihli ~{p_dip} {b} dibine gerileyen {ad}, bu dipten sonra toparlanmaktadır; güncel fiyat ~{p_son} {b}."),
        trend_down2=("**Trend Yapısı ({tr}):** {t_dip} tarihli ~{p_dip} {b} dibinden {t_zirve} tarihli ~{p_zirve} {b} zirvesine yükselen {ad}, bu zirveden sonra gerilemektedir; güncel fiyat ~{p_son} {b}."),
        ma_celiski=("**Hareketli Ortalamalar (MA20 & MA50):** Kısa vadeli MA20 (~{ma20} {b}), orta vadeli MA50'nin (~{ma50} {b}) {iliski} seyretmektedir; bu görünüm {trend_l}i henüz teyit etmemektedir.{kesisim} Fiyat {konum}."),
        konum_ikisi_ust="iki ortalamanın da üzerindedir", konum_ikisi_alt="iki ortalamanın da altındadır", konum_arada="iki ortalamanın arasındadır",
        ma_ustunde="üzerinde", ma_altinda="altında",
        golden=" Kısa süre önce MA20, MA50'yi yukarı kesmiştir (Golden Cross).", death=" Kısa süre önce MA20, MA50'yi aşağı kesmiştir (Death Cross).",
        konum_up="üzerinde seyretmesi yükseliş trendinin gücünü göstermektedir", konum_down="altında seyretmesi düşüş trendinin baskısını göstermektedir",
        ma_tam=("**Hareketli Ortalamalar (MA20 & MA50):** Kısa vadeli MA20 (~{ma20} {b}) ile orta vadeli MA50 (~{ma50} {b}), MA20'nin MA50'nin {iliski} seyretmesiyle {trend_l}i teyit etmektedir.{kesisim} Fiyatın ortalamaların {konum}."),
        ma_tek=("**Hareketli Ortalamalar (MA20):** ~{ma20} {b} seviyesindeki MA20'nin {yon} seyreden fiyat, MA50 için yeterli geçmiş veri bulunmadığından sadece MA20 ile değerlendirilmiştir."),
        hacim_yuksek=("**Hacim Analizi:** Güncel hacim, 20 günlük ortalamanın {oran} katı - bu, mevcut fiyat hareketinin hacimle desteklendiğine ve olası bir kırılımın güvenilirliğinin arttığına işaret etmektedir."),
        hacim_normal=("**Hacim Analizi:** Güncel hacim, 20 günlük ortalamanın {oran} katı - ortalama seviyede seyretmekte, belirgin bir hacim onayı henüz oluşmamıştır."),
        hacim_yok="**Hacim Analizi:** Bu varlık için hacim verisi bulunmuyor.",
        ikili_dip=" Ayrıca {t1} - {t2} aralığında ~{p} {b} seviyesinde bir İkili Dip (Double Bottom) formasyonu görülmektedir.",
        ikili_tepe=" Ayrıca {t1} - {t2} aralığında ~{p} {b} seviyesinde bir İkili Tepe (Double Top) formasyonu görülmektedir.",
        son_durum="**Son Durum:** Fiyat şu anda ~{p_son} {b} seviyesinde, ana direnç ~{p_dir} {b} ile ana destek ~{p_des} {b} arasında hareket etmektedir.{form}",
        hedef_yok="Bu seviyenin ötesinde belirgin bir geçmiş referans yok.",
        hedef_zirve="fiyatın bir sonraki hedefi ~{p} {b} önceki zirve olur.", hedef_dip="fiyatın bir sonraki hedefi ~{p} {b} önceki dip olur.",
        hedef_donem="fiyatın bir sonraki hedefi dönem içindeki en düşük seviye olan ~{p} {b} olur.",
        hedef_olculu="ölçülü hareket (measured move) projeksiyonuna göre fiyatın ~{p} {b} seviyesine yönelmesi beklenir.",
        tbl_baslik="**Kritik Seviyeler ve Fiyat Hedefleri**", tbl_kolon="| Seviye Tipi | Fiyat Noktası | Kırılım Durumunda İzlenecek Hedefler |",
        satir_direnc="| Ana Direnç | ~{p} {b} ({t}) | Bu seviye yukarı yönlü hacimli kırılırsa, {hedef} |",
        kisa_destek="| Kısa Vadeli Destek | {ma} | Fiyatın bu seviyenin altına sarkması durumunda düşüş onayı alınır ve fiyat ilk olarak ana destek seviyesine çekilebilir. |",
        kisa_direnc="| Kısa Vadeli Direnç | {ma} | Fiyatın bu seviyeyi hacimli aşması durumunda toparlanma onayı alınır ve fiyat ilk olarak ana direnç seviyesine yönelebilir. |",
        ana_destek="| Ana Destek | {seviye} | Kısa vadeli destek kırılırsa ana hedef ve karar noktası bu seviyedir. {hedef} Bu seviyenin de kırılması trendin tamamen tersine döndüğüne işaret eder. |",
        ana_direnc2="| Ana Direnç (2.) | {seviye} | Kısa vadeli direnç aşılırsa ana hedef ve karar noktası bu seviyedir. Bu seviyenin de aşılması trendin tamamen tersine döndüğüne işaret eder. |",
        ana_direnc2_yok="| Ana Direnç (2.) | Yeterli veri yok | MA50 hesaplanamayacak kadar kısa geçmiş ve ikinci bir direnç noktası bulunamadı. |",
        kapanis=("Grafikteki mevcut görünüm, fiyatın {a} seviyesine olan mesafesini ve {b2} seviyesini sınama ihtimalini takip etmeyi gerektirmektedir."),
        a_destek="ana destek", a_direnc="ana direnç", b_destek="ana destek", b_direnc="ana direnç",
        uyari=("*Bu otomatik bir teknik özet olup yatırım tavsiyesi değildir. Doğrudan alım/satım yerine belirtilen seviyelerin hacimli kırılımını veya seviyeye geri çekilmeyi beklemek riski azaltan bir yaklaşımdır.*"),
    ),
    "de": dict(
        yetersiz="Für diese Anlage liegen nicht genug Kursdaten vor (mindestens 20 Tage erforderlich).",
        giris=("In der technischen Analyse ist es ein zentrales Element, mögliche Zielmarken zu bestimmen, die der Kurs nach dem Durchbrechen wichtiger Unterstützungs- oder Widerstandsniveaus erreichen kann. "
               "Bei Widerstandsausbrüchen entstehen Aufwärtsziele aus Formationszielen, früheren Hochs oder Projektionen der gemessenen Bewegung (Measured Move); "
               "bei Unterstützungsbrüchen gelten tiefere gleitende Durchschnitte und frühere Tiefs als Abwärtsziele."),
        baslik="**{ad} – Tageschart-Analyse über {gun} Tage**",
        trend_yukari="Aufwärtstrend", trend_asagi="Abwärtstrend",
        trend_up=("**Trendstruktur ({tr}):** Ausgehend vom Tief bei ~{p_dip} {b} am {t_dip} hat {ad} bis zum {t_zirve} an Schwung gewonnen und ~{p_zirve} {b} erreicht; der aktuelle Kurs liegt bei ~{p_son} {b}."),
        trend_down=("**Trendstruktur ({tr}):** Ausgehend vom Hoch bei ~{p_zirve} {b} am {t_zirve} ist {ad} bis zum {t_dip} auf ~{p_dip} {b} gefallen; der aktuelle Kurs liegt bei ~{p_son} {b}."),
        trend_up2=("**Trendstruktur ({tr}):** {ad} ist vom Hoch bei ~{p_zirve} {b} am {t_zirve} auf das Tief bei ~{p_dip} {b} am {t_dip} gefallen und erholt sich seitdem; der aktuelle Kurs liegt bei ~{p_son} {b}."),
        trend_down2=("**Trendstruktur ({tr}):** {ad} ist vom Tief bei ~{p_dip} {b} am {t_dip} auf das Hoch bei ~{p_zirve} {b} am {t_zirve} gestiegen und gibt seitdem nach; der aktuelle Kurs liegt bei ~{p_son} {b}."),
        ma_celiski=("**Gleitende Durchschnitte (MA20 & MA50):** Der kurzfristige MA20 (~{ma20} {b}) liegt {iliski} dem mittelfristigen MA50 (~{ma50} {b}); das bestätigt den {trend_l} noch nicht.{kesisim} Der Kurs liegt {konum}."),
        konum_ikisi_ust="über beiden Durchschnitten", konum_ikisi_alt="unter beiden Durchschnitten", konum_arada="zwischen beiden Durchschnitten",
        ma_ustunde="über", ma_altinda="unter",
        golden=" Kürzlich hat der MA20 den MA50 nach oben geschnitten (Golden Cross).", death=" Kürzlich hat der MA20 den MA50 nach unten geschnitten (Death Cross).",
        konum_up="Ein Kurs über den Durchschnitten spricht für die Stärke des Aufwärtstrends", konum_down="Ein Kurs unter den Durchschnitten spricht für den Druck des Abwärtstrends",
        ma_tam=("**Gleitende Durchschnitte (MA20 & MA50):** Der kurzfristige MA20 (~{ma20} {b}) liegt {iliski} dem mittelfristigen MA50 (~{ma50} {b}) und bestätigt damit den {trend_l}.{kesisim} {konum}."),
        ma_tek=("**Gleitende Durchschnitte (MA20):** Der Kurs liegt {yon} dem MA20 bei ~{ma20} {b}; da für den MA50 nicht genug Historie vorliegt, wurde nur der MA20 bewertet."),
        hacim_yuksek=("**Volumenanalyse:** Das aktuelle Volumen beträgt das {oran}-Fache des 20-Tage-Durchschnitts – die aktuelle Kursbewegung wird also durch Volumen gestützt, was die Verlässlichkeit eines möglichen Ausbruchs erhöht."),
        hacim_normal=("**Volumenanalyse:** Das aktuelle Volumen beträgt das {oran}-Fache des 20-Tage-Durchschnitts – es bewegt sich im Durchschnitt, eine deutliche Volumenbestätigung liegt noch nicht vor."),
        hacim_yok="**Volumenanalyse:** Für diese Anlage liegen keine Volumendaten vor.",
        ikili_dip=" Außerdem zeigt sich zwischen {t1} und {t2} eine Doppelboden-Formation (Double Bottom) bei ~{p} {b}.",
        ikili_tepe=" Außerdem zeigt sich zwischen {t1} und {t2} eine Doppeltop-Formation (Double Top) bei ~{p} {b}.",
        son_durum="**Aktuelle Lage:** Der Kurs liegt bei ~{p_son} {b} und bewegt sich zwischen dem Hauptwiderstand bei ~{p_dir} {b} und der Hauptunterstützung bei ~{p_des} {b}.{form}",
        hedef_yok="Über dieses Niveau hinaus gibt es keine deutliche historische Referenz.",
        hedef_zirve="das nächste Ziel des Kurses wäre das frühere Hoch bei ~{p} {b}.", hedef_dip="das nächste Ziel des Kurses wäre das frühere Tief bei ~{p} {b}.",
        hedef_donem="das nächste Ziel des Kurses wäre das Tief des Zeitraums bei ~{p} {b}.",
        hedef_olculu="laut Projektion der gemessenen Bewegung (Measured Move) ist ein Kurs in Richtung ~{p} {b} zu erwarten.",
        tbl_baslik="**Wichtige Niveaus und Kursziele**", tbl_kolon="| Niveau | Kurs | Ziele bei Durchbruch |",
        satir_direnc="| Hauptwiderstand | ~{p} {b} ({t}) | Wird dieses Niveau mit Volumen nach oben durchbrochen, gilt: {hedef} |",
        kisa_destek="| Kurzfristige Unterstützung | {ma} | Fällt der Kurs unter dieses Niveau, gilt der Rückgang als bestätigt und der Kurs kann zunächst zur Hauptunterstützung zurückfallen. |",
        kisa_direnc="| Kurzfristiger Widerstand | {ma} | Überwindet der Kurs dieses Niveau mit Volumen, gilt die Erholung als bestätigt und der Kurs kann zunächst in Richtung Hauptwiderstand steigen. |",
        ana_destek="| Hauptunterstützung | {seviye} | Bricht die kurzfristige Unterstützung, ist dieses Niveau das Hauptziel und der Entscheidungspunkt. {hedef} Ein Bruch auch dieses Niveaus deutet auf eine vollständige Trendumkehr hin. |",
        ana_direnc2="| Hauptwiderstand (2.) | {seviye} | Wird der kurzfristige Widerstand überwunden, ist dieses Niveau das Hauptziel und der Entscheidungspunkt. Auch eine Überwindung dieses Niveaus deutet auf eine vollständige Trendumkehr hin. |",
        ana_direnc2_yok="| Hauptwiderstand (2.) | Zu wenig Daten | Die Historie ist zu kurz für einen MA50 und ein zweiter Widerstandspunkt wurde nicht gefunden. |",
        kapanis=("Das aktuelle Chartbild erfordert, den Abstand des Kurses {a} und die Möglichkeit eines Tests {b2} zu beobachten."),
        a_destek="zur Hauptunterstützung", a_direnc="zum Hauptwiderstand", b_destek="der Hauptunterstützung", b_direnc="des Hauptwiderstands",
        uyari=("*Dies ist eine automatische technische Zusammenfassung und keine Anlageberatung. Statt sofort zu kaufen oder zu verkaufen, kann es das Risiko senken, einen Ausbruch dieser Niveaus mit Volumen oder einen Rücksetzer an das Niveau abzuwarten.*"),
    ),
    "en": dict(
        yetersiz="Not enough price history for this asset (at least 20 days are required).",
        giris=("In technical analysis, identifying the potential targets the price may follow once key support or resistance levels are broken is a core element. "
               "On resistance breakouts, pattern targets, earlier highs or measured-move projections form upside targets; "
               "on support breakdowns, lower moving averages and earlier lows are followed as downside targets."),
        baslik="**{ad} {gun}-Day Chart Analysis**",
        trend_yukari="Uptrend", trend_asagi="Downtrend",
        trend_up=("**Trend structure ({tr}):** Rising from a low of ~{p_dip} {b} on {t_dip}, {ad} gained momentum up to ~{p_zirve} {b} on {t_zirve}; the current price is ~{p_son} {b}."),
        trend_down=("**Trend structure ({tr}):** Falling from a high of ~{p_zirve} {b} on {t_zirve}, {ad} declined to ~{p_dip} {b} on {t_dip}; the current price is ~{p_son} {b}."),
        trend_up2=("**Trend structure ({tr}):** {ad} fell from a high of ~{p_zirve} {b} on {t_zirve} to a low of ~{p_dip} {b} on {t_dip} and has been recovering since; the current price is ~{p_son} {b}."),
        trend_down2=("**Trend structure ({tr}):** {ad} rose from a low of ~{p_dip} {b} on {t_dip} to a high of ~{p_zirve} {b} on {t_zirve} and has been declining since; the current price is ~{p_son} {b}."),
        ma_celiski=("**Moving averages (MA20 & MA50):** The short-term MA20 (~{ma20} {b}) sits {iliski} the medium-term MA50 (~{ma50} {b}), which does not confirm the {trend_l} yet.{kesisim} The price is {konum}."),
        konum_ikisi_ust="above both averages", konum_ikisi_alt="below both averages", konum_arada="between the two averages",
        ma_ustunde="above", ma_altinda="below",
        golden=" Recently the MA20 crossed the MA50 upward (Golden Cross).", death=" Recently the MA20 crossed the MA50 downward (Death Cross).",
        konum_up="sitting above the averages shows the strength of the uptrend", konum_down="sitting below the averages shows the pressure of the downtrend",
        ma_tam=("**Moving averages (MA20 & MA50):** The short-term MA20 (~{ma20} {b}) sits {iliski} the medium-term MA50 (~{ma50} {b}), which confirms the {trend_l}.{kesisim} The price {konum}."),
        ma_tek=("**Moving averages (MA20):** The price is {yon} the MA20 at ~{ma20} {b}; as there is not enough history for the MA50, only the MA20 was used."),
        hacim_yuksek=("**Volume analysis:** The current volume is {oran} times its 20-day average - the current price move is backed by volume, which raises the reliability of a possible breakout."),
        hacim_normal=("**Volume analysis:** The current volume is {oran} times its 20-day average - it is at an average level, so there is no clear volume confirmation yet."),
        hacim_yok="**Volume analysis:** There is no volume data for this asset.",
        ikili_dip=" A Double Bottom pattern is also visible between {t1} and {t2} at ~{p} {b}.",
        ikili_tepe=" A Double Top pattern is also visible between {t1} and {t2} at ~{p} {b}.",
        son_durum="**Current situation:** The price is at ~{p_son} {b}, moving between main resistance at ~{p_dir} {b} and main support at ~{p_des} {b}.{form}",
        hedef_yok="There is no clear historical reference beyond this level.",
        hedef_zirve="the next target of the price would be the earlier high at ~{p} {b}.", hedef_dip="the next target of the price would be the earlier low at ~{p} {b}.",
        hedef_donem="the next target of the price would be the period low at ~{p} {b}.",
        hedef_olculu="based on the measured-move projection, the price is expected to head toward ~{p} {b}.",
        tbl_baslik="**Key levels and price targets**", tbl_kolon="| Level | Price | Targets if broken |",
        satir_direnc="| Main resistance | ~{p} {b} ({t}) | If this level is broken upward with volume, {hedef} |",
        kisa_destek="| Short-term support | {ma} | If the price slips below this level, the decline is confirmed and the price may first fall back to main support. |",
        kisa_direnc="| Short-term resistance | {ma} | If the price clears this level with volume, the recovery is confirmed and the price may first head toward main resistance. |",
        ana_destek="| Main support | {seviye} | If short-term support breaks, this level is the main target and decision point. {hedef} A break of this level too signals a full trend reversal. |",
        ana_direnc2="| Main resistance (2nd) | {seviye} | If short-term resistance is cleared, this level is the main target and decision point. Clearing it too signals a full trend reversal. |",
        ana_direnc2_yok="| Main resistance (2nd) | Not enough data | The history is too short for an MA50 and no second resistance point was found. |",
        kapanis=("The current chart picture calls for watching the price's distance to {a} and the chance of it testing {b2}."),
        a_destek="main support", a_direnc="main resistance", b_destek="main support", b_direnc="main resistance",
        uyari=("*This is an automatic technical summary and not investment advice. Rather than buying or selling right away, waiting for a volume breakout of the levels shown or a pullback to the level is an approach that lowers risk.*"),
    ),
}


def _buyuk(s):
    return s[:1].upper() + s[1:] if s else s


def tarih_uzun(t, dil):
    """'2026-05-21' ya da tarih nesnesi -> 21 Mayıs 2026 / 21. Mai 2026 / 21 May 2026."""
    d = pd.Timestamp(t)
    ay = AYLAR[dil][d.month - 1]
    return f"{d.day}. {ay} {d.year}" if dil == "de" else f"{d.day} {ay} {d.year}"


def _sayi(v, dil, ond):
    s = f"{v:,.{ond}f}"
    if dil == "en":
        return s
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fiyat_bicim(v, dil):
    """Fiyat metni: >=1000 -> 0 ondalik; >=1 -> 2; >=0,01 -> 4; daha kucuk -> 6 ondalik (kripto)."""
    v = float(v)
    a = abs(v)
    return _sayi(v, dil, 0 if a >= 1000 else 2 if a >= 1 else 4 if a >= 0.01 else 6)


def bicimci(dil, ondalik=None):
    """Fiyat bicimi: ondalik verilirse (doviz) sabit hane, 0,01 alti 6 hane; yoksa buyukluge gore."""
    return (lambda x: _sayi(float(x), dil, 6 if abs(float(x)) < 0.01 else ondalik)) if ondalik else (lambda x: fiyat_bicim(x, dil))


def hacim_duzelt(t, dilim, bugun):
    """Bugunun hacmi gun bitmeden eksiktir: son mum bugune aitse hacim orani, tamamlanmis son gunle hesaplanir."""
    if t and t.get("hacim_var") and len(dilim) > 21 and dilim.index[-1].date() >= bugun:
        v = dilim["Volume"].iloc[:-1]
        ort = float(v.tail(20).mean())
        t["hacim_guncel_ort20_orani"] = float(v.iloc[-1]) / ort if ort > 0 else None
    return t


def yorum(t, ad, dil="tr", birim="EUR", ondalik=None, ek=""):
    """analiz() sonucundan Markdown metni. t bos ise 'yeterli veri yok' mesaji. ek: uyaridan once eklenecek hazir bolum (grafik yontemleri)."""
    s = M.get(dil, M["tr"])
    dil = dil if dil in M else "tr"
    if not t:
        return s["yetersiz"]
    b = birim
    f = bicimci(dil, ondalik)
    td = lambda d: tarih_uzun(d, dil)
    up = t["fiyat_ma_ustunde"]
    trend = s["trend_yukari"] if up else s["trend_asagi"]
    gun = t.get("donem_gun_sayisi") or 90
    dip, zirve = t["donem_en_dusuk"], t["donem_en_yuksek"]
    kw = dict(tr=trend, ad=ad, b=b, p_dip=f(dip["fiyat"]), t_dip=td(dip["tarih"]), p_zirve=f(zirve["fiyat"]), t_zirve=td(zirve["tarih"]), p_son=f(t["son_fiyat"]))
    ters = pd.Timestamp(zirve["tarih"]) < pd.Timestamp(dip["tarih"]) if up else pd.Timestamp(dip["tarih"]) < pd.Timestamp(zirve["tarih"])      # olay sirasi kalip cumleye uymuyor
    trend_madde = s[("trend_up" if up else "trend_down") + ("2" if ters else "")].format(**kw)

    if t.get("ma50") is not None:
        iliski = s["ma_ustunde"] if t["ma20_ma50_iliski"] == "MA20_USTUNDE_MA50" else s["ma_altinda"]
        kesisim = s["golden"] if t.get("son_kesisim") == "golden_cross" else s["death"] if t.get("son_kesisim") == "death_cross" else ""
        kw_ma = dict(ma20=f(t["ma20"]), ma50=f(t["ma50"]), b=b, iliski=iliski, trend_l=(trend if dil == "de" else trend.lower()), kesisim=kesisim)
        f_ustu = (t["son_fiyat"] > t["ma20"]) + (t["son_fiyat"] > t["ma50"])                          # fiyat kac ortalamanin uzerinde
        if (t["ma20_ma50_iliski"] == "MA20_USTUNDE_MA50") == up and f_ustu == (2 if up else 0):
            ma_madde = s["ma_tam"].format(konum=s["konum_up" if up else "konum_down"], **kw_ma)
        else:                                                                                        # ortalamalar trendi teyit etmiyor
            ma_madde = s["ma_celiski"].format(konum=s[("konum_ikisi_alt", "konum_arada", "konum_ikisi_ust")[f_ustu]], **kw_ma)
    else:
        ma_madde = s["ma_tek"].format(ma20=f(t["ma20"]), b=b, yon=s["ma_ustunde"] if up else s["ma_altinda"])

    if t.get("hacim_var") and t.get("hacim_guncel_ort20_orani"):
        oran = t["hacim_guncel_ort20_orani"]
        hacim_madde = s["hacim_yuksek" if oran > 1.2 else "hacim_normal"].format(oran=_sayi(oran, dil, 1))
    else:
        hacim_madde = s["hacim_yok"]

    form = ""
    if t.get("ikili_dip"):
        (t1, p1), (t2, p2) = t["ikili_dip"]
        form = s["ikili_dip"].format(t1=td(t1), t2=td(t2), p=f((p1 + p2) / 2), b=b)
    elif t.get("ikili_tepe"):
        (t1, p1), (t2, p2) = t["ikili_tepe"]
        form = s["ikili_tepe"].format(t1=td(t1), t2=td(t2), p=f((p1 + p2) / 2), b=b)
    son_durum = s["son_durum"].format(p_son=f(t["son_fiyat"]), b=b, p_dir=f(t["ana_direnc"]["fiyat"]), p_des=f(t["ana_destek"]["fiyat"]), form=form)

    def hedef_cumle(h):
        if not h:
            return s["hedef_yok"]
        anahtar = {"onceki_zirve": "hedef_zirve", "onceki_dip": "hedef_dip", "donem_dusugu": "hedef_donem"}.get(h["kaynak"], "hedef_olculu")
        return s[anahtar].format(p=f(h["fiyat"]), b=b)

    direnc_hedef = hedef_cumle(t.get("yukari_kirilim_hedefi"))
    destek_hedef = hedef_cumle(t.get("asagi_kirilim_hedefi"))
    ma20_str = f"~{f(t['ma20'])} {b} (MA20)"
    kisa = s["kisa_destek" if up else "kisa_direnc"].format(ma=ma20_str)
    if (t["ana_destek"]["fiyat"] >= t["ma20"]) if up else (t["ana_direnc"]["fiyat"] <= t["ma20"]):       # ana seviye MA20'den once geliyor: "once MA20, sonra ana seviye" cumlesi yanlis olur
        kisa = ""
    ma50_uygun = t.get("ma50") is not None and (t["ma50"] < t["son_fiyat"]) == up            # MA50 yalniz fiyatin altindaysa destek, ustundeyse direnc olabilir
    if ma50_uygun:
        seviye = f"~{f(t['ma50'])} {b} (MA50)"
    elif up:
        seviye = f"~{f(t['ana_destek']['fiyat'])} {b} ({td(t['ana_destek']['tarih'])})"
    elif t.get("ikinci_direnc"):
        seviye = f"~{f(t['ikinci_direnc']['fiyat'])} {b} ({td(t['ikinci_direnc']['tarih'])})"
    else:
        seviye = None
    if up:
        ana_alt = s["ana_destek"].format(seviye=seviye, hedef=_buyuk(destek_hedef))
    elif seviye is not None:
        ana_alt = s["ana_direnc2"].format(seviye=seviye)
    elif t.get("ma50") is not None:
        ana_alt = ""                                                                             # MA50 var ama fiyatin altinda, ikinci direnc de yok: satir yazilmaz
    else:
        ana_alt = s["ana_direnc2_yok"]
    tablo = (f"{s['tbl_baslik']}\n\n{s['tbl_kolon']}\n|---|---|---|\n"
             + s["satir_direnc"].format(p=f(t["ana_direnc"]["fiyat"]), b=b, t=td(t["ana_direnc"]["tarih"]), hedef=direnc_hedef) + (f"\n{kisa}" if kisa else "") + (f"\n{ana_alt}" if ana_alt else ""))
    kapanis = s["kapanis"].format(a=s["a_destek"] if up else s["a_direnc"], b2=s["b_direnc"] if up else s["b_destek"])
    return (f"{s['giris']}\n\n{s['baslik'].format(ad=ad, gun=gun)}\n\n- {trend_madde}\n- {ma_madde}\n- {hacim_madde}\n- {son_durum}\n\n{tablo}\n\n{kapanis}\n\n{ek + chr(10) * 2 if ek else ''}{s['uyari']}")

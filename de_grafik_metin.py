"""de_grafik_yontem.hesapla() sonucundan Markdown tablo ve kesisim metni (tr / de / en). Sabit sablon; butun sayilar hesaptan gelir."""
import de_grafik_yontem as G

M = {
    "tr": dict(
        baslik="**Grafik Yöntemleriyle Değerlendirme**",
        ozet="Sonuç veren {n} yöntemden {u} tanesi yukarı, {a} tanesi aşağı, {o} tanesi nötr gösteriyor.",
        kolon="| Yöntem | Bulgu | Yön |", yon={1: "Yukarı", -1: "Aşağı", 0: "Nötr"},
        g1="1. Matematiksel ve geometrik araçlar", g2="2. Destek, direnç ve trend", g3="3. Grafik ve mum formasyonları", g4="4. Dinamik araçlar ve hacim profili",
        fibonacci="Fibonacci", harmonik="Harmonik formasyon", gann="Gann açıları", dirgen="Andrews dirgeni", elliott="Elliott dalgaları", pivot="Pivot noktaları",
        destek_direnc="Yatay destek ve direnç", trend="Trend çizgisi ve kanal", formasyon="Grafik formasyonu", mum="Mum formasyonu", ma200="200 günlük ortalama",
        bollinger="Bollinger bantları", ichimoku="Ichimoku bulutu", hacim="Hacim profili", momentum="RSI ve MACD",
        fib_y="Fiyat, {d} - {z} yükselişinin {o} kadarını geri verdi; en yakın seviye {yo} ({yf}). %61,8 düzeltme: {s618}. Zirve aşılırsa uzantılar: {uz}.",
        fib_a="Fiyat, {z} - {d} düşüşünün {o} kadarını geri aldı; en yakın seviye {yo} ({yf}). %61,8 tepki: {s618}. Dip kırılırsa uzantılar: {uz}.",
        har_ad=dict(gartley="Gartley", yarasa="Yarasa", kelebek="Kelebek", yengec="Yengeç"),
        har_t="{ad} oranları tamamlandı (B {b}, D {do}); D noktası {d}, {t}. Beklenen dönüş: {yy}.",
        har_b="{ad} oranlarına uyan bir yapı oluşuyor (B {b}); tamamlanırsa D bölgesi {d}.",
        gann_m="{t} tarihli {p} {uc} başlayan 1x1 açısı bugün {g11}; fiyat bu çizginin {yer}. {diger}", uc_dip="dibinden", uc_tepe="zirvesinden", ustunde="üzerinde", altinda="altında",
        dir_m="Medyan {m}, dış çizgiler {a} - {u}. Fiyat {yer}.",
        dir_yer=dict(ust_disi="üst çizginin dışında", alt_disi="alt çizginin dışında", ust_yari="kanalın üst yarısında", alt_yari="kanalın alt yarısında"),
        ell_yon={1: "Yükseliş", -1: "Düşüş"},
        ell_dort="{y} yönünde 1-2-3 dalgaları kurallara uyuyor ({t1} - {t2}); 4. dalga sürüyor olabilir. {s} geçilirse sayım geçersiz olur.",
        ell_bes="{y} yönünde beş dalga sayılabiliyor ({t1} - {t2}); sırada a-b-c düzeltmesi beklenir. Olağan bölge: {b}.",
        ell_duz="{y} yönünde beş dalga {t2} tarihinde tamamlanmış görünüyor; {k}. düzeltme dalgası sürüyor. Olağan bölge: {b}.",
        piv_h="Önceki haftanın pivotu", piv_a="Önceki ayın pivotu", piv_m="{d} {p}. Alttaki seviye {a}, üstteki seviye {u}.", yok="yok",
        dd_alt="Destek {p} ({k} temas).", dd_ust="Direnç {p} ({k} temas).", dd_kir_y="{t} tarihinde {p} direnci hacimli aşıldı.", dd_kir_a="{t} tarihinde {p} desteği hacimli kırıldı.",
        tr_y="Yükselen dip çizgisi", tr_a="Alçalan tepe çizgisi", tr_m="{ad} bugün {s} ({k} temas), kanalın karşı ucu {ka}. {d}",
        tr_kirik_y="Fiyat çizginin altına indi.", tr_kirik_a="Fiyat çizginin üzerine çıktı.", tr_tut="Çizgi henüz kırılmadı.", tr_iki=" İki temas zayıf dayanaktır; üçüncü temas beklenir.",
        obo="Omuz-Baş-Omuz", ters_obo="Ters Omuz-Baş-Omuz", obo_k="{ad}: boyun çizgisi {b} kırıldı, ölçülen hedef {h}.", obo_b="{ad} görünümü: boyun çizgisi {b} henüz kırılmadı; kırılırsa ölçülen hedef {h}.",
        sekil=dict(yukselen_ucgen="Yükselen üçgen", alcalan_ucgen="Alçalan üçgen", simetrik_ucgen="Simetrik üçgen", yukselen_kama="Yükselen kama", alcalan_kama="Alçalan kama"),
        sek_ic="{ad}: çizgiler {a} - {u} arasında daralıyor; kırılım yönü henüz belli değil.", sek_y="{ad}: fiyat üst çizginin ({u}) üzerine çıktı.", sek_a="{ad}: fiyat alt çizginin ({a}) altına indi.",
        bayrak="Bayrak", flama="Flama", bay_m="{ad}: sert hareketten sonra {a} - {u} arasında mola.{h}", bay_h=" Devam ederse ölçülen hedef {h}.",
        fin_b="Fincan-kulp: kenar {k} henüz aşılmadı; aşılırsa ölçülen hedef {h}.", fin_k="Fincan-kulp: kenar {k} aşıldı, ölçülen hedef {h}.",
        mum_ad=dict(uc_asker="Üç Beyaz Asker", uc_karga="Üç Kara Karga", sabah="Sabah Yıldızı", aksam="Akşam Yıldızı", yutan_boga="Yutan Boğa", yutan_ayi="Yutan Ayı", cekic="Çekiç", ters_cekic="Ters Çekiç", asili_adam="Asılı Adam", kayan_yildiz="Kayan Yıldız", doji="Doji (kararsızlık)"),
        mum_m="{t}: {ad}.", ma_m="Ortalama {p}; fiyat {yer}.",
        bb_m="Bantlar {a} - {u}. {d}{s}", bb_ust="Fiyat üst bandın dışında: kısa vadede gerilmiş.", bb_alt="Fiyat alt bandın dışında: kısa vadede gerilmiş.", bb_ic="Fiyat bantların içinde.",
        bb_dar=" Bantlar son 6 ayın en dar %20'lik diliminde; sert bir kırılım gelebilir, yönü belli değil.",
        ich_m="Bulut {a} - {u}; fiyat {yer}. Tenkan {t}, Kijun {k}. Chikou {c}, ileri bulut {i}.", ich_yer={1: "bulutun üzerinde", 0: "bulutun içinde", -1: "bulutun altında"},
        ich_c={True: "yükselişi destekliyor", False: "düşüşü destekliyor"}, ich_i={1: "yukarı", -1: "aşağı"},
        hac_m="En yoğun fiyat (POC) {p}; hacmin %70'i {a} - {u} arasında. Fiyat bu alanın {yer}.{z}", hac_yer={1: "üzerinde", 0: "içinde", -1: "altında"}, hac_az=" İşlemsiz gün çok olduğu için güvenilirliği düşük.",
        mom_m="RSI {r}; MACD sinyal çizgisinin {yer}.",
        sonucsuz="Bu aralıkta kurallara uyan bir sonuç vermeyenler: {l}.",
        kes_b="**Kesişim (konfluans)**", kes_alt="Altta {p}: {y} aynı bölgede.", kes_ust="Üstte {p}: {y} aynı bölgede.", kes_yok="Fiyatın yakınında en az üç yöntemin buluştuğu bir bölge yok.",
        sv=dict(fib="Fibonacci {o}", pivot="Pivot {o}", gann="Gann 1x1", dirgen="dirgen medyanı", trend="trend çizgisi", ma200="200 günlük ortalama", ma50="50 günlük ortalama", poc="hacim profili (POC)", bb_ust="Bollinger üst bandı", bb_alt="Bollinger alt bandı", bulut="Ichimoku bulutu", yatay="yatay seviye"),
        not_='*"Yön", yöntemin klasik okumasıdır, tahmin değildir. Kendi denememizde (22 varlık, en çok 5 yıl) fiyat, "yukarı" okumalarından sonraki 20 işlem gününde %54, "aşağı" okumalarından sonra %57 oranında arttı; yani yön sayıları geleceği göstermedi. Formasyonlar ve kesişim bölgeleri rastgele karıştırılmış fiyatlarda da benzer sıklıkta çıktı. Seviyeleri izleme noktası olarak kullanın. Fibonacci, Gann, dirgen, Elliott ve hacim profili görünen aralığa göre hesaplanır; yakınlaştırınca değişir.*',
    ),
    "de": dict(
        baslik="**Bewertung mit grafischen Methoden**",
        ozet="Von {n} Methoden mit Ergebnis zeigen {u} nach oben, {a} nach unten und {o} neutral.",
        kolon="| Methode | Befund | Richtung |", yon={1: "Aufwärts", -1: "Abwärts", 0: "Neutral"},
        g1="1. Mathematische und geometrische Werkzeuge", g2="2. Unterstützung, Widerstand und Trend", g3="3. Chart- und Kerzenformationen", g4="4. Dynamische Werkzeuge und Volumenprofil",
        fibonacci="Fibonacci", harmonik="Harmonische Formation", gann="Gann-Winkel", dirgen="Andrews Pitchfork", elliott="Elliott-Wellen", pivot="Pivot-Punkte",
        destek_direnc="Horizontale Unterstützung und Widerstand", trend="Trendlinie und Kanal", formasyon="Chartformation", mum="Kerzenformation", ma200="200-Tage-Durchschnitt",
        bollinger="Bollinger-Bänder", ichimoku="Ichimoku-Wolke", hacim="Volumenprofil", momentum="RSI und MACD",
        fib_y="Der Kurs hat {o} des Anstiegs {d} - {z} wieder abgegeben; nächstes Niveau {yo} ({yf}). 61,8-%-Korrektur: {s618}. Erweiterungen über dem Hoch: {uz}.",
        fib_a="Der Kurs hat {o} des Rückgangs {z} - {d} aufgeholt; nächstes Niveau {yo} ({yf}). 61,8-%-Erholung: {s618}. Erweiterungen unter dem Tief: {uz}.",
        har_ad=dict(gartley="Gartley", yarasa="Fledermaus (Bat)", kelebek="Schmetterling (Butterfly)", yengec="Krabbe (Crab)"),
        har_t="Verhältnisse der Formation {ad} erfüllt (B {b}, D {do}); Punkt D bei {d} am {t}. Erwartete Wende: {yy}.",
        har_b="Eine Struktur mit den Verhältnissen der Formation {ad} entsteht (B {b}); bei Vollendung liegt Zone D bei {d}.",
        gann_m="Der 1x1-Winkel ab dem {uc} bei {p} ({t}) liegt heute bei {g11}; der Kurs ist {yer}. {diger}", uc_dip="Tief", uc_tepe="Hoch", ustunde="darüber", altinda="darunter",
        dir_m="Medianlinie {m}, Außenlinien {a} - {u}. Kurs {yer}.",
        dir_yer=dict(ust_disi="oberhalb der oberen Linie", alt_disi="unterhalb der unteren Linie", ust_yari="in der oberen Kanalhälfte", alt_yari="in der unteren Kanalhälfte"),
        ell_yon={1: "Aufwärts", -1: "Abwärts"},
        ell_dort="{y}: Die Wellen 1-2-3 erfüllen die Regeln ({t1} - {t2}); Welle 4 könnte laufen. Jenseits von {s} wird die Zählung ungültig.",
        ell_bes="{y}: Fünf Wellen zählbar ({t1} - {t2}); als Nächstes wäre eine a-b-c-Korrektur zu erwarten. Übliche Zone: {b}.",
        ell_duz="{y}: Fünf Wellen scheinen am {t2} abgeschlossen; Korrekturwelle {k} läuft. Übliche Zone: {b}.",
        piv_h="Pivot der Vorwoche", piv_a="Pivot des Vormonats", piv_m="{d} {p}. Niveau darunter {a}, Niveau darüber {u}.", yok="keines",
        dd_alt="Unterstützung {p} ({k} Berührungen).", dd_ust="Widerstand {p} ({k} Berührungen).", dd_kir_y="Am {t} wurde der Widerstand {p} mit Volumen überwunden.", dd_kir_a="Am {t} wurde die Unterstützung {p} mit Volumen gebrochen.",
        tr_y="Steigende Linie der Tiefs", tr_a="Fallende Linie der Hochs", tr_m="{ad} heute bei {s} ({k} Berührungen), Gegenseite des Kanals {ka}. {d}",
        tr_kirik_y="Der Kurs ist unter die Linie gefallen.", tr_kirik_a="Der Kurs ist über die Linie gestiegen.", tr_tut="Die Linie ist noch nicht gebrochen.", tr_iki=" Zwei Berührungen sind eine schwache Grundlage; die dritte bleibt abzuwarten.",
        obo="Schulter-Kopf-Schulter", ters_obo="Inverse Schulter-Kopf-Schulter", obo_k="{ad}: Nackenlinie {b} gebrochen, Messziel {h}.", obo_b="Mögliche {ad}: Nackenlinie {b} noch nicht gebrochen; bei Bruch Messziel {h}.",
        sekil=dict(yukselen_ucgen="Aufsteigendes Dreieck", alcalan_ucgen="Absteigendes Dreieck", simetrik_ucgen="Symmetrisches Dreieck", yukselen_kama="Steigender Keil", alcalan_kama="Fallender Keil"),
        sek_ic="{ad}: Die Linien verengen sich zwischen {a} und {u}; Ausbruchsrichtung noch offen.", sek_y="{ad}: Kurs über die obere Linie ({u}) gestiegen.", sek_a="{ad}: Kurs unter die untere Linie ({a}) gefallen.",
        bayrak="Flagge", flama="Wimpel", bay_m="{ad}: Pause zwischen {a} und {u} nach kräftiger Bewegung.{h}", bay_h=" Bei Fortsetzung Messziel {h}.",
        fin_b="Tasse mit Henkel: Rand {k} noch nicht überwunden; danach Messziel {h}.", fin_k="Tasse mit Henkel: Rand {k} überwunden, Messziel {h}.",
        mum_ad=dict(uc_asker="Drei weiße Soldaten", uc_karga="Drei schwarze Krähen", sabah="Morgenstern", aksam="Abendstern", yutan_boga="Bullish Engulfing", yutan_ayi="Bearish Engulfing", cekic="Hammer", ters_cekic="Umgekehrter Hammer", asili_adam="Hanging Man", kayan_yildiz="Shooting Star", doji="Doji (Unentschlossenheit)"),
        mum_m="{t}: {ad}.", ma_m="Durchschnitt {p}; der Kurs liegt {yer}.",
        bb_m="Bänder {a} - {u}. {d}{s}", bb_ust="Kurs außerhalb des oberen Bandes: kurzfristig überdehnt.", bb_alt="Kurs außerhalb des unteren Bandes: kurzfristig überdehnt.", bb_ic="Kurs innerhalb der Bänder.",
        bb_dar=" Die Bänder gehören zu den engsten 20 % der letzten 6 Monate; ein kräftiger Ausbruch ist möglich, die Richtung ist offen.",
        ich_m="Wolke {a} - {u}; Kurs {yer}. Tenkan {t}, Kijun {k}. Chikou {c}, künftige Wolke {i}.", ich_yer={1: "über der Wolke", 0: "in der Wolke", -1: "unter der Wolke"},
        ich_c={True: "stützt den Anstieg", False: "stützt den Rückgang"}, ich_i={1: "aufwärts", -1: "abwärts"},
        hac_m="Preis mit dem höchsten Umsatz (POC) {p}; 70 % des Volumens zwischen {a} und {u}. Der Kurs liegt {yer}.{z}", hac_yer={1: "über diesem Bereich", 0: "in diesem Bereich", -1: "unter diesem Bereich"}, hac_az=" Wegen vieler Tage ohne Handel wenig verlässlich.",
        mom_m="RSI {r}; MACD {yer} der Signallinie.",
        sonucsuz="Ohne regelkonformes Ergebnis in diesem Zeitraum: {l}.",
        kes_b="**Zusammentreffen (Konfluenz)**", kes_alt="Darunter {p}: {y} in derselben Zone.", kes_ust="Darüber {p}: {y} in derselben Zone.", kes_yok="In Kursnähe gibt es keine Zone, in der sich mindestens drei Methoden treffen.",
        sv=dict(fib="Fibonacci {o}", pivot="Pivot {o}", gann="Gann 1x1", dirgen="Pitchfork-Median", trend="Trendlinie", ma200="200-Tage-Durchschnitt", ma50="50-Tage-Durchschnitt", poc="Volumenprofil (POC)", bb_ust="oberes Bollinger-Band", bb_alt="unteres Bollinger-Band", bulut="Ichimoku-Wolke", yatay="horizontales Niveau"),
        not_='*„Richtung“ ist die klassische Lesart der Methode, keine Prognose. In unserem eigenen Test (22 Anlagen, bis zu 5 Jahre) stieg der Kurs in den 20 Handelstagen nach „aufwärts“ in 54 % und nach „abwärts“ in 57 % der Fälle; die Richtungszahlen zeigten die Zukunft also nicht an. Formationen und Konfluenzzonen traten in zufällig gemischten Kursen ähnlich häufig auf. Nutzen Sie die Niveaus als Beobachtungspunkte. Fibonacci, Gann, Pitchfork, Elliott und Volumenprofil beziehen sich auf den sichtbaren Zeitraum und ändern sich beim Zoomen.*',
    ),
    "en": dict(
        baslik="**Assessment with chart methods**",
        ozet="Of {n} methods with a result, {u} point up, {a} point down and {o} are neutral.",
        kolon="| Method | Finding | Direction |", yon={1: "Up", -1: "Down", 0: "Neutral"},
        g1="1. Mathematical and geometric tools", g2="2. Support, resistance and trend", g3="3. Chart and candlestick patterns", g4="4. Dynamic tools and volume profile",
        fibonacci="Fibonacci", harmonik="Harmonic pattern", gann="Gann angles", dirgen="Andrews pitchfork", elliott="Elliott waves", pivot="Pivot points",
        destek_direnc="Horizontal support and resistance", trend="Trendline and channel", formasyon="Chart pattern", mum="Candlestick pattern", ma200="200-day average",
        bollinger="Bollinger Bands", ichimoku="Ichimoku cloud", hacim="Volume profile", momentum="RSI and MACD",
        fib_y="The price has given back {o} of the {d} - {z} rise; the nearest level is {yo} ({yf}). 61.8% retracement: {s618}. Extensions above the high: {uz}.",
        fib_a="The price has recovered {o} of the {z} - {d} fall; the nearest level is {yo} ({yf}). 61.8% rebound: {s618}. Extensions below the low: {uz}.",
        har_ad=dict(gartley="Gartley", yarasa="Bat", kelebek="Butterfly", yengec="Crab"),
        har_t="{ad} ratios completed (B {b}, D {do}); point D at {d} on {t}. Expected turn: {yy}.",
        har_b="A structure with {ad} ratios is forming (B {b}); if completed, zone D is {d}.",
        gann_m="The 1x1 angle from the {uc} of {p} ({t}) is at {g11} today; the price is {yer} it. {diger}", uc_dip="low", uc_tepe="high", ustunde="above", altinda="below",
        dir_m="Median {m}, outer lines {a} - {u}. The price is {yer}.",
        dir_yer=dict(ust_disi="outside the upper line", alt_disi="outside the lower line", ust_yari="in the upper half of the channel", alt_yari="in the lower half of the channel"),
        ell_yon={1: "Upward", -1: "Downward"},
        ell_dort="{y}: waves 1-2-3 satisfy the rules ({t1} - {t2}); wave 4 may be under way. Beyond {s} the count becomes invalid.",
        ell_bes="{y}: five waves can be counted ({t1} - {t2}); an a-b-c correction would come next. Usual zone: {b}.",
        ell_duz="{y}: five waves appear complete on {t2}; correction wave {k} is under way. Usual zone: {b}.",
        piv_h="Previous week's pivot", piv_a="Previous month's pivot", piv_m="{d} {p}. Level below {a}, level above {u}.", yok="none",
        dd_alt="Support {p} ({k} touches).", dd_ust="Resistance {p} ({k} touches).", dd_kir_y="On {t} the resistance at {p} was cleared with volume.", dd_kir_a="On {t} the support at {p} was broken with volume.",
        tr_y="Rising line of lows", tr_a="Falling line of highs", tr_m="{ad} at {s} today ({k} touches), opposite side of the channel {ka}. {d}",
        tr_kirik_y="The price has fallen below the line.", tr_kirik_a="The price has risen above the line.", tr_tut="The line has not been broken yet.", tr_iki=" Two touches are weak support; a third is awaited.",
        obo="Head and Shoulders", ters_obo="Inverse Head and Shoulders", obo_k="{ad}: neckline {b} broken, measured target {h}.", obo_b="Possible {ad}: neckline {b} not broken yet; if broken, measured target {h}.",
        sekil=dict(yukselen_ucgen="Ascending triangle", alcalan_ucgen="Descending triangle", simetrik_ucgen="Symmetrical triangle", yukselen_kama="Rising wedge", alcalan_kama="Falling wedge"),
        sek_ic="{ad}: the lines narrow between {a} and {u}; the breakout direction is still open.", sek_y="{ad}: the price rose above the upper line ({u}).", sek_a="{ad}: the price fell below the lower line ({a}).",
        bayrak="Flag", flama="Pennant", bay_m="{ad}: pause between {a} and {u} after a sharp move.{h}", bay_h=" If it continues, measured target {h}.",
        fin_b="Cup and handle: rim {k} not cleared yet; if cleared, measured target {h}.", fin_k="Cup and handle: rim {k} cleared, measured target {h}.",
        mum_ad=dict(uc_asker="Three White Soldiers", uc_karga="Three Black Crows", sabah="Morning Star", aksam="Evening Star", yutan_boga="Bullish Engulfing", yutan_ayi="Bearish Engulfing", cekic="Hammer", ters_cekic="Inverted Hammer", asili_adam="Hanging Man", kayan_yildiz="Shooting Star", doji="Doji (indecision)"),
        mum_m="{t}: {ad}.", ma_m="Average {p}; the price is {yer} it.",
        bb_m="Bands {a} - {u}. {d}{s}", bb_ust="The price is outside the upper band: stretched in the short term.", bb_alt="The price is outside the lower band: stretched in the short term.", bb_ic="The price is inside the bands.",
        bb_dar=" The bands are among the narrowest 20% of the last 6 months; a sharp breakout is possible, the direction is open.",
        ich_m="Cloud {a} - {u}; the price is {yer}. Tenkan {t}, Kijun {k}. Chikou {c}, future cloud {i}.", ich_yer={1: "above the cloud", 0: "inside the cloud", -1: "below the cloud"},
        ich_c={True: "supports the rise", False: "supports the decline"}, ich_i={1: "up", -1: "down"},
        hac_m="Busiest price (POC) {p}; 70% of the volume lies between {a} and {u}. The price is {yer}.{z}", hac_yer={1: "above this area", 0: "inside this area", -1: "below this area"}, hac_az=" Less reliable because of many days without trades.",
        mom_m="RSI {r}; MACD is {yer} its signal line.",
        sonucsuz="No result meeting the rules in this range: {l}.",
        kes_b="**Confluence**", kes_alt="Below, {p}: {y} in the same zone.", kes_ust="Above, {p}: {y} in the same zone.", kes_yok="There is no zone near the price where at least three methods meet.",
        sv=dict(fib="Fibonacci {o}", pivot="Pivot {o}", gann="Gann 1x1", dirgen="pitchfork median", trend="trendline", ma200="200-day average", ma50="50-day average", poc="volume profile (POC)", bb_ust="upper Bollinger Band", bb_alt="lower Bollinger Band", bulut="Ichimoku cloud", yatay="horizontal level"),
        not_='*"Direction" is the method\'s classic reading, not a forecast. In our own test (22 assets, up to 5 years) the price rose over the next 20 trading days in 54% of cases after "up" and in 57% after "down", so the direction counts did not show the future. Patterns and confluence zones appeared about as often in randomly shuffled prices. Use the levels as points to watch. Fibonacci, Gann, pitchfork, Elliott and the volume profile are calculated on the visible range and change when you zoom.*',
    ),
}
GRUPLAR = (("g1", ("fibonacci", "harmonik", "gann", "dirgen", "elliott", "pivot")), ("g2", ("destek_direnc", "trend")), ("g3", ("formasyon", "mum")),
           ("g4", ("ma200", "bollinger", "ichimoku", "hacim", "momentum")))


def yuzde_bicim(dil, sayi):
    """Yuzde metni: %38,2 / 38,2 % / 38.2%."""
    return lambda v, o=1: ("%" + sayi(v, o)) if dil == "tr" else (sayi(v, o) + " %") if dil == "de" else (sayi(v, o) + "%")


def bolum(s, dil, f, sayi, td, birim):
    """s: G.hesapla sonucu. f(fiyat) -> metin, sayi(v, ondalik) -> metin, td(tarih) -> uzun tarih. Markdown dondurur (s None ise bos)."""
    if not s:
        return ""
    m = M.get(dil, M["tr"])
    yz = yuzde_bicim(dil if dil in M else "tr", sayi)
    ix = s["index"]
    p = lambda v: f"{f(v)} {birim}"
    ar = lambda a, u: f"{f(a)} - {f(u)} {birim}"

    def metin(k):
        """(bulgu, yon) ya da None."""
        x = s.get(k)
        if not x:
            return None
        if k == "fibonacci":
            sv = x["seviyeler"]
            uz = ", ".join(f"{yz(o * 100)} = {p(v)}" for o, v in x["uzanti"].items()) or m["yok"]
            return m["fib_y" if x["yukari"] else "fib_a"].format(d=f(x["dip"]), z=f(x["zirve"]), o=yz(x["oran"] * 100, 0), yo=yz(x["yakin"] * 100), yf=p(sv[x["yakin"]]), s618=p(sv[0.618]), uz=uz)
        if k == "harmonik":
            ad = m["har_ad"][x["ad"]]
            if x["durum"] == "tamam":
                return m["har_t"].format(ad=ad, b=yz(x["b"] * 100, 0), do=yz(x["d_oran"] * 100, 0), d=p(x["d"]), t=td(ix[x["i"]]), yy=m["yon"][x["yon"]].lower())
            return m["har_b"].format(ad=ad, b=yz(x["b"] * 100, 0), d=p(x["d_alt"]) if x["d_ust"] - x["d_alt"] < 1e-12 else ar(x["d_alt"], x["d_ust"]))
        if k == "gann":
            diger = "; ".join(f"{a} = {p(v)}" for a, v in x["acilar"].items() if a != "1x1")
            return m["gann_m"].format(t=td(x["tarih"]), p=p(x["baslangic"]), uc=m["uc_dip" if x["yukari"] else "uc_tepe"], g11=p(x["acilar"]["1x1"]), yer=m["ustunde" if x["ustunde"] else "altinda"], diger=(diger + ".") if diger else "")
        if k == "dirgen":
            return m["dir_m"].format(m=p(x["medyan"]), a=f(x["alt"]), u=p(x["ust"]), yer=m["dir_yer"][x["yer"]])
        if k == "elliott":
            kw = dict(y=m["ell_yon"][x["s"]], t1=td(ix[x["i0"]]), t2=td(ix[x["i5"]]))
            if x["durum"] == "dort":
                return m["ell_dort"].format(s=p(x["sinir"]), **kw)
            b = ar(*x["bolge"])
            return m["ell_bes"].format(b=b, **kw) if x["durum"] == "bes" else m["ell_duz"].format(b=b, k="abc"[x["kalan"] - 1], **kw)
        if k == "pivot":
            g = lambda a: f"{a} {p(x['s'][a])}" if a else m["yok"]
            return m["piv_m"].format(d=m["piv_h" if x["hafta"] else "piv_a"], p=p(x["s"]["P"]), a=g(x["alt"]), u=g(x["ust"]))
        if k == "destek_direnc":
            c = [m["dd_alt"].format(p=p(x["alt"][0]), k=x["alt"][1])] if x["alt"] else []
            c += [m["dd_ust"].format(p=p(x["ust"][0]), k=x["ust"][1])] if x["ust"] else []
            if x["kirilim"]:
                c.append(m["dd_kir_y" if x["kirilim"]["yukari"] else "dd_kir_a"].format(t=td(x["kirilim"]["tarih"]), p=p(x["kirilim"]["seviye"])))
            return " ".join(c)
        if k == "trend":
            d = m["tr_tut"] if not x["kirik"] else m["tr_kirik_y" if x["yukselen"] else "tr_kirik_a"]
            return m["tr_m"].format(ad=m["tr_y" if x["yukselen"] else "tr_a"], s=p(x["simdi"]), k=x["temas"], ka=p(x["kanal"]), d=d) + (m["tr_iki"] if x["temas"] < 3 else "")
        if k == "ma200":
            return m["ma_m"].format(p=p(x["deger"]), yer=m["ustunde" if x["ustunde"] else "altinda"])
        if k == "bollinger":
            return m["bb_m"].format(a=f(x["alt"]), u=p(x["ust"]), d=m["bb_ust" if x["yer"] > 1 else "bb_alt" if x["yer"] < 0 else "bb_ic"], s=m["bb_dar"] if x["dar"] else "")
        if k == "ichimoku":
            return m["ich_m"].format(a=f(x["alt"]), u=p(x["ust"]), yer=m["ich_yer"][x["yer"]], t=f(x["tenkan"]), k=f(x["kijun"]), c=m["ich_c"][x["chikou"]], i=m["ich_i"][x["ileri"]])
        if k == "hacim":
            return m["hac_m"].format(p=p(x["poc"]), a=f(x["alt"]), u=p(x["ust"]), yer=m["hac_yer"][x["yon"]], z=m["hac_az"] if x["az_islem"] else "")
        if k == "momentum":
            return m["mom_m"].format(r=sayi(x["rsi"], 0), yer={"de": {True: "über", False: "unter"}}.get(dil, {True: m["ustunde"], False: m["altinda"]})[x["macd_ust"]])
        if k == "mum":
            return m["mum_m"].format(t=td(x["tarih"]), ad=m["mum_ad"][x["ad"]]) if x["ad"] else None

    def sekil(x):
        a = x["ad"]
        if a in ("obo", "ters_obo"):
            return m["obo_k" if x["kirik"] else "obo_b"].format(ad=m[a], b=p(x["boyun"]), h=p(x["hedef"]))
        if a in ("bayrak", "flama"):
            return m["bay_m"].format(ad=m[a], a=f(x["alt"]), u=p(x["ust"]), h=m["bay_h"].format(h=p(x["hedef"])) if x["hedef"] else "")
        if a == "fincan":
            return m["fin_k" if x["kirik"] else "fin_b"].format(k=p(x["kenar"]), h=p(x["hedef"]))
        return m[{1: "sek_y", -1: "sek_a", 0: "sek_ic"}[x["kirik"]]].format(ad=m["sekil"][a], a=f(x["alt"]) if x["kirik"] == 0 else p(x["alt"]), u=p(x["ust"]))

    satir, bos = [], []
    for g, anahtarlar in GRUPLAR:
        alt = []
        for k in anahtarlar:
            if k == "formasyon":
                alt += [f"| {m[k]} | {sekil(x)} | {m['yon'][x['yon']]} |" for x in s[k]]
                if not s[k]:
                    bos.append(m[k])
                continue
            c = metin(k)
            if c:
                alt.append(f"| {m[k]} | {c} | {m['yon'][s[k]['yon']]} |")
            else:
                bos.append(m[k])
        if alt:
            satir += [f"| **{m[g]}** | | |"] + alt
    u, a, o = G.yonler(s)

    def sv(y):
        if y.startswith("fib"):
            return m["sv"]["fib"].format(o=yz(float(y[3:])))
        return m["sv"]["pivot"].format(o=y[5:]) if y.startswith("pivot") else m["sv"][y]
    ks = []
    for k, sab in (("ust", "kes_ust"), ("alt", "kes_alt")):
        z = s["kesisim"][k]
        if z:
            ks.append("- " + m[sab].format(p=p(z["alt"]) if f(z["alt"]) == f(z["ust"]) else ar(z["alt"], z["ust"]), y=", ".join(sv(y) for y in z["yontem"])))
    parca = [m["baslik"], m["ozet"].format(n=u + a + o, u=u, a=a, o=o), m["kolon"] + "\n|---|---|---|\n" + "\n".join(satir)]
    if bos:
        parca.append(m["sonucsuz"].format(l=", ".join(bos)))
    parca += [m["kes_b"] + "\n\n" + ("\n".join(ks) if ks else m["kes_yok"]), m["not_"]]
    return "\n\n".join(parca)

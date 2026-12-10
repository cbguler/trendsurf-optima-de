"""Faz 1 ekran - cok dilli metinler (Turkce, Almanca, Ingilizce) ve dile gore sayi/tarih bicimleri. Streamlit'e bagimli degildir (test edilebilir)."""
import datetime as dt
import math

DILLER = ["tr", "de", "en"]
DIL_ADI = {"tr": "Türkçe", "de": "Deutsch", "en": "English"}

# anahtar: (tr, de, en)
_M = {
    "app_title": ("TrendSurf Optima - Almanya", "TrendSurf Optima - Deutschland", "TrendSurf Optima - Germany"),
    "language": ("Dil", "Sprache", "Language"),
    "page_home": ("Ana Sayfa", "Übersicht", "Overview"),
    "page_stocks": ("Hisseler", "Aktien", "Stocks"),
    "page_funds": ("ETF / ETC / ETN", "ETF / ETC / ETN", "ETF / ETC / ETN"),
    "page_fx": ("Döviz Kurları", "Wechselkurse", "FX Rates"),
    "page_health": ("Veri Sağlığı", "Datenqualität", "Data Health"),
    "page_help": ("Yardım", "Hilfe", "Help"),
    "nav": ("Sayfa", "Seite", "Page"),
    "db_error": ("Veritabanına bağlanılamadı. NEON_DB_URL ayarını ve bağlantıyı kontrol edin.", "Keine Verbindung zur Datenbank. Bitte NEON_DB_URL und Verbindung prüfen.", "Could not connect to the database. Check the NEON_DB_URL setting and the connection."),
    "no_data": ("Veri bulunamadı.", "Keine Daten gefunden.", "No data found."),
    "demo_banner": ("DEMO VERİSİ - gerçek piyasa verisi değildir", "DEMO-DATEN - keine echten Marktdaten", "DEMO DATA - not real market data"),
    # ana sayfa
    "home_title": ("Almanya Piyasası - Genel Bakış", "Deutscher Markt - Überblick", "German Market - Overview"),
    "m_total": ("Toplam Enstrüman", "Instrumente gesamt", "Total instruments"),
    "m_stocks": ("Hisse", "Aktien", "Stocks"),
    "m_etf": ("ETF", "ETF", "ETFs"),
    "m_etc": ("ETC", "ETC", "ETCs"),
    "m_etn": ("ETN", "ETN", "ETNs"),
    "m_priced": ("Fiyatı Olan Hisse", "Aktien mit Kurs", "Stocks with price"),
    "m_reliable": ("Güvenilir Değerleme", "Verlässliche Bewertung", "Reliable valuation"),
    "m_last_price": ("Son Fiyat Tarihi", "Letztes Kursdatum", "Latest price date"),
    "m_last_fx": ("Son Kur Tarihi", "Letztes Kursdatum (FX)", "Latest FX date"),
    "movers_up": ("En Çok Yükselenler (son işlem günü)", "Größte Gewinner (letzter Handelstag)", "Top gainers (last trading day)"),
    "movers_down": ("En Çok Düşenler (son işlem günü)", "Größte Verlierer (letzter Handelstag)", "Top losers (last trading day)"),
    "home_note": ("Tüm tutarlar avro (EUR) cinsindendir; Xetra dışı para birimleri ECB kuruyla çevrilir.", "Alle Beträge in Euro (EUR); andere Währungen werden mit dem EZB-Kurs umgerechnet.", "All amounts are in euro (EUR); other currencies are converted at the ECB rate."),
    # hisseler
    "stocks_title": ("Hisseler (Xetra)", "Aktien (Xetra)", "Stocks (Xetra)"),
    "search": ("Ara (ad, kod ya da ISIN)", "Suche (Name, Kürzel oder ISIN)", "Search (name, ticker or ISIN)"),
    "only_reliable": ("Yalnızca güvenilir satırlar", "Nur verlässliche Zeilen", "Reliable rows only"),
    "min_mcap": ("Asgari piyasa değeri (milyon EUR)", "Mindest-Marktkapitalisierung (Mio. EUR)", "Minimum market cap (EUR million)"),
    "pe_range": ("F/K aralığı", "KGV-Bereich", "P/E range"),
    "pb_range": ("PD/DD aralığı", "KBV-Bereich", "P/B range"),
    "sort_by": ("Sırala", "Sortieren nach", "Sort by"),
    "descending": ("Azalan", "Absteigend", "Descending"),
    "rows_shown": ("{n} hisse listeleniyor (toplam {total})", "{n} Aktien angezeigt (gesamt {total})", "Showing {n} stocks (total {total})"),
    "pick_hint": ("Ayrıntı için tablodan bir satır seçin.", "Für Details eine Zeile in der Tabelle auswählen.", "Select a row in the table for details."),
    "col_name": ("Ad", "Name", "Name"),
    "col_ticker": ("Kod", "Kürzel", "Ticker"),
    "col_isin": ("ISIN", "ISIN", "ISIN"),
    "col_price": ("Fiyat (EUR)", "Kurs (EUR)", "Price (EUR)"),
    "col_mcap": ("Piyasa Değeri (mn EUR)", "Marktkap. (Mio. EUR)", "Market Cap (EUR m)"),
    "col_pe": ("F/K", "KGV", "P/E"),
    "col_pb": ("PD/DD", "KBV", "P/B"),
    "col_d1": ("1G %", "1T %", "1D %"),
    "col_m1": ("1A %", "1M %", "1M %"),
    "col_y1": ("1Y %", "1J %", "1Y %"),
    "col_date": ("Fiyat Tarihi", "Kursdatum", "Price date"),
    "col_quality": ("Veri Kalitesi", "Datenqualität", "Data quality"),
    "col_currency": ("Para Birimi", "Währung", "Currency"),
    "col_type": ("Tür", "Typ", "Type"),
    "col_rate": ("Kur", "Kurs", "Rate"),
    "col_change": ("Değişim %", "Änderung %", "Change %"),
    "q_ok": ("Güvenilir", "Verlässlich", "Reliable"),
    "q_adr": ("ADR şüphesi", "ADR-Verdacht", "ADR suspected"),
    "q_stale": ("Eski fiyat", "Veralteter Kurs", "Stale price"),
    "q_multi": ("Çok sınıflı hisse şüphesi", "Mehrere Aktiengattungen vermutet", "Multi-class suspected"),
    "q_extreme": ("Uç değer", "Extremwert", "Extreme value"),
    "q_nodata": ("Temel veri eksik", "Fundamentaldaten fehlen", "Fundamentals missing"),
    # ayrinti
    "detail": ("Ayrıntı", "Details", "Details"),
    "period": ("Dönem", "Zeitraum", "Period"),
    "p_1m": ("1 ay", "1 Monat", "1 month"),
    "p_3m": ("3 ay", "3 Monate", "3 months"),
    "p_6m": ("6 ay", "6 Monate", "6 months"),
    "p_1y": ("1 yıl", "1 Jahr", "1 year"),
    "p_5y": ("5 yıl", "5 Jahre", "5 years"),
    "p_max": ("Tümü (10 yıl)", "Alle (10 Jahre)", "All (10 years)"),
    "chart_price": ("Fiyat", "Kurs", "Price"),
    "chart_volume": ("Hacim", "Volumen", "Volume"),
    "ccy_price": ("Fiyat para birimi: {c}", "Kurswährung: {c}", "Price currency: {c}"),
    "fund_title": ("Temel Veriler", "Fundamentaldaten", "Fundamentals"),
    "fund_ni": ("Net Kar (son 12 ay)", "Jahresüberschuss (letzte 12 Monate)", "Net income (trailing 12 months)"),
    "fund_eq": ("Özkaynak", "Eigenkapital", "Shareholders' equity"),
    "fund_shares": ("Hisse Sayısı", "Aktienanzahl", "Shares outstanding"),
    "fund_unit": ("Tutarlar milyon EUR; hisse sayısı milyon adet.", "Beträge in Mio. EUR; Aktienanzahl in Mio. Stück.", "Amounts in EUR million; share count in millions."),
    "fund_asof": ("Dönem sonu: {d}", "Stichtag: {d}", "Period end: {d}"),
    "fund_src": ("Kaynak: {s}", "Quelle: {s}", "Source: {s}"),
    "fund_hist_title": ("Yayım tarihli geçmiş (EDGAR)", "Historie mit Veröffentlichungsdatum (EDGAR)", "Point-in-time history (EDGAR)"),
    "fund_hist_note": ("Her değer, yayımlandığı tarihten itibaren bilinen ilk değerdir.", "Jeder Wert ist der ab dem Veröffentlichungsdatum bekannte Erstwert.", "Each value is the first figure known as of its publication date."),
    "fund_none": ("Bu enstrüman için temel veri yok.", "Für dieses Instrument liegen keine Fundamentaldaten vor.", "No fundamentals available for this instrument."),
    "col_period_end": ("Dönem sonu", "Stichtag", "Period end"),
    "col_published": ("Yayım tarihi", "Veröffentlicht", "Published"),
    "col_value": ("Değer", "Wert", "Value"),
    "div_title": ("Temettü ve Bölünmeler", "Dividenden und Splits", "Dividends and Splits"),
    "col_kind": ("Tür", "Art", "Kind"),
    "kind_dividend": ("Temettü", "Dividende", "Dividend"),
    "kind_split": ("Bölünme", "Split", "Split"),
    "col_amount": ("Tutar / Oran", "Betrag / Verhältnis", "Amount / Ratio"),
    # fonlar
    "funds_title": ("ETF / ETC / ETN", "ETF / ETC / ETN", "ETF / ETC / ETN"),
    "funds_type": ("Tür", "Typ", "Type"),
    "funds_note": ("Not: ETC/ETN ürünlerinin bir kısmının Xetra fiyatı yoktur.", "Hinweis: Für einen Teil der ETC/ETN gibt es keinen Xetra-Kurs.", "Note: some ETCs/ETNs have no Xetra price."),
    # kurlar
    "fx_title": ("ECB Referans Kurları (1 EUR karşılığı)", "EZB-Referenzkurse (je 1 EUR)", "ECB Reference Rates (per 1 EUR)"),
    "fx_pick": ("Para birimi", "Währung", "Currency"),
    "fx_note": ("Kaynak: Avrupa Merkez Bankası. Hafta sonu ve tatillerde kur yayımlanmaz.", "Quelle: Europäische Zentralbank. An Wochenenden und Feiertagen gibt es keine Kurse.", "Source: European Central Bank. No rates are published on weekends and holidays."),
    # saglik
    "health_title": ("Veri Sağlığı", "Datenqualität", "Data Health"),
    "h_rows_day": ("Günlük fiyat satırı (son 10 işlem günü)", "Kurszeilen pro Tag (letzte 10 Handelstage)", "Price rows per day (last 10 trading days)"),
    "h_status": ("Fiyat durumu (enstrüman sayısı)", "Kursstatus (Anzahl Instrumente)", "Price status (instrument count)"),
    "h_db": ("Veritabanı boyutu", "Datenbankgröße", "Database size"),
    "h_fund": ("Temel veri durumu", "Fundamentaldaten-Status", "Fundamentals status"),
    "h_growth": ("Depo ölçümleri", "Speichermessungen", "Storage measurements"),
    "col_count": ("Adet", "Anzahl", "Count"),
    "col_status": ("Durum", "Status", "Status"),
    "col_measured": ("Ölçüm zamanı", "Gemessen", "Measured"),
    "col_db_mb": ("Veritabanı (MB)", "Datenbank (MB)", "Database (MB)"),
    "col_price_rows": ("Fiyat satırı", "Kurszeilen", "Price rows"),
    # yardim
    "help_title": ("Yardım", "Hilfe", "Help"),
    "help_body": (
        "**Bu ekran ne gösterir?** Xetra'da işlem gören enstrümanların fiyatlarını (günlük kapanış), avro bazlı F/K ve PD/DD oranlarını, temel verileri ve ECB kurlarını gösterir.\n\n"
        "**Veri kaynakları:** Fiyat ve temel veri Yahoo Finance; ABD/Kanada hisselerinde özkaynak, net kar ve hisse sayısı için SEC EDGAR (yayım tarihli); kurlar Avrupa Merkez Bankası; evren Xetra listesi.\n\n"
        "**Güvenilir satır:** Fiyatı güncel olan, ADR ya da çok sınıflı hisse şüphesi taşımayan ve piyasa değeri hesaplanabilen satırlardır. Tarama için yalnızca bu satırlar kullanılmalıdır.\n\n"
        "**Saklama:** Veri tam 10 yıl tutulur; her ayın 1'inde en eski ay silinir.",
        "**Was zeigt diese Ansicht?** Kurse (Tagesschlusskurse) der an Xetra gehandelten Instrumente, KGV und KBV auf Euro-Basis, Fundamentaldaten und EZB-Kurse.\n\n"
        "**Datenquellen:** Kurse und Fundamentaldaten von Yahoo Finance; für US-/kanadische Aktien Eigenkapital, Jahresüberschuss und Aktienanzahl von SEC EDGAR (mit Veröffentlichungsdatum); Wechselkurse von der Europäischen Zentralbank; Universum aus der Xetra-Liste.\n\n"
        "**Verlässliche Zeilen:** Aktueller Kurs, kein ADR- oder Mehrgattungs-Verdacht und berechenbare Marktkapitalisierung. Für Screenings sollten nur diese Zeilen verwendet werden.\n\n"
        "**Aufbewahrung:** Daten werden genau 10 Jahre gehalten; am 1. jedes Monats wird der älteste Monat gelöscht.",
        "**What does this screen show?** Prices (daily closes) of instruments traded on Xetra, euro-based P/E and P/B ratios, fundamentals and ECB rates.\n\n"
        "**Data sources:** Prices and fundamentals from Yahoo Finance; for US/Canadian stocks equity, net income and share count from SEC EDGAR (with publication dates); FX rates from the European Central Bank; universe from the Xetra list.\n\n"
        "**Reliable rows:** Current price, no ADR or multi-class suspicion and a computable market cap. Only these rows should be used for screening.\n\n"
        "**Retention:** Data is kept for exactly 10 years; on the 1st of each month the oldest month is deleted.",
    ),
}

METIN = {k: dict(zip(DILLER, v)) for k, v in _M.items()}


def t(anahtar, dil="tr", **kw):
    """Metni dile gore getirir; eksik dil Turkceye, eksik anahtar anahtarin kendisine duser."""
    m = METIN.get(anahtar)
    if m is None:
        return anahtar
    s = m.get(dil) or m["tr"]
    return s.format(**kw) if kw else s


def _bos(x):
    return x is None or (isinstance(x, float) and math.isnan(x)) or (hasattr(x, "__class__") and x.__class__.__name__ == "NAType")


def _bicim(v, ondalik, dil):
    s = f"{abs(v):,.{ondalik}f}"
    if dil != "en":
        s = s.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return s


def sayi(x, ondalik=2, dil="tr"):
    """Dile gore sayi bicimi: tr/de 1.234,56 ; en 1,234.56. Bos deger bos metin; yuvarlayinca sifir olan sayida eksi isareti yok."""
    if _bos(x):
        return ""
    v = round(float(x), ondalik)
    return ("-" if v < 0 else "") + _bicim(v, ondalik, dil)


def yuzde(x, ondalik=2, dil="tr"):
    """Isaretli yuzde (+1,23 / -0,50); yuvarlayinca sifir olan degerde isaret yok."""
    if _bos(x):
        return ""
    v = round(float(x), ondalik)
    return ("+" if v > 0 else "-" if v < 0 else "") + _bicim(v, ondalik, dil)


def tarih(d, dil="tr"):
    if _bos(d) or d is None:
        return ""
    if isinstance(d, str):
        d = dt.date.fromisoformat(d[:10])
    if hasattr(d, "date") and not isinstance(d, dt.date):
        d = d.date()
    return d.strftime("%Y-%m-%d") if dil == "en" else d.strftime("%d.%m.%Y")


def eksik_ceviri():
    """Her anahtarda uc dilin de dolu oldugunu denetler; eksikleri dondurur (test icin)."""
    return [(k, l) for k, m in METIN.items() for l in DILLER if not (m.get(l) or "").strip()]

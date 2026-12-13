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
    "page_metals": ("Değerli Madenler", "Edelmetalle", "Precious Metals"),
    "page_dividends": ("Temettü", "Dividenden", "Dividends"),
    "col_price_native": ("Fiyat (işlem para birimi)", "Kurs (Handelswährung)", "Price (trading currency)"),
    "divp_title": ("Temettü Takibi (son 12 ay)", "Dividenden-Übersicht (letzte 12 Monate)", "Dividend Tracker (last 12 months)"),
    "divp_note": ("Son fiyat gününden geriye 365 gün içinde Yahoo Finance'te temettü kaydı olan hisse ve ETF'ler. Temettü/hisse bu sürede kaydedilen ödemelerin toplamıdır; verim, bu toplamın son fiyata oranıdır (geçmiş ödemeler, gelecek vaadi değildir). Temettü tutarının para biriminin fiyatınkiyle aynı olduğu varsayılır. Tarih, temettü hakkının düştüğü (ex) gündür.",
                  "Aktien und ETFs mit einem Dividendeneintrag bei Yahoo Finance in den letzten 365 Tagen bis zum letzten Kurstag. Dividende je Aktie ist die Summe der in dieser Zeit erfassten Zahlungen; die Rendite ist diese Summe im Verhältnis zum letzten Kurs (vergangene Zahlungen, kein Versprechen für die Zukunft). Die Dividendenwährung wird als identisch mit der Kurswährung angenommen. Das Datum ist der Ex-Tag.",
                  "Stocks and ETFs with a dividend record at Yahoo Finance within 365 days of the last price day. Dividend per share is the sum of payments recorded in that period; the yield is that sum relative to the last price (past payments, not a promise for the future). The dividend currency is assumed to equal the price currency. The date is the ex-dividend day."),
    "divp_count": ("{n} varlık listeleniyor | Medyan verim: %{medyan}", "{n} Anlagen angezeigt | Median-Rendite: {medyan} %", "Showing {n} assets | Median yield: {medyan}%"),
    "divp_none": ("Son 12 ayda temettü kaydı olan varlık bulunamadı.", "Keine Anlage mit Dividendeneintrag in den letzten 12 Monaten gefunden.", "No asset with a dividend record in the last 12 months."),
    "divp_min_yield": ("En az verim (%)", "Mindestrendite (%)", "Minimum yield (%)"),
    "divp_col_ttm": ("Temettü / hisse (12A)", "Dividende je Aktie (12M)", "Dividend per share (12M)"),
    "divp_col_yield": ("Verim %", "Rendite %", "Yield %"),
    "divp_col_npay": ("Ödeme sayısı (12A)", "Zahlungen (12M)", "Payments (12M)"),
    "divp_col_last": ("Son temettü (ex) günü", "Letzter Ex-Tag", "Last ex-dividend day"),
    "divp_col_last_amt": ("Son tutar", "Letzter Betrag", "Last amount"),
    "acc_title": ("TrendSurf Optima - Almanya", "TrendSurf Optima - Deutschland", "TrendSurf Optima - Germany"),
    "acc_intro": ("Devam etmek için giriş yapın veya kayıt olun.", "Bitte melden Sie sich an oder registrieren Sie sich.", "Please sign in or register to continue."),
    "acc_login_tab": ("Giriş", "Anmelden", "Sign in"),
    "acc_register_tab": ("Kayıt Ol", "Registrieren", "Register"),
    "acc_email": ("E-posta", "E-Mail", "Email"),
    "acc_password": ("Şifre", "Passwort", "Password"),
    "acc_password2": ("Şifre (tekrar)", "Passwort (wiederholen)", "Password (repeat)"),
    "acc_name": ("Ad Soyad", "Vor- und Nachname", "Full name"),
    "acc_remember": ("Beni hatırla (90 gün)", "Angemeldet bleiben (90 Tage)", "Remember me (90 days)"),
    "acc_login_btn": ("Giriş Yap", "Anmelden", "Sign in"),
    "acc_register_btn": ("Kayıt Ol", "Registrieren", "Register"),
    "acc_logout": ("Çıkış Yap", "Abmelden", "Sign out"),
    "acc_fill_all": ("Lütfen tüm alanları doldurun.", "Bitte alle Felder ausfüllen.", "Please fill in all fields."),
    "acc_err_login": ("E-posta veya şifre hatalı.", "E-Mail oder Passwort falsch.", "Wrong email or password."),
    "acc_err_pending": ("Hesabınız henüz onaylanmadı. Lütfen bekleyin.", "Ihr Konto wurde noch nicht freigegeben. Bitte warten.", "Your account has not been approved yet. Please wait."),
    "acc_err_locked": ("Çok fazla hatalı deneme. 15 dakika sonra tekrar deneyin.", "Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.", "Too many failed attempts. Try again in 15 minutes."),
    "acc_err_email": ("Geçerli bir e-posta adresi girin.", "Bitte eine gültige E-Mail-Adresse eingeben.", "Enter a valid email address."),
    "acc_err_pw_short": ("Şifre en az 8 karakter olmalı.", "Das Passwort muss mindestens 8 Zeichen haben.", "The password must have at least 8 characters."),
    "acc_err_pw_match": ("Şifreler eşleşmiyor.", "Die Passwörter stimmen nicht überein.", "The passwords do not match."),
    "acc_err_name": ("Ad soyad girin.", "Bitte den Namen eingeben.", "Enter your full name."),
    "acc_err_exists": ("Bu e-posta adresi zaten kayıtlı.", "Diese E-Mail-Adresse ist bereits registriert.", "This email address is already registered."),
    "acc_err_db": ("Hesap veritabanına ulaşılamadı. Lütfen biraz sonra tekrar deneyin.", "Die Kontodatenbank ist nicht erreichbar. Bitte später erneut versuchen.", "The account database is unreachable. Please try again shortly."),
    "acc_reg_ok_pending": ("Kaydınız alındı. Hesabınız yönetici onayından sonra açılacak.", "Registrierung eingegangen. Ihr Konto wird nach der Freigabe durch den Administrator aktiviert.", "Registration received. Your account will be activated after the administrator approves it."),
    "acc_reg_ok_admin": ("Yönetici hesabı oluşturuldu. Giriş yapabilirsiniz.", "Administratorkonto erstellt. Sie können sich anmelden.", "Administrator account created. You can sign in."),
    "acc_admin_badge": ("Yönetici", "Administrator", "Admin"),
    "acc_plan": ("Plan: {plan}", "Tarif: {plan}", "Plan: {plan}"),
    "yorum_btn": ("Grafiği Yorumla", "Chart interpretieren", "Interpret chart"),
    "yorum_loading": ("Grafik analiz ediliyor...", "Chart wird analysiert...", "Analysing chart..."),
    "page_crypto": ("Kriptolar", "Kryptowerte", "Crypto"),
    "page_admin": ("Yönetim", "Verwaltung", "Administration"),
    "page_settings": ("Ayarlar", "Einstellungen", "Settings"),
    "set_title": ("Ayarlar", "Einstellungen", "Settings"),
    "set_account": ("Hesap Bilgileri", "Kontodaten", "Account details"),
    "set_email_ro": ("E-posta (değiştirilemez)", "E-Mail (nicht änderbar)", "Email (cannot be changed)"),
    "set_since": ("Üyelik tarihi: {tarih}", "Mitglied seit: {tarih}", "Member since: {tarih}"),
    "set_phone": ("Telefon (isteğe bağlı)", "Telefon (optional)", "Phone (optional)"),
    "set_save": ("Kaydet", "Speichern", "Save"),
    "set_profile_ok": ("Hesap bilgileriniz kaydedildi.", "Ihre Kontodaten wurden gespeichert.", "Your account details were saved."),
    "set_pw_title": ("Şifre Değiştir", "Passwort ändern", "Change password"),
    "set_pw_old": ("Mevcut şifre", "Aktuelles Passwort", "Current password"),
    "set_pw_new": ("Yeni şifre", "Neues Passwort", "New password"),
    "set_pw_new2": ("Yeni şifre (tekrar)", "Neues Passwort (wiederholen)", "New password (repeat)"),
    "set_pw_btn": ("Şifreyi Değiştir", "Passwort ändern", "Change password"),
    "set_pw_ok": ("Şifreniz değiştirildi. Diğer cihazlardaki oturumlar kapatıldı.", "Ihr Passwort wurde geändert. Sitzungen auf anderen Geräten wurden beendet.", "Your password was changed. Sessions on other devices were signed out."),
    "set_pw_err_old": ("Mevcut şifre hatalı.", "Das aktuelle Passwort ist falsch.", "The current password is wrong."),
    "set_pref_title": ("Tercihler", "Voreinstellungen", "Preferences"),
    "set_pref_lang": ("Varsayılan dil", "Standardsprache", "Default language"),
    "set_pref_strat": ("Varsayılan bütçe stratejisi", "Standard-Budgetstrategie", "Default budget strategy"),
    "set_pref_note": ("Bu tercihler her girişte uygulanır; oturum içinde dilediğiniz gibi değiştirebilirsiniz.", "Diese Einstellungen gelten bei jeder Anmeldung; innerhalb der Sitzung können Sie sie jederzeit ändern.", "These preferences apply at every sign-in; you can still change them during a session."),
    "set_pref_ok": ("Tercihleriniz kaydedildi.", "Ihre Einstellungen wurden gespeichert.", "Your preferences were saved."),
    "plan_free": ("Ücretsiz", "Kostenlos", "Free"),
    "plan_premium": ("Premium", "Premium", "Premium"),
    "acc_role_admin": ("Yönetici hesabı", "Administratorkonto", "Administrator account"),
    "admin_title": ("Yönetim Paneli", "Verwaltungsbereich", "Administration"),
    "admin_denied": ("Bu sayfa yalnız yöneticiler içindir.", "Diese Seite ist nur für Administratoren.", "This page is for administrators only."),
    "admin_tab_members": ("Üyeler", "Mitglieder", "Members"),
    "admin_tab_health": ("Veri Sağlığı", "Datenqualität", "Data health"),
    "admin_pending_title": ("Onay bekleyenler ({n})", "Auf Freigabe wartend ({n})", "Waiting for approval ({n})"),
    "admin_pending_notice": ("{n} kayıt onay bekliyor (Yönetim sayfası)", "{n} Registrierung wartet auf Freigabe (Seite Verwaltung)", "{n} registration waiting for approval (Administration page)"),
    "admin_pending_none": ("Onay bekleyen kayıt yok.", "Keine Registrierung wartet auf Freigabe.", "No registrations are waiting for approval."),
    "admin_members_title": ("Üyeler ({n})", "Mitglieder ({n})", "Members ({n})"),
    "admin_approve": ("Onayla", "Freigeben", "Approve"),
    "admin_reject": ("Reddet ve sil", "Ablehnen und löschen", "Reject and delete"),
    "admin_disable": ("Pasife al", "Deaktivieren", "Deactivate"),
    "admin_enable": ("Etkinleştir", "Aktivieren", "Activate"),
    "admin_delete": ("Sil", "Löschen", "Delete"),
    "admin_delete_confirm": ("Bu hesap kalıcı olarak silinecek.", "Dieses Konto wird endgültig gelöscht.", "This account will be deleted permanently."),
    "admin_delete_yes": ("Evet, sil", "Ja, löschen", "Yes, delete"),
    "admin_status_disabled": ("Pasif", "Inaktiv", "Inactive"),
    "admin_registered": ("Kayıt", "Registriert", "Registered"),
    "admin_last_login": ("Son giriş", "Letzte Anmeldung", "Last sign-in"),
    "admin_never": ("hiç girmedi", "nie angemeldet", "never signed in"),
    "admin_you": ("siz", "Sie", "you"),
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
    "m_crypto": ("Kripto", "Krypto", "Crypto"),
    "m_priced": ("Fiyatı Olan Hisse", "Aktien mit Kurs", "Stocks with price"),
    "m_reliable": ("Güvenilir Değerleme", "Verlässliche Bewertung", "Reliable valuation"),
    "m_last_price": ("Son Fiyat Tarihi", "Letztes Kursdatum", "Latest price date"),
    "m_last_fx": ("Son Kur Tarihi", "Letztes Kursdatum (FX)", "Latest FX date"),
    "movers_up": ("En Çok Yükselenler (son işlem günü)", "Größte Gewinner (letzter Handelstag)", "Top gainers (last trading day)"),
    "movers_down": ("En Çok Düşenler (son işlem günü)", "Größte Verlierer (letzter Handelstag)", "Top losers (last trading day)"),
    "home_note": ("Tüm tutarlar avro (EUR) cinsindendir; Xetra dışı para birimleri ECB kuruyla çevrilir.", "Alle Beträge in Euro (EUR); andere Währungen werden mit dem EZB-Kurs umgerechnet.", "All amounts are in euro (EUR); other currencies are converted at the ECB rate."),
    # butce optimizasyonu (Ana Sayfa)
    "bud_sidebar": ("Bütçe Optimizasyonu", "Budget-Optimierung", "Budget Optimization"),
    "bud_amount": ("Bütçe (EUR)", "Budget (EUR)", "Budget (EUR)"),
    "bud_placeholder": ("Tutar girin, örnek: 20000", "Betrag eingeben, z. B. 20000", "Enter an amount, e.g. 20000"),
    "bud_selected": ("Seçilen: {tutar} EUR", "Gewählt: {tutar} EUR", "Selected: {tutar} EUR"),
    "bud_risk": ("Risk Toleransı", "Risikotoleranz", "Risk tolerance"),
    "bud_max": ("Max Varlık Sayısı", "Max. Anzahl Anlagen", "Max number of assets"),
    "bud_max_help": ("Portföyde kaç farklı varlık olacağını belirler", "Legt fest, wie viele verschiedene Anlagen das Portfolio enthält", "Sets how many different assets the portfolio holds"),
    "risk_Çok Düşük": ("Çok Düşük", "Sehr niedrig", "Very low"),
    "risk_Düşük": ("Düşük", "Niedrig", "Low"),
    "risk_Orta": ("Orta", "Mittel", "Medium"),
    "risk_Yüksek": ("Yüksek", "Hoch", "High"),
    "risk_Çok Yüksek": ("Çok Yüksek", "Sehr hoch", "Very high"),
    "cat_Hisse": ("Hisse", "Aktie", "Stock"),
    "cat_ETF": ("ETF", "ETF", "ETF"),
    "cat_Tahvil": ("Tahvil ETF", "Anleihen-ETF", "Bond ETF"),
    "cat_Nakit": ("Nakit ETF", "Geldmarkt-ETF", "Cash ETF"),
    "cat_ETC": ("ETC (değerli maden)", "ETC (Edelmetall)", "ETC (precious metal)"),
    "cat_Kripto": ("Kripto", "Krypto", "Crypto"),
    "bud_title": ("Önerilen Dağılım - {butce} EUR | Risk: {risk} | Max: {max} varlık", "Empfohlene Aufteilung - {butce} EUR | Risiko: {risk} | Max.: {max} Anlagen", "Suggested allocation - {butce} EUR | Risk: {risk} | Max: {max} assets"),
    "bud_empty": ("Sol panelden bir bütçe girerek optimize edilmiş öneri listesini görün.", "Geben Sie links ein Budget ein, um die optimierte Vorschlagsliste zu sehen.", "Enter a budget in the left panel to see the optimized suggestion list."),
    "strat_title": ("Bütçe Dağılım Stratejisi", "Strategie der Budgetaufteilung", "Budget allocation strategy"),
    "strat_trend_risk": ("Trend-Risk", "Trend-Risiko", "Trend-Risk"),
    "strat_kuresel": ("Optimal Dağılım", "Optimale Aufteilung", "Optimal allocation"),
    "strat_kategori_guvenceli": ("Kategorik Dağılım", "Kategorische Aufteilung", "Category allocation"),
    "strat_side_note": (
        "**Trend-Risk:** Kendi kategorisinde risk başına getirisi en iyi, yükseliş trendindeki varlıklar.\n\n**Optimal Dağılım:** Her kategoride Optima skoru en yüksek varlıklar.\n\n**Kategorik Dağılım:** Adayı olan her kategoriden en yüksek skorlu varlıklar.",
        "**Trend-Risiko:** Aufwärtstrend-Anlagen mit der besten Rendite je Risiko in ihrer Kategorie.\n\n**Optimale Aufteilung:** Je Kategorie die Anlagen mit dem höchsten Optima-Score.\n\n**Kategorische Aufteilung:** Aus jeder Kategorie mit Kandidaten die Anlagen mit dem höchsten Score.",
        "**Trend-Risk:** Uptrend assets with the best return per unit of risk in their category.\n\n**Optimal allocation:** The highest Optima-score assets in each category.\n\n**Category allocation:** The highest-score assets from every category that has candidates."),
    "bud_note_kuresel": (
        "**Optimal Dağılım:** Her kategoriye risk profilinizdeki payı kadar yer ayrılır; kategori içinde Optima skoru en yüksek varlıklar seçilir. Aday olmak için skor en az 60, 1 aylık getiri pozitif olmalı; fiyat 60 günlük ortalamanın altındaysa ve 3 aylık getiri kategori ortancasından düşükse (düşüş trendi) ya da sinyal SAT ise varlık alınmaz. Bir kategoride yeterli aday yoksa kalan yer diğer kategorilerin en yüksek skorlularına geçer. Kategori bütçesi, risk payının seçilen varlıkların ortalama skoruyla ağırlıklandırılmasıyla bulunur; kategori içinde varlıklara eşit pay verilir. **Sinyal** ve **Optima Skoru** tablodaki aynı değerlerdir. Tutarlar avro (EUR) cinsindendir.",
        "**Optimale Aufteilung:** Jede Kategorie erhält so viele Plätze, wie es Ihrem Risikoprofil entspricht; innerhalb der Kategorie werden die Anlagen mit dem höchsten Optima-Score gewählt. Kandidat ist nur, wer einen Score von mindestens 60 und eine positive 1-Monats-Rendite hat; liegt der Kurs unter dem 60-Tage-Durchschnitt und die 3-Monats-Rendite unter dem Kategorie-Median (Abwärtstrend) oder lautet das Signal VERKAUFEN, wird die Anlage nicht aufgenommen. Gibt es in einer Kategorie zu wenig Kandidaten, gehen die freien Plätze an die Besten der anderen Kategorien. Das Kategoriebudget ergibt sich aus dem Risikoanteil, gewichtet mit dem durchschnittlichen Score der gewählten Anlagen; innerhalb der Kategorie erhält jede Anlage den gleichen Anteil. **Signal** und **Optima-Score** sind die Werte der Tabelle. Alle Beträge sind in Euro (EUR).",
        "**Optimal allocation:** Each category gets as many slots as your risk profile gives it; within a category the assets with the highest Optima score are chosen. A candidate needs a score of at least 60 and a positive 1-month return; an asset is left out if its price is below the 60-day average and its 3-month return is below the category median (downtrend), or if its signal is SELL. If a category has too few candidates, the free slots go to the best assets of the other categories. The category budget is the risk share weighted by the average score of the chosen assets; assets within a category get equal shares. **Signal** and **Optima score** are the values shown in the table. All amounts are in euro (EUR)."),
    "bud_note_kategori_guvenceli": (
        "**Kategorik Dağılım:** Uygun adayı olan her kategoriden (Hisse, ETF, Tahvil, Nakit, ETC, Kripto) en yüksek Optima skorlu varlıklar seçilir; sepet kategoriler arasında dengelenir. Kalan yerler kategorilerin sıradaki en yüksek skorlularına gider. Aday olmak için skor en az 60, 1 aylık getiri pozitif olmalı; düşüş trendindeki ya da SAT sinyalindeki varlıklar alınmaz. Kategori bütçesi, risk payının seçilen varlıkların ortalama skoruyla ağırlıklandırılmasıyla bulunur; kategori içinde varlıklara eşit pay verilir. Tutarlar avro (EUR) cinsindendir.",
        "**Kategorische Aufteilung:** Aus jeder Kategorie mit geeigneten Kandidaten (Aktie, ETF, Anleihe, Cash, ETC, Krypto) werden die Anlagen mit dem höchsten Optima-Score gewählt; der Korb wird über die Kategorien ausgewogen. Restliche Plätze gehen an die jeweils nächstbesten Anlagen der Kategorien. Kandidat ist nur, wer einen Score von mindestens 60 und eine positive 1-Monats-Rendite hat; Anlagen im Abwärtstrend oder mit Signal VERKAUFEN werden nicht aufgenommen. Das Kategoriebudget ergibt sich aus dem Risikoanteil, gewichtet mit dem durchschnittlichen Score der gewählten Anlagen; innerhalb der Kategorie erhält jede Anlage den gleichen Anteil. Alle Beträge sind in Euro (EUR).",
        "**Category allocation:** From every category with suitable candidates (stock, ETF, bond, cash, ETC, crypto) the assets with the highest Optima score are chosen; the basket is balanced across categories. Remaining slots go to the next-best assets of the categories. A candidate needs a score of at least 60 and a positive 1-month return; assets in a downtrend or with a SELL signal are left out. The category budget is the risk share weighted by the average score of the chosen assets; assets within a category get equal shares. All amounts are in euro (EUR)."),
    "bud_note": (
        "**Trend-Risk:** Fiyatı 60 günlük ortalamanın üstünde ve 3 aylık getirisi pozitif olan varlıklar, kendi kategorisinde 3 aylık getiri / volatilite (risk başına getiri) sırasına göre seçilir; her varlığa eşit bütçe ayrılır. Kategorilerin sayısı risk toleransına göre belirlenir. **Trend-Risk Puanı** bu sıranın kategori içindeki yüzdeliğidir (en iyi 100). **Sinyal** aynı kuraldan gelir. **Optima Skoru** varlığın genel durumunu özetler; seçimi ve sinyali belirlemez. Boş kalan yerler nakit ETF'leriyle doldurulur. Tutarlar avro (EUR) cinsindendir.",
        "**Trend-Risiko:** Anlagen, deren Kurs über dem 60-Tage-Durchschnitt liegt und deren 3-Monats-Rendite positiv ist, werden in ihrer Kategorie nach 3-Monats-Rendite / Volatilität (Rendite je Risiko) ausgewählt; jede Anlage erhält das gleiche Budget. Die Zahl der Anlagen je Kategorie richtet sich nach der Risikotoleranz. Der **Trend-Risiko-Wert** ist der Perzentilrang innerhalb der Kategorie (beste = 100). Das **Signal** stammt aus derselben Regel. Der **Optima-Score** fasst den allgemeinen Zustand zusammen; er bestimmt weder Auswahl noch Signal. Freie Plätze werden mit Geldmarkt-ETFs gefüllt. Alle Beträge in Euro (EUR).",
        "**Trend-Risk:** Assets whose price is above the 60-day average and with a positive 3-month return are picked in their category by 3-month return / volatility (return per unit of risk); every asset gets an equal budget. The number of assets per category follows the risk tolerance. The **Trend-Risk score** is the percentile rank within the category (best = 100). The **signal** comes from the same rule. The **Optima score** summarizes the general condition; it determines neither the selection nor the signal. Unfilled slots are filled with cash ETFs. All amounts are in euro (EUR).",
    ),
    "bud_crypto_note": ("Kripto için borsanın asgari emir tutarı kontrol edilmez; kesirli adet gösterilir.", "Für Krypto wird der Mindestorderbetrag der Börse nicht geprüft; es werden Bruchteile angezeigt.", "The exchange's minimum order amount is not checked for crypto; fractional quantities are shown."),
    "bud_col_cat": ("Kategori", "Kategorie", "Category"),
    "bud_col_trs": ('Trend-Risk', 'Trend-Risiko', 'Trend-Risk'),
    "bud_col_r3": ('3A %', '3M %', '3M %'),
    "bud_col_r1": ('1A %', '1M %', '1M %'),
    "bud_col_qty": ('Birim', 'Stück', 'Units'),
    "bud_col_amt": ('Tutar €', 'Betrag €', 'Amount €'),
    "bud_col_price": ("Fiyat €", "Kurs €", "Price €"),
    "bud_col_opt": ("Optima", "Optima", "Optima"),
    "bud_pie_cat": ("Kategori Dağılımı", "Kategorieverteilung", "Category allocation"),
    "bud_pie_score": ("Bütçe Sepetinin Optima Skor Bileşimi", "Optima-Score-Zusammensetzung des Budgetkorbs", "Optima score composition of the budget basket"),
    "bud_pie_none": ("Skor bileşimi için yeterli veri yok.", "Nicht genug Daten für die Score-Zusammensetzung.", "Not enough data for the score composition."),
    "bud_pick_hint": ("Analizini görmek için tablodan bir satır seçin.", "Wählen Sie eine Zeile aus, um die Analyse zu sehen.", "Select a row to see its analysis."),
    "bud_detail": ("Detay", "Detail", "Detail"),
    "bud_cash_fill": ("(nakit yedeği)", "(Geldmarkt-Ersatz)", "(cash filler)"),
    "bud_total": ("TOPLAM", "SUMME", "TOTAL"),
    "bud_usage": ("Bütçe Kullanımı", "Budgetnutzung", "Budget usage"),
    "bud_total_amt": ("Toplam Tutar", "Gesamtbetrag", "Total amount"),
    "bud_left": ("Kalan", "Rest", "Remaining"),
    "bud_short": ("İstenen varlık sayısı **{istenen}**, önerilen **{verilen}**. Sistem boş kalan yerleri uygun olmayan bir varlıkla zorla doldurmaz; bütçeyi artırmak veya Max Varlık Sayısı'nı azaltmak bu durumu çözebilir.", "Gewünschte Anzahl Anlagen **{istenen}**, vorgeschlagen **{verilen}**. Freie Plätze werden nicht mit ungeeigneten Anlagen aufgefüllt; ein höheres Budget oder eine kleinere Max.-Anzahl kann helfen.", "Requested number of assets **{istenen}**, suggested **{verilen}**. The system does not force unsuitable assets into empty slots; raising the budget or lowering the max number of assets may help."),
    "bud_overview": ("Piyasa Özeti", "Marktüberblick", "Market overview"),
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
    "metals_title": ("Değerli Madenler (altın, gümüş, platin, paladyum ETC'leri)", "Edelmetalle (Gold-, Silber-, Platin-, Palladium-ETCs)", "Precious Metals (gold, silver, platinum, palladium ETCs)"),
    "metals_note": ("Xetra'da işlem gören, fiziksel ya da vadeli dayanaklı değerli maden ETC'leri; kaldıraçlı ve ters ürünler hariçtir. Fiyat işlem para biriminde gösterilir.", "An Xetra gehandelte Edelmetall-ETCs; gehebelte und inverse Produkte sind ausgeschlossen. Kurse in der Handelswährung.", "Precious-metal ETCs traded on Xetra; leveraged and inverse products are excluded. Prices in trading currency."),
    "metal_filter": ("Maden", "Metall", "Metal"),
    "col_metal": ("Maden", "Metall", "Metal"),
    "metal_gold": ("Altın", "Gold", "Gold"),
    "metal_silver": ("Gümüş", "Silber", "Silver"),
    "metal_platinum": ("Platin", "Platin", "Platinum"),
    "metal_palladium": ("Paladyum", "Palladium", "Palladium"),
    "metal_basket": ("Karma / diğer", "Mix / sonstige", "Mixed / other"),
    "metals_count": ("{n} ürün listeleniyor", "{n} Produkte angezeigt", "Showing {n} products"),
    "crypto_title": ("Kriptolar (Bitvavo, EUR)", "Kryptowerte (Bitvavo, EUR)", "Crypto (Bitvavo, EUR)"),
    "crypto_note": ("Fiyatlar Bitvavo'daki EUR piyasalarının günlük kapanışıdır; hacim son günün EUR cirosudur. Mum grafiği Bitvavo'dan anlık çekilir. Kripto varlıklar çok yüksek oynaklık taşır.", "Kurse sind die Tagesschlusskurse der EUR-Märkte bei Bitvavo; das Volumen ist der EUR-Umsatz des letzten Tages. Kerzen werden live von Bitvavo geladen. Kryptowerte sind sehr volatil.", "Prices are daily closes of the EUR markets at Bitvavo; volume is the last day's EUR turnover. Candles are fetched live from Bitvavo. Crypto assets are highly volatile."),
    "crypto_count": ("{n} kripto listeleniyor (toplam {total})", "{n} Kryptowerte angezeigt (gesamt {total})", "Showing {n} crypto assets (total {total})"),
    "crypto_min_turnover": ("En az günlük ciro (EUR)", "Mindestumsatz pro Tag (EUR)", "Minimum daily turnover (EUR)"),
    "col_turnover": ("Ciro €", "Umsatz €", "Turnover €"),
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
    # skor ve analiz (blok 1b)
    "top_scores": ("En Yüksek Optima Skorlar (güvenilir hisseler)", "Höchste Optima-Scores (verlässliche Aktien)", "Highest Optima Scores (reliable stocks)"),
    "col_score": ("Optima Skor", "Optima-Score", "Optima Score"),
    "col_signal": ("Sinyal", "Signal", "Signal"),
    "sig_AL": ("AL", "KAUFEN", "BUY"),
    "sig_SAT": ("SAT", "VERKAUFEN", "SELL"),
    "sig_TUT_IZLE": ("TUT", "HALTEN", "HOLD"),
    "sig_NONE": ("Veri yetersiz", "Zu wenig Daten", "Insufficient data"),
    "filter_signal": ("Sinyal", "Signal", "Signal"),
    "min_score": ("Asgari Optima Skor", "Mindest-Optima-Score", "Minimum Optima Score"),
    "score_title": ("Optima Skor", "Optima-Score", "Optima Score"),
    "score_breakdown": ("Skoru oluşturan unsurlar", "Bestandteile des Scores", "Score components"),
    "comp_rsi": ("RSI Bölgesi", "RSI-Zone", "RSI zone"),
    "comp_mom": ("Momentum (1 aylık getiri)", "Momentum (1-Monats-Rendite)", "Momentum (1-month return)"),
    "comp_vol": ("Volatilite", "Volatilität", "Volatility"),
    "comp_pe": ("F/K", "KGV", "P/E"),
    "comp_pb": ("PD/DD", "KBV", "P/B"),
    "comp_div": ("Temettü Verimi", "Dividendenrendite", "Dividend yield"),
    "sc_nofund": ("Temel veri yok: teknik bileşenler 100/75 ile ölçeklendi, dilimlerin toplamı taban skora eşittir.", "Keine Fundamentaldaten: technische Komponenten mit 100/75 skaliert, die Summe entspricht dem Basis-Score.", "No fundamentals: technical components scaled by 100/75, slices add up to the base score."),
    "sc_steps": ("Skorun adımları", "Schritte des Scores", "Score steps"),
    "sc_base": ("Taban skor (bileşenlerin toplamı)", "Basis-Score (Summe der Komponenten)", "Base score (sum of components)"),
    "sc_volume_adj": ("Hacim düzeltmesi", "Volumen-Korrektur", "Volume adjustment"),
    "sc_dd_adj": ("Maksimum düşüş düzeltmesi (son 252 gün)", "Korrektur maximaler Rückgang (252 Tage)", "Max drawdown adjustment (last 252 days)"),
    "sc_age": ("Yaş çarpanı (fiyat geçmişi)", "Alters-Faktor (Kurshistorie)", "Age multiplier (price history)"),
    "sc_final": ("Nihai skor", "Endgültiger Score", "Final score"),
    "sc_limited": ("Sınırlı veri: fiyat geçmişi yaklaşık 1 yıldan kısa ({g} işlem günü). Skor %{p} düşürüldü ve AL sinyali verilmez.", "Begrenzte Daten: Kurshistorie unter ca. 1 Jahr ({g} Handelstage). Score um {p} % gesenkt, kein Kaufsignal.", "Limited data: price history under about 1 year ({g} trading days). Score reduced by {p}% and no buy signal is given."),
    "sc_age_cut": ("Fiyat geçmişi {g} işlem günü (3 yıldan kısa): skor %{p} düşürüldü.", "Kurshistorie {g} Handelstage (unter 3 Jahren): Score um {p} % gesenkt.", "Price history {g} trading days (under 3 years): score reduced by {p}%."),
    "sc_stale": ("Skorun dayandığı son fiyat eski ({d}); skor güncel olmayabilir.", "Der letzte Kurs ({d}) ist veraltet; der Score ist evtl. nicht aktuell.", "The latest price ({d}) is stale; the score may be out of date."),
    "sc_missing": ("Bu enstrüman için skor yok: 22 günden az fiyat geçmişi var ya da skor henüz hesaplanmadı.", "Kein Score: weniger als 22 Kurstage oder noch nicht berechnet.", "No score: fewer than 22 price days or not yet computed."),
    "sc_computed": ("Skor {d} tarihinde hesaplandı; fiyat günü {g}.", "Score berechnet am {d}; Kurstag {g}.", "Score computed on {d}; price day {g}."),
    "tech_title": ("Teknik göstergeler", "Technische Indikatoren", "Technical indicators"),
    "ind_rsi": ("RSI (14)", "RSI (14)", "RSI (14)"),
    "ind_ret1m": ("1 aylık getiri %", "1-Monats-Rendite %", "1-month return %"),
    "ind_ret3m": ("3 aylık getiri %", "3-Monats-Rendite %", "3-month return %"),
    "ind_vol": ("Yıllık volatilite %", "Volatilität p. a. %", "Annual volatility %"),
    "ind_trend": ("Trend (fiyat / MA20)", "Trend (Kurs / MA20)", "Trend (price / MA20)"),
    "trend_YUKSELIS": ("Yükseliş", "Aufwärts", "Up"),
    "trend_DUSUS": ("Düşüş", "Abwärts", "Down"),
    "ind_ma20": ("MA20", "MA20", "MA20"),
    "ind_ma50": ("MA50", "MA50", "MA50"),
    "ind_macd": ("MACD / sinyal", "MACD / Signal", "MACD / signal"),
    "ind_52w": ("52 hafta aralığındaki konum %", "Position in 52-Wochen-Spanne %", "Position in 52-week range %"),
    "ind_h52": ("52 hafta yüksek", "52-Wochen-Hoch", "52-week high"),
    "ind_l52": ("52 hafta düşük", "52-Wochen-Tief", "52-week low"),
    "ind_maxdd": ("Maks. düşüş (252 gün) %", "Max. Rückgang (252 Tage) %", "Max drawdown (252 days) %"),
    "ind_voltrend": ("Hacim trendi (5 gün / 20 gün)", "Volumentrend (5 / 20 Tage)", "Volume trend (5 / 20 days)"),
    "vt_ARTIYOR": ("Artıyor", "Steigend", "Rising"),
    "vt_AZALIYOR": ("Azalıyor", "Fallend", "Falling"),
    "vt_NORMAL": ("Normal", "Normal", "Normal"),
    "vt_YOK": ("Hacim yok", "Kein Volumen", "No volume"),
    "loading": ("Veriler yükleniyor...", "Daten werden geladen ...", "Loading data ..."),
    "zoom_days": ("gün", "Tage", "days"),
    "zoom_on": ("Tekerlek: yakınlaştırma (kapatmak için grafiğe tıklayın)", "Mausrad: Zoom (zum Ausschalten ins Diagramm klicken)", "Wheel: zoom (click the chart to turn off)"),
    "zoom_off": ("Tekerlek: sayfa kaydırma (yakınlaştırmak için grafiğe tıklayın; sürükleyerek kaydırın)", "Mausrad: Seite scrollen (zum Zoomen ins Diagramm klicken; Ziehen verschiebt)", "Wheel: page scroll (click the chart to zoom; drag to pan)"),
    "candle_src_crypto": ("Açılış, yüksek, düşük ve kapanış Bitvavo'dan anlık çekilir; veritabanında saklanmaz. Skor ise veritabanındaki kapanışlardan hesaplanır.", "Eröffnung, Hoch, Tief und Schluss werden live von Bitvavo geladen; sie werden nicht in der Datenbank gespeichert. Der Score wird aus den gespeicherten Schlusskursen berechnet.", "Open, high, low and close are fetched live from Bitvavo; they are not stored in the database. The score is computed from stored closing prices."),
    "candle_title": ("Mum grafiği ve göstergeler", "Kerzenchart und Indikatoren", "Candlestick chart and indicators"),
    "candle_src": ("Açılış, yüksek, düşük ve kapanış Yahoo Finance'ten anlık çekilir; veritabanında saklanmaz. Skor ise veritabanındaki kapanışlardan hesaplanır.", "Eröffnung, Hoch, Tief und Schluss werden live von Yahoo Finance geladen und nicht gespeichert. Der Score basiert auf den gespeicherten Schlusskursen.", "Open, high, low and close are fetched live from Yahoo Finance and not stored. The score is computed from the stored closes."),
    "candle_fallback": ("Yahoo'dan mum verisi alınamadı; veritabanındaki kapanış çizgisi gösteriliyor.", "Keine Kerzendaten von Yahoo; es wird die gespeicherte Schlusskurslinie gezeigt.", "No candle data from Yahoo; showing the stored closing-price line."),
    "show_ma": ("MA20 / MA50", "MA20 / MA50", "MA20 / MA50"),
    "show_boll": ("Bollinger bantları", "Bollinger-Bänder", "Bollinger bands"),
    "show_rsi": ("RSI paneli", "RSI-Panel", "RSI panel"),
    "show_macd": ("MACD paneli", "MACD-Panel", "MACD panel"),
    "p_2y": ("2 yıl", "2 Jahre", "2 years"),
    "chart_ma20": ("MA20", "MA20", "MA20"),
    "chart_ma50": ("MA50", "MA50", "MA50"),
    "chart_info_ma20": ("20 günlük basit ortalama", "20-Tage-Durchschnitt", "20-day simple average"),
    "chart_info_ma50": ("50 günlük basit ortalama", "50-Tage-Durchschnitt", "50-day simple average"),
    "chart_info_boll_up": ("20 günlük ortalama + 2 standart sapma", "20-Tage-Durchschnitt + 2 Standardabweichungen", "20-day average + 2 standard deviations"),
    "chart_info_boll_lo": ("20 günlük ortalama - 2 standart sapma", "20-Tage-Durchschnitt - 2 Standardabweichungen", "20-day average - 2 standard deviations"),
    "chart_info_rsi": ("14 günlük göreceli güç endeksi (30 altı aşırı satım, 70 üstü aşırı alım)", "14-Tage-Relative-Stärke-Index (unter 30 überverkauft, über 70 überkauft)", "14-day relative strength index (below 30 oversold, above 70 overbought)"),
    "chart_info_macd": ("12 ve 26 günlük üstel ortalamaların farkı", "Differenz der 12- und 26-Tage-Durchschnitte (exponentiell)", "difference of the 12 and 26-day exponential averages"),
    "chart_info_macd_sig": ("MACD'nin 9 günlük üstel ortalaması", "9-Tage-Durchschnitt des MACD (exponentiell)", "9-day exponential average of MACD"),
    "chart_info_macd_hist": ("MACD ile sinyal farkı", "Differenz von MACD und Signal", "MACD minus signal"),
    "chart_boll": ("Bollinger", "Bollinger", "Bollinger"),
    "chart_boll_up": ("Bollinger üst", "Bollinger oben", "Bollinger upper"),
    "chart_boll_lo": ("Bollinger alt", "Bollinger unten", "Bollinger lower"),
    "chart_macd_hist": ("MACD histogram", "MACD-Histogramm", "MACD histogram"),
    "chart_macd_line": ("MACD", "MACD", "MACD"),
    "chart_macd_sig": ("MACD sinyal", "MACD-Signal", "MACD signal"),
    "help_body": (
        "**Bu ekran ne gösterir?** Xetra'da işlem gören enstrümanların fiyatlarını (günlük kapanış), avro bazlı F/K ve PD/DD oranlarını, temel verileri ve ECB kurlarını gösterir.\n\n"
        "**Veri kaynakları:** Fiyat ve temel veri Yahoo Finance; ABD/Kanada hisselerinde özkaynak, net kar ve hisse sayısı için SEC EDGAR (yayım tarihli); kurlar Avrupa Merkez Bankası; evren Xetra listesi.\n\n"
        "**Güvenilir satır:** Fiyatı güncel olan, ADR ya da çok sınıflı hisse şüphesi taşımayan ve piyasa değeri hesaplanabilen satırlardır. Tarama için yalnızca bu satırlar kullanılmalıdır.\n\n"
        "**Saklama:** Veri tam 10 yıl tutulur; her ayın 1'inde en eski ay silinir.\n\n**Optima Skor (0-100):** Teknik 75 puan (RSI bölgesi 25, 1 aylık getiri 35, yıllık volatilite 15) ve temel 25 puan (F/K 10, PD/DD 8, temettü verimi 7). Temel veri yoksa teknik puan 100/75 ile ölçeklenir. Sonra hacim trendi (+5 / -10 / -3 / +2) ve son 252 günün maksimum düşüşü (-3 / -7) düzeltmeleri, en sonda fiyat geçmişi 3 yıldan kısaysa yaş çarpanı (x0,70 / x0,80 / x0,90) uygulanır. 1 yıldan kısa geçmişte AL sinyali verilmez.\n\n**Sinyal:** SAT: fiyat 20 günlük ortalamanın %2'den fazla altında. AL: fiyat 60 günlük ortalamanın üstünde ve 3 aylık getiri pozitif. Diğer her durumda TUT. Sinyal Optima Skorundan bağımsızdır (skor genel durum ve uyarı puanı olarak kalır). Volatilite puanı, enstrümanın kendi türü (hisse, ETF, ETC, ETN) içindeki sıraya göre verilir: en sakin çeyrek 15, sonraki 10, sonraki 5, en oynak çeyrek 0. Formül Türkiye uygulamasıyla aynıdır; skor her hafta içi sabah veritabanındaki kapanışlardan hesaplanır. Mum grafiği Yahoo Finance'ten anlık çekilir.",
        "**Was zeigt diese Ansicht?** Kurse (Tagesschlusskurse) der an Xetra gehandelten Instrumente, KGV und KBV auf Euro-Basis, Fundamentaldaten und EZB-Kurse.\n\n"
        "**Datenquellen:** Kurse und Fundamentaldaten von Yahoo Finance; für US-/kanadische Aktien Eigenkapital, Jahresüberschuss und Aktienanzahl von SEC EDGAR (mit Veröffentlichungsdatum); Wechselkurse von der Europäischen Zentralbank; Universum aus der Xetra-Liste.\n\n"
        "**Verlässliche Zeilen:** Aktueller Kurs, kein ADR- oder Mehrgattungs-Verdacht und berechenbare Marktkapitalisierung. Für Screenings sollten nur diese Zeilen verwendet werden.\n\n"
        "**Aufbewahrung:** Daten werden genau 10 Jahre gehalten; am 1. jedes Monats wird der älteste Monat gelöscht.\n\n**Optima-Score (0-100):** Technisch 75 Punkte (RSI-Zone 25, 1-Monats-Rendite 35, Volatilität 15) und fundamental 25 Punkte (KGV 10, KBV 8, Dividendenrendite 7). Ohne Fundamentaldaten wird der technische Teil mit 100/75 skaliert. Danach Korrekturen für Volumentrend (+5 / -10 / -3 / +2) und maximalen Rückgang der letzten 252 Tage (-3 / -7), zuletzt ein Alters-Faktor bei weniger als 3 Jahren Kurshistorie (x0,70 / x0,80 / x0,90). Unter 1 Jahr Historie gibt es kein Kaufsignal.\n\n**Signal:** VERKAUFEN: Kurs mehr als 2 % unter dem 20-Tage-Durchschnitt. KAUFEN: Kurs über dem 60-Tage-Durchschnitt und positive 3-Monats-Rendite. Sonst HALTEN. Das Signal ist unabhängig vom Optima-Score (der Score bleibt Gesamtzustand und Warnpunktzahl). Die Volatilitätspunkte richten sich nach dem Rang innerhalb der eigenen Instrumentenart (Aktie, ETF, ETC, ETN): ruhigstes Viertel 15, dann 10, dann 5, volatilstes Viertel 0. Die Formel ist identisch mit der türkischen Anwendung; der Score wird werktags morgens aus den gespeicherten Schlusskursen berechnet. Kerzencharts werden live von Yahoo Finance geladen.",
        "**What does this screen show?** Prices (daily closes) of instruments traded on Xetra, euro-based P/E and P/B ratios, fundamentals and ECB rates.\n\n"
        "**Data sources:** Prices and fundamentals from Yahoo Finance; for US/Canadian stocks equity, net income and share count from SEC EDGAR (with publication dates); FX rates from the European Central Bank; universe from the Xetra list.\n\n"
        "**Reliable rows:** Current price, no ADR or multi-class suspicion and a computable market cap. Only these rows should be used for screening.\n\n"
        "**Retention:** Data is kept for exactly 10 years; on the 1st of each month the oldest month is deleted.\n\n**Optima Score (0-100):** Technical 75 points (RSI zone 25, 1-month return 35, annual volatility 15) and fundamental 25 points (P/E 10, P/B 8, dividend yield 7). Without fundamentals the technical part is scaled by 100/75. Then adjustments for volume trend (+5 / -10 / -3 / +2) and maximum drawdown over the last 252 days (-3 / -7), and finally an age multiplier when the price history is under 3 years (x0.70 / x0.80 / x0.90). With under 1 year of history no buy signal is given.\n\n**Signal:** SELL: price more than 2% below its 20-day average. BUY: price above its 60-day average and a positive 3-month return. Otherwise HOLD. The signal is independent of the Optima score (the score remains the general status and warning score). Volatility points depend on rank within the instrument's own type (stock, ETF, ETC, ETN): calmest quarter 15, next 10, next 5, most volatile quarter 0. The formula is identical to the Turkish app; the score is computed each weekday morning from the stored closes. Candlestick charts are fetched live from Yahoo Finance.",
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

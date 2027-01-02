# TrendSurf Optima DE - Proje Notlari

Bu depo, TrendSurf Optima'nin Almanya surumudur (trendsurf-optima-de). Turkiye
uygulamasindan (cbguler/trendsurf-optima) tamamen bagimsizdir: ortak kod,
skorlama, arayuz, veritabani, dagitim veya is akisi yoktur.

## 0A. Kalici kararlar (12 Kasim 2026)

- Mimari: ayri depo, ayri Supabase projesi, ayri Streamlit dagitimi. Turkiye
  uygulamasina dokunulmaz. Her depo kendi skorlamasina sahiptir.
- Arayuz dili: Almanca, Turkce, Ingilizce (secilebilir).
- Kapsam: Xetra'daki tum hisseler (12.11.2026 itibariyle 1.752 aktif hisse;
  409'u Alman ISIN'li, 829'u ABD kaynakli). Fiyat, urunun Xetra'daki gercek
  EUR fiyatidir; yabanci fiyat kurla cevrilmez ("asla ve asla" kurali aynen gecerli).
- Temel veri: birincil kaynak sarttir. Yahoo temel veri kaynagi olarak kullanilmaz.
- Haber: kamu yayincilari (Tagesschau, DW) kaynak sayilir. Turkiye'deki
  "devlet bagli kaynak dislanir" kurali Almanya'da kamu yayincilari icin
  uygulanmaz (karar: Bahri). Diger kaynaklar icin sahiplik ve tarafsizlik
  denetimi yapilir.
- Enflasyon: yalnizca resmi Destatis ve Eurostat verisi.
- Enstruman kapsami: hisse, ETF (tahvil ETF'leri dahil), ETC, ETN. Sertifika,
  varant, vadeli islemler ve tek tek tahviller kapsam disidir. Bund getiri
  egrisi makro gosterge olarak kullanilir.
- Her yeni Supabase tablosu icin RLS ve acik GRANT zorunludur.
- Her degisiklik bu dosyaya islenir. Surum numarasi zip adinda yer alir.

## Faz 0 - Kaynak dogrulamasi

- faz0_kaynak_testi.py ve .github/workflows/faz0_kaynak_testi.yml: 27 kaynagi
  GitHub calistiricisindan dener (durum, boyut, sure, icerik beklentisi).
- Bilinen not: Xetra liste adresi www.xetra.com'dan
  www.cashmarket.deutsche-boerse.com'a tasinmis (301).
- SEC testleri icin SEC_UA gizli degiskeni (iletisim bilgisi) gerekir;
  tanimli degilse atlanir.

### Faz 0 sonuclari (12 Kasim 2026, calistirici run 43239096061)

- 27 kaynaktan 22'si TAMAM: Xetra listesi, Yahoo (SAP.DE), Boerse Frankfurt
  fiyat akisi, GLEIF, Unternehmensregister, Bundesanzeiger, EQS, BaFin
  (yonetici islemleri, oy haklari), ECB, Bundesbank, Eurostat, sekiz haber akisi
  (Tagesschau ve DW dahil), Kraken, Bitvavo.
- Sorunlu: Destatis GENESIS (zaman asimi), ESAP (esap.europa.eu adresi
  cozumlenmiyor; testten cikarildi), Stooq (CSV yerine HTML donuyor),
  filings.xbrl.org (kosesi parantezleri URL kodlanmadan 403; kodlanirsa 200).
- SEC testleri atlandi (SEC_UA tanimli degil).
- filings.xbrl.org'da SAP SE kaydi var ama hic dosyasi yok; indeksteki
  ulkeler SE, MT, UA, GB, DK, FR, GR, PT, LT. Almanya (DE) ESEF dosyasi yok.
  Alman sirketleri icin birincil temel veri kaynagi olarak kullanilamaz.
- ESEF mali tablolari yalnizca yillik rapordur; ceyreklik veri birincil
  kaynakta makine okunur degildir (acik sorun).

### Faz 0 - Unternehmensregister ve Bundesanzeiger incelemesi (12 Kasim 2026)

- Unternehmensregister: robots.txt arama, yayin ve belge yollarini
  (/de/suche, /de/search, /de/veroeffentlichung, /de/publication ...) otomatik
  erisime kapatiyor. Kullanim kosullari (D061, 01/2018) elle goruntulemeye ve
  kopyalamaya izin veriyor, otomatik toplu erisimden soz etmiyor. Karar:
  zamanlanmis bot ile taranmaz. Mali tablolar (ESEF/XHTML) burada, ama
  otomasyona acik bir API yok.
- Bundesanzeiger: robots.txt yalnizca /nlp (net aciga satis pozisyonlari) ve
  bakim sayfasini kapatiyor. Arama formu (Wicket, oturumlu, 30 dk) captcha
  olmadan calisti. SAP SE aramasi: temettu duyurusu (06.05.2026, hisse basi
  2,50 EUR), genel kurul daveti, birlesme duyurulari dondu; duyuru metni
  acildi. SAP'nin mali tablolari bu aramada cikmadi.
- Sonuc: Bundesanzeiger, KAP'in "sirket duyurulari" tarafinin (temettu, genel
  kurul, birlesme) birincil kaynagi olabilir. Mali tablo (bilanco, gelir
  tablosu) icin otomasyona acik ucretsiz birincil kaynak bulunamadi.
- Net aciga satis: Bundesanzeiger /nlp robots.txt ile kapali; otomatik alinmaz.
- Incelenmeyenler: Bundesanzeiger'in okuyucu tarafi kullanim kosullari
  (sayfada yalnizca yayinci AGB'leri var), Fondsdata (fon fiyatlari).

### Karar degisikligi: temel veri kaynagi (12 Kasim 2026, Bahri)

- Otomasyona acik birincil mali tablo kaynagi bulunamadigi icin: Yahoo'dan
  temel veriye ulasilabiliyorsa Yahoo kullanilir. (Onceki "Yahoo temel veri
  kaynagi olarak kullanilmaz" karari bununla degisti.) Sirket duyurulari
  (temettu, genel kurul, birlesme) icin birincil kaynak Bundesanzeiger'dir.
- Test: Yahoo fundamentals-timeseries ucu (crumb gerektirmez) SAP.DE ve SIE.DE
  icin ceyreklik ve yillik gelir, net kar, ozkaynak dondurdu (SAP son ceyrek
  2026-09-30, EUR). quoteSummary ucu crumb istiyor; crumb istegi 429 verdi,
  bu uca guvenilmez.
- Acik sorun: Xetra'daki ABD kaynakli hisselerde (ornek APC.DE) mali tablolar
  USD, fiyat EUR. F/K, PD/DD gibi oranlar icin para birimi uyumu nasil
  saglanacak, "kur cevirme yasagi" ile birlikte karara baglanmali.

### Karar: yabanci para raporlayan sirketlerde oran hesabi (12 Kasim 2026, Bahri)

- Mali tablosu EUR disinda (ornek USD) olan sirketlerde F/K, PD/DD gibi
  oranlar hesaplanirken mali tablo tutari ECB resmi referans kuruyla EUR'ya
  cevrilir. Fiyat her zaman Xetra'nin gercek EUR fiyatidir; hicbir fiyat kurla
  turetilmez. Kur kullanildigi ekranda belirtilir.
- Faz 0 calistirici testi (run 43243309367): Yahoo temel veri ucu
  calistiricidan da calisiyor (SAP.DE, APC.DE). filings.xbrl.org
  calistiricidan 403 veriyor (zaten kullanilmayacak).

### Karar: veritabani (12 Kasim 2026, Bahri)

- Supabase ucretsiz planinda kisi basina 2 aktif proje siniri dolu oldugu icin
  Almanya tablolari, mevcut TrendSurf Optima Supabase projesinde ayri bir
  semada (de) tutulur. Bu, "ayri Supabase projesi" kararinin yerine gecer.
- Yalitim: Almanya uygulamasi yalnizca "de" semasinda yetkili, ayri bir
  Postgres rolu (tso_de) ile baglanir; public semasina (Turkiye tablolari)
  erisimi yoktur. Kullanici tablosu dahil tum tablolar de semasindadir.
- Bilinen bedel: iki uygulama ayni veritabani kotasini ve baglanti sinirini
  paylasir. Ileride Pro plana gecilirse sema ayri projeye tasinabilir.

### Faz 1 - veritabani baglantisi (30 Kasim 2026)

- Bahri SQL Editor'de: `de` semasi ve `tso_de` rolu (LOGIN, search_path=de,
  USAGE+CREATE on de, public'ten REVOKE ALL), sifre Bahri'de.
- Baglanti: Supabase Session pooler (aws-1-eu-central-1.pooler.supabase.com:5432).
  Ozel rol icin kullanici adi `tso_de.<proje-kodu>` bicimindedir.
- Gizli degisken: SUPABASE_DB_URL (GitHub repository secret).
- db_baglanti_testi.py + .github/workflows/db_baglanti_testi.yml: baglanti, rol,
  search_path, de semasinda yazma ve public tablolarinin OKUNAMADIGI (yalitim) testi.
- Test sonucu (30.11.2026, run 46425861812): 7/7 TAMAM. Baglanti (PostgreSQL 17.6),
  current_user=tso_de, search_path=de, de semasinda tablo olustur/yaz/oku/sil calisiyor;
  public semasinda hicbir tablo adi bile gorunmuyor, okunamiyor; public'e tablo
  olusturulamiyor. Veritabani boyutu 174 MB (ucretsiz kota 500 MB, Turkiye ile ortak).
- Sifre: SQL Editor'de rastgele uretilip dogrudan GitHub secret'ina konuldu; kimsede
  ayrica kayitli degil. Gerekirse ayni yontemle yenilenir (gizli degisken de guncellenir).

### Faz 1 - Xetra evreni (7 Aralik 2026)

- Faz 0 durumu: tamam (kaynak testi, temel veri ve oran kararlari). Faz 1'de veritabani baglantisi 30.11.2026'da
  hazirdi (tso_de, de semasi, 7/7). Bu adim: ilk veri tablosu.
- Kaynak: Xetra "all tradable instruments" CSV (Deutsche Boerse), Faz 0'daki adres; 07.12.2026 tarihli dosya 5.585 kayit:
  ETF 3.240, hisse (CS) 1.747, ETN 389, ETC 209. Tur dagilimi kapsam kararimizla ayni (sertifika, varant, tek tahvil dosyada yok).
  Hisselerin tamami EUR; ABD kaynakli 841 (NAM0), Almanya 246+DAX/MDAX/SDAX (42+54+73) vb. Aktif olmayan: 8 kayit
  (5 PendingDeletion, 3 Inactive).
- Onemli bulgu: ISIN tekrar edebilir (ayni ETF birden fazla islem satiri: ornek EUR ve USD, farkli Instrument ID ve Mnemonic).
  Bu yuzden anahtar `instrument_id`, ISIN yalniz indeks. Fiyat takibi ayni ISIN icin satir bazinda yapilir.
- Tablolar (de semasi): `de.instruments` (kimlik, tur, durum, grup, para birimi, likidite sinifi, listeleme tarihleri,
  listed/first_seen/last_seen), `de.universe_sync_log` (her yuklemenin ozeti). RLS acik; GRANT yalniz tso_de'ye (de
  semasi API'ye acik degil, anon/authenticated'a bilerek hic yetki verilmedi).
- `evren_yukle.py`: indirir, ayristirir (gerekli sutunlar ve liste tarihi dogrulanir), < 4.000 kayit ya da sutun degisimi
  halinde HICBIR sey yazmaz. Dosyada gorunmeyen enstruman silinmez, `listed=false` olur. Idempotent. Is akisi
  `evren_yukle.yml` (dal tetiklemesi ilk calistirma icin, sonra elle/zamanlanmis).
- Test: test_evren_yukle.py 11/11 (ayni ISIN iki satir, kapsam disi tur, bozuk dosya reddi) + gercek dosyayla ayristirma.
- Acik: ETF'lerin alt turu (hisse/tahvil/emtia ETF'i) Xetra dosyasinda yok (Security Sub Type bos); tahvil ETF'i ayrimi
  icin ayri kaynak gerekir (sonraki adimlar). Fiyat gecmisi ve temel veri sonraki adimlar.

### Faz 1 - Veritabani karari: Almanya uygulamasi Neon'a (7 Aralik 2026)

- Karar (Bahri): Turkiye uygulamasi (TSO) Supabase'de kalir; Almanya uygulamasi Neon uzerine kurulur.
- Gerekce: tum evrenin gunluk fiyat gecmisi tahminen 9,5 milyon satir (tahmini 570-860 MB; 130 enstrumanlik ornekten
  hesaplandi, olculmus degil). Supabase ucretsiz plan 500 MB ve 174 MB'i TSO ile ortak dolu. Neon ucretsiz plan: proje basina
  1 GB, 100 proje, toplam 20 GB; sinir asilirsa yazma hatasi verir (hesaplama 5 dk bostan sonra uykuya gecer).
  Sigmazsa sira: Neon'da ikinci proje, sonra 4 yil, sonra 3 yil derinlik (Bahri'nin siralamasi).
- Neon projesi: trendsurf-optima-de, AWS Frankfurt (eu-central-1), Postgres 18, havuzlu baglanti. Gizli degisken: NEON_DB_URL
  (GitHub secret). Parola/baglanti dizesi hicbir yere yazilmaz.
- Test (neon_baglanti_testi.py + neon_baglanti_testi.yml): 8/8 TAMAM (baglanti, rol neondb_owner, TLS 1.3, bos public
  semasi, gecici tabloda yazma/okuma, tablo olusturma yetkisi). Not: havuzlayici arkasinda pg_stat_ssl ic baglantiyi
  gosterir; SSL istemci tarafindan (conn.info) kontrol edilir.
- Sonraki adimlar: evren tablosunu Neon'a yukle (Neon'da `de` semasi gerekmez, public kullanilir); sonra fiyat gecmisi
  (Yahoo chart ucu, period1=0 ile gunluk; range=max aylik doner, kullanilmaz). Supabase'deki `de` semasi ve `tso_de` rolu
  Bahri onayiyla sonra temizlenecek (simdilik dokunulmadi).

### Faz 1 - Evren tablosu Neon'da (7 Aralik 2026)

- `evren_yukle.py` Neon'a tasindi: NEON_DB_URL, tablolar public semasinda (`instruments`, `universe_sync_log`); Supabase'e ozgu
  GRANT/rol satirlari kaldirildi, RLS ileride Data API acilirsa her seyi reddetsin diye acik birakildi.
- Neon'a ilk yukleme: 5.585 kayit (ETF 3.240, hisse 1.747, ETN 389, ETC 209), yeni 5.585, listeden cikan 0. Ayristirma testi 11/11.
- Supabase'deki eski `de.instruments` tablosu artik kullanilmiyor (silme Bahri onayiyla yapilacak).
- Sonraki adim: fiyat gecmisi (Yahoo chart ucu, Xetra mnemonic + ".DE", gunluk, period1=0). Ornek denemede 58 enstrumandan 55'i
  geldi, para birimi Xetra satiriyla uyustu (USD satirlari USD). 404 donenler: PCFN, WGLD (ETC), XRRL (ETN); bu enstrumanlar
  icin ikinci kaynak/yontem gerekecek.

### Faz 1 - Gunluk fiyat gecmisi (7 Aralik 2026)

- Kaynak ve yontem: Yahoo chart ucu, sembol = Xetra mnemonic + ".DE", `period1=0` ile gunluk (range=max aylik doner, kullanilmaz).
  Yanit Xetra degilse ya da para birimi Xetra satirindan farkliysa enstruman yazilmaz (durum `mismatch`). Baska borsanin
  fiyati Xetra fiyati yerine konmaz. USD islem goren Xetra satirlari USD olarak saklanir, kurla cevrilmez.
- Tablolar (Neon, public): `prices` (instrument_id, d, close real, volume bigint; PK instrument_id+d), `corporate_actions`
  (temettu ve bolunme, Yahoo olaylari), `price_status` (enstruman basina durum, ilk/son tarih, satir sayisi, not).
  Kapanis: Yahoo'da bolunmeye gore duzeltilmis, temettuye gore duzeltilmemis. Yahoo degerleri zaten float32 kaynaklidir;
  4 haneye yuvarlanip real saklanir.
- Pilot (150 enstruman, 242.052 satir, 76 bayt/satir) tam evren icin ~9 milyon satir, ~650-700 MB diye tahmin ettirdi; tam
  calisma bunu dogruladi.
- Tam calisma (run 47843896872, 5.580 enstruman, 1 sa 36 dk): 9.304.623 satir; `prices` 665,5 MB (75 bayt/satir); veritabani
  680,9 MB (Neon ucretsiz sinir 1 GB; ~340 MB bos). Yukleyici 900 MB'ta kendiliginden durur.
- Sonuc: ok 5.243 (hisse 1.674, ETF 3.186, ETC 109, ETN 274); fiyat gelmeyen 337:
  * no_data 332: hisse 70, ETF 53, ETC 100, ETN 109 (HTTP 404 veya bos seri).
    Hisse no_data'nin tamami 2026'da Xetra'ya yeni kotasyon (cogu 04.06.2026 ve 19.10.2026'da eklenen ABD hisseleri); Yahoo'da
    Xetra serisi yok ya da bos. ETC/ETN'lerin yaklasik yarisi icin Yahoo'da Xetra kotasyonu yok (ISIN aramasi yalniz Londra,
    Paris, Stuttgart gibi baska borsalari verdi; bunlar kullanilmaz).
  * mismatch 5 (ETN): COMS, RAND (borsa YHD), SCHE, SJPL, XBJF (borsa Berlin): Yahoo'da bu sembol baska borsaya ait; yazilmadi.
- Fiyat gelmeyenler `price_status`'ta kayitli; sonraki gunluk calismalarda yeniden denenir (yeni kotasyonlar zamanla dolabilir).
- Tahmini buyume: ~5.200 enstruman x 1 satir/is gunu x 75 bayt = ~0,4 MB/gun (~100-140 MB/yil); ~340 MB bos yer yaklasik 2-3 yil
  yeter (tahmin; olculmus deger degil).
- Sonraki adim: gunluk guncelleme (is gunleri Xetra kapanisindan sonra, yalniz son ~10 gun yeniden cekilir) ve zamanlama.

### Faz 1 - Gunluk artimli fiyat guncelleme (7 Aralik 2026)

- `fiyat_yukle.py` artimli calisir: 'ok' enstrumanlar icin yalniz son 10 gun yeniden cekilir (duzeltmeleri yakalamak icin), ayni
  gun kapanistan sonra zaten cekilmis olanlar atlanir, fiyati gelmeyenler (no_data/mismatch) yalniz pazartesi yeniden denenir
  (FORCE_RETRY=1 ile her gun). Degismeyen satirlar yeniden yazilmaz (`where ... is distinct from`), boylece sisme olmaz.
- Zamanlama: `.github/workflows/fiyat_yukle.yml`, is gunleri 17:07 UTC (Berlin 18:07 kis / 19:07 yaz; Xetra kapanis muzayedesi 17:35
  Berlin'de biter). Zamanlanmis calisma yalniz main dalinda tetiklenir, bu yuzden dal main'e alininca etkinlesir.
- Ders (performans): ilk surum her enstruman icin ayri veritabani gidis-donusu yapiyordu (GitHub calistiricisi -> Neon Frankfurt);
  36 dakikada bitmedi, iptal edildi. Cekimler 6 is parcacigiyla paralel, yazma 60'lik gruplar halinde toplu yapilinca 2.198
  enstruman 212 saniyede islendi (~0,1 sn/enstruman). Tam gunluk calisma tahminen 8-10 dakika (olculmus: 2.198 icin 3,5 dk).
- Dogrulama (run 47901195752): Xetra kapanisindan sonra, 5.177 enstrumanin 07.12.2026 fiyati var; toplam 9.309.883 satir; prices
  665,8 MB; veritabani 681,5 MB (1 GB sinirina ~342 MB kaldi); 6 gunden bayat 'ok' enstruman: 9 (incelenecek: kotasyon bitisi mi).
- GitHub Actions dakika butcesi: ozel depolar icin GitHub Free plani ayda yaklasik 2.000 dakika (GitHub belgesi; kasim 2026'da
  dolar bazli $12 hakka gecildigini yazan kaynaklar da var, yaklasik ayni). Bu hak TSO is akislariyla ORTAK (ayni hesap).
  Almanya gunluk guncelleme tahminen ayda ~200-250 dakika. Ilk gun harcama: ~150 dakika (tam yukleme 96 dk, iptal edilen 37 dk, diger).
- Gozlem: iptalden sonra yapilan push'lar bir sure koşu tetiklemedi; `gh workflow run fiyat_yukle.yml --ref <dal>` ile elle tetiklendi.
- Sonraki adim: temel veri (Yahoo fundamentals-timeseries; Faz 0 kararlarina gore) ya da bayat 9 enstrumanin incelenmesi.

### Faz 1 - Temel veri (8 Aralik 2026)

- Kaynak: Yahoo fundamentals-timeseries (Faz 0 karari, Bahri 12.11.2026). Yalniz hisseler (1.744). Sembol = mnemonic + ".DE".
  Tablolar (Neon): `fundamentals` (instrument_id, kalem kodu, donem turu A/Q/T, donem sonu, span, para birimi, deger, first_seen,
  last_changed), `fundamental_items` (kod-ad), `fundamentals_status`. Degerler HAM ve Yahoo'nun para biriminde; kurla cevrilmez
  (EUR karsiligi oran asamasinda ECB kuruyla). `as_of` mali donem sonudur, YAYIN TARIHI DEGILDIR; first_seen = verinin bize ilk
  ulastigi gun (ilk yuklemede hepsi 08.12.2026). Gecmise donuk "o gun bilinen veri" testi icin yayin tarihi ayrica gerekecek.
- BULGU (Faz 0'dan farkli): Yahoo'da TotalRevenue hicbir hisse icin gelmiyor; BasicEPS/DilutedEPS yalniz 5 hissede var. Sonuc:
  gelir ve hisse basi kar dogrudan YOK. GrossProfit (1.200 hisse) ve CostOfRevenue (1.199) var; gelir = GrossProfit + CostOfRevenue
  turetmesi mumkun (banka/sigorta gibi sirketlerde ikisi de yok). EPS = net kar / hisse sayisi ile yaklasik hesaplanabilir
  (donem sonu hisse sayisi, ortalama degil). Bu turetmeler burada YAPILMADI; skor asamasinda "turetilmis" etiketiyle yapilacak.
- Calisma (run 48067032009, 3 dk 23 sn): 1.339 hisse ok (ceyreklik 1.318, yillik 1.338), 405 hisse "bos yanit". 225.773 deger;
  yillik 100.828, ceyreklik 99.235, TTM 25.710; `fundamentals` 21,6 MB (100 bayt/satir); veritabani 703 MB.
  Para birimi dagilimi (deger sayisi): USD 122.494, EUR 90.478, GBP 3.479, SEK 3.103, DKK 2.600, CHF 2.429, CAD 724, CNY 381,
  MYR 84, AUD 1. Donem uzunluklari yalniz 3M / 12M / TTM (6M yok).
- Kalem kapsami (hisse sayisi): NetIncome, TotalAssets, StockholdersEquity, PretaxIncome, TotalLiabilities 1.339; Cash 1.337;
  hisse sayisi 1.336; TaxProvision 1.326; TotalDebt 1.318; FreeCashFlow 1.315; OperatingCashFlow 1.307; InterestExpense 1.299;
  CapitalExpenditure 1.277; OperatingIncome ve NormalizedEBITDA 1.232; GrossProfit 1.200; CostOfRevenue 1.199; CashDividendsPaid 926.
- Veri gelmeyen 405 hisse: 370'i 2026'da Xetra'ya yeni kotasyon (ABD kaynakli 241 dahil: ulke dagilimi US 241, SE 21, CH 20,
  GB 17, NL 16, ES 12, IT 12, FR 11, DE 10, IE 10, AT 8, BE 7); 35'i eski kotasyon (ornek: SIKA.DE, CSF.DE Thales, FMNB.DE Leonardo,
  RTO1.DE Rentokil). Yahoo bu .DE sembolleri icin mali tablo baglamamis; sirketin ana borsa sembolu (ISIN ile eslestirilerek)
  denenebilir, fakat eslestirme hatasi riski var; Bahri'ya sorulacak.
- Zamanlama: temel_yukle.yml haftalik (cumartesi 05:23 UTC); main'e alininca etkinlesir. Haftada ~3-4 dakika.

## 08.12.2026 - Faz 1: temel veri, ana borsa kodu ile tamamlama
- Karar (Bahri): .DE'de verisi olmayan 405 hisse aktif; ana borsa koduyla tamamlanacak. Yalniz mali tablo icindir, fiyat her zaman Xetra fiyatidir.
- Yontem: Yahoo ISIN aramasi, Alman borsalari (GER, FRA, STU, BER, DUS, HAM, MUN, HAN, XETRA, GETTEX) disarida, en fazla 3 aday;
  Xetra adi ile Yahoo adinin ilk anlamli kelimesi uyusmuyorsa eslesme KABUL EDILMEZ. Eslesmeler `symbol_map` tablosunda.
- Sonuc (run 48070936492, 4 dk 25 sn): 385 hisse tamamlandi; toplam ok 1.724 / 1.744 hisse. 295.713 satir, fundamentals 29,4 MB,
  veritabani 711,5 MB. Ana borsa dagilimi: NYQ 162, NMS 86, STO 20, EBS 18, LSE 13, MIL 12, MCE 12, PAR 11, AMS 9, diger.
- Kalan 20: 13'unde ISIN aramasinda Alman olmayan kotasyon yok (cogu Alman kucuk sirket); 7'si isim kontrolunde reddedildi
  (F5, Banco BPM, Richemont, International Paper, DO & CO, CF Industries, Monte dei Paschi: kisaltma farki, ayni sirket gorunuyor;
  kontrolu gevsetmek ya da elle onaylamak Bahri'ya sorulacak).
- Para birimi: USD agirlikli; EUR disindaki tablolar icin ECB kuru (fx_rates) sonraki adim.
- Kalan 7 hisse (Bahri karari: Claude'a birakildi): Xetra adi ile Yahoo adi tek tek karsilastirildi, ayni sirket (kisaltma farki); ISIN aramasi
  zaten birebir ISIN ile yapildigindan bu 7 ISIN icin isim kontrolu atlandi (ISIN_ONAYLI). Sonuc (run 48083393887): ok 1.731 / 1.744;
  296.860 satir; veritabani 711,6 MB. Kalan 13: ISIN aramasinda Alman olmayan kotasyon yok (10 DE, BG, LU, SE) - kabul edildi.

## 08.12.2026 - Faz 1: ECB kurlari (fx_rates)
- Kaynak: ECB eurofxref-hist.zip (1999'dan bugune, gunluk, 41 para birimi, ucretsiz). Kur birimi: 1 EUR = rate birim yabanci para
  (yabanci tutari euroya cevirmek icin tutar / rate). Hafta sonu ve TARGET tatillerinde kur yok; oran hesabinda ilgili tarihten
  onceki en son kur kullanilacak (sonraki adim).
- Tablo `fx_rates(d, currency, rate, PK(d,currency))`: 222.456 satir, 15,6 MB, veritabani 727,2 MB. Ek indeks kaldirildi (24 MB -> 15,6 MB).
- RUB kuru ECB'de 01.03.2022'de bitiyor (yayin durduruldu); RUB ile raporlayan 10 deger icin bu tarihten sonra euro cevirimi YAPILAMAZ,
  uretilmeyecek (veri yok olarak kalir). MYR ve CNY 2005'ten, digerleri 1999'dan.
- Zamanlama: fx_yukle.yml hafta ici 15:41 UTC (ECB yayini 16:00 CET'ten sonra); artimli (son tarihten 10 gun geri). main'e alininca etkinlesir.
  Dogrulama kosusu: run 48085726146 (tum gecmis, 9 sn) ve ek indeks sonrasi ikinci kosu, ikisi de basarili.

## 08.12.2026 - Faz 1: valuation_current (euro bazli F/K ve PD/DD)
- `oran_hesapla.py` SQL gorunumunu olusturur (her okumada guncel veriden hesaplanir, zamanlama yok); calistirma: `oran_hesapla.yml` (elle/dal).
- Kurallar: fiyat = Xetra son kapanis; piyasa degeri = fiyat x donem sonu hisse sayisi (OrdinarySharesNumber); net kar = TTM
  NetIncomeCommonStockholders (yoksa NetIncome); ozkaynak = son Q/A StockholdersEquity. Mali tablo tutari kendi as_of tarihindeki ECB kuruyla
  euroya cevrilir (tatilde 10 gune kadar onceki kur; daha eskiyse oran bos). TTM net kar tek kurla cevrilir (ceyrek ortalama kur kullanilmaz).
  F/K net kar <= 0 ise, PD/DD ozkaynak <= 0 ise bos. as_of yayim tarihi degil: yalniz "bugunku durum" icin, geriye donuk test icin degil.
- Sonuc (run, 08.12): 1.674 hisse; piyasa degeri 1.661; F/K 1.277; PD/DD 1.572. Net kar para birimi: USD 872, EUR 658, GBP 35, SEK 33, CHF 33,
  DKK 20; kuru bulunamayan yok. Bos nedenleri: net kar <= 0 378, ozkaynak <= 0 89, net kar yok 16, ozkaynak yok 10, hisse sayisi yok 13.
  F/K yuzdelikleri (5/25/50/75/95): 6,3 / 13,1 / 21,1 / 33,6 / 90,9. PD/DD: 0,48 / 1,3 / 2,6 / 5,7 / 16,8.
- Bilinen sinirlar (bayrak/uyari, hesaptan cikarilmadi): adr_suspect (1 hisse: Alibaba ADR, fiyat ADR basina, hisse sayisi adi hisse; mcap sisik),
  stale_price (3 hisse, ornek Berkshire A son fiyat 2021), cok sinifli hisselerde Yahoo hisse sayisi tek sinif olabilir (ornek Berkshire B:
  BRYN F/K 0,01 hatali). Uc degerler (F/K < 2: 14, F/K > 100: 56, PD/DD < 0,1: 9) genelde tek seferlik kar/zarar ya da cok kucuk sirket.
  Ekran/puanlama bayrakli ve uc satirlari ayiklamali; cok sinifli sirketler icin genel bir dogrulama henuz yok.
- Saglamlastirma (08.12.2026, dal faz1-oran-saglamlastir): valuation_current'a bayraklar eklendi: adr_suspect (1), stale_price (3),
  multi_class_suspect (10: Berkshire A/B, Sartorius ST/VZ, Sixt ST/VZ, Draegerwerk ST/VZ, Baywa; Yahoo tek hisse sayisini iki sinifa uygulamis),
  extreme_value, reliable. Cok sinif tespiti: ayni net kar + donem + para birimi + adin ilk 4 harfi ayni olan satirlarin piyasa degerleri
  %20'den fazla ayriliyorsa supheli (Alphabet, Investor, Maersk, Henkel, VW, Ericsson tutarli). Yahoo degerleri milyona yuvarlar; ad on eki sarti
  tesadufi esitlikleri eler (ilk surumde 24 supheli, 14'u yanlis alarmdi). Sinir: ayni sirketin yalniz bir sinifi Xetra'da ise tespit edilemez.
  Sonuc: 1.674 hisseden guvenilir 1.648; guvenilir ve F/K olan 1.266, PD/DD olan 1.561; guvenilir ama uc degerli 51. Ekran yalniz reliable kullanmali.
- Resmi kaynak arastirmasi (Bahri sorusu, KAP benzeri): Almanya'da KAP gibi tek, yapilandirilmis, API'li kaynak yok. Secenekler: ABD hisseleri icin SEC EDGAR
  (data.sec.gov, ucretsiz, anahtarsiz, XBRL companyfacts, `filed` yayim tarihi var, ceyreklik 10-Q); AB icin ESEF (yalniz yillik, filings.xbrl.org JSON API,
  eksik olabilir) ve ESAP (veri toplama 07.2026'da basladi, kamuya erisim 07.2027). Unternehmensregister/Bundesanzeiger resmi ama insan arayuzlu.
  Karar bekliyor: EDGAR ile ABD hisselerinin mali tablo ve hisse sayisini dogrulamak/ikame etmek.

## 10.12.2026 - Faz 1: SEC EDGAR (ABD/Kanada ISIN'li hisseler) ve Yahoo karsilastirmasi
- Zamanlanmis kosular (kontrol): fiyat (08.12 slotu 09.12 02:30 UTC'de) ve kur kosulari basarili, fakat GitHub zamanlamasi 9-14 saat gecikiyor;
  09.12 fiyat slotu 10.12 06:20 UTC'ye kadar hic calismadi. Yahoo gunluk barlarinda son gunun kapanisi saatlerce bos geliyor (09.12 bari 14 saat sonra bile None);
  kod bos kapanisi atiyor, sonraki kosu 10 gunluk ust uste bindirmeyle dolduruyor. 08.12 icin yalniz 448/5.243 enstrumanin son gunu 08.12 idi (dogrulanmadi varsayim:
  Yahoo son gun kapanisini ertesi gun isliyor, fiyatlar 1 gun geriden gelebilir). `saglik_kontrol.py` (salt okunur rapor) eklendi.
- SEC kurali: iletisim e-postali User-Agent zorunlu (yoksa 403). GitHub secret `SEC_USER_AGENT` (Bahri ekledi). E-posta kodda yok.
- `edgar_yukle.py`: ISIN (US/CA) -> ticker (symbol_map ya da Yahoo ISIN aramasi) -> SEC CIK; SEC adi ile Xetra adi uyusmazsa ya da ticker yoksa aday SEC sirketleri
  Yahoo ile FINANSAL DOGRULAMA'ya girer (ayni donem sonunda >= 2 deger %0,5 icinde uyusursa kabul). Sonuc: 842 hisseden 833 eslesti (816 isimle, 17 finansal dogrulamayla:
  Alphabet, Berkshire, HP, IBM, 3M, GE Aerospace, AT&T, PG&E ...), 830'unda us-gaap verisi var; eslesmeyen 9 (IFRS/40-F/20-F: BioNTech, Alibaba ADR, Kinross, Eldorado,
  Nutrien vb. ya da yeni: Anthropic). Yanlis adaylar dogrulamada elendi (Barrick->Abacus, Sernova->Sinovac, Energy Fuels->Eaton Vance).
- Tablolar: edgar_map, edgar_facts (86.988 satir, 9,9 MB; ozkaynak, net kar sureli, kapak hisse sayisi; as_of, start, value, filed, form), edgar_status. Veritabani 737,8 MB.
- Karsilastirma (Yahoo vs EDGAR): ozkaynak 644 ayni-tarihli cift, %98,3 (633) %0,5 icinde, %99,1 (638) %5 icinde; yillik net kar 2.670 cift, %99,2 %0,5 icinde;
  hisse sayisi 702 cift, %95,7 (672) %5 icinde (uyumsuzlar iki yonlu, ornek Waters EDGAR 98,3M / Yahoo 196,5M).
  Yahoo 52/53 haftalik mali takvimli sirketlerde donem sonunu ay sonuna yuvarliyor (26.09 -> 30.09; Apple, Cisco, AMD, Intel, Pfizer ...): Yahoo as_of tam donem sonu degil.
- YAYIM GECIKMESI (ilk bildirim tarihi - donem sonu): ceyreklik medyan 34 gun (%90: 39), yillik medyan 51 gun (%90: 59). Geriye donuk testte as_of + bu gecikme kullanilabilir;
  EDGAR'da gercek `filed` tarihi var.
- SINIR: companyfacts cok sinifli sirketlerde (Alphabet, Berkshire, Shopify, Liberty, Lennar) kapak hisse sayisini VERMIYOR (boyutlu veri disarida); bu sirketlerin hisse sayisi
  EDGAR'dan alinamiyor, cok sinif sorunu EDGAR ile cozulmedi.
- Karar bekliyor: EDGAR'i ABD hisselerinde esas alma (valuation_current'ta ozkaynak/net kar/hisse sayisi, EDGAR varsa onu kullan, yoksa Yahoo) ve haftalik zamanlama.

## 10.12.2026 - Faz 1: EDGAR esas kaynak (dal faz1-edgar-esas)
- Karar (Bahri onayi): ABD/Kanada hisselerinde ozkaynak, net kar ve hisse sayisi icin EDGAR varsa ve donemi Yahoo'dan en fazla 15 gun eski degilse EDGAR esas, yoksa Yahoo.
- Net kar TTM EDGAR'da yoktur, TURETILIR: son FY + YTD - onceki yil ayni donem YTD (52/53 haftalik takvim icin birkac gun tolerans); son donem yillikse FY.
  `edgar_ttm` tablosu (instrument_id, as_of, value, filed, method). Yahoo TTM ile karsilastirma: 679 cift, %98,7 (670) %1 icinde; 772 sirkette TTM var (55'inde son donem yillik).
- valuation_current: yeni kaynak sutunlari ni_src / eq_src / sh_src ve yayim tarihleri ni_filed / eq_filed / sh_filed (yalniz EDGAR satirlarinda dolu).
  Dagilim: ozkaynak EDGAR 710 / Yahoo 954; net kar EDGAR 697 / Yahoo 962; hisse sayisi EDGAR kapak 627 / Yahoo 1.034. EDGAR degerlerinin medyan yasi (yayimdan beri) net kar 36, hisse 37 gun.
  Kapsam: F/K 1.280, PD/DD 1.572; guvenilir 1.648; Apple gibi 52/53 haftalik sirketlerde donem sonu artik tam (26.09).
- EDGAR zamanlamasi: edgar_yukle.yml haftalik (cumartesi 06:37 UTC), main'e alininca etkinlesir; ayrica elle calistirilabilir. Haftada ~2,5 dakika.
- Siradaki: gecmis TTM / ozkaynak serisi (geriye donuk test icin yayim tarihli), Avrupa icin ESAP (07.2027), Streamlit ekrani.

## 10.12.2026 - Faz 1: EDGAR gecmis serileri, yayim tarihli (dal faz1-edgar-gecmis)
- EDGAR derinligi 4 yildan 10 yila cikarildi (YIL_SINIRI=10): edgar_facts 227.146 satir, 30,1 MB (4 yilda 9,9 MB idi). 831 sirket 'ok', 2 'no_data', 9 eslesmeyen.
- Yeni edgar_gecmis.py (agsiz, yalniz edgar_facts'tan hesaplar; edgar_yukle.yml icinde yukleyiciden sonra calisir, her seferinde bastan uretir):
  edgar_eq_hist (her donem sonu icin ILK bildirilen ozkaynak ve ilk bildirim tarihi) 28.794 satir; edgar_ttm_hist (her donem sonu icin yalniz o gune kadar bilinen verilerle turetilmis TTM net kar) 25.146 satir. Toplam 4,8 MB. 792 sirkette TTM serisi, sirket basina medyan 37 donem, en eski donem sonu 25.12.2016.
- Geriye donuk test kurali (T tarihinde bilinen son deger): filed <= T olan satirlar arasinda as_of'u en buyuk olan:
  select distinct on (instrument_id) * from edgar_ttm_hist where filed <= :T order by instrument_id, as_of desc, filed desc
- Ilk bildirimden sonraki duzeltmeler (restatement) gecmis tablolara yansimaz; guncel degerler edgar_facts'ta kalir. Bu bilincli: o gun kamuya acik olan deger kullanilir.
- Kontroller (hepsi workflow ciktisi): yayim tarihi donem sonundan once olan satir 0 (tek veri hatasi, 0P8 ozkaynak 30.09.2021 / bildirim 09.08.2021, filtreyle atildi); en son TTM edgar_ttm ile 774/774 ayni;
  yayim gecikmesi medyan 36, %90 55 gun; Yahoo karsilastirmasi: yillik net kar 3.065 donemde %1 icinde 2.980 (%97,2); TTM 1.278 donemde 1.261 (%98,7); ozkaynak 5.906 donemde 5.750 %0,5 icinde (%97,4).
- Uzun gecikmeli satirlar: 254 sirkette 507 donem, ilk yayim 120 gunden sonra (en uzun 955 gun). Neden: sirket o donemde halka acik/XBRL'li degildi (ornegin SPAC birlesmesi) ve veri ilk kez sonraki bir bildirimde karsilastirma olarak gorundu. Yayim tarihi dogru tutuldugu icin look-ahead yok, backtest o tarihten once kullanmaz.
- Depo: veritabani 763,6 MB / 1024 MB (kalan ~260 MB). Fiyat buyumesi tahmini ~0,4 MB/gun (DOGRULANMADI, olculecek).

## 10.12.2026 - Faz 1: depo olcumu (dal faz1-depo-olcum)
- saglik_kontrol.py artik depo raporu da veriyor ve her calismada `depo_olcum` tablosuna (zaman, db_bayt, fiyat_satir, son_fiyat_gunu) bir satir yaziyor; gercek buyume bu kayitlardan okunacak.
- Olcum (10.12.2026): veritabani 763,6 MB. prices 666,2 MB (tablo 463,6 + indeks 202,4), 9.315.614 satir, satir basina 75 bayt, 24 Mart 1995'ten beri. Digerleri: edgar_facts 30,1; fundamentals 29,5; fx_rates 15,6; corporate_actions 4,5; edgar gecmis 2x2,4.
- Fiyat buyumesi: son ~60 gunde gunluk ortalama 4.871 yeni satir = ~0,35 MB/gun = ~88 MB/yil (252 islem gunu). Yillik satir: 2016 346.650 ... 2025 870.709, 2026 1.020.473 (enstruman sayisi 1.421 -> 5.242).
- Karar (Bahri): 10 yillik veri tutulur, her yeni yila girerken en eski yil silinir. Takvim kurali onerisi: yil Y'de `d >= (Y-10)-01-01` tutulur (2026'da 2016'dan itibaren). Fiyat satiri: 2016+ = 6.677.991 satir (~478 MB, simdikinden ~188 MB az).
- DIKKAT: DELETE dosya boyutunu kuculmez (Neon boyutu dosya boyutuna gore sayar); bos kalan sayfalar sonraki eklemelerde yeniden kullanilir. VACUUM FULL / yeni tabloya kopya gecici iki kat yer ister (666 + 478 MB > 1 GB), bu yuzden uygulanamaz. Bu yuzden silme ile boyut hemen dusmez, ~188 MB'lik alan sonraki ~2 yilin buyumesini karsilar.
- Tahmin (DOGRULANMADI, varsayim: enstruman sayisi 5.240 sabit, 1,32 milyon satir/yil, 75 bayt/satir): fiyat tablosu 10 yil kurali ile 2030 sonunda ~780 MB, kalici durumda (her yil tam doluyken, 11 takvim yili) ~1,09 GB; digerleri ~90 MB. Yani ~2033-2035'ten sonra 1 GB'a sigmaz; o zamana kadar olculerek yeniden bakilir.

## 10.12.2026 - Faz 1: 10 yillik saklama kurali (dal faz1-saklama)
- Karar (Bahri): 10 yillik veri tutulur, her yeni yila girerken en eski yil silinir. Kural saklama.py'de: yil Y'de `tarih >= (Y-10)-01-01` tutulur (2026'da 2016-01-01; 01.01.2027'de 2016 silinir). Pencere yil icinde 10'dan 11 takvim yilina buyur.
- yillik_temizlik.py: fiyat, kurumsal islemler, kur, temel veri, EDGAR tablolarindan kesimden eski satirlari siler (yil yil parcali), price_status.first_date'i gunceller, VACUUM (ANALYZE) calistirir.
  Varsayilan RAPOR modudur (silmez). Silme: workflow'u elle `uygula=true` ile ya da 2 Ocak zamanlamasiyla. Guvenlik: tek seferde fiyat satirlarinin %40'indan fazlasi silinecekse durur (ZORLA=1 ile asilir).
- Rapor (10.12.2026, silinmedi): prices 2.637.623 satir (%28,3; 9.315.614 -> 6.677.991), corporate_actions 9.584, fx_rates 135.886 (%61,1; ~9,5 MB); fundamentals ve EDGAR tablolari 0 (zaten 2016'dan itibaren).
- Yukleyiciler pencereye uyduruldu: fiyat_yukle yeni enstrumani yalniz kesimden itibaren ceker (onceden tum gecmis), fx_yukle ilk yuklemede yalniz kesimden itibaren yazar. EDGAR ayikla 3650 gunluk kayan pencere olarak kaldi (kesimden dar, cakisma yok).
- Ilk temizlik henuz UYGULANMADI (Bahri onayi bekliyor): `Yillik Temizlik` workflow'u uygula=true ve zorla=false ile (%28,3 < %40).
- Not: DELETE dosya boyutunu kuculmez; ~188 MB'lik bos alan sonraki ~2 yilin buyumesini karsilar. Yillik 2 Ocak temizligi ayni mantikla yeniden kullanilacak alan acar.

## 10.12.2026 - Faz 1: saklama kurali aylik takip (dal faz1-saklama-aylik) - onceki yillik kurali gunceller
- Ilk silme (yillik kurala gore, kesim 01.01.2016) yapildi: prices 2.637.623, corporate_actions 9.584, fx_rates 135.886 satir; veritabani dosyasi 763,6 MB (kuculmez).
- Karar (Bahri): pencere TAM 10 yil, aylik takip. Her ayin 1'inde `kesim = (yil-10) yilinin ayni ayinin 1'i`; kesimden onceki her sey silinir, yani her ay tam bir ay. Ornek: 01.01.2027 -> Aralik 2016 silinir; 01.02.2027 -> Ocak 2017. Ayni ay icinde kesim ayni (gecikmeli zamanlanmis calisma sonucu degistirmez). Pencere hep 10 yil + icinde bulunulan ay.
- Dosya adlari: aylik_temizlik.py, test_aylik_temizlik.py, .github/workflows/aylik_temizlik.yml (zamanlama `23 3 1 * *`; elle calistirilinca varsayilan RAPOR, silmek icin uygula=true). Yukleyiciler (fiyat_yukle, fx_yukle) ayni kesim_tarihi'ni kullanir.
- Hata duzeltildi: yil_araliklari, kesim silinecek en eski verinin yiliyla ayni yildaysa bos liste donuyordu (hicbir sey silinmezdi); test eklendi.
- Gecis (Bahri karari, secenek 1): birikmis 11 aylik fazla veri (Ocak-Kasim 2016) birlikte bir kez silinir: kesim 01.12.2016. Rapor: prices 316.888 (%4,7), corporate_actions 1.434, fx_rates 7.316, fundamentals 1 satir. Birlestirmeden sonra workflow `uygula=true` ile calistirilacak.
- Boyut tahmini (DOGRULANMADI; 5.240 enstruman sabit, 1,32 milyon satir/yil, 75 bayt/satir varsayimi): kalici durumda fiyat ~990 MB + diger ~90 MB = ~1,08 GB; gercek buyume depo_olcum kayitlarindan izlenecek.

## 10.12.2026 - Faz 1: Streamlit ekrani v0.1 (dal faz1-ekran)
- Istek (Bahri): Turkiye uygulamasina benzer arayuz; ek olarak Turkce, Almanca, Ingilizce dil secimi.
- Dosyalar: app.py (ekran), de_i18n.py (3 dilli metinler, tr/de 1.234,56 - en 1,234.56 sayi bicimi, tarih), de_tema.py (Turkiye ile ayni palet: zemin #f0f4f8, kenar cubugu #d0e4ff, lacivert #1b2a4a), de_veri.py (salt okunur veri katmani; oturum readonly), .streamlit/config.toml, logo.png ve favicon.png (Turkiye uygulamasindan), requirements.txt (Streamlit Cloud).
- Sayfalar: Ana Sayfa (sayilar, en cok yukselen/dusen 8 guvenilir hisse), Hisseler (arama, yalniz guvenilir, piyasa degeri/F-K/PD-DD filtreleri, siralama; satir secince fiyat+hacim grafigi, avro piyasa degeri/F-K/PD-DD, temel veriler, EDGAR yayim tarihli gecmis, temettu ve bolunmeler), ETF/ETC/ETN, Doviz Kurlari (ECB), Veri Sagligi, Yardim.
- Dil: kenar cubugundan secilir, URL'de ?dil=de ile de acilir; varsayilan Turkce. Metinler de_i18n.py'de tek yerde; test_de_i18n.py her metnin uc dilde dolu ve yer tutucularin ayni oldugunu denetler.
- Fiyat grafigi KAPANIS cizgisidir (mum degil): veritabaninda acilis/yuksek/dusuk yok. Donemler 1 ay - 10 yil.
- Testler: test_de_i18n.py 11/11; test_ekran.py (yerel Postgres + sentetik veri, ekran_test_verisi.py ile) 26/26: sorgular, salt okunur oturum, 6 sayfa x 3 dil hatasiz. Sentetik veri yalniz gelistirme icin; EKRAN_DEMO=1 ile ekranda "DEMO VERISI" seridi cikar (uretimde bu degisken tanimli degil).
- Gercek veride dogrulama (Ekran Kontrol workflow'u, salt okunur): 1.674 fiyatli hisse, 1.648 guvenilir, F/K 1.280, PD/DD 1.572 (valuation_current ile ayni); 3.838 fon (3.240 ETF, 389 ETN, 209 ETC; 269 fiyatsiz); hisse listesi 4,0 sn, fiyat gecmisi 10 yil 1,5 sn, kurlar 1,3 sn, saglik 5,5 sn. Ekran sonuclari 10 dk (saglik 30 dk) onbellekte tutulur.
- Bilinen sinirlar: grafik tarih ekseni ay adlari Ingilizce gelir (Plotly); ADR/cok sinifli hisse sayisi sorunlari ekranda kalite etiketiyle gosterilir; giris/kullanici yonetimi YOK - uygulama Streamlit Cloud'da ozel (yalniz davet edilen e-postalar) yayinlanmali.
- Siradaki: Streamlit Cloud'a dagitim (Bahri): repo cbguler/trendsurf-optima-de, ana dosya app.py, Secrets'a NEON_DB_URL, paylasimi ozel yap.

## 11.12.2026 - Faz 1, Blok 1a: Optima Skor motoru (dal faz1-skor)
- Istek (Bahri): Turkiye uygulamasinda ne varsa ayni sistem; once skor ve analiz blogu. Karar: skor formulu ilk surumde Turkiye'dekiyle BIREBIR; Almanya icin esik ayari sonra, Bahri onayiyla.
- Dosyalar: skor_motoru.py (saf hesap, veritabani yok), skor_hesapla.py (gunluk betik, `scores` tablosu + dogrulama raporu), test_skor_motoru.py, .github/workflows/skor_hesapla.yml.
- Formul (Turkiye scoring.py, app.py, worker.py, uyari_katmani.py'den tasindi): teknik 75 (RSI(14) bolgesi 25 + 1 aylik getiri 35 + yillik volatilite 15) + temel 25 (F/K 10 + PD/DD 8 + temettu verimi 7); temel veri yoksa teknik x 100/75. Sonra hacim trendi (+5/-10/-3/+2) ve son 252 gunun maks. dususu (<-%50: -3, <-%70: -7), sonra yas carpani (<260 islem gunu x0,70 ve AL sinyali yok; <520 x0,80; <780 x0,90). Sinyal: GUCLU AL / KADEMELI AL / TUT IZLE / KADEMELI SAT / NET SAT.
- Turkiye'ye ozgu katmanlar TASINMADI: tedbir, KAP, MSCI Turkiye rejimi, PD/DD erken uyari carpani.
- Turkiye'de tutarsiz/belirtilmemis olup BENIM SECTIGIM (Bahri onayina acik) noktalar: (1) trend = son kapanis >= 20 gunluk ortalama (Turkiye listede ret1m>=0, detayda MA20 kullaniyor); (2) volatilite penceresi son 63 islem gunu (Turkiye toplu listede 3 aylik veri); (3) temettu verimi = son 365 gundeki temettu toplami / son kapanis, para birimi KONTROL EDILMEDI; (4) temel veri var sayilan = valuation_current'ta `reliable` olup F/K ya da PD/DD dolu; (5) yas esikleri Turkiye BIST kurali olan 260/520/780 islem gunu, ama Almanya'da veritabani en fazla 10 yil tutuyor.
- Testler: test_skor_motoru.py 21/21; Turkiye kodunun KENDISIYLE karsilastirma: optima_score ve sinyal 3000 rastgele girdide birebir, yas kademesi/carpani ayni, bilesen ayristirmasi ayni, RSI/MACD/hacim-dusus duzeltmesi 200 rastgele seride birebir. Yerel sentetik veride betik hatasiz (47 enstruman).
- Calistirma: dal push'u ve elle calistirma varsayilan YALNIZ RAPOR; tabloyu yazmak icin elle `yaz=true`; zamanlanmis calisma (main) tabloyu yazar (hafta ici sabah 04:47 UTC).

## 11.12.2026 - Faz 1, Blok 1b: skor ve analiz arayuzu (dal faz1-skor-ekran)
- Kararlar (Bahri): saklama 10 yil KALIR (sorun cikarsa 5 yil sonra gundeme gelir); mum grafigi depoya OHLC eklenmeden, secilen enstruman icin Yahoo'dan ANLIK cekilir (depo siniri nedeniyle). Hacim zaten depoda. Kripto alim satimi ve Turkiye'deki gibi simulasyon yol haritasina eklendi (henuz yapilmadi; kripto icin veri kaynagi karari Bahri'ye ait, simulasyon icin once Turkiye kodu okunacak).
- Hisseler ve ETF/ETC/ETN tablolarina Optima Skor ve Sinyal sutunlari (sinyal yazi rengi Turkiye gibi), sinyal filtresi, asgari skor, skora gore siralama; Ana Sayfa'ya en yuksek 10 skor (guvenilir, bayat olmayan).
- Detay: skor paneli (skor, sinyal, hesap zamani, bayat/sinirli veri/yas kesintisi uyarilari), bilesen pastasi (temel veri yoksa 100/75 ile olceklenir), skor adimlari (taban, hacim, maks. dusus, yas carpani, nihai), teknik gostergeler (RSI, getiriler, volatilite, trend, MA20/MA50, MACD, 52 hafta, maks. dusus, hacim trendi).
- Mum grafigi (yahoo_ohlc.py, teknik_gosterge.py): Yahoo chart API range=2y, 1 saat onbellek; donemler 3 ay - 2 yil; hacim paneli; istege bagli MA20/MA50, Bollinger, RSI, MACD panelleri. Yahoo yanit vermezse kapanis cizgisi grafigine duser. Skor veritabanindaki kapanislardan hesaplanir, mumlar Yahoo'dan gelir; ikisi ayni sembol ve ayni kapanis kaynagidir.
- Gosterge serileri skor motorundaki son-deger fonksiyonlariyla ayni tanimlidir (RSI basit ortalamali, MACD 12-26-9, Bollinger 20 gun 2 sigma); test_gosterge.py bunu dogrular (16/16), Yahoo ayristirma testleri dahil.
- Dil: 70 yeni metin 3 dilde; yardim sayfasina Optima Skor aciklamasi eklendi.
- Dogrulama: yerel test_ekran.py 26/26 (demo veri); tarayicida (Playwright) hisse ve fon detayi, tum anahtarlar acik, istisna yok. Yerel testin YAKALAMADIGI hata: satir secilince mum panelinde boolean indeks uyusmazligi (AppTest satir secemez) - tarayici testiyle bulundu ve duzeltildi. Gercek veri dogrulamasi: Ekran Kontrol workflow'u (skor birlesimi, gercek Yahoo OHLC, kapanis karsilastirmasi).
- Bilinen sinirlar: Plotly tarih ekseni hafta sonlarini gizler ama tatilleri gizlemez; mum grafigi Yahoo'ya baglidir (Streamlit Cloud'dan erisim denenmedi); fon listesi altyazisi "hisse listeleniyor" der (eski metin).

## 11.12.2026 - Duzenleyici ve haber katmani: arastirma ve YONTEM NOTU (dal faz1-kaynak-yoklama; henuz uretim kodu YOK)
- Istek (Bahri): Almanya'nin SPK karsiligi (BaFin) dahil edilsin; Alman/Avrupa/ABD/Ingiliz gazetelerinden abonelik gerektirmeyen kaynaklarla bilgi alinsin; Bundesbank istatistikleri kullanilsin; Turkiye'deki yontemler AYNEN uygulansin ve UNUTULMASIN. Ayrica: kripto alim-satim, Turkiye'deki gibi simulasyon (en sonda), butce optimizasyonu (blok 2).
- UNUTULMAMASI GEREKEN TURKIYE YONTEMLERI (haber_izleme.py, kap_risk*.py, spk_bulten_izleme.py, piyasa_tedbir.py, islem_gormuyor.py):
  1. Haber: yalniz UCRETSIZ RSS; her kaynak GitHub Actions kosucusundan CANLI test edilir, 403/bot korumali/odemeli olanlar sessizce tutulmaz CIKARILIR; hedef 20-30 kaynak; kaynak listesi degisince app.py altyazisi elle guncellenir.
  2. Tarafsizlik: hicbir ulkenin/hukumetin sesi olmayan kaynaklar (devlet ajanslari, Al Jazeera, AA cikarildi); Yunanistan ve Israil kokenli kaynaklar kalici dislanir; BloombergHT, Dunya, Halk TV kullanilmaz (TR icin). Almanya uygulamasinda kamu yayincilari (Tagesschau, DW) Bahri tarafindan kabul edildi (12.11.2026).
  3. Boru hatti: RSS -> anahtar kelime on suzgeci ("kalip": jeopolitik, petrol, fed, kredi_notu, kripto_olay, merkez bankasi guvenilirligi; kelime siniri regex; kalip/kelime/etki veritabani tablolarinda, yonetim panelinden duzenlenir) -> yapay zeka dogrulama (Gemini ucretsiz kota, gunluk butce 120, Groq yedek; yabanci dilli haberler toplu cevrilir) -> "bekliyor" olarak yazilir. Haber tespiti ASLA skora otomatik uygulanmaz: kullanici uygulamada onaylar/reddeder, yalniz onaylananlar skoru etkiler. Veritabani erisilemezse kalip eslesmez (fail-safe).
  4. Duzenleyici (SPK/KAP): kap_risk siniflandirmasi AGIR -> Optima Skor 0 + "KAP UYARISI"; ORTA -> skor x0,5; BILGI -> degisiklik yok; risk listesi her seferinde arsivden yeniden hesaplanir (uyarilar suresi dolunca kalkar); KAP erisilemezse hicbir sey silinmez; SPK bulteni tarama: deterministik regex + evren eslestirme, istege bagli yapay zeka ikinci gorus (birebir alinti sart), hisse suc duyurusu/islem yasagi (v2.0.7.437'den) onaysiz uygulanir, diger insan onayli. islem_gormuyor: hacim tam 0 ve kapanis ayni >=10 seans.
  5. Gizlilik: SEC iletisim e-postasi ve DB baglanti dizesi koda/dosyaya/sohbete YAZILMAZ (GitHub/Streamlit secret).
- ARASTIRMA SONUCLARI (11.12.2026, GitHub kosucusundan canli test, rapor: Actions "Kaynak Yoklama 1/2/3"):
  * BaFin: API YOK (arama ve resmi sayfalarda bulunamadi; yalniz Unternehmensdatenbank arama portali ve ucuncu taraf kazicilar). RSS VAR ve kosucudan calisiyor: tum yayinlar rssnewsfeed.xml, Presse, Aufsicht, Massnahmen (onlemler/uyarilar), Rundschreiben - hepsi https://www.bafin.de/DE/service/rss/_function/<ad>.xml?nn=150166 (adlar: rssnewsfeed, RSS_Presse, RSS_Aufsicht, RSS_Massnahmen, RSS_Rundschreiben). Ilk denemede zaman asimi/502/503 geldi, yeniden denemede 3 turun 3'unde de 200 (gecici dalgalanma: istemci yeniden deneme yapmali). Kullanim kosullari: icerik kaynak gosterilerek saklanabilir/cogaltilabilir (Nutzungsbedingungen); robots.txt RSS'i engellemiyor.
  * Bundesanzeiger net kisa pozisyon (nlp): arama ve "Download as CSV" sayfada var AMA robots.txt `Disallow: /nlp` (arama motoru indekslemesi icin yazilmis not) ve Almanca/Ingilizce yasal sayfalarda otomatik cekime IZIN veren ya da yasaklayan acik hukum BULUNAMADI. Karar: izin netlesmeden otomatik cekilmez; BaFin/Bundesanzeiger Verlag'a yazili sorulabilir.
  * Bundesbank: SDMX REST API calisiyor (api.statistiken.bundesbank.de/rest/data/..., format=bbk_csv denendi, HTTP 200). Ayrica RSS adresleri /service/rss/de/<no>/feed.rss (633282 ve 633286, 633288 kayit veriyor).
  * EZB basin RSS (https://www.ecb.europa.eu/rss/press.xml) ve ESMA RSS calisiyor.
  * Calisan haber RSS (kosucudan 200 + kayit): Handelsblatt Finanzen, BBC Business, Sky News Business, NPR Business, Euronews, RTE Business, Yle, Tagesschau Wirtschaft, DW Wirtschaft (Turkiye'de 403'tu, burada calisiyor), FAZ, Sueddeutsche, Spiegel Wirtschaft, Welt, n-tv, Focus Finanzen, Manager Magazin, Le Figaro, Le Monde, Franceinfo (Turkiye'de 403'tu), BFM Business, CNBC Markets, MarketWatch, Guardian Business.
  * Calismayan/engelli: Les Echos 403, France 24 403, finanzen.net 403, CBC zaman asimi, Deutschlandfunk/Tagesspiegel/Yahoo Finance/Bild eski adresler 404.
  * robots/lisans sorunlari: Zeit (robots `User-agent: * Disallow: /`) KULLANILMAZ; Bild: /feed/alles.xml 50 kayit veriyor AMA rsl.xml lisansi `ai-train ai-input` kullanimini YASAKLIYOR (bizim yapay zeka dogrulamasi ai-input sayilir) -> yapay zekasiz de olsa Bahri karar verecek, varsayilan: KULLANMA. Not: Bild Turkiye kodunda YOK (Turkiye'de tek Almanca kaynak Handelsblatt'ti; Fransiz kaynaklarin hepsi Turkiye'de elenmisti).
  * Her aday kaynaktaki yapay zeka kullanimi icin ayrica kontrol gerekir (robots/RSL/kullanim kosulu); Bahri'nin tarafsizlik kurallari (devlet sesi, Yunanistan/Israil kokenli) aday listesine HENUZ uygulanmadi.
- Siradaki (Bahri onayi bekliyor): hangi kaynaklarin listeye girecegi; sonra BaFin Massnahmen/Presse RSS izleyicisi (uyari katmani), Bundesbank makro, haber kaliplari. Blok sirasi onayi: blok 2 (butce optimizasyonu) once mi, bu katman mi.
- KARAR (Bahri, 11.12.2026 17:58): Bild "baska yol bulana kadar simdilik BASLIK olarak" kullanilabilir. Uygulama sinirlari: yalniz baslik ve baglanti gosterilir; Bild metni yapay zekaya (dogrulama/ceviri) GONDERILMEZ, cunku rsl.xml ai-input'u yasakliyor; Bild haberi skora etki eden kalip tespitinde kullanilmaz, yalniz bilgi olarak listelenir. Baska yol bulununca (ornegin Bild'in yazili izni) bu kisit gozden gecirilir.

## 11.12.2026 - Haber ve duzenleyici kaynak listesi (dal faz1-haber-kaynaklari; YALNIZ VERI, cekim kodu henuz yok)
- Bahri "hepsini kullan" dedi: canli testi gecen TUM kaynaklar listeye alindi (haber_kaynaklari.py: 24 haber + 7 resmi kaynak; Turkiye'deki 20-30 haber kaynagi kurali ve Yunanistan/Israil dislamasi test_haber_kaynaklari.py ile denetlenir). Listede devlet ajansi yok; kamu yayincilari (Tagesschau, DW, BBC, NPR, Franceinfo, RTE, Yle) Bahri'nin 12.11.2026 kararina gore kabul.
- Yapay zeka isaretleri (kaynak_yoklama4.py, kosucudan): rsl.xml `ai-train ai-input` yasagi = Bild ve Welt -> mod 'baslik' (yapay zekaya gonderilmez). robots.txt'te Google-Extended yasagi olanlar (FAZ, n-tv, Le Figaro, Le Monde, Franceinfo, BFM, CNBC, RTE) 'tam' modda DURUYOR: bu bir tarama/egitim isareti, bizim kullanim ise basliklari API ile yapay zekaya gondermek; yorum belirsiz, Bahri karari bekleniyor (muhafazakar secenek: bu 8 kaynagi de 'baslik'a indirmek).
- Resmi kaynaklarin hicbirinde rsl.xml/Google-Extended isareti yok.
- Bundesbank RSS'te kayit veren numaralar: 633282 (Reden/Interviews), 633286 (Statistik), 633288; liste yalniz ilk ikisini aliyor.
- KARAR (Bahri, 11.12.2026 19:51): Google-Extended yasagi olan 8 kaynak (FAZ, n-tv, Le Figaro, Le Monde, Franceinfo, BFM, CNBC, RTE) de 'baslik' moduna indirildi. Sonuc: 24 haber kaynaginin 10'u yalniz baslik+baglanti (Bild, Welt dahil), 14'u yapay zeka dogrulamasina girebilir: Handelsblatt, Tagesschau, DW, Sueddeutsche, Spiegel, Focus, Manager Magazin, BBC, Sky News, Guardian, NPR, MarketWatch, Euronews, Yle. Fransizca kaynaklarin hepsi baslik modunda (yapay zeka degerlendirmesi yok). Not: onceki mesajdaki "16 kaynak" sayisi yanlisti, dogrusu 14.

## 11.12.2026 - BaFin duyuru izleyicisi, ilk surum (dal faz1-bafin-izleme)
- Dosyalar: bafin_motoru.py (saf mantik), bafin_izleme.py (RSS okuma 3 deneme + siniflandirma + evren eslestirme + rapor), test_bafin_motoru.py, .github/workflows/bafin_izleme.yml (ZAMANLAMA YOK: dal push'u ve elle calistirma yalniz rapor; tabloyu yazmak icin elle `yaz=true`).
- Tablo (yaz=true ile olusur): regulatory_alerts (alert_id, kaynak, yayin, baslik, baglanti, siddet AGIR/ORTA/BILGI, tur, firma, esles_durum, instrument_ids[]). Hicbir satir silinmez.
- SKORA ETKISI YOK. Turkiye'de SPK/KAP onlemleri skoru dusuruyor (AGIR -> 0, ORTA -> x0,5), ama bunu Almanya icin ayri karar olarak Bahri'ye soracagiz; once raporu gozden gecirmesi gerekiyor.
- Gercek veri (11.12.2026, 45 benzersiz kayit, 1.747 hisse evreni): 3 AGIR, 16 ORTA, 26 BILGI; evrenle eslesen 5: Energiekontor (BaFin inceleme basladi, BILGI), Hypoport (konsolide tabloda hata tespiti, ORTA), Dermapharm (Fehlerbekanntmachung, ORTA), Deutsche Bank (Geldbusse, ORTA), FCR Immobilien (Geldbusse, ORTA). Kalan AGIR/ORTA kayitlar borsada islem gormeyen kurum/sirketlere ait (Volksbank, C24, Gruengold vb.).
- Gercek veriden cikan siniflandirma hatalari ve duzeltmeleri: (1) 'Partners Group ...: Bafin warnt vor Anbieter ... Identitaetsmissbrauch' firmaya yonelik onlem DEGIL (baskasi firma adini kullaniyor): tum 'warnt vor'/Identitaetsmissbrauch basliklari BILGI/tuketici_uyarisi, evrenle eslestirilmez; (2) 'Bafin stellt Fehler im Konzernabschluss fest' ve 'Fehlerbekanntmachung' ORTA; (3) 'Bafin prueft ...' (inceleme baslangici, bulgu degil) BILGI/pruefung_eingeleitet; (4) 'Bafin-...' ve 'Bafin warnt ...' ile baslayan basliklar firma sayilmaz.
- Sinirlar: kurallar yalniz 45 kayitlik ornege dayanir (Handelsaussetzung, Leerverkaufsverbot, Marktmanipulation gibi AGIR kaaliplari bu ornekte HIC gorulmedi; yalniz kural olarak var); firma adi yalniz 'Firma: ...' basligindan cikar, basliksiz kayitlar (orn. 'Bafin verwarnt Geschaeftsleiter') eslesmez; eslestirme ad onekine dayanir, cok sinifli hisse 'coklu' doner. Net kisa pozisyon (Bundesanzeiger) YOK (izin netlesmedi). Directors' Dealings ve ad-hoc bildirimleri henuz yok.
- Siradaki: Bahri raporu onaylar -> (a) tabloyu yazdirma/zamanlama, (b) skor etkisi karari, (c) uygulamada uyari seridi.

## Skor ve sinyal sistemi Turkiye'nin guncel haline getirildi (11.12.2026, dal faz1-skor-guncel)
- Neden: Almanya'ya eski 5 sinyalli sistem tasinmisti; Turkiye 1 Aralik 2026'da SAT / AL / TUT IZLE (Trend-Risk) ve kategori ici volatilite puanina gecti. Bahri guncellemeyi onayladi.
- Sinyal: SAT = son kapanis / 20 gunluk ortalama < 0,98 (once bakilir); AL = fiyat 60 gunluk ortalamanin ustunde VE 3 aylik getiri > 0; digerleri TUT IZLE. Yas siniri: 1 yildan kisa gecmiste AL -> TUT IZLE, SAT kalir.
- Volatilite puani: enstruman turu (CS, ETF, ETC, ETN) icinde ceyreklik; gruptaki gecerli uye sayisi 5'ten azsa sabit bantlar 20/35/55. Fon akisi duzeltmesi (TEFAS) Almanya'da yok.
- Dogrulama: test_skor_motoru.py 28/28; Turkiye scoring.py ile sinyal (3000 rastgele girdi), vol esikleri, vol puani (1000 nokta) ve trend gostergeleri (150 seri) birebir ayni. Yerel sentetik veride skor betigi tutarli (47 enstruman, tutarlilik kontrolu 0), ekran testi 26/26.
- scores tablosuna ma20_oran ve sma60_alti sutunlari eklendi (alter table ... if not exists). Arayuz: sinyal kodlari AL/TUT_IZLE/SAT, yardim metni 3 dilde guncellendi.
- Gercek veride henuz calistirilmadi: skor_hesapla.yml raporu (yaz=0) once calistirilacak; sonra yaz=1.
- Siradaki: gercek veri raporu -> birlestirme -> blok 2 (butce optimizasyonu) ve kripto kurumu karari.

## Sinyal etiketi TUT IZLE -> TUT (11.12.2026)
- Bahri'nin karari: Turkiye ve Almanya'da gorunen etiket "TUT". Almanya: de_i18n sig_TUT_IZLE = TUT / HALTEN / HOLD; yardim metinleri guncellendi. Ic kod (veritabani, skor_motoru) TUT_IZLE olarak kaldi, veri degismez. Turkiye: dal tek-tut (scoring.TUT_ETIKET = "TUT").

## Butce optimizasyonu - Almanya (11.12.2026, dal faz2-butce-kategori)
- Moduller: de_kategori.py (enstruman -> kategori), de_optimizasyon.py (Trend-Risk stratejisi), de_opt_veri.py (evren okuyucu, yalniz okur). Testler: test_de_kategori 19/19, test_de_optimizasyon 20/20 (Turkiye yer_sayilari ile 90 durumda birebir ayni).
- Bahri'nin onaylari: (1) kategoriler Hisse (CS), ETF, Tahvil (tahvil ETF), Nakit (gecelik/nakit ETF; para piyasasi fonu karsiligi), ETC (yalniz altin/gumus/platin/paladyum), Kripto; (2) disarida: ETN, EUR disi islem goren, kaldiracli/ters urunler, degerli maden disi emtia ETC'leri; (3) risk profili agirliklari (Nakit/Tahvil/ETF/ETC/Hisse/Kripto): Cok Dusuk 40/30/10/10/8/2, Dusuk 20/25/15/15/20/5, Orta 10/15/15/15/35/10, Yuksek 5/8/10/12/45/20, Cok Yuksek 0/5/5/10/50/30.
- Gercek evren (Xetra + 11.12.2026): Hisse 1.747, ETF 2.223, Tahvil 775, Nakit 5 (YCSH, PJEU, XEON, XEOD, EDEG), ETC 38; optimizasyon disi: ETN 362, EUR disi 258, kaldiracli/ters 21, emtia ETC 154. Sinirlilik: siniflandirma yalniz urun grubu ve ad kaliplarina dayanir (adi metali soylemeyen ETC'ler elenir).
- Kurallar (Turkiye ile ayni): aday = SAT degil (MA20 orani >= 0,98) + fiyat 60 gunluk ortalama ustu + Ret3M > 0; siralama Ret3M/max(Vol,1), Trend-Risk puani = yuzdelik*100; yer sayisi en buyuk artik yontemi; her varlik butce/max_assets; payina dusenden pahali atlanir; dolmayan yer Nakit ETF ile; artan bakiye tam adetli varliklara birer lot. Almanya'ya ozgu: Kripto KESIRLI miktar (Bahri onayi); hissede guvenilir satir (valuation_current.reliable) sarti.
- Likidite suzgeci (BENIM ONERIM, onay bekliyor): son 20 gunluk ortalama gunluk ciro >= 10.000 EUR; veri yasi <= 7 gun.
- Yerel Postgres (sentetik 48 enstruman) ile uctan uca denendi (5.000 EUR, Orta, 6 varlik: hisse ve ETF secildi; sentetik veride tahvil/nakit/kripto yok, bos 3 yer 'doldurulamadi' uyarisi verdi).
- Yapilmadi: kuresel ve kategori_guvenceli stratejileri, Ana Sayfa arayuzu, kripto verisinin yazilmasi (kripto yukleme dali birlesmeyi bekliyor), kripto icin minimum emir tutari.
## Kripto veri kaynagi yoklamasi (11.12.2026, dal faz1-kripto-yoklama; yalniz rapor)
Turkiye: BtcTurk (borsapy), TL cifti, 266 varlik, capraz fiyat yasak. Almanya karsiligi icin halka acik EUR gunluk mum API'leri GitHub Actions'tan sinandi:
- Bitvavo (Hollanda borsasi): 423 EUR cifti (421 islemde); auth gerektirmez; hiz siniri 1000 puan/dk/IP; BTC-EUR ve ETH-EUR 2019-03-08'e kadar 2.834 gunluk mum (limit 1000, end ile geri sayfalama), SOL-EUR 2021-08-03'ten; stabil: yalniz EURC ve USDC (listede).
- Kraken: 482 EUR cifti; OHLC en fazla 720 gun (yaklasik 2 yil, 2024-12-21'den), daha eskisi icin ayri indirme gerekir.
- Coinbase Exchange: yalniz 32 EUR cifti; derin gecmis (BTC-EUR 2017-02-02'den).
- Kosul/Lisans: Bitvavo Developer Agreement lisansi dar ("kendi uygulamanizi Bitvavo hizmetlerine baglamak"), verinin onbellege alinmasi/toplanmasi yalniz izin verilen amaclarla; mum verisini acikca ne serbest ne yasak. Kraken ve Coinbase sartlari henuz okunmadi.
- Karar Bahri'nin (secim ve Bitvavo'dan yazili izin alinip alinmayacagi).

## Bitvavo veri kalitesi raporu (11.12.2026; kripto_veri_raporu.py, yalniz rapor)
- Karar (Bahri): Kraken'in sartlari daha siki ("yazili izin olmadan ucuncu taraf uygulama" maddesi) ve izin yazismasi istenmiyor; Bitvavo ile ilerleniyor. Bitvavo sozlesmesi mum verisi icin acik yasak koymuyor ama lisans dar (veri saklama yalniz izinli amaclar); bu belirsizlik bilinen risk olarak kaydedildi.
- Sonuc: 421 EUR cifti islemde, 419'unun gunluk mumu alindi (2 sn/pazar ortalama, toplam 219 sn). Stabil: yalniz EURC ve USDC; altin tokeni (PAXG, XAUT) yok.
- 24 saatlik EUR hacmi: medyan 36.614; >=10k 338 pazar, >=100k 114, >=1M 25. En hacimli: BTC, SOL, XRP, ETH, HYPE, ADA.
- Gecmis: medyan 868 gun, p90 2.122, en uzun 2.833; >=260 gun 381, >=520 gun 307, >=780 gun 235. En yeni pazarlar 2-74 gunluk.
- Kalite: kapanis <= 0 yok; son 365 gunde eksik gun orani medyan 0, yalniz 2 pazarda >=%20 eksik; 1 pazar bayat (2+ gun). Tek gunde +-%50'den buyuk sicrama iceren 217 pazar (altcoin dogasi; LUNA gibi yeniden baslatmalar), bu yuzden volatilite/ret3m hesabi icin sicrama denetimi gerekecek.
- 34 pazarin fiyati 0,001 EUR altinda (en dusuk 6e-8): "tam hisse" kurali kriptoda anlamsiz, kripto icin kesirli miktar gerekir (karar bekliyor).
- Bugunku (UTC) mum eksik olabilir: yalniz kapanmis gunler alinmali.
- Skora girebilecek (>=260 gun, taze, 24s hacim >= 10.000 EUR): 307.

## Kripto yukleyici (11.12.2026, dal faz1-kripto-yukle; kripto_yukle.py, test_kripto_yukle.py 16/16)
- Bahri'nin onaylari: (1) sicrama denetimi var, YALNIZ RAPORLANIR (veri silinmez/duzeltilmez); (2) kriptoda kesirli miktar (hisse/ETF/ETC tam adet) - optimizasyonda uygulanacak.
- Tasarim: ayri tablo YOK; mevcut `instruments` (instrument_type 'CRYPTO', kimlik 2.000.000.000'dan, isin 'BITVAVO:BASE-EUR', mnemonic = taban simge, name = Bitvavo /assets adi) ve `prices` kullanilir. Boylece skor_hesapla kriptoyu otomatik 'CRYPTO' volatilite grubu olarak hesaplar. Kisit `instruments_instrument_type_check` CRYPTO'yu kabul edecek sekilde yazma aninda guncellenir.
- Korumalar: evren_yukle.py CRYPTO satirlarina dokunmaz (eskiden listede olmayanlari 'listeden cikti' yapardi); fiyat_yukle.py CRYPTO'yu Yahoo'dan cekmez.
- Kurallar: yalniz Bitvavo EUR ciftleri; stabil (EURC, USDC...) ve altin tokenlari (PAXG, XAUT) haric; yalniz kapanmis UTC gunleri; prices.close EUR kapanis, prices.volume EUR cirosu (taban hacim x kapanis); en fazla 1100 gun; sonraki calismalarda son ~10 gun yeniden yazilir.
- Gercek rapor (11.12.2026, yalniz rapor): 419 pazar, 324.505 satir, mum cekme 230 sn; 30 gunden kisa gecmisli 5 yeni pazar; sicrama (+%300/-%75): ani (geri alinan) 1 (TAIKO 1.7.2026 +%476), kalici 2 (STRAX 5.4.2024 -%92, ZKJ 15.6.2025 -%84). Veritabani 766 MB / 1024, tahmini ek yazim ~15 MB.
- Zamanlama YOK: kripto yukleme skor isinden (04:47 UTC) ONCE calismali; siralama karari bekliyor. Likidite suzgeci (24s hacim) ve kategori agirliklari optimizasyonda.
## Almanya uygulamasi uyandirma (11.12.2026, dal faz1-uyandirma)
- Sorun: Streamlit Community Cloud ucretsiz katman, ziyaret edilmeyen uygulamayi uyutuyor (Bahri "Zzzz" ekranini gordu).
- Cozum: wake_app.py (Turkiye'deki ile ayni yontem: gercek headless Chromium) + wake_app.yml, her 4 saatte bir (cron 23 */4). Uyku butonu varsa tiklar; uyaniksa sayfayi 15 sn acik tutar (WebSocket, uyku sayacini sifirlar). Turkiye'den fark: adres yanlissa / uygulama acilmazsa is BASARISIZ olur (Turkiye'de eski adres aylarca fark edilmemisti).
- Adres: https://trendsurfoptima-de.streamlit.app/ (Bahri verdi). Not: cron zamanlamasi best-effort; gerekirse cron-job.org ile workflow_dispatch tetiklenebilir (Turkiye'de firsat_radari icin oyle).

## Kripto yukleme zamanlamasi ve optimizasyon denemesi (11.12.2026, dal faz2-butce-kategori)
- kripto_yukle.yml artik zamanli: 04:17 UTC Sal-Cmt (skor_hesapla 04:47 UTC'den 30 dk once); zamanli calisma yazar, elle calistirma ve dal push'u varsayilan olarak yalniz rapor basar. Kapanmis UTC gunleri yuklendigi icin Pzt/Sal sabahi hafta sonu mumlari da tamamlanir (son ~10 gun yeniden yazilir).
- Kripto ilk yukleme (11.12.2026): 419 pazar, 324.505 satir; skor sonrasi kripto volatilite grubu 415 uye, medyan %79,3.
- opt_deneme.py + opt_deneme.yml: gercek Neon verisiyle optimizasyonu YALNIZ OKUYARAK dener (Orta/Cok Dusuk/Cok Yuksek, 5.000 ve 100.000 EUR), ciktisi Actions gunlugunde.

## Ana Sayfa butce arayuzu - Almanya (11.12.2026, dal faz2-butce-arayuz)
- Ana Sayfa'nin ustune "Onerilen Dagilim" blogu eklendi; sol panelde (yalniz Ana Sayfa'da) Butce (EUR, metin kutusu, varsayilan 20.000), Risk Toleransi (5 kademe, varsayilan Orta), Max Varlik Sayisi (2-30, varsayilan 10). Piyasa ozeti ayni sayfada altta.
- Tablo sutunlari: Kategori, Kod, Ad, Optima Skor, Trend-Risk Puani, 3A Getiri, Sinyal, RSI, 1A Getiri, Fiyat (EUR), Adet, Tutar (EUR); altinda butce kullanimi, toplam, kalan; secilen sayisi istenenden azsa aciklama; kripto varsa asgari emir tutari kontrol edilmez notu. Nakit yedegi satirlarinda Trend-Risk Puani yerine "(nakit yedegi)".
- Veri: de_opt_veri.evren_oku (salt okunur), 10 dk onbellek. Metinler tr/de/en (de_i18n bud_* ve risk_*, cat_*).
- Eksik: kuresel ve kategori guvenceli stratejiler (yalniz Trend-Risk var, strateji secimi yok), satira tiklayinca analiz, kayitli kullanici tercihleri (Kullanicilar blogu gelince), referans oran karsilastirma blogu.

## Ana Sayfa duzeltmeleri (12.12.2026, dal faz2-ana-sayfa; Bahri'nin 10 maddelik listesinden 1, 2, 5-10)
- Logo ve favicon Bahri'nin verdigi dosyalarla degistirildi (favicon 512x512; logo 2112x1890'dan 640 genislige kuculterek).
- Kenar cubugu: Turkiye'deki gibi kapatilip acilabilir; kapaliyken acma oku sol ustte sabit, acikken kapatma dugmesi hep gorunur (de_tema.CSS_KENAR; eski ve yeni Streamlit test kimlikleri).
- Onerilen dagilim tablosu: sayfa genisligine yayilir (Turkiye CSS'i); sutun sirasi Kategori, Kod, Ad, 3A %, 1A %, RSI, Optima, Trend-Risk, Sinyal, Birim, Fiyat EUR, Tutar EUR; sayilar sagda, Sinyal ortada; satir secilince altinda Detay (Optima Skor paneli + mum grafigi; kripto icin DB kapanis grafigi). TOPLAM satiri ust cizgili, Butce Kullanimi / Toplam Tutar / Kalan sagda (Tutar sutununun altinda).
- Iki 3B pasta grafik (de_grafik.py, Turkiye SVG geometrisi): Kategori Dagilimi ve Butce Sepetinin Optima Skor Bilesimi (tutara gore agirlikli bilesenler).
- Testler: test_ekran 42/42 (baslik sirasi, Birim/Fiyat/Tutar sagda, iki pasta, toplam <= butce).
- Sirada (Bahri'nin 3. ve 4. maddeleri): Kriptolar ve Degerli Madenler sayfalari (veri hazir), sonra Butce Dagilim Stratejisi (kuresel, kategori guvenceli), Portfoyum, Temettu, Halka Arz, Haberler, Abonelik, El Kitabi, e-posta/uyari ayarlari, admin, cikis (kullanici sistemi gerektirir).

## Ana Sayfa duzeltmeleri 2 (12.12.2026, dal faz2-ana-sayfa2; Bahri'nin ikinci geri bildirimi)
- Yavas acilis: olculdu (salt okunur is). Neon onbellegi soguk iken "hisseler" sorgusu 37 sn, sicakken 4 sn; neden valuation_current gorunumunun son fiyat alt sorgusunun (distinct on) 6,4 milyon fiyat satirinin hepsini taramasi. Gorunum, kayit basina indeks aramasi (lateral, limit 1) ile yeniden yazildi (oran_hesapla.py); sonuc gercek veride birebir ayni (5.662 satir, fark 0), sicak sure 3,3 -> 1,5 sn. Gorunumun veritabaninda yenilenmesi icin "Oran Gorunumu" is akisi elle bir kez calistirilmali. Ayrica onbellek 10 -> 30 dk, yukleme sirasinda "Veriler yukleniyor" gostergesi.
- Kenar cubugu: Turkiye'deki gibi otomatik gizlenir (ilk acilista tam, ilk etkilesimden sonra 10 px, fare uzerine gelince 300 px; yalniz >= 769 px ekran). de_tema.CSS_OTO_GIZLE.
- Alt tablolar (En Cok Yukselenler/Dusenler, En Yuksek Optima Skorlar): kisa basliklar (Fiyat EUR, 1G %, Optima, F/K, PD/DD, 1A %), sayilar sagda, Sinyal ortada; satir secilince ayni Detay analizi (skor + mum grafigi). Birden fazla tabloda secim kalirsa en son degisen gecerli.
- Skoru olusturan unsurlar donutu: bilesen basina ayirt edilebilir renk (SKOR_RENK; ayni renkler Optima Skor Bilesimi pastasinda da).
- TOPLAM satiri: Toplam Tutar sayisi (EUR eki kaldirildi) Tutar sutununun saginda hizali; Butce Kullanimi ve Kalan solda.
- Kripto grafigi: Bitvavo halka acik mum API'sinden tam OHLC (bitvavo_ohlc.py, 730 gun, 1 saat onbellek; hacim adet x kapanis ile EUR cirosu). Kripto 7 gun islem gordugu icin hafta sonu bosluklari kapatilmaz. Kaynak yoksa kapanis cizgisine duser.
- Grafik: de_mum.py + de_mum_bilesen/ (Plotly.js yerel dosya). Fare tekerlegi yakinlastirma (grafige tiklayinca acilir/kapanir), surukleyerek kaydirma, gorunen araliga gore her Y ekseninin yeniden olceklenmesi (RSI sabit 0-100), secilen donem ilk pencere. Turkiye'deki grafigin mantigi; Python'a deger dondurmez (sayfa yeniden calismaz).
- Testler: test_ekran 53/53, test_bitvavo_ohlc 7/7, test_de_optimizasyon 20/20, test_de_i18n 11/11; gercek tarayicida (Playwright) kenar cubugu daralmasi, satir secimi, tekerlek yakinlastirma, kaydirma ve gercek Bitvavo verisiyle kripto grafigi dogrulandi.
- Sirada: Turkiye surumune bu grafigin tasinmasi (ayri adim, TR deposu); menu sayfalari (3. ve 4. madde).

## Grafik: varlik adi ve imlec (12.12.2026, dal faz2-grafik-baslik)
- Mum/kapanis grafiklerinde seri adi artik "Fiyat" degil varlik adi (kod): "Musterbeispiel AG 25 (MB25)"; grafigin ustunde de ad yazar. Imlec kutusunda ad kisaltilmaz (hoverlabel.namelength=-1); tarih gg.aa.yyyy (en: Ay gg, yyyy).
- Turkiye surumune ayni birlesik imlec (x unified) eklendi: ayni gune ait dikey cizgi ve tum serilerin degerleri tek kutuda.

## Menu: Degerli Madenler ve Kriptolar (12.12.2026, dal faz3-kripto-maden)
- Kenar cubugu sirasi: Ana Sayfa, Hisseler, Fonlar, Degerli Madenler, Kriptolar, Doviz, Veri Sagligi, El Kitabi (SAYFALAR).
- Degerli Madenler: Xetra ETC'leri icinden DEGERLI_MADEN eslesenler, kaldiracli/ters olanlar haric. de_kategori.maden_turu(ad): altin/gumus/platin/paladyum, birden cok ya da belirsizse "basket" (Karma / diger). Maden filtresi (coklu secim), arama, satir secince skor paneli + grafik (Yahoo, Xetra gunlugu).
- Kriptolar: Bitvavo EUR piyasalari (de_veri.KRIPTO_SQL, son kapanis + EUR ciro), ciroya gore sirali; arama + en az gunluk ciro filtresi; sutunlar Fiyat, 1G, 1A, 3A, RSI, Optima, Sinyal, Ciro. Kucuk fiyatlar icin 4/6 ondalik (fiyat_metni). Satir secince skor paneli + Bitvavo mum grafigi.
- Skor/sinyal kurali diger varliklarla ayni (skorla()); degerlendirme sonuclari yalniz veri hazirsa gosterilir.
- Testler: test_ekran 69/69 (her iki sayfa, 3 dil, esik filtresi), test_de_kategori 23/23, test_de_i18n 11/11, test_de_optimizasyon 20/20, test_bitvavo_ohlc 7/7; gercek tarayicida (Playwright) iki sayfada satir secimi ve detay dogrulandi.
- Sirada (3. ve 4. madde): Portfoyum, Temettu, Halka Arz, Haberler, Abonelik, El Kitabi, Makro, e-posta/uyari ayarlari, Admin, Cikis, strateji secimi.
- Grafik donemi ilk acilista 90 gun (3 ay): mper_* radyosunun varsayilani p_3m (onceden 6 ay). Kullanici 6A/1Y/2Y secebilir; test_ekran 70/70.

## Butce Dagilim Stratejisi: Optimal Dagilim ve Kategorik Dagilim (12.12.2026, dal faz3-strateji)
- Kenar cubugunda Butce/Risk/Max Varlik altinda "Butce Dagilim Stratejisi" radyosu (Trend-Risk varsayilan, Optimal Dagilim = kuresel, Kategorik Dagilim = kategori_guvenceli). Secim simdilik yalniz oturumda tutulur; hesap/kullanici bolumu yapilinca kullaniciya kaydedilecek (Turkiye'de oyle).
- de_optimizasyon.optimize(..., strateji): Turkiye portfoy_optimizasyon'daki iki stratejinin uyarlamasi. Aday: Optima skoru >= 60, Ret1M > 0, SAT sinyalinde degil, goreli dusus trendinde degil (fiyat 60g ort. altinda VE Ret3M kategori ortancasindan dusuk). Siralama skor azalan, esitte Ticker. Yer sayisi: kuresel = risk agirligi (en buyuk artik), dolmayanlar kalan adaylarin en yuksek skorlularina; kategori_guvenceli = aday olan her kategoriye esit taban yer, kalanlar en yuksek skorlulara (kategori sayisi > varlik sayisiysa en iyi adayi en yuksek skorlu kategoriler).
- Kategori butcesi = risk agirligi x secilenlerin ortalama skoru (normallestirilir); kategori ici esit pay; payini karsilayamayan tam adetli varlik elenir; kripto kesirli; artan bakiye birer lot dagitilir. Nakit ETF yedegi yalniz Trend-Risk'te.
- Turkiye'den farklar (Bahri onayina tabi): goreli dusus trendi grubu her zaman kategori (Turkiye'de TEFAS'ta fon turu); likidite/veri tazeligi on suzgeci Trend-Risk ile ayni (_on_suz).
- Tabloda Trend-Risk sutunu yalniz Trend-Risk stratejisinde; her strateji icin ayri 3 dilli aciklama notu.
- Testler: test_de_optimizasyon 32/32, test_ekran 79/79, test_de_i18n 11/11.

## Temettu sayfasi (12.12.2026, dal faz3-temettu)
- Kenar cubugunda Kriptolar'dan sonra "Temettu". Kaynak: corporate_actions (Yahoo temettu olaylari, fiyat yukleyici zaten yaziyor); yeni kaynak/tablo yok. de_veri.TEMETTU_LISTE_SQL: son fiyat gunundan geriye 365 gun icinde temettu kaydi olan hisse (CS) ve ETF'ler.
- Sutunlar: Kod, Ad, Tur, Para birimi, Fiyat, Temettu/hisse (12A toplam), Verim % (= 12A toplam / son fiyat), Odeme sayisi (12A), Son temettu (ex) gunu, Son tutar, Optima, Sinyal. Filtre: arama, tur (Hisse/ETF), en az verim. Satir secince skor paneli + temettu gecmisi + fiyat grafigi.
- Odeme sikligi (yillik/ceyreklik) YAZILMAZ; yalnizca 12 aydaki odeme sayisi gosterilir (tahmin yok). Gelecek temettu tarihi/tutari tahmini yok.
- ACIK NOKTA (Bahri onayina tabi): corporate_actions'ta temettunun para birimi saklanmiyor; verim, temettu para biriminin fiyatinkiyle ayni oldugu varsayilarak hesaplaniyor (skor motorundaki temettu verimi de ayni varsayimla). Gercek veride cok yuksek verimli satirlar gorulurse para birimi uyumsuzlugu olabilir; gercek veride kontrol edilmeli (bu ortamda gercek veriye erisim yok).
- Duzeltme: Degerli Madenler tablosunun fiyat basligi "Fiyat (EUR)" yerine "Fiyat (islem para birimi)" (ETC'ler EUR disi olabilir).
- Testler: test_ekran 93/93 (ceyreklik odeyen hissede 4 odeme, ETF filtresi, esik), test_de_i18n 11/11.

## Grafik: cizgi adlari imlec kutusunda (12.12.2026, dal faz3-grafik-adlar)
- Bollinger'in iki bandi artik "Bollinger ust" / "Bollinger alt" (3 dilli, de_i18n chart_boll_up/lo); aciklama satirinda da iki ayri girdi. MACD histogrami ham "hist" yerine "MACD histogram", MACD sinyal cizgisi "MACD sinyal". MA20, MA50, RSI, MACD, Hacim zaten adlariyla gorunuyordu. Turkiye surumunde ayni adlandirma (v2.0.7.461).

## faz3-grafik-yorum (12 Aralik 2026)
- BEAM grafigi tasma hatasi: veri dogruydu (BEAM 2 yilda 0,033 -> 0,003 EUR dustu). Neden: x eksenleri `matches` ile bagli oldugundan acilista yalniz ust x eksenine verilen aralik uygulanmiyor, x ekseni 2 yillik otomatige donuyor, y ekseni 90 gune gore olceklendigi icin cizgiler disari tasiyordu. Cozum: `de_mum_bilesen/index.html` icinde `xAraligi()` aralik ve autorange:false degerlerini tum x eksenlerine yazar (acilis, surukleme, tekerlek).
- Donem secimi (3 ay / 6 ay / 1 yil / 2 yil) grafik penceresini degistirmiyordu (figur ayni oldugu icin `ciz()` erken donuyordu). Artik `varsayilan_gun` degisince pencere yeniden uygulanir.
- Grafigi Yorumla (AV): `de_yorum.py` (TV `_grafik_teknik_analiz` birebir portu + TR/DE/EN sabit sablon, yapay zeka yok), `yorum_blogu()` mum paneli ve yedek cizgi grafikte. Kullanici yakinlastirip kaydirirsa bilesen 0,7 sn sonra gorunen araligi Python'a bildirir (sid = figur ozeti; eski figure ait deger yok sayilir), yorum o araligi analiz eder; aksi halde secili donemi.
- Sablonun son satiri ("yatirim tavsiyesi degildir") TV sablonundan alindi; istenmezse `de_yorum.M[dil]["uyari"]` bosaltilir.
- Testler: test_de_yorum 24/24, test_ekran 97/97, digerleri degismedi.

## faz4-hesap-katmani (12 Aralik 2026)
- Karar (Bahri): AV hesaplari AV'nin kendi Neon veritabaninda tutulur (TV Supabase'e dokunulmaz); kayit olunur, admin onaylar (TV ile ayni).
- `de_auth.py`: tablolar `app_users`, `app_sessions` (AV'ye ozel `app_` oneki); kayit, giris, oturum, cikis, profil, sifre degistirme, tercih (dil, strateji, serbest `ayar` jsonb), yonetici islemleri. Sifre scrypt (ek paket yok); oturum jetonu DB'de yalniz SHA-256 ozeti; 5 hatali giriste 15 dk kilit; ilk yonetici `admin_eposta` secret'indaki adresle kaydolan hesap (koda yazilmaz).
- Henuz arayuz yok: sonraki adimlar giris/kayit/cikis ekrani, hesap ayarlari, yonetici paneli, e-posta/uyari ayarlari, sifre sifirlama.
- Uygulama su an Neon'a salt okunur oturumla baglaniyor; hesap yazmalari `de_auth` icinde ayri baglantiyla yapilir. Gerekirse yalniz `app_` tablolarina yetkili ayri bir Neon rolu (secret `HESAP_DB_URL`) tanimlanabilir; yoksa NEON_DB_URL kullanilir.
- Test: test_de_auth.py 35/35 (yerel Postgres).

## faz4-giris (12 Aralik 2026)
- Giris artik ZORUNLU (Bahri'nin karari, TV gibi): giris yokken yalniz giris/kayit ekrani gorunur, sayfa listesi ve veriler gizlidir. Kayit -> pasif -> admin onayi -> giris.
- `de_giris.py`: giris/kayit formlari (TR/DE/EN), oturum dogrulama (60 sn onbellek), "Beni hatirla" = 90 gun tarayici cerezi `tsode_auth` (extra-streamlit-components, TV'deki `tso_auth` ile karismaz), kenar cubugunda ad/e-posta/plan ve Cikis butonu. Cerez yazma/silme, st.rerun() bileseni kesmesin diye bir sonraki calismada yapilir.
- Ilk yonetici: Streamlit secret `admin_eposta` (veya ortam degiskeni ADMIN_EPOSTA) ile ayni adresle kaydolan hesap onaysiz aktif + yonetici. Adres koda yazilmaz.
- `app.py` icinde modul adi `GIR` (G zaten de_grafik). Testlerde sunucu tarafinda `session_state["kullanici"]` ile giris atlanir; giris akisi test_ekran sonunda gercek yerel DB ile sinanir.
- Tablolar ilk giris ekraninda `sema_kur` ile Neon'da otomatik olusur.
- Tarayicida dogrulandi: kayit, giris, "Beni hatirla" ile yenilemede oturum, cikis (cerez silinir), cikis sonrasi yenilemede giris ekrani.
- Siradaki: hesap ayarlari (profil, sifre, dil/strateji kaydi), yonetici paneli, e-posta ve uyari ayarlari, sifre sifirlama.

## faz4-giris-duzeltme (12 Aralik 2026)
- Yonetici hesabi: `admin_eposta` secret'i kayittan sonra tanimlandiysa ya da kayit aninda okunamadiysa, ayni adresle sifre dogru girilince hesap aktif + yonetici olur (`de_auth.giris(..., admin_eposta)`); secret okuma tolere eder (buyuk/kucuk harf, `admin_email`, `[admin]` bolumunde eposta/email).
- Dugme yazisi okunmuyordu (Streamlit dugme ici `p` ogesi koyu renkteydi): `de_tema.py` dugme ve form dugmelerinin ic ogelerini de beyaz yapar.
- Kucuk fiyatli varliklarda (BEAM) teknik gostergeler: MA20, MA50, 52 hafta yuksek/dusuk ve MACD 0,00 gorunuyordu; artik `fiyat_metni` ile anlamli basamakla gosterilir.
- Grafik imlec kutusu (AV ve TV v2.0.7.462): MA20, MA50, Bollinger ust/alt, RSI, MACD, sinyal, histogram izlerinde "ad : deger | kisa aciklama" (3 dilde); gercek tarayicida dogrulandi. Ayrica Bollinger acikken Grafigi Yorumla basliginin "Bollinger alt" cikmasina yol acan degisken golgelemesi duzeltildi.

## faz4-yonetim (13 Aralik 2026)
- Yonetim Paneli (yalniz yonetici): onay bekleyen kayitlar (Onayla / Reddet ve sil), uyeler (plan Ucretsiz/Premium secimi, pasife al/etkinlestir, sil onayli), kendi hesabi pasife alinamaz/silinemez. Onay bekleyen varsa kenar cubugunda uyari (sayi sayfa adina KONMAZ: etiket degisince radyo secimi sifirlaniyordu). Veri Sagligi sayfasi buraya sekme olarak tasindi; Yardim sayfasi kaldirildi (icerik El Kitabi'nda basliklar olarak ele alinacak).
- Yonetici hesabi planli degil: kenar cubugunda "Yonetici hesabi"; Ucretsiz/Premium yalniz abonelere.
- "Cikis Yap" kenar cubugunun en altinda (`GIR.cikis_dugmesi`, app.py sonunda); islem bir sonraki calismada `kapi()` icinde (cerez bileseni kesilmesin).
- Ana Sayfa: Almanya Piyasasi genel bakisi (butce tablosu, pastalar, piyasa ozeti, yukselen/dusenler, skorlar) kalin cizgiyle biter; secilen varligin analizi (skor + grafik) cizginin altindadir. Butce tablosu da "en son secilen" mantigina katildi (`butce_blogu` artik (satirlar, secili) dondurur).
- Test: test_ekran 119/119 (yonetim: onay, plan, pasif, reddet, uye gorunumu, cikis dugmesi en altta).
- Sirada (Bahri'nin listesi): e-posta ve uyari ayarlari, Doviz'in TV'deki gibi finansal varlik olmasi, Portfoyum, Halka Arz, Abonelik, El Kitabi.

## faz4-logo-animasyon (13 Aralik 2026)
- Kenar cubugu logosu: Bahri'nin hazirladigi animasyonlu logo (`logo_anim.webp`, 10 sn'lik klipten 360 px, 10 kare/sn, 3 dongulu animasyonlu WebP, ~600 KB; ses yok) sayfa ilk acilisinda oynar; `de_logo.SURE` (33 sn) sonra normal logoya (`logo.png`) gecilir. Gecis sunucu tarafinda zamana baglidir (st.fragment run_every); dongu sayisini artirmak icin dosyayi yeniden uretmek ve SURE'yi guncellemek yeter.
- st.image animasyonlu WebP'yi PNG'ye cevirip animasyonu kaybettirdigi icin <img> + base64 kullanilir (yalniz ilk 33 sn gonderilir).
- Tarayicida dogrulandi: 5. sn'de animasyon (WebP), 37. sn'de normal logo (PNG).
- Duzeltme (faz4-logo-seffaf): videonun bej arka plani vardi, Bahri saydam istedi. Kare kare arka plan tahmini (morfolojik kapama + yumusatma) ve 'color to alpha' ile arka plan alfaya cevrildi (koyu ogeler ve renkler korunur, isik parlamalari beyaz yari saydam), kucuk lekeler temizlendi, alfa 16 seviyeye indirildi. 320x180, 10 kare/sn, 100 kare, RGBA animasyonlu WebP ~1,5 MB. Kaynak videonun alfa kanalli (WebM/MOV/PNG dizisi) surumu verilirse daha temiz sonuc alinir.
- Not: oturum ayni sekmede yenilenince (F5) yeni oturum sayilir, animasyon yeniden baslar; menuden sayfa degistirmek baslatmaz.

## faz4-logo-gecis (13 Aralik 2026)
- Sorun: animasyondan normal logoya gecis sunucu tarafinda (fragment) eleman degistirerek yapiliyordu; iki gorsel farkli boyut/konumdaydi, bu yuzden ust uste binme ve atlama oluyordu.
- Cozum (`de_logo.py`): iki gorsel tek sabit boyutlu kutuda (230x134, ortali) ust uste durur; gecis tarayicida CSS ile yapilir: animasyon solar (28,6 - 29,9 sn), hemen ardindan normal logo belirir (29,6 - 31,2 sn). Iki kompozisyon farkli oldugundan (animasyon 16:9, logo daha dik) uzun capraz ortusme "hayalet" goruntu verirdi; bu yuzden ortak an kisa tutuldu. 36. sn'de sunucu ayni geometride yalniz normal logoyu yazar (gorunur degisiklik yok, animasyon verisi artik gonderilmez).
- Ayar: `DONGU_SN`, `CIK_SN/CIK_BAS`, `GIR_SN/GIR_BAS` (de_logo.py). Normal logo artik 230 px kutuda ortalidir (eskiden sola dayali 150 px).
- Tarayicida olculdu: kutu ve normal logo konumu gecis boyunca ve sunucu degisiminden sonra aynidir; opaklik 29,2 sn'de 0,47/0, 30,5 sn'de 0/0,67, 34 sn'de 0/1.
- Test: test_ekran 122/122, diger paketler gecer.

## faz4-ayarlar (13 Aralik 2026)
- Yeni sayfa "Ayarlar" (kenar cubugunda Doviz Kurlari'ndan sonra, tum uyelerde): Hesap Bilgileri (ad soyad, telefon; e-posta degistirilemez; plan/yonetici etiketi ve uyelik tarihi), Sifre Degistir (mevcut sifre dogrulanir, en az 8 karakter; basarida diger cihazlardaki oturumlar kapanir, mevcut oturum korunur), Tercihler (varsayilan dil ve butce stratejisi; hesaba kaydedilir).
- Kayitli tercih yalniz kullanici Ayarlar'dan kaydettiyse uygulanir (`ayar.tercih_kayitli`): DB'deki varsayilan 'tr' giristen once secilmis Almanca/Ingilizce secimini ezmesin. Dil her giriste bir kez uygulanir (oturum icinde secim kutusu yine serbest); strateji ana sayfadaki secimin varsayilani olur.
- Radyo (sayfa listesi) sabit anahtar (`sayfa_sec`) aldi: dil degisince secili sayfa artik Ana Sayfa'ya donmez (eskiden etiketler degisince radyo sifirlaniyordu; bu ayni zamanda kenar cubugundan dil degistirmeyi de duzeltir).
- Profil/tercih kaydi sonrasi oturum onbellegi bosaltilir (`de_giris.kullanici_yenile`), kenar cubugundaki ad hemen guncellenir.
- E-posta raporu ve uyari ayarlari BU ADIMDA YOK: TV'de bunlar Portfoyum'e bagli (portfoy raporu, kar realizasyonu uyarisi: peak_tracker) ve SMTP secret'lari gerektirir; Portfoyum sayfasiyla birlikte eklenecek. Yeni kayitta yoneticiye e-posta da SMTP secret'lariyla birlikte gelecek.
- Test: test_ekran 134/134 (profil, bos ad, yanlis/kisa/eslesmeyen sifre, sifre degisimi, tercih kaydi, yeni oturumda kayitli dil ve strateji); gercek tarayicida dogrulandi.

## faz4-bayrak (13 Aralik 2026)
- Dil secimi: kenar cubugundaki acilir kutu yerine yan yana uc bayrak dugmesi (soldan saga Alman, Ingiliz, Turk); tiklanan bayragin dili secilir, secili bayrak koyu cerceveli, digerleri soluk. Giris/kayit ekraninda da gorunur (kenar cubugu giristen once cizilir).
- Yeni modul `de_bayrak.py`: bayraklar emoji degil, satir ici SVG'dir (Windows'ta bayrak emojileri "DE/GB/TR" harfleri olarak gorunur; projede emoji de kullanilmaz). SVG'ler dugmenin CSS arka plani olarak verilir; dugme metni gorunmez ama erisilebilirlik icin dil adini tasir. Turk bayragi geometrisi bayrak yasasi insa sheet'ine gore (hilal r=1/4 ve 1/5, yildiz hilale dogru bir uc).
- Boyut: bayraklar 35x19 px (ilk surumun yarisi), logonun altinda ortali (5 sutun: kenarlar bos, ortadaki uc sutun bayrak); "Dil" etiketi de ortali; secili cerceve 2 px.
- Dil artik secim kutusu degil duz oturum anahtari (`dil`); tiklama callback ile yazilir, kayitli dil tercihi (`_dil_bekle`) ve test altyapisi aynen calisir. Ayarlar'daki "Varsayilan dil" secim kutusu (metin adli) korundu.
- Test: test_ekran 138/138 (dugme sirasi, her bayragin dili degistirmesi, sayfanin korunmasi); gercek tarayicida bayraklarin cizildigi ve dilin degistigi dogrulandi.

## faz4-doviz (13 Aralik 2026)
- Doviz artik TV'deki gibi finansal varlik: 11 parite (EUR/USD, GBP, CHF, JPY, AUD, CAD, NZD, NOK, SEK, DKK, CNY) `instruments` tablosunda `instrument_type='FX'` olarak tutulur (id 2_100_000_001 ve sonrasi, isin "FXEUR"+kod, mnemonic "EUR"+kod; kripto icin 2_000_000_000 tabani ayriydi). Kapanis fiyati `prices` tablosunda, kaynak ECB referans kuru (1 EUR = x yabanci para); hacim NULL.
- Besleme: `doviz_yukle.yaz()` her `fx_yukle.py` calismasinda ECB verisi `fx_rates`e yazildiktan sonra cagrilir (artimli: son kayittan 10 gun geriden, ECB duzeltmeleri yayilir; tekrar calistirmak degisiklik uretmez). Skorlar mevcut gunluk `skor_hesapla` ile hesaplanir (FX ayri volatilite grubu, hacim trendi "YOK"). Ilk gercek skorlar: fx_yukle calistiktan sonraki skor_hesapla'da olusur.
- `instrument_type` check kisitina 'FX' eklendi (`doviz_yukle.SEMA_SQL`, evren_yukle, kripto_yukle ayni listeyi kullanir). `evren_yukle` ve `fiyat_yukle` FX'i ve kriptoyu atlar (Xetra'ya ait degiller).
- Sayfa: arama kutusu + tablo (Parite, Para Birimi, Kur, 1G/1A/3A, RSI, Optima, Sinyal, Tarih); satir secilince Optima Skor paneli (kur 4 hane, JPY ve >=100 icin 2 hane), mum grafigi ve "Grafigi Yorumla". Mum verisi Yahoo'dan anlik cekilir (EURUSD=X ... ), veritabaninda saklanmaz; hacim yoksa hacim paneli acilmaz. Not: Yahoo mumlari ile ECB kapanislari kucuk farklar gosterebilir (hisselerde DB kapanisi ile canli veri farki gibi).
- Yorum (`de_yorum.yorum`) doviz icin 4 ondalik kullanir (`ondalik` parametresi).
- BUTCE OPTIMIZASYONU HENUZ DOVIZI ICERMIYOR: `de_kategori.kategori` FX icin "bilinmeyen tur" dondurur, optimizasyon disinda kalir. Dahil etmek icin risk seviyesi basina kategori agirligi, kesirli tutar ve likidite filtresi istisnasi Bahri'nin kararini gerektirir (tahmin edilmedi).
- Test: test_doviz_yukle 16/16, test_ekran 149/149 (11 satir, sira, dile gore para adi, hacimsiz demo mum).

## faz4-bayrak-hiza (13 Aralik 2026)
- Sorun: logo kutusu sabit 230 px ve sola dayaliydi, bayraklar ise kenar cubugunun tam ortasindaydi; kenar cubugu genisligi tarayicida farkli olunca (ornegin 380 px) bayraklar logonun sagina kayiyordu.
- Cozum: logo kutusu (`de_logo.py` `.tl-kutu`) kenar cubugu icerik genisligini kaplar, gorseller kutuda %50'ye ortalanir; bayraklar tek satirda sabit 35 px'lik uc sutun, aralarinda 12 px, satir ortali (`de_bayrak.py`). Boylece logo (yazi TRENDSURF logonun tam genisligidir) ve bayrak grubu ayni dikey eksende ortalanir.
- Olculdu: kenar cubugu 300 px'te logo merkezi 150 / bayrak grubu 150; 380 px'te 190 / 190. Test: test_ekran 138/138.

## faz4-doviz-sutunlar (13 Aralik 2026)
- Doviz tablosu: "Kur" sutunu "Fiyat" oldu (yalniz doviz tablosunda), "Fiyat Tarihi" sutunu kaldirildi, Optima'dan sonra "Trend-Risk" sutunu eklendi (sira: ... Optima, Trend-Risk, Sinyal).
- Trend-Risk puani (`de_optimizasyon.trend_risk_puani`): 3 aylik getiri / max(volatilite, 1) siralamasinin listedeki TUM 11 parite icindeki yuzdeligi (en iyi 100); butce havuzundaki formulle ayni, fark yalniz kapsam (havuz yalniz AL adaylarini siralar, doviz tablosu hepsini).
- Sinyal kurali DEGISMEDI (tum varliklarda ayni): fiyat < 0,98 x MA20 -> SAT; fiyat > MA60 ve 3 aylik getiri > 0 -> AL; digerleri TUT. Sinyal Optima skoruna bagli degildir; Optima genel durum ozetidir, secim ve sinyali belirlemez (Bahri bu kurali korumayi secti).
- Fiyat gunu: ECB yalniz TARGET is gunlerinde kur yayimlar; hafta sonu ve tatilde son is gununun kuru gorunur.
- Test: test_ekran 155/155, test_de_optimizasyon 34/34.

## faz4-doviz-sira (13 Aralik 2026)
- Sorun: Trend-Risk puani 11 paritenin hepsi arasinda siralaniyordu (goreceli), sinyal ise mutlak AL kapisindan (fiyat > MA60 ve Ret3M > 0) geciyordu; bu yuzden yuksek puanli bir parite TUT olabiliyordu (ornegin getirisi 0 olan EUR/DKK).
- Cozum: `trend_risk_puani(..., uygun=...)` yuzdeligi yalniz uygun (sinyali AL) olanlar arasinda hesaplar, digerlerine puan yazilmaz (butce havuzuyla ayni mantik). Puani gorunen her parite AL'dir.
- Doviz tablosu artik Trend-Risk puanina gore azalan siralanir; puansiz pariteler altta, kendi aralarinda sabit liste sirasiyla (USD, GBP, ...). Eskiden sabit liste sirasiydi.
- Test: test_ekran 161/161, test_de_optimizasyon 35/35.

## faz4-doviz-butce (13 Aralik 2026)
- Doviz butce optimizasyonuna katildi (7. kategori "Doviz"; Bahri kararlari: pay Turkiye'nin yarisi, TAM ADET).
- Doviz payi (`de_optimizasyon.DOVIZ_PAYI`): Cok Dusuk %10, Dusuk %7,5, Orta %5, Yuksek %4, Cok Yuksek %2,5. Diger kategoriler eski (11.12.2026 onayli) oranlarini koruyarak (birbirlerine orani degismeden) (1 - doviz payi) ile carpilir; her satir %100 (`_ESKI_AGIRLIK` eski tabloyu saklar). Orta 10 varlikta yer dagilimi: Nakit 1, Tahvil 1, ETF 1, ETC 2, Hisse 3, Kripto 1, Doviz 1 (eskiden Hisse 4, Doviz yoktu).
- Fiyat/miktar: kur 1 EUR = x XXX oldugundan 1 birim XXX'in fiyati 1/kur EUR'dur; `evren_hazirla` FX satirlarinda son fiyati 1/kur'a cevirir. Tabloda "Fiyat EUR" bu deger (EUR/NZD icin 0,5977), "Birim" alinan yabanci para adedi (tam sayi). Fiyat 0,01'in altindaysa 6 hane gosterilir (JPY).
- Likidite suzgeci (ort. gunluk ciro) doviz icin uygulanmaz: doviz hacimsizdir (ECB kuru).
- Secim kurallari ayni (Trend-Risk: AL kapisi + 3A getiri/vol; Optimal ve Kategorik dagilim: kendi kurallari). Doviz AL adayi yoksa yeri Nakit ETF ile dolar (mevcut mekanizma).
- Ana sayfada doviz satirina tiklaninca detay: Optima skor paneli (4 hane) + Yahoo mum grafigi (EURXXX=X).
- Bahri'nin tarayicida dogruladigi sinyal/puan kurallari degismedi. Test: test_de_optimizasyon 46/46, test_ekran 161/161.

## faz4-varsayilan (13 Aralik 2026)
- Baslangic degerleri: Butce 500 EUR (eskiden 20.000), Max Varlik Sayisi 5 (eskiden 10); Risk Toleransi Orta kaldi. (Bahri "Risk toleransi 500 EUR" dedi; 500 EUR butce olarak uygulandi.)
- Birim sutunu: kesirli adet (kripto) YALNIZ gosterimde kisaltilir: >=1000 tam sayi, >=10 iki hane, >=1 dort hane, <1 sekiz haneye kadar (sondaki sifirlar atilir); hesaplar (`optimize`) 8 haneli tam hassasiyetli miktari kullanmaya devam eder.
- Test: test_ekran 168/168.

## faz4-portfoy (13 Aralik 2026) - Portfoyum 1. asama: pozisyonlar
- Yeni sayfa "Portfoyum" (Ana Sayfa'dan sonra, tum uyelerde). Kapsam (Bahri'nin secimi): pozisyon ekle/duzelt/sil + tablo + detay; satis gecmisi, komisyon, sermaye/nakit, kiyaslama ve e-posta raporu/uyarilar sonraki asamalar (SMTP secret'lari gerekecek).
- Tablo `app_portfolio` (de_auth.SEMA_SQL; kullanici silinince cascade): user_id, instrument_id, quantity > 0, unit_cost_eur >= 0, purchase_date, note. Her alim ayri satir (Turkiye gibi). Tum islemler user_id ile sinirli (baska kullanicinin satiri okunmaz/degistirilmez/silinmez).
- Eklenebilir varliklar: fiyati olan tum enstrumanlar (hisse, ETF, ETC, ETN, kripto, doviz). Guncel fiyat EUR: EUR disi para birimi ECB kuruyla cevrilir, kripto aynen, doviz 1/kur. Birim maliyet kullanicidan EUR olarak alinir; varsayilan guncel fiyat.
- Sayi girisi (`de_portfoy.sayi_oku`): tr/de nokta binlik, virgul ondalik; tek noktali tam 3 haneli ('3.325') binlik sayilir, 'ondalik' tek noktali ('2.5', '0.001') ondalik; en: tersi. Girilen sayi "Algilanan: ..." satiriyla gosterilir.
- Tablo: Kod, Ad, Tur, Alim Tarihi, Miktar, Maliyet EUR (birim), Guncel EUR, Deger EUR, K/Z EUR, K/Z %, Optima, Trend-Risk (kategori havuzunda AL adayi ise), Sinyal; altinda toplam maliyet/deger/K-Z. Satir secilince duzeltme formu, silme (onayli), Optima skor paneli ve mum grafigi (doviz icin 4 hane + Yahoo).
- Fiyati bulunamayan (listeden cikmis) enstrumanlar tabloda gorunur, toplamlara dahil edilmez.
- Test: test_de_portfoy 46/46 (veri katmani), test_ekran 179/179.
- (Cozuldu: faz4-doviz-yon bolumune bak.)


## faz4-doviz-yon (13.12.2026) - Doviz yonu: XXX/EUR (1 birim XXX'in avro fiyati)
Sorun: doviz fiyati ECB kuru (1 EUR = rate XXX) olarak saklaniyordu; skor/sinyal/butce bu seri uzerinden calisinca yukselen EUR/AUD (AL) aslinda AUD'nin DEGER KAYBETMESI demekti ve
optimizasyon dusen para birimini aliyordu. Bahri onayi: "uygundur" (XXX'in avro fiyati, TV'deki USD/TRY mantigi).
- `doviz_yukle`: mnemonic 'USDEUR', ad 'USD/EUR', isin 'FXUSDEUR', currency 'EUR'; `prices.close = (1.0 / rate)::real`; `para_kodu(mnem)` (USDEUR -> USD), `yahoo_sembol('USDEUR') = 'EURUSD=X'` (Yahoo'nun standart cifti; eski 'EURUSD' mnemonic'i artik None).
- GECIS: `yaz()` son kayitli fiyatin kura mi 1/kura mi yakin oldugunu bakar (`_eski_yon`); kura yakinsa saklama penceresindeki TUM gecmis 1/kur olarak yeniden yazilir (tek seferlik); sonrasi artimli ve idempotent. instruments satiri (isin, ad, mnemonic, currency) ayni kimlikte guncellenir.
- Mum: `yahoo_ohlc.tersle` EURXXX mumlarini 1/x ile XXX/EUR yonune cevirir (open=1/o, high=1/low, low=1/high, close=1/c); `mum_paneli(..., ters=True)` doviz icin. Ters sembol (XXXEUR=X) Yahoo'da dogrulanmadigi icin KULLANILMAZ.
- `de_optimizasyon.evren_hazirla`: 1/kur donusumu kaldirildi (fiyat zaten EUR); `de_portfoy.VARLIK_SQL`: FX price_eur = close.
- app.py: para kodu `DV.para_kodu(mnemonic)`; `kur_metni`/`skor_paneli`: 0,01 altinda 6 ondalik (JPY/EUR 0,006196), digerleri 4; `de_yorum`: ayni 6 hane kurali; i18n `fx_title`, `fx_note`, `bud_fx_note` yeni metin.
- Portfoyum: mevcut doviz pozisyonlarinin birim maliyeti girildigi gibi kalir (avro cinsinden birim fiyat); degerleme tutarli (price_eur = avro fiyat).
- Test: test_doviz_yukle 18/18 (gecis testi dahil), test_de_portfoy 46/46, test_de_optimizasyon 46/46, test_ekran 180/180, diger takimlar gecti.
- DEPLOY SIRASI: birlestir -> "ECB Kurlari Yukle" (FX gecmisini 1/kur yazar) -> "Skor Hesapla" (yaz=true) -> uygulamayi reboot.

## faz4-sayfa-duzen (14.12.2026) - Varlik sayfalari ortak standart (Doviz duzeni), menu sirasi, ETF/ETC/ETN aciklamalari
Bahri'nin istegi: Doviz sayfasinda yapilan duzeltmeler tum varlik sayfalarina; okunmayan "butonlar"; menu sirasi; ETF/ETC/ETN yanina iki kelimelik aciklama.
- Ortak sutun sirasi (Hisseler, ETF/ETC/ETN, Madenler, Kripto, Doviz): [sayfaya ozgu on sutunlar] Fiyat, 1G %, 1A %, 3A %, RSI, Optima, Trend-Risk, Sinyal [sayfaya ozgu son sutunlar]. Yardimcilar: `tr_ekle`, `tr_sirala`, `ortak_sutunlar`, `ortak_ayar` (app.py). "Fiyat Tarihi" sutunu tum sayfalardan kaldirildi (Hisseler detay basliginda tarih duruyor).
- Trend-Risk sayfa havuzunda hesaplanir: yalniz sinyali AL olanlar arasinda yuzdelik (Hisseler: guvenilir AL hisseler; ETF/ETC/ETN: ayni tur icinde; Madenler, Kripto, Doviz: kendi havuzu). Tablolar varsayilan olarak Trend-Risk'e gore azalan, puansizlar sonda; Hisseler'de siralama kutusunun ilk/varsayilan secenegi Trend-Risk. NOT: sayfa puani butce havuzundaki puanla ayni formul ama havuz farkli (butcede likidite suzgeci ve kategori ayrimi var), birebir ayni olmayabilir.
- Hisseler'de 1A % / 3A % / RSI artik scores tablosundan (diger sayfalarla ayni kaynak); F/K, PD/DD, Piyasa Degeri, 1Y %, Veri Kalitesi sayfaya ozgu son sutunlar. Fon ve maden sayfalarinda Para Birimi sutunu korunur (fiyat islem para biriminde).
- Tablo yuksekligi icerige gore kisalir (bos satir yok): `tablo_sec_ayarli` / `tablo_sec` min(sinir, 35*(satir+1)+3); Styler icin `_satir_sayisi`.
- Menu sirasi: Ana Sayfa, Portfoyum, Hisseler, ETF/ETC/ETN, Degerli Madenler, Kriptolar, Doviz, Temettu, Ayarlar (Haberler, Abonelik vb. sonra eklenecek).
- ETF/ETC/ETN aciklamalari (TR/DE/EN): "ETF (endeks fonu)", "ETC (emtia urunu)", "ETN (banka senedi)" - menu, sayfa basligi, Tur filtresi ve Tur sutunu, Ana Sayfa kutulari (`m_etf/m_etc/m_etn`), Temettu Tur filtresi.
- Okunmayan "butonlar" = filtre (multiselect) secili-deger etiketleri; koyu yazi koyu zeminde idi. `de_tema.CSS`: `[data-tag]` etiketleri beyaz yazi. "Choose options" ingilizce yer tutucu `choose_options` anahtariyla cevrildi.
- Test: test_ekran 210/210 (5 sayfa x 3 dil icin ortak sutun sirasi, tarih sutunu yok, Trend-Risk azalan sirali).

## faz4-sayfa-duzen2
- Ana sayfa basligi "Almanya Finansal Piyasalar - Genel Bakis"; kategori adlari: ETF (endeks fonu), ETF (tahvil fonu), ETF (nakit fonu), ETC (emtia urunu). Menude kisa "ETF / ETC / ETN".
- Tum varlik tablolarinda standart "Fiyat €" (FON_SQL price_eur, TEMETTU_LISTE_SQL kur ile EUR'a cevrilir); Para birimi ve ISIN sutunlari kaldirildi (ISIN arama ve detay panelinde duruyor).
- Sayisal sutunlar Styler.format ile gosterilir: baslik tiklayinca gercek sayisal siralama; eksik deger -1e12 isaretcisiyle siralanir, bos gorunur (NA_DEGER).
- Tur / Maden / Sinyal filtreleri st.pills (secim yok = hepsi); kripto min-ciro filtresi kaldirildi (Ciro € sutunu duruyor).
- Trend-Risk yalniz AL adaylari icin hesaplanir; listede AL yoksa `no_al_note` notu gosterilir.
- Temettu: yalniz arama kutusu; Tur/min-verim filtresi ve Tur/Para birimi sutunlari yok; basliklar kisaltildi (Toplam €, Verim %, Odeme, Son Gun, Son Tutar €), yatay kaydirma yok. Gelecek temettu: sonraki adim (kaynak dogrulanacak).
- "Ayarlar" -> "Abonelik Ayarlari"; Yonetim radyo secenegi kalktı, sol menu altinda "Admin Paneli" dugmesi (Cikis Yap'in hemen ustunde, yalniz yonetici).
- Bekleyen: E-Posta Ayarlari ve Uyari Ayarlari (SMTP secret gerekir), anlik veri katmani, Halka Arz, Haberler.

## faz4-anlik-veri
- `de_canli.py`: gosterim icin anlik fiyat katmani. Hisse/ETF/ETC/ETN/doviz: Yahoo chart meta.regularMarketPrice (Xetra .DE ~15 dk gecikmeli; doviz EURXXX=X ters cevrilir); kripto: Bitvavo /ticker/24h (tek istek, 24s degisim ve ciro). Veritabanina yazilmaz.
- Surec ici onbellek: basarili fiyat 300 sn, hata 120 sn; toplu getirmede en fazla 8 sn beklenir, gelmeyenler arka planda dolar (ilk acilista kismi, sonraki yenilemede tam). "Fiyatlari yenile" dugmesi onbellegi temizler.
- Yalniz Fiyat, 1G ve tarih anliktir; skor/RSI/sinyal/Trend-Risk gunluk kapanista kalir. Guvenlik: Yahoo para birimi satirla ayni degilse ya da canli/kapanis orani 0,2-5 disindaysa canli deger kullanilmaz.
- Sayfalar: Hisseler, ETF/ETC/ETN, Degerli Madenler, Kriptolar, Doviz. Henuz yok: Ana Sayfa (yukselen/dusen), Portfoyum, Temettu.
- NOT: Yahoo sandbox'tan erisilemedigi icin gercek ag cagrisi test EDILEMEDI (ayristirma ve mantik sahte yanitlarla testli). Ilk gercek dogrulama Streamlit'te.
- kripto_yukle ve skor_hesapla zamanlamasi her gun (hafta sonu dahil). Dis tetikleyici icin: workflow_dispatch; kripto_yukle girdisi yaz=true gerekir (aksi halde yalniz rapor).
- Anlik veri 2. tur: acilista arka plan onyukleme (`DC.isit`, 4 dk aralik), sayfada 30 sn'ye kadar bekleme + "Anlik fiyatlar aliniyor..." yukleme gostergesi, 24 is parcacigi; "alinamadi" notu yeniden yazildi. Hisseler/ETF/Madenler: arama kutusu disindaki tum suzgecler tek kapanir "Suzgecler" kutusunda; Hisseler'den Veri Kalitesi sutunu kaldirildi (detay panelinde kaliyor).
- "Fiyatlari yenile" dugmesi her yerden kaldirildi; yerine st.fragment(run_every=60) ile onbellek suresi (300 sn) dolunca sayfa kendiliginden yenilenir. Yukleme sirasinda spinner gorunur.

## faz4-temettu
- Hisseler tablosu: Piyasa Degeri sutunu kalkti; sira Fiyat, 1G, 1A, 3A, 1Y, F/K, PD/DD, RSI, Optima, Trend-Risk, Sinyal. Kriptolar: Ciro sutunu kalkti (DB'deki ciro UTC gununun Bitvavo EUR cirosu, grafikteki hacim adet x kapanis; ikisi tutmuyordu).
- Temettu sayfasi: sutun aciklamalari (Toplam €, Ödeme Adedi, Son Gün/Son Tutar €, Gelecek Gün) sayfa notunda; ust kisimda 3 ozet kutusu; fiyat/verim anlik fiyata gore; "Yalniz yaklasan temettuler" kutusu; en yakin Gelecek Gun en ustte, 14 gun icindekiler turuncu.
- Gelecek temettu: `temettu_takvim.py` (Yahoo quoteSummary calendarEvents/summaryDetail, cerez+crumb) -> `dividend_calendar` (instrument_id, ex_date, pay_date, fetched_on). Gercek dogrulama (GitHub Actions rapor modu, 15 Aralik 2026): 1861 sembolun hepsi yanit verdi, 76'sinda gelecek ex gunu var; odeme gunu cogunlukla bos (gosterilmez). Tutar YAZILMAZ/GOSTERILMEZ (Yahoo duyurmaz); tarih sirket tarafindan kesinlestirilmemis/tahmini olabilir.
- Workflow "Temettu Takvimi": dal push'u ve elle calistirma rapor modunda; yazmak icin elle yaz=true ya da zamanlanmis (main) her gun 05:11 UTC. Tablo yoksa sayfa bos "Gelecek Gün" ile calisir.
- Temettu 2. tur: 'Yalniz yaklasan' kutusu dikey hizali; sutun genislikleri piksel; basliklar Odeme, Onceki Gun, Onceki Tutar €, Gelecek Gun (hover aciklamalari: help). Gelecek Gun, son kayitli temettu gunune esit/oncesi ise (zaten gerceklesmis) bos sayilir. Siralama: gelecek gunu olanlar once, EN UZAKTAN EN YAKINA (Bahri istegi); sonra verim. Trend-Risk sutunu eklendi (Hisseler/ETF sayfalariyla ayni havuzdan: tr_haritasi). Bos tarih/sayi: tablo_goster sentinel (NA_TARIH, NA_DEGER) ile bos gosterilir (Streamlit bos tarihi 'None' yaziyordu).
- Sinyal mantigi (skor_motoru): SAT = fiyat < 0,98 x MA20; AL = fiyat > 60 gunluk ortalama VE 3A getiri > 0; digeri TUT. Temettu verimi sinyali ETKILEMEZ; Optima'ya en fazla 7 puan (>%4: 3, >%8: 7) katar. Trend-Risk yalniz AL adaylari icin (3A getiri + volatilite siralamasi).
- Temettu para birimi dogrulamasi (gercek Neon + Yahoo, 16 Aralik 2026, GitHub Actions tanisi): temettu odeyen 1863 urunun 1828'i EUR, 33'u USD, 2'si GBP. EUR olan Disney (WDP.DE): Xetra fiyati EUR, Yahoo temettuyu EUR'a cevirip veriyor (0,9348; DB'de yukleme gunundeki kurla 0,9309) -> tutar EUR, kur=1 dogru. EUR disi 35 urunde DB para birimi = Yahoo para birimi = temettu olcegi (fiyatla ayni birim) -> "temettu para birimi = fiyat para birimi" varsayimi dogrulandi. Not: EUR'a cevrilen ABD hisselerinin gecmis temettu tutarlari yukleme gunundeki kurla saklandigi icin Yahoo'nun bugunku degerinden %0,4-1,5 farkli olabilir.
- Toplam € penceresi artik bugune gore (son 365 gun, price_date ile bugunun buyugu): en son odenen temettu Toplam'a dahil.
- Temettu 3. tur: sayfa basligi "Temettu Takibi" (son 12 ay ibaresi kalkti; tabloda artik onceki ve gelecek temettu de var); "Toplam €" sutunu "Yillik Tutar €" oldu (son 12 ay anlamı ipucunda).
- Cerez bileseni uyarisi ("trouble loading CookieManager component") icin onlem (NEDEN DOGRULANMADI, sandbox'ta uretilemiyor): Yahoo eszamanli istek sayisi 24 -> 10, sayfada bloklu bekleme 30 -> 12 sn, hatali sembol bir kez yeniden denenir; bekleyen semboller varsa fragment 10 sn'de bir sayfayi yenileyip tabloyu doldurur (`DC.bekleyen()`).
- Temettu 4. tur: sutun basliklarina imleç getirince aciklama gorundugunu soyleyen gorunur bilgi kutusu (divp_hint) tablonun ustune eklendi; sayfa notundaki parantez ici ibare kaldirildi.

## Dis tetikleyici (cron-job.org) - 16 Aralik 2026
- Neden: GitHub zamanlayicisi gecikebilir/atlayabilir; cron-job.org GitHub'in `workflow_dispatch` API'sini cagirir (POST https://api.github.com/repos/cbguler/trendsurf-optima-de/actions/workflows/<dosya>.yml/dispatches, body {"ref":"main"}; yazan islerde {"ref":"main","inputs":{"yaz":"true"}}; basari kodu 204).
- Kimlik: GitHub fine-grained token `tso-de-cron` (yalniz trendsurf-optima-de reposu, yalniz Actions: Read and write, Metadata: Read-only, suresiz). Token yalniz cron-job.org'daki Authorization basliginda durur; kodda, dosyada ya da sohbette ASLA yer almaz. Turkiye uygulamasinin (trendsurf-optima) cron islerine ve token'ina dokunulmaz.
- Isler (hepsi Europe/Berlin): DE fiyat_yukle (Pzt-Cum 18:10), DE fx_yukle (Pzt-Cum 16:45), DE kripto_yukle (her gun 06:20, yaz=true), DE skor_hesapla (her gun 06:50, yaz=true), DE temettu_takvim (her gun 07:20, yaz=true). Test: fiyat, fx, skor, kripto 204 + yesil; temettu islemi kopya olarak kuruldu, ayri test edilmedi.
- GitHub'daki kendi `schedule:` satirlari yerinde duruyor (yedek); workflow'larin `concurrency` gruplari ayni isin cift calismasini onler.
- Karar (Bahri): gostergeler (1A/3A/1Y, RSI, F/K, PD/DD, Optima, Trend-Risk, Sinyal) gunluk kapanisa gore kalir; yalniz Fiyat ve 1G (Temettu'de verim de) anliktir.

## faz4-halka-arz
- Kaynak arastirmasi (gercek veri, GitHub Actions tanisi, 16 Aralik 2026): Xetra evrenindeki `instruments.first_trading_date` GERCEK halka arz tarihi DEGIL (Xetra'da islem gormeye basladigi tarih; son 730 gunde 1.114 hisse, ornegin 19 Ekim 2026'da toplu eklenen Viyana/Bruksel hisseleri) -> halka arz tespitinde kullanilamaz.
- Kullanilan kaynak: Deutsche Borse (Frankfurt Borsasi) 'Neue Unternehmen / New Companies' resmi istatistigi (ucretsiz). Liste sayfasi (sayfa basina 50 secenegi, durum parametresi sayfadan okunur) + her sirketin detay sayfasi duz metin olarak ayristirilir (ISIN, arz fiyati, ilk fiyat, arz hacmi, talep toplama donemi, piyasa degeri, halka aciklik...). Indirme sayfasindaki PM_Statistik_EN.csv daha ayrintili ama GUNCEL DEGIL (en yeni kayit 30.04.2026; web listesi Aralik 2026'ya kadar) -> CSV kullanilmadi.
- `halka_arz_yukle.py` + `test_halka_arz_yukle.py` (21/21, gercek sayfa metinleriyle) + `.github/workflows/halka_arz_yukle.yml`: tablo `ipo_listings` (kayit_id pk). Dal push'u ve elle calistirma varsayilan YALNIZ RAPOR; yazmak icin elle yaz=true veya zamanlanmis (main) her gun 06:35 UTC. Fail-safe: okunamazsa/ayristirilamazsa hicbir sey yazilmaz. Gercek rapor (16 Aralik): 26 giris, 26'si ayristirildi, hatali 0.
- Sayfa `ipo` (menu: Halka Arz, Temettu'nun ustunde): son 24 ay (`first_day >= current_date - 730`), varsayilan yalniz Halka Arz (NI) turu, filtre: Halka Arz / Borsaya Kote / Ozel Plasman / Cift Kote / Transfer (hicbiri secili degilse hepsi). Evrenimizde ISIN ile eslesen hissede fiyat (anlik), ilk fiyata/arz fiyatina gore %, Optima, Trend-Risk, Sinyal; eslesmeyende bos. Satir secilince ayrintilar (+ eslesen hissede skor ve mum grafigi).
- KARAR (Bahri): yalniz borsaya gelmis sirketler; 'Yaklasan halka arzlar' bolumu YOK (ucretsiz, resmi, yapilandirilmis takvim yok; BaFin izahname veritabani tarihe gore liste vermiyor, ihraccilar tek tek taranmali, sermaye artirimi/tahvil karisir). Sayfada bu not gorunur. Tur filtresi: hepsi, varsayilan Halka Arz.
- Bilinen: iki Deutsche Borse sayfasi bazi ilk fiyatlari farkli veriyor (ornek HELIOS SOLAR: live.deutsche-boerse.com 4,50 / cashmarket 4,15); kullanilan kaynak cashmarket istatistigi. Ulke ve satis yontemi alanlari kaynaktaki Ingilizce haliyle gosterilir.
- Test: 259/259 (EKRAN_DEMO=1), demo `ipo_listings` (2 halka arz + 1 kote + 1 cift kote + 1 pencere disi).

### Halka Arz sayfasi: TV tasarimina uyarlama (16 Aralik 2026)
- Bahri'nin istegi: tablo yatay kaydirma gerektirmesin, Turkiye uygulamasindaki Halka Arz sayfasi gibi olsun.
- st.dataframe yerine ozel HTML tablo (`_ipo_tablo_html`, `_IPO_SUTUNLAR`): sabit yuzde sutun genislikleri (toplam 100), iki satirli basliklar, sirket adi sutunu yok (ad hisse kodunun ustune gelince gorunur), koyu mavi baslik (#0d2b4e), cizgili satirlar, dikey kaydirmada sabit baslik; yatay kaydirma yalniz dar ekranda (telefon).
- Sayfa: arama, 4 ozet kutusu (listelenen, halka arz sayisi, ort. Optima skor, ort. 1 aylik getiri), ipucu kutusu, tablo, "Nasil okunur" kutusu (TV ile ayni gorunum), CSV indir, sirket secimi (selectbox) ile ayrinti + skor paneli + mum grafigi.
- TV'deki Graham/Carpan'a gore arz fiyati renklendirmesi DE'de yok (bu veri yok).

### Halka Arz: Graham ve Carpan Bazli Deger (16 Aralik 2026)
- Neden eskiden yoktu: Turkiye'deki degerler KAP Fiyat Tespit Raporu'ndan geliyor; Almanya'da yapilandirilmis, ucretsiz bir karsiligi yok. Ancak ayni formuller kendi Yahoo mali tablolarimizdan hesaplanabiliyor (gercek veri tanisi: 23 kayittan 18'i evrende; temel veri 1.731 hissede; Yahoo sektoru 1.207 hissede (%70)).
- Betik: `arz_deger_hesapla.py` -> tablolar `ipo_degerleme` (kayit_id, graham, carpan, donem, para, sektor, medyan_carpan, esdeger_sayisi, neden) ve `instrument_sector` (Yahoo assetProfile sektoru, 30 gunde bir yenilenir). Workflow `arz_deger_hesapla.yml` (her gun 07:05 UTC; dal push'u ve elle calistirma varsayilan olarak YALNIZ RAPOR, yazmak icin yaz=true). Ekran yalniz okur (`de_veri.ipo_listesi` kayit_id ile birlestirir; tablo yoksa sutunlar bos).
- Yontem: yalniz Halka Arz (NI). Donem = halka arzdan ONCEKI son yillik mali tablo (en cok 600 gun once). Graham = sqrt(22,5 x EPS x BVPS), EPS = net kar / hisse (EPS kalemi veritabaninda yok). Carpan = (EBITDA x sektor medyan EV/EBITDA - net borc) / hisse; medyan: ayni Yahoo sektorunde, EBITDA > 0, mali tablo para birimi = islem para birimi, 2 <= EV/EBITDA <= 60 olan hisseler, en az 8 es deger, finans sektoru haric. Mali tablo EUR degilse bos. Veri yoksa bos (uydurma yok); neden `neden` sutununda.
- Gercek veri raporu (rapor modu): 9 NI kaydindan 4'u hesaplandi (SMAG, electrovac, VINCORION, innoscripta); HELIOS (MYR), Gabler (Yahoo'da veri yok), ASTA (halka arz oncesi yillik donem yok), Ottobock (FY2024 verisi yok), PFISTERER (evrende yok) bos.
- Sinirlar: es deger carpani bugunun piyasa verisinden (halka arz gunundeki degil); resmi degerleme belgesi degil. Sayfada Arz Fiyati hucresi TV'deki gibi renklenir (yesil/sari/kirmizi), "Nasil okunur" kutusu aciklar. Tablodan Arz Hacmi, Trend-Risk ve Kaynak sutunlari cikarildi (yatay kaydirma olmasin diye): arz hacmi ayrinti tablosunda, Trend-Risk skor panelinde, kaynak baglantisi ayrintida.
- Cron-job.org: `DE arz_deger_hesapla` isi eklenecek (gunluk ~07:50 Europe/Berlin, govde {"ref":"main","inputs":{"yaz":"true"}}); ilk calistirma elle (yaz=true).
- 17 Aralik 2026: Bahri'nin ekran goruntusunde Halka Arz tablosunun baslik satiri bos (beyaz) ve hucreler arasinda dikey cizgiler gorundu: Streamlit Cloud'daki (requirements `streamlit>=1.50`, yerelden daha yeni olabilir) markdown tablo stili sinif tabanli CSS'i eziyordu. Cozum: basliga ve hucrelere satir ici stil (koyu mavi arka plan, beyaz yazi, kenarliksiz) + CSS'te !important. Yerelde dusmanca bir `[data-testid=stMarkdownContainer] table th` kuraliyla dogrulandi (baslik rgb(13,43,78), yazi beyaz kaldi).
- 17 Aralik 2026 (2): satir ici stil + !important sonrasi dikey cizgiler gitti ama baslik satiri Bahri'nin tarayicisinda hala bos kaldi; `td` hucrelerinin satir ici stilleri (arz renkleri) ise calisiyordu. Neden kesin dogrulanamadi (Streamlit Cloud'un yalniz `th` elemanlarina bir stil uygulamasi varsayimi). Cozum: baslik hucreleri `<th>` yerine `<thead><tr><td class="ipo-th">` olarak cizilir (satir ici koyu mavi arka plan, beyaz yazi). Sonuc Bahri'nin ekran goruntusuyle dogrulanacak.

## faz5-haberler (Son Dakika Haberleri, 17 Aralik 2026)
- Karar (Bahri): kapsam "TV'nin tamami"; kaynaklar uc grubun hepsi (Almanca ozel basin, kamu yayincisi ve merkez bankalari, kuresel Ingilizce); haber SECILI SAYFA DILINE cevrilir (TR/DE/EN). Teslim asamali: ASAMA A (bu teslim) = toplama + akis sayfasi + ceviri. B = anahtar kelime kalip isaretleme, C = AI dogrulama (ucretsiz Gemini/Groq anahtari gerekir), D = onay akisi + Optima Skor etkisi (DE icin skor tasarimi gerekir).
- Kaynaklar (gercek erisim testi GitHub Actions'ta, 17 Aralik 2026; hepsi HTTP 200): Handelsblatt, FAZ, Sueddeutsche, Spiegel, Zeit, Investing.com DE (ozetsiz), Tagesschau, Bundesbank, EZB (ozetsiz), BBC Business, Sky News Business, NPR Business, CNBC, MarketWatch. Calismayanlar: finanzen.net (403), Boerse.de (404), BaFin RSS adresi (404), Yahoo Finance genel akis (404), Euronews Business (406). Yunanistan/Israil mensheli ve devlet kontrollu (AA/Al Jazeera) kaynaklar yok.
- Betik `haber_izle.py` (+ `test_haber_izle.py`, `.github/workflows/haber_izle.yml`): her 10 dakikada (GitHub schedule yedek; asil tetik cron-job.org `yaz=true`). Tablolar `news_feed` (url pk, source, lang, published, title, summary, title_tr/de/en, summary_tr/de/en, translate_tries) ve `news_source_status`. 7 gun saklanir. Yalniz kaynagin RSS'teki basligi ve kisa ozeti (en cok 400 karakter) tutulur ve gosterilir, tam metin KAZINMAZ (telif).
- Ceviri: kaynak dili haric iki dile. Zincir: GEMINI_API_KEY secret'i varsa hedef dil basina 20'serli TOPLU Gemini (TV ile ayni anahtar) -> yoksa/eksikse tek tek MyMemory (GitHub'dan calisiyor; anonim gunluk kota kucuk, istege bagli MYMEMORY_EMAIL secret'i kotayi artirir; kota dolunca donen uyari metni ceviri sayilmaz) -> Google (GitHub IP'lerinden 429 veriyor, 17 Aralik testi). Her turda en cok 40 madde (en yeni once), bir madde en cok 3 kez denenir. Ceviri yoksa orijinal dilde gosterilir ve "orijinal dil: ..., ceviri yok" notu dusulur; hicbir sey uydurulmaz. NOT: Gemini anahtari yoksa ceviri kapsami sinirli kalir.
- Sayfa `news` (menu: Halka Arz'dan sonra, Temettu'den once): zaman araligi (24 sa / 48 sa / 7 gun), kaynak filtresi (bos = hepsi), baslikta arama, 3 ozet kutusu (haber, calisan kaynak, en yeni haber), baslik linki yeni sekmede kaynaga, ozet, "kaynak - tarih - kac dk once - cevrildi/orijinal" satiri, yanit vermeyen kaynak uyarisi (son basarili okuma 45 dk'dan eski), kaynak listesi. Zaman Istanbul/Berlin/Londra saatiyle sayfa diline gore.
- Hata duzeltmeleri testlerle yakalandi: pandas bos ozeti NaN (float) verdi -> `haber_goster` metin olmayan her seyi bos sayar; kaynak filtresi varsayilan "hepsi secili" iken aralik genisleyince yeni kaynaklar elenirdi -> varsayilan bos secim = hepsi.
- Test: test_haber_izle 26/26 (saf fonksiyonlar, sahte Gemini/cevirmen, DB ceviri akisi), test_ekran 307/307.
- Gelecek: cron-job.org'a `DE haber_izle` isi (her 10 dk, govde {"ref":"main","inputs":{"yaz":"true"}}); GitHub secret `GEMINI_API_KEY` (istege bagli ama onerilir).

## faz6-canli-ana-portfoy (17 Aralik 2026)
- Bilinen eksik kapatildi: anlik fiyat katmani (Yahoo / Bitvavo / doviz) artik Ana Sayfa ve Portfoyum'de de var (Hisseler, ETF, Madenler, Kripto, Doviz, Temettu, Halka Arz'da zaten vardi). Ayni `canli_ekle` + otomatik yenileme (`canli_notu`).
- Ana Sayfa: "Yukselen / Dusen" tablolari anlik fiyat ve anlik gunluk degisime gore (hisse evreni, Yahoo). Anlik veri gelmeyen hisse kapanisla kalir; `son = en yeni fiyat gunu` kurali geregi anlik gunu olmayan satirlar listeden elenir, bu yuzden arka plandaki yukleme bitene kadar liste hissenin yalniz yuklenmis kismindan olusur (sayfadaki "N / toplam" notu bunu gosterir). En yuksek skorlar tablosu gunluk kapanista kalir (skorlar kapanisla hesaplanir; Bahri'nin onceki karari).
- Portfoyum: `canli_portfoy` yalniz portfoydeki varliklar icin tur gruplarini ayri uygular: hisse/ETF/ETC/ETN (Yahoo), kripto (Bitvavo, price_eur = price_raw), doviz (Yahoo ters parite). Deger, kar/zarar ve toplamlar anlik fiyatla; bir grubun kaynagi yanit vermezse yalniz o varliklar gunluk kapanisla kalir. `de_portfoy.VARLIK_SQL`'e isin, price_date ve price_raw eklendi (degerle() yalniz kendi sutunlarini kullanir).
- Test: test_ekran 315/315 (hisse degeri, kripto yamasi, doviz ters parite, kaynak hatasinda kismi geri dusme, Ana Sayfa fiyat/siralama/not). Test yazarken bulunan tuzak: `canli_ekle` hatayi sessizce yutar (try/except); yamali sahte kaynaktaki bir hata "anlik veri yok" gibi gorunur.

## fix-hacim-renk (17 Aralik 2026)
- Bahri'nin karsilastirmasi (Portfoyum, BTC): TV'de hacim cubuklari yukselen gun mavi (#3b7dd8), dusen gun lacivert (#1b2a4a), opaklik 0,75, legend'de yok; DE'de tek renkti. Duzeltme: `de_tema.hacim_renkleri` ve ayni renkler; mum grafiginde kapanis >= acilis mavi, cizgi grafikte (hacimli fiyat grafigi) onceki kapanisa gore. Test 317/317.
- Ayni gun Bahri "hepsini esitle" dedi; TV'ye gore uyarlandi: (1) MA20 lacivert noktali, MA50 turuncu kesikli; (2) RSI paneli varsayilan kapali; (3) donem secenekleri 1A/3A/6A/1Y/5Y (varsayilan 3 ay); Yahoo OHLC "2y" -> "5y", Bitvavo 730 -> 1000 gun (Bitvavo'nun ust siniri; 5Y secilince eldeki tum veri gorunur); (4) `skor_paneli` TV duzeninde: 5 ozet kutusu (Son Fiyat - tablodaki anlik fiyatla ayni, Skor, RSI, 1A getiri, yillik volatilite), renkli sinyal seridi (trend, skor, MACD, hacim durumu ve puani, maks. dusus ve puani), kapali "Teknik Gostergeleri Goster" kutusu (MA20/MA50 yesil-kirmizi, 52H, maks. dusus, MACD + DE'de ek 3A getiri, 52H konum, hacim trendi). DE'ye ozgu skor pastasi ve adimlari SILINMEDI, ayri kapali kutuda ("Skor nasil olustu"). Donem secimi TV'de metriklerin ustundeydi; DE'de grafik bolumunde kaldi (DE'de yalniz grafik penceresini belirler, metrikler donemden bagimsiz).
- Test: test_ekran 327/327 (secim durumu `at.session_state["tbl_stocks"] = {"selection": {"rows": [0], "columns": []}}` ile enjekte edilerek detay paneli artik testlenebiliyor).

## faz7-portfoy-muhasebe (17 Aralik 2026) - Portfoyum 2. asama, 1. adim
- Bahri'nin karsilastirmasi (TV vs DE Portfoyum): DE'de secili satirda Sil/Sat/Duzelt dugmeleri ve muhasebe bolumleri yoktu. Kapsam adimlara bolundu; bu adim: dugmeler + satis + Gerceklesmis K/Z (Muhasebe). Sonraki adimlar (sirayla): Sermaye ve Nakit Durumu, TOPLAM PORTFOY DEGERI satiri, Getiri Kiyaslamasi / Enflasyona Karsi Performans / Pozisyon Bazli Karsilastirma (DE kiyas serileri icin Bahri'nin karari gerekir).
- Secili satirda TV'deki gibi uc dugme: `Sil: <kod>` (onay penceresi), `Sat: <kod>` (ana dugme), `Duzelt: <kod>`. Duzelt ve Sat formlari dugmeyle acilir (oturum anahtari `pf_islem` = (islem, satir_id); baska satir secilince kapanir), Vazgec ile kapanir.
- Satis: tarih, miktar (varsayilan eldeki tamami; kismi satis serbest), fiyat (varsayilan anlik EUR fiyat), komisyon ve vergi = dekonttaki GERCEK EUR tutari (varsayilan 0; DE icin vergi/komisyon orani VARSAYILMADI), not. Onizleme: Brut K/Z | Komisyon | Vergi | Net K/Z. Brut = (satis - birim maliyet) x adet; Net = Brut - komisyon - vergi.
- Veri: yeni tablo `app_sales` (de_auth.SEMA_SQL, kullanici silinince cascade; enstruman kimligi + kod/ad/tur kopyasi saklanir, boylece enstruman listeden cikarsa da kayit okunur). `de_portfoy.sat` tek islemde (select for update) satis kaydi ekler ve pozisyonu azaltir ya da tamami satildiysa siler; gecersiz girdide hicbir sey degismez. `satis_sil(geri_ac)`: yalniz kaydi siler ya da satilan miktari satistaki alis maliyeti/tarihiyle YENI lot olarak geri acar. Saf fonksiyonlar: `satis_dogrula`, `satis_hesapla`, `tarih_ozeti`, `donem_ozeti`.
- Gerceklesmis K/Z (Muhasebe) bolumu: tarih araligi (varsayilan yil basi - bugun) icin 5 metrik, Aylik ve Yillik Ozet, Tum Islem Gecmisi (satir secip silme). Pozisyon listesi bos olsa ve satir secilmese de gorunur (`pf_muhasebe`).
- Test: test_de_portfoy 66/66, test_ekran 345/345 (dugmeler, kismi satis, gecersiz miktar, onizleme, metrikler, ozet tablolari, silip geri acma, 3 dil), test_de_auth 39/39. Tarayicida gorsel kontrol yapildi.

## faz8-sermaye-nakit (17 Aralik 2026) - Portfoyum 2. asama, 2. adim
- "Sermaye ve Nakit Durumu" (TV'deki bolumun DE karsiligi), Gerceklesmis K/Z bolumunun ustunde; pozisyon listesi bos olsa ve satir secilmese de gorunur (`pf_alt_bolumler` = `pf_sermaye` + `pf_muhasebe`).
- Veri: yeni tablo `app_capital` (para yatirma DEPOSIT / cekme WITHDRAWAL, tutar > 0, tarih, not; kullanici silinince cascade). Fonksiyonlar `sermaye_dogrula/ekle/listele/sil`, saf `nakit_hesapla`.
- Nakit TURETILIR (kayitli bakiye yok): yatirilan - cekilen - TUM alimlarin maliyeti (acik pozisyonlar + satilanlarin alis maliyeti) + satislardan net gelen (adet x satis fiyati - komisyon - vergi). TV gibi bilincli olarak negatife dusebilir; negatifse uyari ve "eksik tutari para yatirma olarak kaydet" tek tik dugmesi (tarih secilebilir). Valor (T+2) DE'de modellenmedi.
- Metrikler: Net yatirilan sermaye, Kullanilabilir nakit, Guncel varlik degeri (canli fiyatli, fiyati bulunamayan pozisyon hariç), Toplam servet = nakit + varlik, Toplam K/Z = servet - net sermaye (= acik K/Z + gerceklesen net K/Z; test edildi) ve yuzdesi net sermayeye gore.
- Hareket gecmisi: acilir bolum, satir secip Sil (onayli).
- Test: test_de_portfoy 79/79, test_ekran 360/360 (ekleme/dogrulama, cekme, silme, negatif nakit ve tek tik duzeltme, 3 dil), test_de_auth 39/39.

## toplam-portfoy-degeri (17 Aralik 2026)
- Portfoyum tablosunun altindaki 4 ozet kutusu kaldirildi; yerine TV'deki gibi sutunlara hizali "TOPLAM PORTFOY DEGERI" satiri geldi (toplam maliyet, deger, K/Z, K/Z %; K/Z % agirlikli = toplam K/Z / toplam maliyet, satir ortalamasi degil). Hiza icin tablo sutunlarina sabit piksel genislik verildi (`pf_gen`) ve altindaki satir ayni CSS izgarasini kullanir (TV'deki yontem: 33 px onay kutusu + sutun genisligi + esit ek pay). Genis ekranda sutunlarin altina oturur; dar ekranda tablo yatay kayarken satir sabit kalir (bilinen sinir).
- Testler satir degerlerini `data-k` etiketlerinden okur (`_ft`).

## faz9-kiyas (17 Aralik 2026) - Getiri Kiyaslamasi, 1. adim: referans oranlari arsivi
- Karar (Bahri): "Onerileri uygulayalim" -> cekirdek set: DAX, MSCI World (EUR), altin (EUR), EUR/USD, enflasyon (HICP), EUR-STR (repo karsiligi), vadeli mevduat; 2 yillik Bund ve Euro Stoxx 50 istege bagli (arsivde 2y Bund var). Ucretsiz resmi kaynaklar, anahtar yok.
- Erisim yoklamasi (GitHub Actions, 17 Aralik 2026): ECB data-api (EUR-STR, MIR mevduat, ICP) 200 ama YAVAS (25 sn asabiliyor -> betik 90 sn zaman asimi, 3 deneme); Bundesbank BBSIS (2y Bund) 200; Eurostat 200; Yahoo (^GDAXI, EUNL.DE, IWDA.AS, ^STOXX50E, EURUSD=X) 200. Bundesbank BBIM1 mevduat anahtari 404 -> mevduat icin ECB MIR kullanilir.
- Seriler (`bench_rates(series, d, value)`; `kiyas_izle.py`, `.github/workflows/kiyas_izle.yml` gunde bir kez 06:17 UTC + elle yaz=true; dal push'u yalniz rapor): ESTR (gunluk, 2026-12-16'ya kadar), MEVDUAT_DE (aylik, hanehalki vadeli mevduat <=1 yil yeni is, ECB MIR M.DE.B.L22.F.R.A.2250.EUR.N; son gozlem 2026-10), BUND2Y (gunluk), HICP_DE (ECB ICP M.DE.N.000000.4.INX aylik endeks 2015=100).
- VERI BOSLUGU: HICP yalniz 2025-12'ye kadar yayinli gorunuyor (Eurostat ve ECB ayni); hesap Ekim 2026'da basliyor. Bahri'nin karari: enflasyon icin SON BILINEN YILLIK ORAN sabit varsayilir ve grafikte 'varsayim' notuyla gosterilir. Faiz serilerinde (mevduat, EUR-STR) son kayittan sonrasi icin SABITLEME YOK: yalniz gercek veri, cizgi veri bitince biter.
- Sonraki adimlar: (2) uygulama tarafi: fiyat kiyaslari (DAX, EUNL.DE, altin, EUR/USD) icin Yahoo/DB okuma + hesap duzeyinde zaman agirlikli getiri (TV `hesap_getirisi.py` DE uyarlamasi: app_portfolio + app_sales + app_capital) ve Getiri Kiyaslamasi grafigi/tablosu; (3) Enflasyona Karsi Performans; (4) Pozisyon Bazli Getiri Karsilastirmasi.
- Test: test_kiyas_izle 9/9 (yerel DB ile; CI'da 7/7).

## faz10-kiyas-grafik (18 Aralik 2026) - Getiri Kiyaslamasi, 2. adim: portfoy ve olcutler grafigi
- Yeni modul `de_hesap_getirisi.py`: TV'deki zaman agirlikli getiri hesabinin DE uyarlamasi (acik pozisyon + satis kayitlari + sermaye hareketleri; para yatirma/cekme ve yeni alim getiriyi sicratmaz; alim gununde yetmeyen nakit "ortuk para yatirma" sayilir ve ekranda bildirilir).
- Yeni modul `de_kiyas.py`: olcut serileri (DAX = Yahoo ^GDAXI, MSCI World = IE00B4L5Y983, altin = DE000A0S9GB0 [Xetra-Gold], EUR/USD = ECB kuru, vadeli mevduat / EUR-STR / 2y Bund = `bench_rates` arsivinden basit faiz birikimi, enflasyon = HICP). Karsilastirma baslangici: ilk alis, ama arsiv 2025-01-01'den basladigi icin ondan onceye gidilmez (not gosterilir).
- Kararlar (Bahri): enflasyonda son bilinen yillik oran sabit VARSAYILIR ve grafigin altinda belirtilir; faiz serilerinde (mevduat, EUR-STR, Bund) yalniz gercek veri, veri bittigi yerde cizgi biter, ileri tasima yok.
- Arayuz: Portfoyum sayfasinda `pf_kiyas` (sira: Kiyaslama, Sermaye ve Nakit, Muhasebe). Kumulatif getiri cizgi grafigi (farkli renk/desen, uc etiketleri birbirine binmez), baslangictan bugune toplam degisim satiri, aylik degisim tablosu, "Kaynaklar ve varsayimlar" acilir bolumu. Verisi bulunamayan olcutler (ornegin gercek veritabaninda MSCI World / Xetra-Gold yoksa) grafikte yer almaz ve ustte listelenir.
- Acik nokta: MSCI World ve Xetra-Gold ISIN'lerinin gercek enstruman evreninde bulunup bulunmadigi dogrulanmadi (yoksa eksik olcut olarak gorunur).
- Testler: test_de_kiyas.py 33, test_ekran.py 370 (kiyas bolumu icin sentetik bench_rates ile 9 kontrol).
- Siradaki: (3) Enflasyona Karsi Performans, (4) Pozisyon Bazli Getiri Karsilastirmasi.

## fix-kiyas-baslangic (18 Aralik 2026)
- Sorun: Getiri Kiyaslamasi'nda portfoy cizgisi ilk gun 0'dan baslamiyordu (BTC ornegi: girilen alis fiyati 73.433 EUR, alis gunu kapanisi daha dusuk -> ilk gun yaklasik -%5), olcutler ise 0'dan basliyordu.
- Cozum (`de_hesap_getirisi.zaman_agirlikli_getiri`): alis gunu, girilen alis fiyati ile o gunun kapanisi arasindaki fark getiri sayilmaz (alim olcutlerdeki gibi o gunun kapanisindan yapilmis kabul edilir). Tum cizgiler baslangic gununun kapanisindan 0 ile baslar; sonraki alimlar da cizgiyi sicratmaz. Gercek maliyete gore K/Z tabloda kalir; aciklama `kk_intro` metninde.
- Testler: test_de_kiyas.py 35, test_ekran.py 370.
- Not: Portfoyum sayfasinda gorulen "CookieManager bileseni yuklenemedi" uyarisi bu degisiklikten bagimsiz (de_giris.py, faz oncesinden beri); yerelde yeniden uretilemedi, Bahri'ye soruldu.

## kiyas-aylik-degisim (18 Aralik 2026) - Getiri Kiyaslamasi mantigi degisti (Bahri'nin karari)
- Eski mantik (baslangictan birikimli getiri, 0'dan baslama) KALDIRILDI. Yeni mantik: her cizgi, o gunku degerin BIR AY (takvim ayi) ONCESINE GORE yuzde degisimidir (ornek: EUR/USD 29 Eylul -> 29 Ekim). Hicbir cizgi baslangic tarihinden sifirlanmaz; grafik ilk alis gunu baslar ama degerler bir ay oncesine bakarak hesaplanir.
- Hesap (`de_kiyas.kiyas_hazirla`): seriler `genis` aralikta (baslangic - 1 ay) kumulatif hesaplanir, `bir_ay_oncesine_gore` ile gosterim araligina cevrilir (carpimsal: fiyat/portfoy/enflasyon; toplamsal: faiz birikimi). Bir ay oncesi ya da gun verisizse NaN (uydurma/ileri tasima yok).
- Portfoy: zaman agirlikli getiri; ilk alistan beri bir ay gecmediyse degisim ilk alis MALIYETINE gore (tablodaki K/Z ile ayni baz; alis fiyati ile kapanis farki dahil, onceki "fark getiri sayilmaz" duzeltmesi geri alindi). Bilinen davranis: ilk alis gunundeki fark, bir ay dolunca pencereden cikar ve portfoy cizgisinde bir basamak olusur.
- Faiz serileri: bir aylik donemde birikmis basit faiz (oran x gun / 365). Veri bir aylik donemin tamami icin yoksa o gun NaN. Aylik mevduat verisi geride kaldigi icin cizgi veri tarihinde biter; ozet satirinda tarihiyle gosterilir.
- Enflasyon: HICP gozlem sonrasi son bilinen yillik oran sabit varsayilir (not "Kaynaklar ve varsayimlar"da). Aylik tablo: her ayin son degeri.
- Testler: test_de_kiyas.py 40, test_ekran.py 370.

## faz11-enflasyon (19 Aralik 2026) - Enflasyona Karsi Performans (yol haritasi adim 3)
- Gercek evren dogrulandi (GitHub Actions, salt okunur): MSCI World = EUNL (IE00B4L5Y983, id 2505656), altin = 4GLD Xetra-Gold (DE000A0S9GB0, id 2506202); ikisi de listed ve fiyat gecmisi guncel. Acik nokta kapandi. (Gecici dal diag-enstruman ve kiyas_enstruman_yoklama.py/workflow'u main'e alinmadi; GitHub'dan silinebilir.)
- Getiri Kiyaslamasi bolumunun altina "Enflasyona Karsi Performans": ilk alistan bugune portfoyun zaman agirlikli getirisi ile ayni donemin HICP enflasyonu, puan farki cumlesi ("X puan ustunde/altinda"), reel getiri = (1+n)/(1+e)-1, enflasyon verisi eksik/varsayim ise acik not. `de_kiyas.kiyas_hazirla` yeni anahtar 'kumulatif' {portfoy, enflasyon, reel} (ya da None), `reel_getiri()`.
- Bilinen kisit: arsivdeki HICP son gozlemi Aralik 2025; bu yuzden bugunku donemlerin enflasyonu tamamen VARSAYIM (son bilinen yillik oran sabit) ve bu ekranda yazar. Daha guncel bir HICP kaynagi arastirilabilir.
- Testler: test_de_kiyas.py 43, test_ekran.py 375.
- Siradaki: (4) Pozisyon Bazli Getiri Karsilastirmasi.

## db-sorgu (19 Aralik 2026) - Salt okunur teshis sorgu araci
- `db_sorgu.py` + `.github/workflows/db_sorgu.yml` + `test_db_sorgu.py` (+ sorgu/README.md): `sorgu-**` dallarina push'ta `sorgu/*.sql` dosyalarini Neon'a SALT OKUNUR oturumla calistirir, sonucu Actions gunlugune yazar (`gh run view --repo cbguler/trendsurf-optima-de --log`). Kullanim: `sorgu-<ad>` dali ac, `sorgu/<ad>.sql` ekle, push et; dal isi bitince atilir, sorgu dosyalari main'e alinmaz.
- Korumalar: yalniz select/with/explain/show; `app_users`, `app_sessions`, `pw_hash`, `token_hash`, password/secret/api_key gecen deyimler reddedilir; baglanti dizesi (ve kullanici/sifre/host parcalari) cikti ve hata metninden ayiklanir; en fazla 200 satir; 60 sn zaman asimi. Baglanti dizesi yalniz GitHub secret `NEON_DB_URL`.
- Testler: test_db_sorgu.py 17 (yerel DB ile) / 14 (DB'siz).

## hicp-bbk (19 Aralik 2026) - HICP arsivinin Aralik 2025'te bitmesi: neden ve cozum
- Teshis (GitHub Actions): ECB ICP (M.DE.N.000000.4.INX) ve Eurostat prc_hicp_midx/manr Almanya serilerinin SON gozlemi Aralik 2025 (Eurostat veri seti guncelleme tarihi 06.02.2026); yani eksik arsivimiz degil, kaynaklar. Bundesbank BBDP1.M.DE.N.HVPI.C.A00000.I.A (ayni HICP, mevsimsellikten arindirilmamis, 2025=100) Kasim 2026'ya kadar guncel.
- Uyum kontrolu: 2025'in 12 ayinda ECB/Bundesbank orani 1,3186-1,3196 (sabit, yalniz yuvarlama farki); Bundesbank 2025 ortalamasi 99,999. Ayni seri, farkli taban.
- Cozum (`kiyas_izle.hicp_zincirle` / `hicp_uzat`): ECB'nin son gozleminden sonraki aylar, son 12 ortak ayin ECB/Bundesbank oraniyla ECB tabanina cevrilerek HICP_DE'ye eklenir. Oran tutarsizsa (sapma > %0,2) ya da ortak ay < 6 ise UZATILMAZ. Yardimci seri HICP_DE_BBK veritabanina yazilmaz. ECB ileride 2026 aylarini yayinlarsa o aylarin degeri ECB'den gelir (upsert ustune yazar).
- Gercek kaynaklarla rapor modunda dogrulandi: HICP_DE 23 gozlem, 2025-01..2026-11, 11 ay uzatma, oran 1.31918. Bundesbank'in 2026 yillik oranlari ~%2,0-3,3.
- Arsivin veritabanina yazilmasi icin "Kiyas Izle" workflow'u main'de yaz=true ile bir kez calistirilmalidir (zamanlanmis gunluk calisma 06:17 UTC'de de yazar).
- Testler: test_kiyas_izle.py 15 (zincirleme dahil).

## pozisyon-kiyas (19 Aralik 2026) - Pozisyon Bazli Getiri Karsilastirmasi
- Portfoyum'da Getiri Kiyaslamasi'nin altinda yeni bolum. Kullanici kararlari: (1) bicim Getiri Kiyaslamasi ile ayni: gunluk cizgi, her gun o gunku degerin BIR AY ONCESINE gore yuzde degisimi (Turkiye'deki aylik nokta bicimi alinmadi); (2) ayni varligin birden cok alisi TEK cizgi.
- Cizgiler: acik pozisyonlardaki her varlik (instrument_id; etiket = mnemonic, ayni kodlu cakisirsa kimlik eklenir) + HICP enflasyonu. Degisim varligin KENDI EUR kapanis fiyatinin degisimidir, alis tarihine bagli degildir; alis tarihleri hover'da. Portfoy/olcut cizgisi yok (onlar ustteki bolumde).
- Baslangic: acik pozisyonlarin ilk alisi, en erken 01.01.2025 (HG.kiyas_baslangici). Hicbir cizgi baslangictan sifirlanmaz.
- Fiyat gecmisi olmayan varlik grafikte yer almaz, aciklamada adiyla belirtilir (alis fiyatiyla sabit sayilmaz). HICP yoksa enflasyon cizgisi yoktur; enflasyon varsayim notu Getiri Kiyaslamasi ile ayni.
- Kod: `de_kiyas.pozisyon_kiyas_hazirla`; `app.py` `pf_pozisyon_kiyas` / `c_pozisyon_kiyas`; cizgi grafigi `kiyas_cizgi_grafigi` her iki bolumde ortak (pf_kiyas bu yardimciya tasindi, davranis ayni). i18n: pk_* anahtarlari.
- Testler: test_de_kiyas 51 (8 yeni), test_ekran 382 (7 yeni).
## simulasyon-6donem (19 Aralik 2026) - 6 donemlik optimizasyon yontemi simulasyonu
- Soru: Almanya piyasalarinda hangi optimizasyon yontemi daha az riskli ve daha karli? Donemler: 2024/2025/2026 icin ilk 6 ay ve son 6 ay (6 donem); her donem ayri rapor + genel ozet.
- Kurallar: baslangic 1.000 EUR; her gun degerlendirme; alinan varlik, alimdan beri zirvesinden %2 dusunce o gunun kapanisindan satilir; satis bedeli takas gunu sonra nakde doner (hisse/ETF/ETC/tahvil 2 is gunu, kripto ve doviz ayni gun); yeni alim paralel yapilabilir; Orta risk, en fazla 5 varlik; komisyon ve vergi YOK (sonraki adim).
- Muhasebe: tum alim, satim ve para yatirma Portfoyum modulunden (PF.ekle / PF.sat / PF.sermaye_ekle) gecici ayri veritabanina islenir; `tutarlilik` muhasebe nakit + acik pozisyon ile simulasyon toplamini karsilastirir. Gercek calismada 48 kosunun tamaminda fark 0,00 EUR.
- Yontemler (8): uygulamadaki 3 strateji (trend_risk, kuresel, kategori_guvenceli) + saf Optima skoru + klasik 4 yontem (esit agirlik, minimum varyans, risk paritesi, maksimum Sharpe). Klasik yontemlerin parametreleri (20'lik havuz, %40 tavan, beklenen getiri = 3 aylik getiri x 4, 60 gunluk kovaryans) simulasyon icin secilmistir, uygulamada kullanilmaz.
- Veri: gercek Neon verisi, salt okunur; fiyatlar indirme aninda bolunmeye gore duzeltilmis, temettu duzeltmesiz. 70 bolunmeden 4'u duzeltilmemisti, `bolunme_duzelt` ile duzeltildi. Skor yalniz fiyat/hacim bazli, haftada bir hesaplanir (temel veri yok). Referans: MSCI World ETF'ini ilk gun alip tutmak.
- Calistirma: `simulasyon-**` dallarina push'ta `.github/workflows/simulasyon.yml` (test + 48 kosu, ~17 dk); cikti artifact `simulasyon-rapor` (rapor_<donem>.md, ozet.md).
- Sinirlar: ayni gun kapanis fiyatindan islem; sadece guncel listeli evren (hayatta kalma yanliligi); 6 aylik tek ornekler; asiri sonuclar birkac dusuk likit kucuk hisse/kripto isleminden geliyor (DFTK, INIT, BEZ, SOH1 gercek fiyat hareketi olarak dogrulandi); komisyon/vergi/spread yok; Portfoyum modulu takasi modellemez (satis islem gununde kayitlanir, simulasyon nakdi takas gunune kadar bekletir).
- Sonuc ozeti (ortalama 6 donem): ortalama dusus en dusuk maks. Sharpe/risk paritesi/min. varyans (-2,3 ila -3,2%), en yuksek esit agirlik (-13,8%) ve saf Optima (-12,1%). MSCI World al-tut donem getirisi ortalama ~7,6%; hicbir yontem 2024-H1, 2024-H2, 2025-H2'de onu gecemedi.
- sorgu-* dallari (sorgu-kapsam, sorgu-splits, sorgu-sinama) birlestirilmez; yalniz teshis icindi.

## saglam-simulasyon (19 Aralik 2026) - Simulasyonun saglamlastirilmasi
- `simulasyon_saglam.py` + `.github/workflows/simulasyon_saglam.yml` (`saglam-**` dallari) + `de_simulasyon.simule_et(secenek=...)`: 30 kayan 6 aylik pencere (her ayin 1'i, 2024-01..2026-06) x 5 varyant x 8 yontem = 1.200 kosu, hepsi Portfoyum muhasebe modulunde (en buyuk fark 0,01 EUR); ~50 dk.
- Varyantlar: temel | likit (20 gunluk ort. ciro >= 100.000 EUR) | gecikme (karar gun sonunda, islem ertesi islem gunu kapanisinda) | bekleme (stop sonrasi ayni varlik 10 islem gunu alinmaz) | sert (uc kisit birlikte). Esik ve sure benim secimimdir.
- Istatistik: bilesik sira (medyan getiri, pozitif pencere orani, ort. en buyuk dusus, en kotu pencere); pencereler ust uste bindigi icin blok bootstrap (blok 6, 5.000 tekrar); maliyet duyarliligi (devir x oran, gosterge).
- Sonuc: genel sira (5 varyant ort.) Maks. Sharpe 1,8; Risk paritesi 2,4; Min. varyans 2,6; Kuresel 4,6; Kategori Guvenceli 5,0; Trend-Risk 5,4; Esit agirlik 6,8; Saf Optima 7,4. Hicbir yontem MSCI World al-tut'u gecmedi (ort. getiri %7,36, ort. dusus %-8,2; yontemlerin ort. getirisi %-3,8 .. +%2,7). Trend-Risk (uygulamadaki strateji) 5 varyantin 4'unde orta/alt sirada.
- Cikti: artifact `simulasyon-saglam-rapor` (rapor_saglam.md, sonuclar.csv).

## denetim-muhasebe (19 Aralik 2026) - Portfoyum muhasebe modulunun bagimsiz denetimi
- `test_muhasebe_denetim.py`: rastgele islem dizileri (5 tohum x 150 adim, iki kullanici ic ice; alim, kismi/tam satis, komisyon/vergi, lot duzeltme/silme, para yatirma/cekme, satis silme +/- geri acma); her adimda lotlar, satis kayitlari, sermaye defteri, nakit_hesapla, tarih_ozeti/donem_ozeti, degerle ve "servet - net sermaye = gerceklesen net + gerceklesmemis K/Z" kimligi Decimal tabanli bagimsiz modelle karsilastirilir. 750 adimda fark 0. Hatali satislar (fazla adet, alistan once/gelecek tarih, negatif fiyat/komisyon/vergi, olmayan satir) reddedilir ve hicbir seyi degistirmez; kullanici izolasyonu dogrulandi. Testin hatayi yakaladigi kasitli bozuk hesapla dogrulandi.
- `muhasebe_denetim_gercek.py` (+ `.github/workflows/muhasebe_denetim.yml`, `denetim-**` dallari): gercek fiyatlarla simulasyon 3 donem (2024-07, 2025-01, 2026-01) x 8 yontem (+ sert varyant, 2025-01) icin gun gun yeniden oynatilir; her gun sonunda modulun lotlari, nakdi, toplam serveti, gerceklesmis K/Z'si simulasyonla karsilastirilir (`simule_et(gun_sonu=...)` geri cagrisi). 32 kosu, ~4.000 gun-denetimi: hata yok (maks. nakit/servet farki 0,005 EUR = modulun 2 ondalik yuvarlamasi; gerceklesmis K/Z farki en cok 0,03 EUR, satis basina yuvarlama).
- `test_muhasebe_ekran.py`: yogun veri (kesirli adetler, 44 satis) ile Portfoyum ekraninin metrik ve tablolari (3 dilde) modelle karsilastirilir: hepsi tamam.
- Bulgu 1 (hata degil, tasarim siniri): valor/takas modellenmez; satis bedeli islem gununde nakde doner. Gercek veride takas bekleyen tutar gunlerin %0-%25'inde servetin ortalama %0-28'ine kadar cikti (bkz. rapor).
- Bulgu 2 (eksik ozellik): alim komisyonu/vergisi icin alan yok (komisyon ve vergi yalniz satista girilir). Komisyon-vergi adiminda karar gerekir.
- Bulgu 3: gerceklesmis net K/Z satir basina 2 ondalige yuvarlanir, nakit ise yuvarlanmamis tutarlardan hesaplanir; ikisi arasinda satis basina en cok ~0,005 EUR fark olusabilir (davranis dogru, bilgi icin).

## komisyon-vergi (19 Aralik 2026) - Komisyon ve vergi ayari (Adim A1: Portfoyum tarafi)
- Karar (Bahri): kullanici ayari formlari onerisiyle doldurur; hicbir oran varsayilmaz (hepsi 0); kullanici ekstreye gore duzeltebilir. Komisyon varlik turune gore ayri: Hisse (CS), ETF/ETC/ETN/tahvil (FON), Kripto, Doviz; her kural "oran % + islem basina sabit EUR", alim ve satista ayni kural. Vergi: satis karindan oran ayari.
- Sema: `app_portfolio.fee_eur` (alim komisyonu, lot basina) ve `app_sales.buy_fee_eur` (satilan paya dusen alim komisyonu); ikisi de numeric(28,2) not null default 0 check >= 0 (SEMA_SQL'de `add column if not exists`, mevcut kayitlar 0 kalir). Ayar: `app_users.ayar -> komisyon_vergi` (jsonb, `de_portfoy.ayar_*`).
- Alim komisyonu maliyete eklenir: acik maliyet = adet x birim maliyet + komisyon (`acik_maliyet`, `degerle`, `nakit_hesapla`, Kiyas'in `lotlar()`).
- Satista alim komisyonu payi: tam satista lotun kalan tum komisyonu, kismi satista adet/eldeki orani (2 ondalik, ardisik satislarda toplam korunur); pay satis kaydina `buy_fee_eur` olarak yazilir, lottan dusulur; satis geri acilinca (satis_sil) lota geri eklenir.
- Net K/Z = brut - alis komisyonu payi - satis komisyonu - vergi. Ozetlerdeki "komisyon" = alis payi + satis komisyonu.
- Vergi onerisi (BENIM FORMUL SECIMIM, Bahri'nin teyidi gerekir): max(0, brut K/Z - alis komisyonu payi - satis komisyonu) x oran/100; zararda 0. Gercek vergi mevzuatina gore farkli olabilir; kullanici onerilen degeri formda degistirebilir.
- Hala modellenmeyen: valor/takas (T+2), bkz. denetim-muhasebe Bulgu 1.
- Testler: test_de_portfoy 92/92, test_muhasebe_denetim 37/37 (alim komisyonlu model), test_muhasebe_ekran 46/46 (ayar kaydi, form onerileri, alim payi, 3 dil), test_de_i18n 11/11, test_de_kiyas 51/51, test_de_simulasyon 84/84, test_kiyas_izle 17/17, test_ekran 379/382 (3 basarisiz "haberler ozet kutulari" testi main dalinda da ayni sekilde basarisiz: komisyon-vergi ile ilgisiz, once de vardi).
- Siradaki: A2 (simulasyonda komisyon/vergi senaryolari), sonra B (stop esikleri %5, %8, stopsuz ile saglamlik calismasinin tekrari).

## vergi-profili (19 Aralik 2026) - Aracı kurum secenekleri ve Almanya vergi profili (Adim A1b)
- Neden: Bahri Almanya'daki isleyisi bilmiyor; komisyon ve vergi alim/satim sirasinda SECENEKLERLE uygulama tarafindan onerilsin (Temel profil + hazir aracı kurum secenekleri secildi).
- Aracı kurum secenegi (ayar bolumunde, formun disinda): secilince hisse ve ETF/ETC/tahvil sabit komisyonu doldurulur (oran 0), kripto/doviz degismez; kullanici alanlari yine elle degistirebilir. Yalniz KAYNAKTAN dogrulanan ucretler: Trade Republic 1 EUR (Bestpreis) / 2 EUR (serbest borsa), Scalable Capital 0,99 EUR (EIX) / 1,99 EUR (gettex, Xetra). Kaynak: finanz.de "Broker-Gebuehren 2026" (TR icin 02.07.2026 basin bildirisi); dogrudan kurum fiyat sayfasindan DOGRULANMADI (TR fiyat sayfasi yalniz uygulama/JavaScript). Dogrulanmayan kurumlar (ING, comdirect vb.) ve kripto/doviz ucretleri bilerek yok. Ucretler degisebilir.
- Vergi modu: 'elle' (tek oran, varsayilan 0) veya 'de' (Almanya profili: kilise vergisi yok/%8/%9, yillik Sparer-Pauschbetrag yok/1.000/2.000, kripto-doviz icin kisisel oran). Ayar alanlari: mod, kilise, pausch, araci (+ onceki kom, vergi). Hicbir sey varsayilmaz: varsayilan elle, kilise yok, vergisiz tutar yok.
- Hisse ve ETF/ETC/tahvil (Abgeltungsteuer): Kapitalertragsteuer = kar / (4 + kilise orani) (EStG 32d; kilise yoksa %25); + %5,5 Soli + kilise vergisi. Toplam: yok 26,375; %8 27,82; %9 27,995 (kaynaklar 27,99 yazar: parcalar kurus yuvarlanir). Oneri artimli: tax(onceki + bu satis) - tax(onceki), tax(x) = max(0, x - Pauschbetrag) x oran; onceki = ayni takvim yilinda uygulamada kayitli hisse+fon satislarinin vergi oncesi net kari; zararda 0.
- Kripto ve doviz (SS 23 EStG ozel satis): alisla satis arasi 1 yildan uzunsa 0 (sure alis gununu izleyen gunde baslar, bir yil sonraki ayni tarihin sonunda biter); degilse kisisel gelir vergisi orani (ayarda 'vergi'; girilmediyse 0 ve arayuz uyarir). Kaynaklar kripto icin dogrulandi; DOVIZ icin ayni kuralin uygulandigi ayrica dogrulanmadi (dovizi kriptoyla ayni sayiyorum).
- MODELLENMEYENLER (arayuzde de yazar): ETF kismi muafiyeti (Teilfreistellung; hisse fonlari icin oneriler fazla vergi gosterir), hisse zarar havuzu ayrimi, kripto icin 1.000 EUR Freigrenze, temettu, baska bankadaki kar veya kullanilan Pauschbetrag, ETC/ETN'nin gercek vergi rejimi (Bahri'nin gruplamasiyla fon grubunda sayildi, dogrulanmadi), degerli madenler (tanimsiz tur: oneri 0).
- Testler: test_de_portfoy 111/111, test_muhasebe_ekran 61/61 (aracı kurum, profil, Pauschbetrag + onceki satis, kripto sure kurali), test_de_i18n 11/11, test_muhasebe_denetim 37/37, test_de_kiyas 51/51, test_de_simulasyon 84/84, test_ekran 379/382 (3 haber testi onceki gibi).

## varsayilan-yontem (19 Aralik 2026) - En verimli alim yontemi varsayilan, sekiz yontem secenek
- Karar (Bahri): saglamlik calismasinin en verimli yontemi (Maksimum Sharpe, 5 varyantin ortalama sirasi 1,8) butce onerisinin varsayilani; diger yontemler secenek, her birinin aciklamasi arayuzde.
- Sekiz yontem (O.STRATEJILER, ilk sirada varsayilan; sira calismadaki genel sira): maks_sharpe, risk_paritesi, min_varyans, kuresel (Optimal Dagilim), kategori_guvenceli (Kategorik Dagilim), trend_risk, esit_agirlik, optima_skor (Saf Optima). Yan panelde radyo + her secenegin altinda kisa aciklama (`captions`), "Yontemlerin aciklamasi" bolumunde ayrintili metinler ve calisma ozeti; secili yontemin ayrintili notu tablonun ustunde.
- Varsayilan: `O.VARSAYILAN_STRATEJI = "maks_sharpe"` (tek satir). Kullanici varsayilani: Ayarlar'dan KAYDEDILMIS tercih (`ayar.tercih_kayitli`) varsa o, yoksa urun varsayilani (veritabanindaki eski 'trend_risk' varsayilani yok sayilir; sutun varsayilani da maks_sharpe yapildi). `optimize()` motor varsayilani (strateji verilmezse/gecersizse) eski davranisla `trend_risk` kaldi (`MOTOR_VARSAYILANI`).
- Klasik yontemler (maks_sharpe, risk_paritesi, min_varyans, esit_agirlik): canli uygulamada simulasyondaki ile AYNI hesap (agirliklar/_sinirla artik de_optimizasyon'da, de_simulasyon bunlari oradan alir). Aday havuzu: tum kategorilerin Trend-Risk havuzlari, payina dusen tutardan pahali tam adetli varlik atlanir, risk basina getiriye gore ilk max(20, secilen varlik sayisi); kovaryans son 60 islem gunu (de_opt_veri.fiyat_gecmisi_oku: bolunme duzeltmesi + tatil elemesi), beklenen getiri = 3 aylik getiri x 4, risksiz faiz yok; tek varlik <= %40; en yuksek agirlikli max_assets varlik; butce agirliga gore bolunur (tam adet asagi, kripto kesirli, 0 adet cikan satir atilir), kalan bakiye tam adetli varliklara birer lot. Fiyat gecmisi yoksa/yetersizse (<2 uygun varlik ya da <20 gun): esit agirlik + uyari.
- FARKLAR (bilerek, Bahri bilmeli): (1) Bu yontemlerde risk profili ve kategori payi KULLANILMAZ (calismada da ayni; risk kaydirgaci yalniz Trend-Risk, Optimal ve Kategorik'te etkili; arayuzde not var). (2) Simulasyondaki satis kurali (zirveden %2 stop), takas ve komisyon/vergi canli oneri tablosunda YOK; tablo yalniz alim dagilimi onerir. (3) Canli havuz buyuklugu secilen varlik sayisina gore max(20, N) (calismada N=5 sabit). (4) Tatil elemesi canli kodda aday kumesi uzerinden %25 esigiyle yapilir (calismada tum evren). Bunlarin sonuclari calismadaki sirayi birebir garanti etmez.
- Ayrica HALA GECERLI: hicbir yontem MSCI World al-tut'u gecemedi; maliyet %0,10'da Maks. Sharpe getirisi %1,15 -> ~%0,21. A2 (komisyon/vergi senaryolari) ve B (stop esikleri %5, %8, stopsuz) tamamlaninca varsayilan yontem yeniden degerlendirilebilir (tek satir).
- Testler: test_de_optimizasyon 74/74 (klasik yontemler sentetik ve gercek veride), test_ekran 390/393 (3 haber testi onceden beri basarisiz; 8 yontem, varsayilan ve kayitli tercih), test_de_simulasyon 84/84 (agirlik hesabi ortak), test_de_auth 39/39, test_de_i18n 11/11, portfoy/denetim/kiyas takimlari degismedi ve gecti.

## sayfa-yontemi (19 Aralik 2026) - Varlik sayfalari ana sayfada secilen yontemi kullanir
- Karar (Bahri): strateji YALNIZ ana sayfada secilir; Hisseler, ETF/ETC/ETN, Degerli Madenler, Kriptolar, Doviz, Temettu ve Portfoyum tablolarindaki "Trend-Risk" sutunu secili yontemin sutunuyla degisir. Secim `st.session_state["_strateji_sec"]` (ana sayfada her calismada yazilir; Ayarlar'dan kaydedilen tercih de bunu gunceller; ilk acilista `etkin_strateji()`). Ana sayfa butce/risk/varlik sayisi `_ana_ayar` ile saklanir.
- Sutun: Trend-Risk secili ise eskisi gibi (Trend-Risk puani). Klasik yontemler (Maks. Sharpe, Risk Paritesi, Min. Varyans, Esit Agirlik): o yontemin ana sayfadaki onerisinde varliga dusen AGIRLIK (%). Optimal / Kategorik Dagilim / Saf Optima: yontemin aday kurallarini gecen varliklarin Optima skoru (skor >= 60, 1A getiri > 0, dusus trendinde degil, sinyal SAT degil); diger varliklarda bos. Sayfalar bu sutuna gore azalan siralanir (bos olanlar sonda).
- Uygulama: `O.yontem_haritasi` (de_optimizasyon), `c_yontem_harita` (15 dk onbellek), `yontem_uygula` (tr_ekle sonunda; Temettu `tr_haritasi` ve Portfoyum da kullanir); `t()` sarmalayicisi `bud_col_trs`, `divp_h_trs`, `no_al_note` anahtarlarini yonteme gore ycol_/yhelp_/yno_ anahtarlarina cevirir; ortak tablolarin ustunde `ynote_agirlik`/`ynote_skor` aciklama notu.
- BENIM SECIMLERIM (Bahri teyit etmeli): (1) Klasik yontemde agirlik, ana sayfadaki BUTCE ve varlik sayisiyla hesaplanir (kucuk butcede tam adetle alinamayan varliklar onerilmedigi icin bos kalir); butce/risk/varlik sayisi degisince sutun degisir. (2) Klasik yontemin agirliklari yalniz onerilen en cok N varlik icin gosterilir; diger varliklar bos. (3) Ana sayfa hic acilmadiysa varsayilan butce 500 EUR, Orta risk, 5 varlik varsayilir.
- Testler: test_ekran 406/409 (3 haber testi onceden beri basarisiz; yeni: 6 sayfada Risk Paritesi sutunu, strateji radyosu yalniz ana sayfada, secim korunur, 4 yontemde ETF sutunu, yontem_haritasi), diger takimlar degismedi.
- Duzeltme (Bahri'nin ekran goruntuleri sonrasi): Ana sayfa onerisinde ayri "Agirlik %" sutunu kaldirildi; Sinyal'in solundaki sutun secili yontemin sutunu (varsayilan "Maks. Sharpe %"; Trend-Risk'te puan, skor yontemlerinde Optima skoru), varlik sayfalariyla ayni (`yontem_degeri`). Anlik fiyat notundaki "Trend-Risk" ifadesi "yontem sutunu" oldu. Varlik sayfalarinda klasik yontem sutunu YALNIZ ana sayfadaki onerinin en cok N varligi icin dolu (sinyalle ilgisi yok; sinyal skor_motoru: SAT fiyat < 0,98 x MA20; AL fiyat 60 gunluk ortalamanin ustunde ve 3A getiri > 0; digeri TUT). Tam adetle alinamayan varlik oneriden duser, agirliklar yeniden normallestirilmez (toplam <%100 olabilir). requirements.txt'e scipy eklendi (Streamlit Cloud'da klasik yontemler ModuleNotFoundError veriyordu).

## yontem-sirasi (20 Aralik 2026) - Yontem menusu ortalama getiriye gore
- Karar (Bahri): sol menudeki Butce Dagilim Stratejisi yontemleri saglamlik calismasinda net getiriye gore en yuksekten en dusuge siralansin. Olcut: 1.200 kosunun (30 pencere x 5 varyant, yontem basina 150 kosu) ortalama getirisi; calismada komisyon ve vergi yok, yani "net" = satislar (stop) sonrasi, komisyon/vergiden ONCE.
- Sira (ortalama getiri): maks_sharpe %1,16; risk_paritesi %0,22; min_varyans %0,17; kuresel %0,15; esit_agirlik %-0,99; trend_risk %-1,36; kategori_guvenceli %-1,38; optima_skor %-2,56. Eski sira bilesik siraya (medyan, pozitif pencere orani, dusus, en kotu pencere) gore idi: ... kategori_guvenceli, trend_risk, esit_agirlik. Degisen: esit_agirlik 7. -> 5., kategori_guvenceli 5. -> 7. (trend_risk ile farki %0,02, fiilen esit).
- Dikkat: ortadaki farklar cok kucuk (risk_paritesi/min_varyans/kuresel; trend_risk/kategori_guvenceli); pencereler ust uste bindigi icin sira kesin degil. Komisyonda cok islem yapan yontemler (esit_agirlik, saf optima) daha cok kaybeder; A2'de olculecek ve sira yeniden gozden gecirilecek. Tek satir: `O.STRATEJILER` (de_optimizasyon.py); menu, aciklama kutusu ve Ayarlar listesi ayni listeden gelir. `strat_study` metni 3 dilde ortalama getirilerle guncellendi.
- Testler: test_de_optimizasyon 75/75, test_ekran 412/415 (3 haber testi onceden beri), test_de_i18n 11/11, test_de_simulasyon 84/84.

## sim-sayfasi (20 Aralik 2026) - Uygulama ici Simulasyon sayfasi (Adim 1; simdilik yalniz yonetici)
- Istek (Bahri): kullanici kendi sermayesi, risk seviyesi, tarih araligi, varlik adedi ve ayarlarla simulasyonu kendisi calistirsin; kendi stratejisini de tanimlayabilsin. Kararlar (Bahri, soru-cevap): kendi strateji = hazir 8 yontem + ayar VE kural kurucu (kural kurucu Adim 2); ek ayarlar = stop yuzdesi, varlik turu secimi, likidite ve gecikme; sonuc = deger egrisi + MSCI World, olcut tablosu, islem listesi, yontemleri yan yana karsilastirma; once yalniz yonetici.
- Adim 1 (bu dal): `de_simulasyon.simule_et` parametreli (secenek: stop [kesir, None = stopsuz], max_varlik, risk, turler [izinli kategoriler], ciro_esik, gecikme, bekleme) ve `url=None` ile Portfoyum muhasebesine yazmadan calisir (varsayilanlar eskisiyle ayni; muhasebeli ve muhasebesiz egri ve islemler birebir ayni, 8 yontemde test edildi). Klasik yontem havuzu artik max(HAVUZ, max_varlik) (canli uygulamayla ayni). `skorlari_hesapla(ilerleme=)` geri cagrisi.
- `de_sim_veri.py` (YALNIZ OKUR): `yukle` yalniz [bas - 430 gun, bit] araligini ve secilen kategorileri yukler; bugunku 20 gunluk ort. cirosu 2.000 EUR'nun altindaki varliklar (doviz ve MSCI haric) HIC yuklenmez (BENIM SECIMIM: bellek ve sure; gecmiste likit olup bugun cok ince islem goren varlik evrende yok). `skorlar` (haftalik, tek surec), `calistir`, `islem_tablosu`, `referans_olcut`.
- Sayfa (`sayfa_sim`, menude Abonelik Ayarlari'ndan once, yalniz yonetici): tarih araligi (en fazla `SIM_MAX_GUN` = 366 gun; BENIM SECIMIM, sure olculunce gevsetilir), sermaye, risk, max varlik, stop (%2/%5/%8/%10/stopsuz/ozel), varlik turleri, yontemler (cok secim), likidite suzgeci (100.000 EUR), gecikmeli islem, yeniden alim bekleme. Sonuc oturumda tutulur: grafik, olcut tablosu (MSCI satiri dahil), islem listesi (yontem secimi, CSV), varsayimlar notu. Veri + skor `st.cache_resource` (2 kayit, 30 dk): ayni donem ve turlerle yeniden calistirmada skorlar tekrar hesaplanmaz.
- OLCULMEDI: gercek Neon verisiyle sure ve bellek. Tahmin: skor hesabi ~2,1 ms/cagri; gercek evrende likit sutun sayisi bilinmiyor (1.500-2.500 varsayilirsa 6 ay icin ~1,5-2,5 dk, 12 ay ~3-5 dk; Streamlit Cloud CPU'su daha yavas olabilir) + yontem basina birkac saniye. Yonetici gercek veride deneyip sure/bellek bildirecek; sonra herkese acilir.
- Komisyon ve vergi bu adimda YOK (Bahri'nin ek ayar listesinde secilmedi); A2 (komisyon/vergi senaryolari) ayri adim olarak duruyor.
- Testler: test_de_simulasyon 104/104 (parametreler, url=None esitligi), test_ekran 427/430 (3 haber testi onceden beri; simulasyon sayfasi: menu, dogrulamalar, calistirma, olcut ve islem tablosu, yonetici olmayana gorunmez), diger takimlar degismedi.
- Siradaki: Adim 2 (kural kurucu: aday havuzu suzgeci, siralama olcutu, agirlik yontemi; yan yana karsilastirmaya eklenir).

## sim-duzenleme (20 Aralik 2026) - Simulasyon sayfasi duzenlemeleri (Bahri'nin geri bildirimi)
- Baslik "Butce Dagilim Stratejileri Simulasyonu"; giris metni Bahri'nin yazdigi metin (yalniz dilbilgisi duzeltmeleri: "Stratejisini ... yeniden degerlendirir", "maksimum", "sunulur"); "Ozel" yerine "Kullanici Tanimli" (secilince stop yuzdesi kutusu gorunur; sayfa artik st.form kullanmaz).
- Varlik turleri ve yontemler cok secimli liste yerine onay kutulari (4 sutun). Gelismis ayarlar (az islem gorenleri ele, ertesi gun islem, stop sonrasi bekleme) kapali bir bolume tasindi; her biri sade dille aciklandi (kutu ipucu + aciklama satiri). Bunlar saglamlik calismasinin varyantlariydi (likit, gecikme, bekleme); kullanici icin gerekli degil, Bahri kaldirilmasini isterse yalniz arayuzden silinir (motor destegi kalir).
- Olcut tablosu getiriye gore siralanir, "Sira" ve "MSCI farki (puan)" sutunlari eklendi (verimlilik raporu: giris metnindeki rapor sozunu karsilar); aciklama notu.
- HATA DUZELTMESI: `st.cache_resource` icindeki ilerleme geri cagrisi Streamlit ogesi yazdigi icin ayni donemle ikinci calistirmada CacheReplayClosureError veriyordu. Onbellek `de_sim_veri.veri_ve_skor` (surec ici, 2 kayit, 30 dk) olarak yeniden yazildi.
- Testler: test_ekran 435/438 (3 haber testi onceden beri), test_de_simulasyon 104/104, test_de_i18n 11/11.

## sim-kural (20 Aralik 2026) - Simulasyon geri bildirimi 2: alim kurali, alt not, grafik ipucu, gercek veri olcumu
- Bahri'nin 5 sorusu (gercek veriyle 2024-01-01..2024-12-31, 1.000 EUR, Yuksek risk, 10 varlik, stop %5, bekleme 1; Streamlit sayfasinin 8,7 dk surdugu kosu). Tani: `tani-sim-**` dali (`simulasyon_tani.py` + `simulasyon_tani.yml`, salt okunur, main'e ALINMAZ; GitHub'dan silinebilir).
- OLCUM (GitHub kosucusu): yukleme 20-24 sn (3.059 enstruman, 1.454.554 fiyat satiri), Optima skoru hesabi 384-390 sn (toplam surenin ~%92'si), her yontem 0,1-3 sn; Python sureci bellek tepesi 577 MB (Streamlit ve uygulama onbellekleri HARIC). Streamlit belgesi (Subat 2024 itibariyla yaklasik): bellek 690 MB asgari - 2,7 GB azami. Uygulamanin ilk denemedeki yeniden baslamasinin nedeni log'dan anlasilamadi (log yalniz 12:45:05 UTC'deki taze kurulumu ve baslangici gosteriyor, hata/bellek satiri yok).
- BULGU (hata degil, tasarim sonucu): Maks. Sharpe, Risk Paritesi, Min. Varyans ve Esit Agirlik portfoyleri neredeyse tamamen kisa vadeli (0-3 yil) Avro tahvil fonlarina yerlesti (aday havuzu "risk basina getiri"ye gore siralandigi icin en dusuk oynakliktaki fonlar basa geciyor). Bu fonlar %5 stopa hemen hic takilmadigi icin yil boyu islem yapilmadi: son islem tarihleri Risk Paritesi 02.01, Esit Agirlik 15.01, Min. Varyans 22.01, Maks. Sharpe 15.08.2024 (donem 02.01-30.12.2024, 254 islem gunu; grafik tum donemi gosterir). Getiriler (%3 civari) fonlarin getirisidir. MSCI World al-tut %25,65; hicbir yontem gecemedi (onceki saglamlik calismasindaki sonuc ile uyumlu).
- ALIM KURALI (Bahri'nin tarifi): alinan varlik zirveden belirlenen yuzde dusunce satilir; satis bedeliyle (takas dolunca) "Onerilen Dagilim" listesinin en ustundeki varlik alinir; dongu surer. ESKI motor yeni varligi yontemin hedef agirligi x toplam servet kadar aliyor, kalan nakdi bosta birakiyordu (tek bos yerde 76-258 EUR bosta kalan alimlar olculdu). YENI: `al_toplu`: kullanilabilir nakit bos yerlere listenin ustunden baslayarak harcanir; tek bos yerde tum nakit ilk varliga gider, birden cok bos yerde yontemin agirliklariyla orantili bolunur (ilk gun sermaye yontemin agirliklariyla bolunur); fiyati payina yetmeyen tam adetli varlik atlanir, siradaki denenir. Test: test_de_simulasyon 105/105 (yeni test eski motorda basarisiz, yenide gecer).
- SONUC DEGISTI (2024, ayni ayarlar; eski -> yeni getiri %): Maks. Sharpe 3,83 -> 3,77; Risk Paritesi 3,10 -> 3,10; Min. Varyans 3,38 -> 3,19; Optimal Dagilim -1,38 -> -4,37; Esit Agirlik 3,12 -> 3,12; Trend-Risk 4,39 -> 9,43; Kategorik Dagilim 2,77 -> -0,67; Saf Optima 3,22 -> 0,55. Tek yillik tek yol sonuclari kural ayrintisina cok duyarli. UYARI: "yontem-sirasi" menusu ve varsayilan yontem ESKI kuralla yapilan 1.200 kosuluk calismaya dayaniyor; yeni kuralla calisma yeniden yapilmadan sira garanti degildir.
- Acik nokta: tam adet yuvarlamasindan artan nakit, bos yer yoksa bosta kalir (Risk Paritesi ve Esit Agirlik portfoyunun ~%11-12'si yil boyu nakit). Bahri'nin karari bekleniyor.
- Not (alt yazi): "karar ve islem ayni gunun kapanisiyla yapilir" cumlesi Bahri'nin istegiyle kaldirildi, yerine kendi tarifi 3 dilde kondu. Motor stopu GUNLUK KAPANIS fiyatiyla denetler ve o kapanistan satar (veritabaninda gun ici en yuksek/dusuk yok: `prices` tablosunda yalniz close ve volume var); bu not metninde artik yazmiyor, Bahri'ye soruldu.
- Grafik: ipucu "x unified" yerine "closest": yalniz imlecin yakinindaki serinin degeri gorunur.
- KARARLAR (Bahri, 20.12.2026, ikinci tur): (1) Stop satisi esik fiyatindan olmali (varlik verilen esigin altina dustugu andaki fiyat), kapanistan degil. UYGULANDI: kapanisi esigin (zirve x (1 - stop)) altinda olan ilk gun esik fiyatindan satilir. SINIR: veritabaninda gun ici veri yok (prices: yalniz close, volume); gun icinde esigi gecip kapanisi ustte kalan dususler gorulmez, bosluk acilislari esik fiyatindan satilmis sayilir (IYIMSER), zirve en yuksek kapanistir. Duzgun cozum gun ici en yuksek/dusuk (OHLC) verisini yuklemek (ayri is, karar bekliyor). Gecikmeli secenekte satis ertesi gunun kapanisindan. (2) Tam adet yuvarlamasindan artan nakit sonraki alimda satis gelirine eklenir: bu zaten `al_toplu` davranisi (tum kullanilabilir nakit harcanir). (3) MSCI World bir yontem degil KIYAS cizgisidir; sayfaya aciklama eklendi (`sim_ref_note`). Bahri "en cok getiren varlik" yazilmasini istedi; DOGRULANMADI: gercek veride 2024'te olculen 3.000 enstrumandan 480'i (146 hisse, 47 kripto) MSCI World'den (%26,0) fazla getirdi, 52'si %100 ustu (sorgu-msci-sira); bu yuzden metinde "en cok getiren varlik olmak zorunda degil, ortak olcut" denildi.
- SONUC (2024, ayni ayarlar, esik fiyatli yeni motor; %): Trend-Risk 11,52; Saf Optima 8,78; Optimal Dagilim 6,68; Kategorik Dagilim 4,13; Maks. Sharpe 3,88; Esit Agirlik 3,20; Min. Varyans 3,17; Risk Paritesi 3,10; MSCI al-tut 25,65. Gozlem (incelenmedi): Optimal Dagilim yil sonunda 356 EUR (%33) nakitte; Risk Paritesi 122 EUR (%12) ve Esit Agirlik 114 EUR (%11) yil boyu nakitte (bos yer yok / aday yok).
- Testler: test_de_simulasyon 106/106 (yeni: esik fiyati testi, tek bos yer nakit testi), test_ekran 435/438 (3 haber testi onceden beri), test_de_i18n 11/11, test_muhasebe_denetim 37/37.

## gunici-fiyat (20.12.2026): gun ici en yuksek/en dusuk (acilis dahil) fiyat yukleme ve stop'ta kullanimi
Istek (Bahri): her enstruman icin gunluk en yuksek/en dusuk fiyat da yuklensin; simulasyondaki stop bunlari kullansin.
- Tasarim: `prices` tablosuna sutun EKLENMEDI (UPDATE sisi/indeks sismesi, 1 GB siniri). Ayri tablo `prices_intraday(instrument_id, yil, gun smallint[], o/h/l smallint[])`: enstruman-yil basina bir satir, degerler O/H/L'nin o gunun kapanisina gore baz puan farki (2 bayt). Kod: `de_gunici.py`.
- Kaynaklar: Xetra enstrumanlari Yahoo chart yanitinda zaten OHLC var (`fiyat_yukle.yahoo_ayristir` artik `gunici` da dondurur); kripto Bitvavo mumlari (`kripto_yukle.gunici_gunler`). DOVIZ icin gun ici veri YOK (ECB gunluk kuru) -> kapanis mantigi.
- Yazma: gunluk yukleyiciler fiyatlar commit edildikten SONRA ayri islemde yazar; hata fiyat yuklemeyi engellemez.
- Geriye donuk doldurma: `gunici_yukle.py` + is akisi "Gun Ici Fiyat Geri Doldurma" (elle calistirilir; `kaynak`, `limit`, `yil` girdileri; ilk denemede limit=50 onerilir). Yalniz `prices_intraday` ve kucuk `prices_intraday_durum` tablosuna yazar; kaldigi yerden devam eder; DB 900 MB'yi asarsa durur. Sonunda KAPSAM satiri (satir, enstruman, yil, gun, MB, bayt/gun) yazdirilir.
- Boyut: sentetik olcum ~12 bayt/gun; 6,77 milyon gun icin TAHMIN ~83 MB (GERCEK DEGER OLCULMEDI; geri doldurma KAPSAM ciktisindan okunacak). Mevcut DB 770 MB / 1024 MB; yillik buyume tahmini ~55 MB.
- Temizlik: `aylik_temizlik.py` kesim yilindan eski `prices_intraday` satirlarini siler.
- Motor (`de_simulasyon.stop_degerlendir`, `gunici_ekle`): varlik varsa o gun icin A/H/L matrisleri (kapanis x (1 + bp/1e4)); yoksa NaN -> eski kapanis mantigi (kapanis esigin altindaysa esik fiyatindan satis, zirve en yuksek kapanis). Gun ici veri varsa: acilis esigin altindaysa acilis fiyatindan; aksi halde gunun yolu bilinmedigi icin standart varsayim (yukselen gun: once dusuk sonra yuksek; dusen gun: once yuksek sonra dusuk); zirve en yuksek gun ici yuksek. Gecikmeli mod kapanis mantiginda kalir.
- Yukleyici: `de_sim_veri.yukle` yalniz okur; tablo yoksa bos liste (`bilgi['gunici_hucre']` = doldurulan hucre sayisi).
- Testler: test_de_gunici 21/21, test_de_simulasyon 117/117.
- Acik: yontem menusu sirasi ve varsayilan yontem eski kural ve kapanis verisiyle yapilan 1.200 kosuluk calismaya dayaniyor; yeniden calistirilmasi gerekir.
- (20.12.2026, Bahri) Simulasyon sayfasinda stop secenek listesi kaldirildi: "Stop (alistan sonraki zirveden dusus, %)" dogrudan yazilan sayi (0,1-50; varsayilan 2,00) + ayri "Stopsuz" onay kutusu. Gerekce: Euro varliklari TL'ye gore daha dusuk oynadigi icin %1 gibi dar stoplar bilincli olarak denenebilmeli. Bilinen gozlem: 2025, %1 stop, 10.000 EUR, risk Yuksek, 10 varlik: Esit Agirlik %89,47 (720 alim, devir %17.114, getiri/risk 4,35); sonuc supheli bulundu (surtunmesiz esik fiyatindan satis varsayimi dar stopta iyimser olabilir), varsayilan yontem bu tek kosuya gore DEGISTIRILMEDI; %5 stopla karsilastirma ve islem tablosu incelemesi bekliyor.
- (20.12.2026) NEON AG TRAFIGI UYARISI: proje trendsurf-optima-de aylik 5 GB ucretsiz "public network transfer" sinirinin %86'sina (4,3 GB) ulasti (Neon e-postasi 21:55). Ucretsiz planda sinira ulasinca bilgi islem (compute) bir sonraki fatura ayina kadar ASKIYA ALINIR (Neon belgesi): uygulama ve gunluk yukleyiciler durur. Kaynak: her simulasyon kosusu ~2 milyon fiyat satirini ceker; ayri bir olcum yok, hangi isin ne kadar kullandigi Neon konsolundan okunmali.
  Onlem: `de_sim_veri.fiyat_parcalari` fiyatlari enstruman basina dizi (array_agg; tarih gun farki, kapanis real) olarak ceker; satir tabanli sorguyla BIREBIR ayni degerler (test_sim_veri.py), yerel olcumde ~3,2 kat az bayt (tahmin: COPY metin boyutu + protokol basligi; gercek ag baytlari olculmedi).
- Simulasyon sayfasi: Risk Toleransi, Max Varlik, Stopsuz, Stop % dort oge yan yana (dar kaydiricilar, alt hizali).
- Gozlem: "Az islem gorenleri ele" (100.000 EUR) isaretliyken Esit Agirlik %109,92 (+93 puan), yani ustunluk yalniz mikro varliklardan gelmiyor; gun ici veri anahtari (ac/kapat) ve en karli satislarin incelenmesi bekliyor.

## karar-calismasi (21.12.2026): en verimli Butce Dagilim Stratejisini belirleme
- Bahri'nin amaci: simulasyonu yalnizca BIR KEZ, en verimli stratejiyi belirleyip varsayilan yapmak ve menuyu verimden dusuge siralamak icin kullanmak. Sonrasinda simulasyona gerek yok.
- Kararlar (Bahri): kovasiz, tek seferlik GitHub Actions calismasi (Supabase gerekmedi); siralama olcutu = yalnizca KAZANC (ortalama getiri); iki satis senaryosu birlikte: (1) ertesi gun islem (kapanisa gore karar, ertesi kapanista satis/alim) ve (2) gun ici esik fiyati + %1 kayma (ilk karar %2 idi, Bahri 21.12'de %1'e cevirdi; stop %1 iken %2 kayma fiilen %3 olurdu).
- Motor: `kayma` secenegi (stop satislari hesaplanan fiyatin bu oran kadar altinda; gecikmeli modda uygulanmaz) + Gelismis ayarlarda "Kayma (%)" alani. Test: test_de_simulasyon 120/120.
- Betik: `simulasyon_karar.py` (+ `.github/workflows/karar_calismasi.yml`): 15 kayan 6 aylik pencere x stop %1/2/3/5 x 2 senaryo x 8 yontem (+ likit evren duyarlilik, siralamaya girmez); ortak ayar: 10.000 EUR, risk Yuksek, 10 varlik, tum turler, bekleme 1 gun. Ana siralama = YALNIZ stop %1 ve %2 hucrelerinin ortalama getirisi (Bahri, 21.12: %1'e agirlik; %3 ve %5 bilgi olarak raporlanir). Cikti: karar_rapor.txt, karar_sonuc.json, karar_ham.csv.
- ONEMLI: Neon ucretsiz plan ag trafigi 21.12'de 4,77 / 5 GB; donem 7 Aralik'ta basladi, yenilenme tahminen 7 Ocak 2027 (teyitsiz). Calisma ~0,4 GB cekebilir (olculmedi); yenilenmeden CALISTIRMA. Calistirmak icin `hazir-karar` dalindan `karar-1` gibi bir dal acip simulasyon_karar.py'ye dokunan bir commit push edilir (dal adi `karar-**` ile eslesince tetiklenir).
- Sonuca gore yapilacak: O.STRATEJILER sirasini (menu) en verimliden dusuge guncelle, varsayilan yontemi ilk siradaki yap, PROJE_NOTLARI'na sonucu yaz.
- Simulasyon sayfasi yalniz yoneticiye acik kalacak (Bahri, 21.12: baska kullanicilara acma dusuncesi birakildi).
- Oneri (henuz yapilmadi, Bahri'ye soruldu): calismada okunan veriyi dosya olarak Actions ciktisina kaydet; sonraki denemeler Neon'a dokunmaz. Repo gizliligi once kontrol edilmeli.

## 21.12.2026: Neon depolama incelemesi ve saklama karari
- Olcum (salt okunur sorgu, gercek veri): veritabani 833 MB (konsol 898 MB); prices 666 MB (tablo 463 + anahtar indeksi 202; 6.759.222 satir, ~98 bayt/satir); prices_intraday 62 MB; diger tablolar ~105 MB. Yillik fiyat satiri: 2023 705 bin, 2024 842 bin, 2025 986 bin, 2026 1,20 milyon.
- Tahmin (DOGRULANMADI): 2027'de yaklasik +145 MB; 1 GB sinirina kalan pay 126-191 MB (konsol / veritabani boyutu); yani sinira ~10-16 ay. Neon'un sinirinin hangi sayiya gore isledigi dogrulanmadi. DELETE dosyayi hemen kucultmez, bos sayfalar sonraki eklemelerde kullanilir.
- Satir dagilimi (bugunku 20 gunluk ort. ciro): 100 bin EUR ve ustu %52, 10-100 bin %29,7, 2-10 bin %11, 2 bin EUR alti 762 enstruman / 461 bin satir (%6,8; doviz haric).
- Karar (Bahri): saklama 10 yildan 5 yila inecek (kesim Ocak 2022; 2016-2021 = 2,38 milyon satir, %35, tahmini ~234 MB). UYGULAMA ZAMANI: 7 Ocak karar calismasindan SONRA (aylik temizlik her ayin 1'inde kendiliginden calisir; kural erken birlestirilirse 1 Ocak'ta siler). Yapilacaklar: saklama.py SAKLAMA_YIL=5; fiyat grafigindeki "Tumu (10 yil)" etiketi ve p_max (3700 gun) guncellenir; testler; ilk silme %35 oldugu icin %40 guvenlik sinirina takilmaz.
- Karar (Bahri): simulasyon sayfasi yalniz yoneticiye acik kalir; baska kullanicilara acilmayacak (sayfa notu guncellendi).

## 21.12.2026: Almanya islem maliyeti ve vergi parametreleri (arastirma, kaynakli)
- Abgeltungsteuer %25 + Soli %5,5 (verginin uzerine) = %26,375; Kirchensteuer %8 (Bayern, Baden-Wuerttemberg) ile %27,82, %9 (diger eyaletler) ile %27,99. Sparer-Pauschbetrag 1.000 EUR (bekar), 2.000 EUR (ortak beyan). Kaynak: Sparkasse, vlh.de, taxfix.
- Teilfreistellung (InvStG para 20): hisse fonlari %30, karma fonlar %15, gayrimenkul fonlari %60 (yabanci %80); kazanc ve zarar simetrik (zarar %70 sayilir). Kaynak: KPMG, Haufe, ING. ETN/ETC icin gecerli olmadigi bilgisi bu aramada kaynakla DOGRULANMADI.
- Aktien-Verlusttopf (EStG para 20 Abs. 6): hisse satis zararlari yalniz hisse satis kazanclariyla mahsup edilir. BVerfG 17.11.2026 (2 BvL 3/21, 08.12.2026 yayin) bunu anayasaya aykiri buldu; yasama 31.12.2027'ye kadar duzenleme yapmali; o tarihe kadar eski kural gecerli. Kaynak: BVerfG kararina atif yapan dejure.org, PwC, test.de, steuerschroeder.de (ikincil kaynaklar).
- Kripto (para 23 EStG, mevcut hukuk): 1 yildan kisa elde tutulanlarin kazanci kisisel gelir vergisi oranina tabi, yil icinde toplam kazanc 1.000 EUR altindaysa vergisiz (Freigrenze, ustune cikinca tamami vergilenir); 1 yildan sonra vergisiz. Referentenentwurf (Boersen-Zeitung, 22.10.2026): 01.01.2027'den sonra edinilenlerde %25 Abgeltungsteuer, elde tutma suresi kalkar; HENUZ KANUN DEGIL (kabine goruşmesi ertelendi).
- Trade Republic: resmi fiyat listesi (v11.2025) Abwicklungskostenpauschale 1,00 EUR/islem; spread yayimlamiyor (ucuncu taraf tahmini kripto ~%0,50, TR kendisi rakam vermiyor). Scalable Free Broker 0,99 EUR/emir; Prime+ 4,99 EUR/ay. Hisse/ETF spread'i enstrumana gore degisir (buyuk endeks ETF ~%0-0,5, egzotik ETF ~%0,5-1, kucuk hisseler birkac %); kaynak: dasinvestment, finanztip, goldesel (genel aralik, enstruman bazli olculmedi).
- Simulasyonda olcek: 2026 Esit Agirlik (stop %2, 10.000 EUR) 822 alim + 812 satis ~1.634 emir; emir basi 1 EUR ile ~1.634 EUR, yani 11.172 EUR kazancin yaklasik %14,6'si (emir sayisi onceki calismadan, ucret sabit 1 EUR varsayimi). Simulasyonda komisyon/spread/vergi henuz YOK.
- Oneri (Bahri'ye soruldu): motora emir basi sabit ucret + taraf basi yuzde maliyet secenegi (varsayilan 0, mevcut sonuclar degismez); karar calismasina eklenip eklenmeyecegi Bahri'nin karari. Vergi secenegi (yil sonu net gerceklesmis kazanc, Pauschbetrag, Teilfreistellung) ayri adim; kisisel oranlar kullanici girisi olmali.

## 21.12.2026: islem maliyeti secenegi ve karar calismasina eklenmesi
- Karar (Bahri): karar calismasina emir basi 1 EUR (Trade Republic resmi fiyat listesi) + taraf basi %0,25 spread eklenir. %0,25 Bahri'nin secimi ve KAYNAKLI DEGIL; gercek spread varliga gore degisir (kripto icin ucuncu taraf tahmini ~%0,50).
- Motor: `ucret` (EUR, her alim ve satis emri basina) ve `spread` (taraf basina oran; alis piyasa fiyatinin ustunden, satis altindan) secenekleri; varsayilan 0 (eski sonuclar degismez). Acik pozisyonlar donem sonunda kapanisla degerlenir, cikis maliyeti dusulmez. Muhasebe kayitli modda desteklenmez. Gelismis ayarlarda "Emir basi ucret (EUR)" ve "Alis-satis farki, taraf basina (%)" alanlari. Test: test_de_simulasyon 127/127, test_de_i18n 11/11, test_ekran 435/438 (bilinen 3 haber testi).
- Karar calismasi: ana siralamadaki tum hucreler maliyetli; ek olarak stop %1/%2 icin maliyetsiz referans ve "maliyetin etkisi" tablosu (siralamaya girmez). Hucre sayisi onceki plana gore ~%25 fazla; sure ~110-120 dk tahmini (olculmedi), zaman asimi 240 dk.
- Vergi secenegi henuz yok (ayri adim; kisisel oranlar kullanici girisi olmali).

## 21.12.2026: Haber etki sistemi (TV'deki sistemin Almanya/AB karsiligi), Faz A ve Faz B
- Plan (Bahri): Faz A edebiyat taramasi, Faz B kalip tablolari + anahtar kelime suzgeci + "bekliyor" kuyrugu, Faz C yapay zeka dogrulamasi, Faz D onay penceresi + Beklenti Modu skor etkisi, Faz E duzenleyici uyarilar (KAP/SPK karsiligi), Faz F kullanici tanimli uyarilar (zirveden dusus, fiyat esigi, haber kalibi secimi). Her faz ayri onayla.
- Faz A (bitti): HABER_ETKI_LITERATUR.md. Ana sonuc: yon tutarli olan turler (yonetici alim/satimi, devlet kredi notu indirimi, acliga satis yasagi) ve basliktan yon cikarilamayan turler (ECB faiz karari: duyurularin ~%47'sinde faiz ve hisse ayni yonde; petrol: yon soka bagli). Buyuklukler ornege ozgu, sabit katsayi olarak kullanilmaz: siddeti kullanici secer. Tek hisse ad-hoc tepkisi ~90 dakikada biter; haber etkisi getiri tahmininden cok risk bayragi olarak anlamli (cikarim, kaynakli degil). Dogrulanacak: BaFin yonetici islemi bildirim esigi (20.000 mi 50.000 EUR mu).
- Faz B (kod): haber_kalip.py (tablolar haber_kaliplari, haber_kalip_kelime, haber_tespit; 9 baslangic kalibi; suzgec; kuyruk), haber_izle.py her turda yeni maddeleri tarar. SKORA VE EKRANA DOKUNMAZ. Etki puani tohumlanmadi. Kelime eslestirme dile gore (Almanca "war" = "was" oldugu icin); Almanca kok + ek, Ingilizce cogul, "=" on ekli kelime tam sozcuk. Anahtar kelimeler benim secimim, kaynakli degil; canli RSS'te (194 madde) ayarlandi: yalniz "EZB/ECB" gecmesi, "kriegst" (gunluk dil) ve siber saldiri yanlis pozitifti, cikarildi.
- Hata dayanikliligi: kalip katmani hata verirse haber akisi durmaz, o turda tespit yazilmaz. Bekleyen tespitler 30 gun sonra silinir (onaylanan/reddedilen korunur). Neon agi: tur basina kucuk (kalip tablolari ~birkac KB okunur, yalniz eslesen satirlar yazilir).
- Kuyrugu gormek icin ekran yok (Faz D); su an yalniz SQL ile bakilir. Admin kalip duzenleme arayuzu sonraki fazlarda.

## 22.12.2026: Haber etki sistemi Faz C1 (kaynak listesi birlestirme)
- Bahri'nin karari: kaynak listesi ne kadar genis olursa o kadar iyi; popup'a dusen tespit en az 3 kaynakla dogrulanmis olmali; kaynaklar cikar grubuna hizmet etmeyen, guvenilir ve demokratik olmali. Yapay zeka butcesi TV ile ayni (gunde 120 cagri).
- haber_izle.py artik tek kaynak listesi kullanir: haber_kaynaklari.py icindeki denetlenmis liste (28 kaynak; BaFin kaynaklari bafin_izleme.py'de kalir). Eski 14 kaynakli ayri liste kaldirildi; Zeit (robots.txt) ve Investing.com DE (denetlenmis listede yok) cikarildi.
- 10 kaynak yalniz baslik modunda (FAZ, Welt, n-tv, Bild, Le Figaro, Le Monde, Franceinfo, BFM, CNBC, RTE): ozet saklanmaz, yapay zekaya ve ceviriye gitmez. Onceki surumde FAZ ve CNBC ceviriye gidiyordu; tek seferlik kaynak_gecisi() eski satirlarin ozet ve cevirisini temizler, eski kaynak adlarini yeni adlara tasir, Zeit/Investing.com satirlarini ve eski durum kayitlarini siler (tekrar calistirmak guvenli).
- haber_kalip.py: jeopolitik kalibindan genel kelimeler (rakete, militaer, eskalation) cikarildi; canli akista SpaceX roketi, kisla ve polis olaylari yanlis eslesiyordu. Yerine somut ifadeler (raketenbeschuss, militaerschlag, missile strike, military action vb.).
- Fransizca kaynaklarin anahtar kelimesi henuz yok (hepsi baslik modunda).
- Acik (Faz C2): 3 kaynak kurali icin olay kumeleme, ajans metni (dpa/Reuters) bagimsizlik sorunu, resmi kaynak istisnasi, baslik modundaki kaynaklarin sayilip sayilmayacagi, "oran" onerisi yalniz literaturde olcumu olan turler/piyasalar icin.

## 22.12.2026: Kaynak listesi genisletme ve 3 kaynak kurali (Faz C2 hazirligi)
- Bahri kararlari: ulke olcutu = Freedom House "Free" ve RSF 2026 puani 70+; ABD kaynaklari listede kalir ama dogrulama sayimina girmez; Euronews "baslik" moduna indi ve sayilmaz (Euractiv sorusturmasi, iddia duzeyinde); merkez bankasi ve denetleyiciler (EZB, Bundesbank, BaFin, ESMA, BoE, BIS) tek basina yeter, hukumet basin burolari sayilmaz; ayni sahibin kaynaklari ve ayni ajans metni tek sayilir; baslik modundakiler sayilmaz.
- haber_kaynaklari.py: 14 yeni kaynak (toplam 45: 36 haber, 9 resmi; haber_izle 42'sini okur). Kurallar: SAHIP, SAYIM_DISI, ULKE_OLCUTU_DISI, sayim_turu(), bagimsiz_kaynaklar(), dogrulandi(). Bu fonksiyonlar henuz HICBIR akista kullanilmiyor (C2'de baglanacak); ajans metni ayrimi da C2'de.
- Euractiv 29.09.2026'da Rapporteur adini aldi (sahibi Mediahuis). ATLANAN_ADRES: Tagesspiegel dpa metinleri, ZDF videolari, WDR ses baglantilari alinmaz.
- DUZELTME: C1'deki jeopolitik kelime duzeltmesi canliya HIC gecmemisti (tohum yalniz bos tabloya yazilir). kelime_gecisi() bunu bir kez tasir ve yanlis bekleyen tespitleri siler. TOHUM'da yapilan her kelime degisikligi icin ayrica gecis gerekir.
- ACIK KARAR: kaynak_yoklama4.py robots.txt'yi yalniz RSS alan adinda ariyordu. Haber baglantisinin alan adinda Google-Extended yasagi olan ama "tam" modunda duran 8 kaynak: Handelsblatt, Tagesschau, DW, Sueddeutsche, BBC, NPR, MarketWatch (tum botlara yasak), Yle. Baslik moduna inerlerse cevrilmezler; geriye 13 bagimsiz sayilan grup kalir. (Hukuki gorus degildir.)
- Haber sayfasi en cok 300 haber yukler (V.HABER_LIMIT); 48 saatte bundan fazlasi var, ekranda not gosterilir. Siniri buyutmek Neon veri cikisini artirir.
- Neon: resmi belgeye gore "public network transfer" yalniz DISARI cikan veriyi sayar; yazma (ingress) kotaya girmez.
- KARAR (Bahri, 22.12.2026): yukaridaki acik karar kapandi. Handelsblatt, Tagesschau, DW, Sueddeutsche, BBC, NPR ve Yle "baslik" moduna indi (ceviri ve ozet yok, sayima girmez); MarketWatch listeden cikti. Liste: 44 kaynak (35 haber, 9 resmi), 14 haber kaynagi "tam", 13 bagimsiz sayilan grup. C2 notu: kuyrukta bu kaynaklardan kalan bekleyen tespitler olabilir; yapay zekaya gondermeden once yapay_zekaya_gidebilir() denetlenmeli.

## 22.12.2026: Haber etki sistemi Faz C2 (yapay zeka dogrulamasi ve 3 kaynak kurali)
- haber_dogrula.py: haber_tespit kuyrugundaki tespitleri Gemini ile eler, ayni olayi anlatanlari haber_olay altinda toplar, bagimsiz kaynagi sayar. Skora ve ekrana ETKISI YOK (onay penceresi Faz D). haber_izle.py'de kalip katmanindan sonra, ceviriden once calisir; hata haber akisini durdurmaz.
- Butce: dogrulama gunde 120 cagri (TV ile ayni), cagri basina en cok 12 tespit, tur basina en cok 3 cagri. Gemini cevirisi ayrica gunde 200 cagriyla sinirlandi (Claude'un secimi; dolunca ucretsiz yedek cevirmen). Ucretsiz kota ~500 istek/gun bilgisi ucuncu taraf kaynaktandir; anahtar TV ile ortak. Sayac: haber_ai_sayac, gun Pasifik saatine gore.
- Model: gemini-3.5-flash-lite. gemini-2.5-flash 01.12.2026'da kapandi, istekleri bu modele yonleniyor. TV kodunda (haber_izleme.py, spk_bulten_izleme.py, app.py) hala eski ad duruyor. Groq yedegi eklenmedi (DE'de anahtari yok; bazi kaynaklar Google disi yapay zeka botlarini yasakliyor).
- Yon yapay zekadan alinmaz: kalibin literatur dayali yon_ipucu; olay kalibin tersiyse 'belirsiz'. Haberde olmayan sayi iceren cumle atilir. Cevap gelmezse tespit reddedilmez, 3 gecersiz cevaptan sonra 'atlandi'.
- Bagimsizlik: ayni sahip, ayni ajans (metinde yaziyorsa) ve sozcuk ortusmesi 0,6+ olan ayni dildeki metin tek kaynak. SINIR: RSS ozetleri ajansi cogu zaman yazmaz; ajans haberi yeniden yazilmissa ya da baska dile cevrilmisse kopya oldugu anlasilmaz.
- Canli deneme (rapor modu, son 7 gun, 37 tespit): 17 Aralik EZB karari ZDF + SRF + Irish Times (3 bagimsiz) ve resmi kaynakla dogrulandi; BoE karari resmi kaynakla; dort jeopolitik olay tek kaynakta kaldi. Yapay zekaya gidebilen tespit az oldugu icin orta olcekli olaylar 3 kaynaga ulasamayabilir; birkac hafta izlenmeli.

## 22.12.2026: Haber etki sistemi Faz D1 (onay penceresi, skora etkisiz)
- de_tespit.py: son 48 saatte dogrulanmis olaylar icin onay penceresi (st.dialog; yalniz yuksek siddet, karar verilmemis) ve Haberler sayfasinda "Dogrulanan olaylar" listesi (tum siddetler, karar degistirilebilir). Kararlar kisiye ozel: haber_olay_karar (user_id, olay_id); tablo ilk kararda olusur. Simdilik YALNIZ yoneticide gorunur; skor etkisi (D2) gelince tum kullanicilara acilacak.
- Pencerede bilimsel bulgu: olculmus deger yalniz yonetici alim/satimi, kredi notu, aciga satis yasagi ve kripto duzenlemesi icin var (makalelerden yeniden kontrol edildi); digerlerinde "oran onerilmiyor" yazar.
- TV'den fark: reddedilen kalibi 24 saat susturma yok (olaylar zaten kumeleniyor).
- haber_izle.py Gemini cevirisi canlida hep JSONDecodeError ile yedek cevirmene dusuyordu; istek artik JSON bicimi istiyor.
- D2 icin acik karar: onaylanan olayin Optima Skoruna kac puan yansiyacagi. Olculen yuzdeler skor puanina cevrilemez (literatur boyle bir donusum vermiyor).

## 22.12.2026: Haber etki sistemi Faz D2 (skor etkisi, Kalip Yonetimi) ve strateji puani
- KARAR (Bahri): onaylanan olay Optima Skorunu etkiler; etkinin gucunu kullanici secer (az 0,5 / orta 1 / cok 1,5). Kalip puanlari ve onaylar KISIYE OZEL; ozellik tum kullanicilara acik. TV'nin Admin sayfasindaki "Kalip Yonetimi (Beklenti Modu)" DE'de Abonelik Ayarlari'nda (de_kalip_ayar.py).
- Kisiye ozel (haber_kalip_ayar): kalip acik/kapali ve kategori puanlari. Ortak ve yalniz yonetici: anahtar kelimeler, taramayi durdurma, kalip ekleme/silme (haber taramasi herkes icin tek). haber_olay_karar'a guc ve yon sutunlari eklendi. Tablolar ilk kayitta kurulur/guncellenir.
- Puan = kategori puani x guc. Yon literaturde belliyse hazir; belirsizse (faiz, petrol, kripto) ya da olay kalibin tersiyse kullanici secmeden onaylayamaz. Olay dogrulandiktan 48 saat sonra etki biter. Ayni kaliptan yalniz en guclu onay sayilir. Skor 0-100'de kalir.
- Baslangic puanlari (T.VARSAYILAN_PUAN) TV'nin tohum degerlerinden: jeopolitik Hisse -6, maden +8; petrol -3/+3; faiz -5/-5; not indirimi -7; kripto -8. Claude'un secimleri: endeks ETF hisse ile ayni; doviz 0 (TV'deki doviz puanlari TL'ye ozgu); aciga satis yasagi 0; yonetici islemleri ve ad-hoc tek sirketi ilgilendirdigi icin kategori puani almaz. Bilimsel olcum DEGILDIR.
- Etki yalniz SKORA islenir (skorla, evren_kisisel); sinyal (AL/SAT) skordan bagimsizdir. Bu yuzden butce onerisi yalniz skor kullanan yontemlerde degisir (Optimal Dagilim, Kategorik Dagilim, Saf Optima); Maksimum Sharpe, Risk Paritesi, Minimum Varyans, Esit Agirlik ve Trend-Risk onerisi degismez. Simulasyon etkilenmez.
- kelime_gecisi() kaldirildi (isi bitti; kalsaydi yoneticinin elle yaptigi kelime degisikligini ezebilirdi).
- Strateji puani: sol menude her yontemin altinda 0-10 GORELI puan ve ortalama getiri. Kaynak 19.12.2026 saglamlik calismasi (O.STRATEJI_GETIRI); en iyi 10, en kotu 0, digerleri dogrusal. 7 Ocak karar calismasindan sonra bu tablo guncellenecek.
- TV'de yapilacak (Bahri istedi): Kalip Yonetimi'nin Admin'den Abonelik sayfasina tasinmasi.

## 22.12.2026: Strateji olcegi aciklamasi ve Grafigi Yorumla'ya grafik yontemleri
- Sol menudeki simulasyon puani (0-10) KALDIRILDI (Bahri: istedigi bu degildi). Yerine her yontemin altinda tablo sutununun olcegi yazar: Trend-Risk, Optimal, Kategorik, Saf Optima = 0-100 puan; Maks. Sharpe, Risk Paritesi, Min. Varyans, Esit Agirlik = puan degil, butce payi (%).
- Grafigi Yorumla: Bahri'nin belgesindeki yontemler eklendi. de_grafik_yontem.py (hesap) + de_grafik_metin.py (3 dil): Fibonacci, harmonik (Gartley, Yarasa, Kelebek, Yengec), Gann, Andrews dirgeni, Elliott, pivot; yatay destek/direnc, trend cizgisi/kanal; OBO, ters OBO, ucgen, kama, bayrak, flama, fincan-kulp; 11 mum formasyonu; MA200, Bollinger, Ichimoku, hacim profili, RSI/MACD; kesisim (en az 3 ayri yontem, yarim ATR icinde). Kurala dayali, yapay zeka yok; araligin sonrasindaki veri kullanilmaz; bugunun tamamlanmamis mumu formasyon sayilmaz.
- OLCUM (20 borsa varligi 5 yil + BTC/ETH 1.000 gun, 180 gunluk gorunum, 2.144 ornek; ornekler ortusur, varliklar elle secildi): 20 islem gunu sonra artis orani taban %55, "yukari" cogunlugundan sonra %54, "asagi" cogunlugundan sonra %57. Formasyon sikliklari, gunluk getirileri karistirilmis fiyatlardakine yakin. SONUC: yon okumalari tahmin gucu gostermedi; bu yuzden Optima Skoruna, sinyale ya da butceye BAGLANMADI. Ekrandaki not bunu soyler.
- Eski ozet metninde (TV'den birebir) uc yanlis cumle DE'de duzeltildi: tepe dipten onceyken "dipten zirveye yukseldi", MA20/MA50 ters iken "teyit ediyor", fiyatin yanlis tarafindaki MA50'nin ana destek/direnc sayilmasi (ve MA20 ana seviyenin otesindeyken kisa vade satiri). TV'de ayni hatalar duruyor.

## 22.12.2026: Grafik yontemlerinin grafige cizimi
- Grafigi Yorumla aciksa secilen yontemler grafige cizilir (de_grafik_cizim.py); kapaninca grafik sade halindedir. Secim, dugmenin altinda esit boyutlu 15 onay kutulu dugmeyle yapilir (Bahri istedi; de_tema ciz_kutular), yaninda Tumunu sec / Temizle; varsayilan Fibonacci, trend, yatay destek/direnc, grafik formasyonu. Secim oturum boyunca diger varliklarda da gecerli (veritabanina yazilmaz). RSI ve MACD'nin kendi paneli oldugu icin listede yok.
- Cizim, figurden AYRI katman olarak bilesene gider (cizim_json): katman degisince grafik yeniden kurulmaz, yakinlastirma korunur; aralik degisince 0,7 sn sonra yeniden hesaplanir. Katman varken son mumun saginda etiket boslugu acilir (index.html ekPay; gorunen aralik hesabina katilmaz). Y ekseni cizim icin her yonde en cok %20 genisler, daha uzak seviyeler yalniz tabloda gorunur.
- Yedek cizgi grafiginde (mum verisi yoksa) ayni izler Plotly figurune eklenir.

## 22.12.2026: Neon aktarim kotasi (5 GB/ay) doldu, veri trafigi azaltildi
- Neon 22.12.2026'da ucretsiz planin aylik disari aktarim kotasinin (5 GB) %100 doldugunu bildirdi. Kota VERITABANINDAN CIKAN bayti sayar. En buyuk duzenli tuketici gunluk Skor Hesapla idi (yaklasik 5.500 varlik x 300 satir; yerel olcumden TAHMIN: calisma basina ~80 MB); bu ayki simulasyonlar da buyuk pay aldi.
- skor_hesapla.seriler(): enstruman basina tek satirda dizi ve gun farki. Yerel olcum (62 varlik, 18.600 satir): 914 KB yerine 330 KB (%64 az). Veri ve skorlar birebir ayni (test_skor_oku.py).
- Uygulama: buyuk listeler 30 dakikada bir degil, veri degisince yeniden okunur. veri_surumu_denetle() 10 dakikada bir ~1 KB'lik sorguyla (scores, price_status, fx_rates) bakar; yeni veri varsa onbellekleri temizler, ust sinir 6 saat. Haber onbellegi 2 yerine 10 dakika.
- KURAL: buyuk tabloyu satir satir cekme; toplama isini sunucuda yap ya da dizi olarak oku. Simulasyon/karar calismasindan once kota hesabi yap.
- Grafigi Yorumla: bugunun yarim hacmi yerine tamamlanmis son gun kullanilir (TV'deki duzeltme tasindi).

## 22.12.2026: Saklama suresi 5 yila indirildi (Bahri: "5 yila simdi gecelim")
- saklama.SAKLAMA_YIL = 5. Onceki "karar calismasindan SONRA" siralamasi gereksizdi: calisma 2024-01'de baslar, 430 gun isinma ile en eski ihtiyaci Ekim 2022; kesim Aralik 2021.
- BULUNAN SORUN VE COZUM: Optima skorundaki yas kademesi (260/520/780 islem gunu) `prices` satir sayisina bakiyordu. Silme sonrasi ince islem goren varliklar ve 2024 pencerelerindeki simulasyon gunleri yanlislikla "genc" sayilirdi. Yeni tablo `prices_silinen` (instrument_id, adet, ilk): silme ile AYNI islemde sayilir; skor_hesapla ve de_sim_veri kalan + silinen toplamini kullanir. test_saklama_db.py: silme oncesi/sonrasi butun skorlar birebir ayni.
- Fiyat grafigi (yedek cizgi grafik) "Tumu (10 yil)" secenegi kaldirildi, en uzun donem 5 yil. EDGAR ve gun ici yukleyicileri de 5 yila uyar (silineni geri getirmesin). Simulasyon baslangic tarihi en erken kesim + 430 gun.
- UYGULAMA: main'e birlesince 1 Ocak 2027 03:23 UTC'deki Aylik Temizlik kendiliginden siler; daha erken icin Actions > Aylik Temizlik > Run workflow, uygula=true. Dosya boyutu (Neon Storage ~910 MB) DUSMEZ; bosalan yer yeni verilerle dolar. Neon'da depolama siniri asilirsa yazmalar durur.
- Neon kota donemi: konsol 22.12'de "9 gun sonra yenilenir" dedi (31 Aralik - 1 Ocak); yukaridaki 7 Ocak tahminleri GECERSIZ.

## 22.12.2026: Haber etki sistemi Faz E (duzenleyici uyarilar ve sirket bildirimleri)
- KAYNAK SONUCU (GitHub kosucusundan yoklandi): BaFin MVP portali (yonetici islemleri, oy haklari) robots.txt "Disallow: /"; Unternehmensregister arama/yayin sayfalari Disallow; EQS News yasal notu veritabaninda saklamayi ve makineyle islemeyi yazili izne bagliyor; GlobeNewswire 403. Bu yuzden Alman sirketlerinin ad-hoc ve yonetici islemi bildirimleri OTOMATIK ALINMAZ (izin yazismasi yapilmayacak: Bahri), yalniz kullanicinin tiklayacagi baglanti verilir. Kullanilabilenler: BaFin RSS, ESMA RSS (zaten haber akisinda), SEC EDGAR (842 ABD/Kanada hissesinin 833'u eslesmis). ESAP kamu erisimi 07.2027.
- KARARLAR (Bahri, "onerilerini uygula"): BaFin karari onaylanirsa AGIR skor 0, ORTA x0,5 (TV'deki KAP kurali); onay KISIYE OZEL; Alman hisseleri icin haber + baglanti.
- bafin_izleme.saatlik(): haber_izle.py'nin her saatin ilk 10 dakikasindaki turunda calisir, yalniz yeni duyurulari isler (regulatory_alerts). Sahte site uyarilari disindaki BaFin duyurulari haber kaliplarina da girer (kaynak turu 'resmi': tek basina dogrular), boylece aciga satis yasagi kalibi BaFin'i de gorur.
- de_uyari.py: onay penceresi (bir calismada tek pencere, BaFin once), Son Dakika Haberleri sayfasinda liste, hisse ayrintisinda not. Etiketler sig_BAFIN_AGIR / sig_BAFIN_ORTA sinyalin yerine gecer; onayli hisse butce onerisi ve yontem haritasindan cikar (TV portfoy_optimizasyon ile ayni). Gecerlilik AGIR 120, ORTA 90 gun: TV KAP pencerelerinden secim, olcum degil. Tablo uyari_karar ilk kararda kurulur.
- sirket_bildirim.py: yalniz portfoylerdeki, edgar_map'te CIK'i olan hisseler; 8-K kalemleri, 10-K/10-Q/6-K, gec bildirim, devralma formlari; 30 gun saklanir, ekranda 7 gun. Skora dokunmaz. Form 25 cogu zaman vadesi gelen tahvildir, risk sayilmaz. SEC_USER_AGENT gizli degiskeni haber_izle.yml'e eklendi. Form 4 (ABD yonetici islemleri) alinmadi: yon icin XML okumak gerekir, hisse odullerinden dolayi gurultulu.
- Adi gecen haberler: news_feed basliklarinda sirket adi (ad_kaliplari; Xetra kisaltmalari, siradan sozcuk listesi). Suzgec SQL'de calisir, Neon'dan yalniz eslesen basliklar cikar.
- Yonetici islemi bildirim esigi dogrulandi: 01.01.2026'dan beri 50.000 EUR.
- Testler: test_de_uyari 27, test_sirket_bildirim 10. Canli deneme (veritabanisiz): SEC 5 sirket ve BaFin 44 duyuru okundu. Gercek veritabaninda ilk kosu birlestirmeden sonraki saat basinda.

## 23.12.2026: Mum grafiginde 18 ve 21 Aralik boslugu; depo herkese acildi
- Bahri: "bazi fonlarin 17-22 Aralik arasi verileri yok". NEDEN: Yahoo'nun gunluk mumlari Xetra ETF/ETC/ETN'lerinin cogunda 18.12 ve 21.12 icin BOS (null) geliyor (77 fonluk orneklem: 18.12'de 68'i, 21.12'de 40'i; hisselerde yok). Veritabaninda kapanislar VAR (ayni aksam yuklenmisti), skor etkilenmedi; yalniz anlik cekilen grafik bosluklu.
- COZUM (yahoo_ohlc.py): bos gun varsa Yahoo'nun saatlik verisinden gunluk mum kurulur (saatlikten), kapanis ve hacim veritabanindan oturtulur (kapanis_oturt); grafigin altinda hangi gunler oldugu yazar. Saatlik verisi de olmayan gun DOLDURULMAZ. Dogruluk (489 enstruman-gun, gercek gunluk mumla): acilis %98,8, en yuksek %78,5, en dusuk %70,6 birebir; saatlik kapanis muzayedeyi icermedigi icin medyan %0,28 farkli, bu yuzden veritabani kapanisi onceliklidir. Test: test_yahoo_ohlc 8.
- 23.12.2026'da depo HERKESE ACILDI (Bahri karari; GitHub Actions 2.000 dk/ay siniri doluyordu, acik depoda sinir yok). KURAL: kod, notlar ve ISLEM GUNLUKLERI herkese gorunur; kisisel bilgi, e-posta, kullanici/portfoy satiri ve baglanti dizesi yazdirilmaz.

## 23.12.2026: Uygulama fiyat bosluklarini kendisi denetliyor (Bahri: "Bunu uygulama kendisi check etsin")
- veri_denetim.py, fiyat_yukle.yml icinde yuklemeden hemen sonra calisir: son 45 gunun islem gunlerinde satiri eksik enstrumanlar bulunur, Yahoo'dan yeniden sorulur. Gercek gunluk kapanis varsa `prices`e yazilir; Yahoo'nun gunluk mumu bossa ama saatlik islem varsa 'yahoo_bos' (sonraki gunlerde yine denenir); islem yoksa 'islem_yok' (yinelenmez). Saatlik son fiyat gercek kapanis olmadigi icin tabloya YAZILMAZ (yalniz grafikte, aciklamasiyla).
- Kapsam alarmi: son islem gununde bir turun fiyatli urun sayisi onceki 10 gunun ortancasinin %85'inden azsa. Sonuc Admin Paneli > Veri Sagligi; alarm ya da 4 gunden eski denetim yoneticiye her sayfada uyari olarak cikar. Tablolar: veri_bosluk, veri_denetim (RLS acik). Test: test_veri_denetim 17.

## 23.12.2026: Haber etki sistemi Faz F (kullanici uyarilari; TV'deki Uyari Ayarlari'nin karsiligi)
- Uc uyari: zirveden dusus (portfoydeki varlik, takip basladiktan sonraki en yuksek fiyat; varsayilan %3, yalniz kardayken, yeni zirveden sonra bir kez), fiyat esigi (herhangi bir varlik, ust/alt, tetiklenince kapanir), haber kalibi (yalniz DOGRULANMIS olay, son 24 saat). Fiyatlar EUR; ayni varligin alimlari agirlikli maliyetle tek pozisyon.
- uyari_motoru.py: haber_izle.yml'in son adimi, 10 dakikada bir; kullanicinin sikligi 10/30/60 dk. Borsa urunleri yalniz Xetra saatlerinde, 90 dakikadan eski ya da para birimi tutmayan fiyat KULLANILMAZ (uyari uretmez). Testi ayni adimda: hatasi haber taramasini durdurmaz.
- Gonderim: uygulamada her sayfada "Yeni uyari" kutusu + e-posta (kullanici basina tek ozet, hata olursa 6 saat yeniden denenir). GitHub Secrets SMTP_USER ve SMTP_PASS yoksa yalniz uygulamada gorunur. Gunlukte yalniz sayilar yazar (depo acik).
- de_alarm.py: Portfoyum > Uyari Ayarlari. Tablolar: uyari_ayar, uyari_zirve, uyari_fiyat, uyari_kayit (RLS acik, kullaniciyla birlikte silinir). Ayari kaydedilmemis kullanici icin zirve ve haber uyarisi CALISMAZ.
- Testler: test_uyari_motoru 28 (veritabanisiz 15), test_de_alarm 15.

## 23.12.2026: Onerilen Dagilim'da artan para (Bahri: "varlik sayisini 10 yaptim, hala 5 gosteriyor")
- NEDEN: Maks. Sharpe adaylarin cogu icin ~0 agirlik bulur; ayrica payi bir tam adede yetmeyen varlik listeden dusuyor, parasi kalanlara ekleniyordu (1.000 EUR ornegi: %14,2 dustu, ilk varlik %40 tavanini asip %46,6 oldu).
- COZUM (4 klasik yontem: Maks. Sharpe, Risk Paritesi, Min. Varyans, Esit Agirlik): artan parayla once payi >= %1 (PAY_ALT) olup adede yetmeyenlerden BIRER adet alinir (payi bir adede en yakin olan once), sonra listedekilere birer adet eklenir; ekleme tavani (AGIRLIK_TAVAN) asamaz, gerekirse nakit kalir. "%" sutunu yontemin hedef payidir, gercek pay tutardan gorulur.
- Listenin altinda gercek neden yazar: kac adaya pay cikmadi / kacinin payi yetmedi / kac yer icin aday yok (eksik_neden; toplami istenen - verilen). Sayi zorla tamamlanmaz. Trend-Risk ve skor yontemleri ile simulasyon DEGISMEDI. TV'de Maks. Sharpe yontemi yok.
- Test: test_de_optimizasyon 114.

## 23.12.2026: Kiyas grafiklerinde enflasyon "0" gorunuyordu (Bahri)
- Veri ve hesap DOGRU: grafik bir aylik degisimi gosterir, aylik enflasyon %0,22 (yillik %2,71; HICP Kasim 2026'ya kadar gercek). BTC -%40 oynayinca cizgi sifira yapisiyor, etiketin ustunden de sifir cizgisi geciyordu.
- Cizgi ucu etiketlerine deger eklendi (iki grafikte, tum cizgiler), etiket zemini beyaz; olcek genisse grafigin altina aylik/yillik enflasyon notu (enflasyon_olcek_notu). "02.11.2026 tarihine kadar gercek" yerine "11.2026 ayina kadar".

## 23.12.2026: Minimum Varyans sakin varliklarda esit agirlikta takiliyordu
- TV geri testinde fark edildi, AV'de dogrulandi: yillik oynakligi cok dusuk adaylarda (tahvil/para piyasasi ETF'leri) hedef fonksiyonun degeri cozucunun durma esiginden kucuk kaliyor, sonuc esit agirlik oluyordu (deneme: oynaklik %0,65; olmasi gereken %0,13). Hedef olceklendi. Hisse agirlikli havuzda sonuc ayni. Maks. Sharpe (varsayilan) ve Risk Paritesi etkilenmiyor.
- 19.12.2026 saglamlik calismasindaki Minimum Varyans sonuclari ESKI hesapla; 1 Ocak karar calismasi yeni hesapla yapilacak.
- 1 Ocak calismasi icin yontem (TV GERI TEST 3-4'ten ders): secim bir donemde, sinama baska donemde; para piyasasi/nakit ETF kiyasi; en iyi varlik cikarilinca sonuc.

## 26.12.2026: Donmus gunluk seri (BBZA) ve Genel Bakis'ta tek secim (Bahri)
- BULGU 1 "BB BIOTECH grafigi bos": Yahoo'nun BBZA.DE GUNLUK serisi 11.07.2025'ten beri her gun 33,40 / hacim 0; saatlik seri gercek (64-65). Sonuc: duz grafik, RSI 100, volatilite 0, skor 46, sahte +%92,51 (En Cok Yukselenler), eski fiyatla F/K ve PD/DD.
- KAPSAM: canli veritabaninda (26.12) 20 gun ayni kapanis + hacim 0 olan 5 enstruman; saatlikte gercek islemi olan yalniz BBZA.
- COZUM (genel kural): `yahoo_ohlc.donuk_onar` grafigi 2 yillik saatlik islemlerden kurar, altina yazar (veritabani kapanisi OTURTULMAZ, o da donmus); saatlikte islem yoksa seri degismez. `skor_motoru.donuk_mu` (20 gun) -> scores.durum = 'donuk', skor/RSI/sinyal uretilmez; ekranda uyari. `donuk_ayikla`: 1G, 1A, 1Y, F/K, PD/DD, piyasa degeri silinir, satir "eski fiyat" sayilir. Saatlik fiyat `prices` tablosuna YAZILMAZ (karar degismedi).
- Ilk skor hesabina kadar gecis kurali: vol 0 VE ret1m 0 (yalniz vol 0 yetmez: para piyasasi ETF'i yuvarlanip 0,0 olabilir).
- BULGU 2 "iki tabloda birden secili kaliyor": `ana_tablo` dort tabloyu ortak yonetir; en son secilen kalir. Secim satir numarasiyla degil instrument_id ile tutulur: anlik fiyat sirayi degistirince isaret baska varliga kaymaz; varlik listeden cikarsa analizi ekranda kalir. Portfoy sayfasinda acik pozisyon / satis tablolari da birbirinin isaretini kaldirir.
- Ek: pasta grafiginde solda kesilen uzun etiket ("ETF (endeks fonu)") icin cizim alani genisler.
- Test: test_yahoo_ohlc 11, test_skor_motoru 31, test_ekran 444/444; secim gercek tarayicida dort tabloyla, BBZA mumlari gercek Yahoo verisiyle denendi.
- EK (26.12.2026, Bahri: "Arattim BBZA yok olmus"): BBZA "guvenilir degil" sayilinca Hisseler sayfasinda varsayilan "Yalnizca guvenilir satirlar" suzgeci onu aramada da gizliyordu. Artik aramada guvenilir eslesme yoksa gizli hisse notla gosterilir (search_unreliable); arama yokken gizli kalir. test_ekran 447/447.

## 26.12.2026: 1 Ocak karar calismasi plani guncellendi (Bahri onayladi: "AV icin onerilerini kabul ediyorum")
- (1) "Dunya Endeksi" (MSCI World ETF, EUNL: pencerenin ilk gunu al, bekle) karar calismasinda sekiz yontemle AYNI siralamaya girer. (2) Yontemler onu gecemezse uygulamada acikca gosterilir: Butce Dagilim Stratejileri listesine "Dunya Endeksi" secenegi eklenir. (3) AV deneme portfoyleri (TV'deki gibi, ileriye donuk) karardan SONRA baslar: secilen yontem, MSCI World ve para piyasasi fonu yan yana.
- HUKUM KURALI (sonuclar gorulmeden sabitlendi; ayni gun Bahri'nin itirazi "secim donemi kisa, 2025 ikinci yarisi ve 2026 ilk yarisi da dahil edilseydi orneklem buyurdu" uzerine DEGISTI; onceki sabit bolme 7 secim + 7 sinama penceresiydi): YURUYEN secim/sinama.
  20 pencere (6 ay, 2 ay adim; Mayis 2023 - Aralik 2026; saklanan verinin izin verdigi en erken). Her pencere icin yontem yalniz o pencere baslamadan bitmis pencerelere gore secilir (en az 4), o pencerede Dunya Endeksi ile karsilastirilir: 14 sinama, son secim 17 pencereyle (2026 ilk yarisi dahil).
  Son aday butun pencerelerin en iyisi; varsayilan olmasi icin uc kosul: yuruyen ortalama > endeks, sinamalarin en az yarisinda endeksi gecmis, butun donem ortalamasi > endeks. Yoksa oneri Dunya Endeksi. Ek satirlar: en iyi varlik katkisi cikarilinca getiri, XEON (LU0290358497), iki yari sira korelasyonu.
  SINIRLAR: pencereler ortusur (yaklasik 7 bagimsiz yarim yil); evren bugun listelenen varliklar oldugu icin geriye gidildikce sonuc yontemler LEHINE sapar.
- Hiz: hucreler surec basina bolunur (KARAR_SUREC; varsayilan cekirdek sayisi). Tek ve iki surec sonucu birebir ayni. Zaman asimi 350 dk. Gercek veride sure OLCULMEDI.
- CALISTIRMA (1 Ocak, Neon kotasi yenilendikten sonra): main'den `karar-1` dali ac, simulasyon_karar.py'ye dokunan bir commit push et. `hazir-karar` dali ESKI (maliyet ve hukum yok), KULLANILMAZ.
- Test: test_simulasyon_karar 13; yerel uydurma veriyle uctan uca calistirildi. Gercek calisma ~3.200 simulasyon.

## 26.12.2026: Neon kota uyarisi (25.12 e-postasi) ve gunluk ikinci skor calismasi
- 25.12.2026 18:30'da ikinci "%100 aktarim" e-postasi geldi. Belgeye gore islem askiya alinmali; 26.12 14:50 UTC'ye kadar butun isler okuyup yazabildi. Neden hala acik oldugu BILINMIYOR; yenilenmeye kadar kapanabilir.
- BULUNAN: Skor Hesapla gunde IKI kez tam calisiyordu (05:50 UTC cron-job.org, ~11:15 UTC GitHub'in gecikmeli zamanlayicisi). yedek_gereksiz(): zamanlayici calismasi, skorlar son 12 saatte yazilmissa atlanir; sabahki olmamissa yedek yine calisir. Test: test_skor_yedek.py.
- TAHMIN (yerelde ~20 bayt/satir olculdu): skor calismasi ~30 MB; ayda ~1,9 GB yerine ~1 GB. Karar calismasi fiyat okumasi en cok ~4,4 milyon satir = ~90 MB.
- IZLENECEK IKINCI KOTA: ucretsiz planda ayda 100 CU-saat. Haber Izle 10 dakikada bir calistigi ve Neon 5 dk bostan sonra uyudugu icin veritabani gunde ~13-14,6 saat uyanik; 0,25 CU varsayimiyla ayda ~100-113 CU-saat (TAHMIN). Gercek deger Neon proje sayfasindan okunacak; sinira yakinsa haber araligi 15-20 dakikaya cikarilabilir (Bahri karar verecek).
- KARAR (Bahri, 26.12.2026): haber taramasi 20 dakikada bir. Asil tetik cron-job.org'dadir (Bahri elle degistirir); workflow yedek zamanlamasi */20. 25.12 calisma surelerinden TAHMIN: haber isi ayda ~50-56 CU-saat (once ~100-113); diger isler ve uygulama kullanimi bunun ustune eklenir.
  Uyari kontrol sikligi secenekleri 10/30/60 yerine 20/40/60 (taramanin kati olmayan siklik tutulamaz); eski 10 ve 30 kayitlari okunurken 20 sayilir. BaFin/SEC turu saatin ilk 20 dakikasindaki calismada. Yukaridaki eski "10 dakika" ifadeleri tarihseldir.

## 28.12.2026: Neon kotadan kapandi; her calisma icin hata e-postasi
- 28.12 07:41-08:01 UTC arasinda Neon baglantiyi kesti ("Your account or project has exceeded the quota"); aktarim 5,49 GB idi. Yenilenme 1 Ocak. O zamana kadar uygulama ve butun yukleyiciler veritabanina ulasamaz.
- neon_kota.py: 11 zamanli is, basta kota yoklar; YALNIZ kota mesajinda kalan adimlar atlanir (yesil + uyari satiri). Diger baglanti hatalari eskisi gibi kirmizi. Istisnalar: skor_hesapla (cron-job.org) kota doluyken de hata verir = gunde bir hatirlatma; aylik_temizlik hic atlanmaz (sessizce kacarsa bir ay beklenir).
- Eksik gunler: fiyat_yukle son kayittan 10 gun, fx_yukle 10 gun, kripto_yukle 10 gun geriden yeniden ceker; kota acilinca kendiliginden tamamlanir. RSS haberlerinin bir kismi kalici olarak kacar.
- KARAR CALISMASI SIRASI: once kota acilir, sonra fiyat_yukle aradaki gunleri tamamlar, SONRA calisma baslar (son pencere 31.12.2026'da biter).
- Kullanim (28.12, 7 Aralik'tan beri): 49,52 CU-saat, 5,49 GB aktarim, 907,73 MB depolama. 27.12 calismalarindan Ocak TAHMINI: en az ~63 CU-saat, ~2,5 GB aktarim.
- Ekran (28.12.2026, Bahri onayi): de_i18n.t("acc_err_db") yakalanan hata Neon kotasiysa "acc_err_quota" metnini verir (uc dil, butun sayfalar); baska hatalarda genel mesaj. Giris: hem sayfa acilisinda hem "Giris Yap"ta denendi.

## 1.01.2027: kota yenilendi; depolama %90,8 uyarisi; aylik temizlik zamanlamasi
- Aktarim 1 Ocak'ta sifirlandi (13:48 TRT: 23,45 MB; 0,97 CU-saat). Neon depolama sinirini 1.000 MB sayiyor: 908,39 MB = %90,8 (onceki %84 uyarisi 1,07 GB'a goreydi).
- OLCUM (salt okunur): veritabani 884,1 MB (22 Aralik'tan beri artmiyor); prices dosyasi 486,1 MB + indeks 212,3 MB, 4,45 milyon satir. Satir basina ~52 bayt hesabiyla fiyat verisi ~231 MB tutar: dosyanin icinde ~250 MB yeniden kullanilabilir bos yer (TAHMIN).
- DUZELTME: "1 Ocak'ta ~234 MB acilacak" ifadesi yanlisti; buyuk silme 22 Aralik'ta yapildi. Aylik temizlik yalniz bir aylik eskiyi siler (1 Ocak: 49.563 satir).
- Aylik temizlik 1 Ocak 03:23 UTC'de tetiklenmedi (GitHub zamanlayicisi). Artik ayin 1-3'unde gunde iki deneme.
- 1 Ocak skorlari: kota kapaliyken hisse/ETF fiyatlari gelmedigi icin 5.170 varlik "bayat" (> 7 gun) ve temel puanlar 0; fiyat_yukle (18:10 Berlin) sonrasi ilk skor calismasinda duzelmesi beklenir, KONTROL EDILECEK.

## 1.01.2027: eski fiyat gununde butce onerisi; avro/dolar tokenlari
- BULGU (Bahri): Ana Sayfa onerisi yalniz kripto, son fiyat 23.12.2026. Neden: kota 28-31 Aralik'ta kapaliydi, hisse/ETF fiyatlari gelmedi; 7 gunden eski fiyat suzgecten elenince aday olarak yalniz (hafta sonu da islem goren) kripto kaldi. Reboot ile ilgisi yok.
- `de_optimizasyon.borsa_fiyati_eski`: kripto/doviz disi varliklarin yarisindan fazlasinin fiyati ya da skoru eskiyse oneri yerine `bud_stale` uyarisi (uc dil).
- EUROP (avro sabit parasi) onerinin %40'iydi: STABIL listesinde yoktu. Artik EUR/USD ile baslayan kripto kodlari evrene alinmaz (kripto_yukle.PARA_ON_EK); butce ve simulasyon sorgulari da eler (ertesi yuklemeye kadar beklemez, karar calismasi da etkilenmez). Su an borsada: EUROP, EURCV, USDCV.

## 2.01.2027: karar calismasinin sonucu; Dunya Endeksi varsayilan strateji
- CALISMA (dal karar-1, 1.01.2027 18:31-19:50 UTC, 3.200 simulasyon, 4.663 sn): onceden sabitlenen kuralin uc kosulu da saglanmadi -> oneri Dunya Endeksi. 6 aylik ortalama (20 pencere, stop %1/%2, iki senaryo, 1 EUR + %0,25): dunya_endeksi 7,86; min_varyans -6,15; risk_paritesi -6,47; trend_risk -7,24; maks_sharpe -7,40; esit_agirlik -11,56; kategori_guvenceli -11,67; kuresel -13,85; optima_skor -16,21.
  Yuruyen secim -6,95 / endeks 6,83 (14 sinamanin 1'inde ustun). Maliyetsiz bile yontemler -5,6 ile +1,5 (endeks 8,1). Stop %1-%5'in hepsinde endeks birinci. Ortusmeyen uc grupta (7/7/6 pencere) endeks 7,6-8,1, en iyi yontem -5,1 ile -6,6; 160 (yontem x pencere) karsilastirmanin 2'sinde yontem ustun. Ham csv'den bagimsiz dogrulandi; endeks getirisi Yahoo ile uyusuyor.
  SINIRLAR: ~7 bagimsiz donem, cogunlukla yukselen piyasa; yontemler STOPSUZ denenmedi; evren bugun listelenen varliklar (yontemler lehine sapma).
- FONUN UZUN GECMISI (EUNL, Yahoo, ay sonu, Eylul 2009 - Aralik 2026): 6 ay ort. %6,4, %21'i zararli, en kotu %-14,3; 12 ay %12,8 / %13 / %-13,6; 36 ay zararli donem yok; en derin dusus %-33,6 (23.03.2020). 2000-2002 ve 2008'i kapsamaz.
- KARAR (Bahri, 2.01.2027): Dunya Endeksi varsayilan. `de_optimizasyon.ENDEKS / SIM_YONTEMLER / STRATEJILER / PAYLI`, `_optimize_endeks` (tek fon, tam adet; sinyal/skor/risk/varlik sayisi kullanilmaz). Diger 8 yontem calismadaki siraya gore menude. Simulasyon sayfasi yalniz 8 yontemi calistirir (endeks zaten kiyas satiri). Bu yontem seciliyken varlik sayfalari Trend-Risk sutununu gosterir. Ayarlar'da strateji KAYDETMIS kullanicida kayitli tercih gecerlidir.
- `xetra_takvim.py`: Xetra tatilleri hesapla bulunur (2025 ve 2026 yayimlanan takvimle sinandi). Ana Sayfa'da kapali gunde son/sonraki islem gunu notu; mum grafiginin altinda son 45 gunun hafta ici tatilleri (Bahri: "data eksikligi var").
- SIRADAKI: AV deneme portfoyleri (secilen yontemler, MSCI World, para piyasasi fonu yan yana).

### 2.01.2027: Dunya Endeksi ekrani anlasilir hale getirildi (kullanici bildirimi)
- Tek fonlu yontemde Risk Toleransi ve Max Varlik Sayisi kaydiricilari KAPALI (hesapta zaten kullanilmiyordu); nedeni altinda yazar. Baska strateji secilince acilir, secilen degerler korunur.
- Sutun basligi "Dunya Endeksi %" (diger klasik yontemlerle ayni kalip: yontem adi + %). Deger butce payidir, puan degildir; aciklama basligin ipucunda.
- Tablonun ustunde "tek satir normaldir" kutusu. Sirket sayisi (yaklasik 1.250) iShares sayfasindan, 18.11.2026 tarihli, SABIT METIN: yilda bir elle guncellenir (de_i18n.py bud_idx_tek).

### 2.01.2027: Dengeli Sepet, varsayilan butce 1.000 EUR, "cookie_manager" uyarisi
- **Dengeli Sepet** (`de_optimizasyon.DENGELI`; Bahri'nin onayi): EUNL + 4GLD + XEON, sabit paylar (dunya/altin/para piyasasi): Cok Dusuk 20/20/60, Dusuk 40/20/40, Orta 60/20/20, Yuksek 80/20/0, Cok Yuksek 100/0/0 (= Dunya Endeksi). Tam adet; artan parayla eksik kalan fona birer adet. Varsayilan strateji DEGISMEDI (Dunya Endeksi).
- Gecmis (13.11.2009 - 30.12.2026, Yahoo Xetra kapanisi, yilda bir esitleme, taraf basina %0,25; yillik getiri / en derin dusus / zararla biten 12 aylik donem): %5,0/-8/12; %7,5/-15/8; %9,9/-21/8; %12,3/-27/8; %12,7/-34/13. Ekrandaki sayilar `DENGELI_GECMIS` sabitidir, yilda bir elle guncellenir. Altin 2018 ortasina kadar yilda %4,2, sonra %14,2 getirdi: yakin donem sonucu guzellestiriyor.
- **Varsayilan butce** 500 -> 1.000 EUR (`VARSAYILAN_BUTCE`).
- **"Your app is having trouble loading ... cookie_manager"**: Streamlit, bir bilesen 60 sn icinde yuklenemezse bu kutuyu gosterir. Cerez bileseni her sayfada, giris yapilmisken de yukleniyordu. Artik cerez `st.context.cookies`'ten okunur; bilesen yalniz giris ekraninda ve cerez yazma/silme aninda (20 sn) yuklenir. `_cerez_isi` istegi 20 sn yinelenir. Gercek tarayicida 10 adim denendi: hatirla ile giris, yenileme, cikis, hatirlamadan giris, cikip hemen giris.

### 2.01.2027: tek varlikli varsayilan kaldirildi; Dengeli Sepet 2-9 varlik (Bahri'nin karari)
- **Bahri:** "bu fonun icinde 1250 sirket var denilerek guzellestirilen varlik sonucta bir tek varliktir ... bu mantik degismelidir." Kabul: sepet cesitliligi VARLIK TURU ve satir sayisiyla olculur, fonun icindeki sirket sayisiyla degil. "Tek satir normaldir / 1.250 sirket" kutusu kaldirildi; bir daha eklenmeyecek.
- **Varsayilan strateji:** Dengeli Sepet. Dunya Endeksi menude ikinci sirada, "tek varlik" diye yazar; kaydiricilar yalniz onda kapali.
- **Kural** (`DENGELI_FON`, `DENGELI_PAY`): Risk Toleransi grup paylarini belirler (hisse/altin/savunma: 20/20/60, 40/20/40, 60/20/20, 75/15/10, 90/10/0). Max Varlik Sayisi kac farkli fon olacagini belirler (2-9; en yuksek riskte 6). Giris sirasi: EUNL, XEON, 4GLD, EUNM, EUN5, IQQ6, EUNH, EXSA, IUS3. Hisse grubunda EUNL 6, digerleri 1 agirlik; savunmada esit. ISIN'ler Xetra "allTradableInstruments" (04.01.2027) ile dogrulandi.
- **Kucuk butce:** payi yarim adedin altinda kalan fon eklenmez, siradaki denenir. Hisse ya da altin payi hedeften 10 puandan fazla saparsa ekran uyarir. 1.000 EUR ve 5 varlikta bes risk basamaginin hepsinde bes varlik kuruluyor.
- **Gecmis** (`DENGELI_GECMIS`, `sepet_gecmis.py`; 13.11.2009 - 30.12.2026): Orta, 5 varlik: yilda %9,5 / en derin dusus %22 / zararla biten 12 ay %9. Dunya Endeksi tek basina %12,7 / %34 / %13. Varlik sayisini 3'un ustune cikarmak sonucu iyilestirmedi (Orta: 3 varlik %9,9 / %21 / %8); farki grup paylari yaratiyor. Paylar geriye donuk eniyilenmedi, yuvarlak sayilardir.

### 2.01.2027: oneri listesinde yalniz AL sinyalli varlik (Bahri'nin karari)
- **Bahri:** "onerilen dagilim aslinda en cok AL onerileri olan varliklardan olusan bir sepettir ... SAT veya TUT'ulmasi onerilen varliklarin bulunmasi cok tuhaf degil mi?" Kabul: liste "bugun alinacaklar"dir. Kural Dengeli Sepet ve Dunya Endeksi'ne kondu; Maksimum Sharpe, Risk Paritesi, Minimum Varyans, Esit Agirlik ve Trend-Risk zaten yalniz AL secer. ACIK: Kategorik, Optimal ve Saf Optima TUT onerebiliyor (degistirilmedi, soruldu).
- **Kural:** grubunda (hisse/altin/savunma) AL veren fon yoksa grubun payi XEON'da, o da AL degilse nakitte bekler; ekranda "Bekleyen" kutusu. Yerine ayni gruptan ya da siradaki AL veren fon girer. Alinan fon sinyal yuzunden SATILMAZ. Dunya Endeksi fonu AL degilse oneri yok.
- **Neden satis kurali yok (Orta, 5 varlik, 2009-2026):** sinyalsiz al-tut yilda %9,5 / dusus 22; SAT'ta ayda bir cikmak %7,5 / 17; her gun cikmak -%0,4 / 31 (masrafsiz %6,0).
- **Kuralin bedeli (her ay baslayan 190 deneme, 12 ay):** Orta: sinyalsiz %9,1, zararla biten %11; yalniz AL + bekleme %7,9, %16. Beklenen grup ortanca 2 ayda AL veriyor. Bekleme olmadan (AL vermeyenin payi yil boyu nakitte) yillik %6,0.
- `DENGELI_GECMIS` artik bu kuralin sonucudur (12 ay ortalama %, zararla biten %, en kotu kayip %); `sepet_gecmis.py` ekranla ayni `_dengeli_hedef` islevini kullanir.
- **Ek (ayni gun):** kural Optimal Dagilim, Kategorik Dagilim, Saf Optima'ya ve Trend-Risk'in nakit dolgusuna da kondu (`skor_havuzu`, `_nakit_yedek`). On stratejinin hicbiri AL disinda varlik onermez; test_de_optimizasyon ve test_ekran bunu denetler. 1.01.2027 calismasi bu uc yontemin ESKI (TUT alabilen) halidir; ekranda yazar.
- **SAT sinyalinin anlami (ayni fonlar, 2009-2026):** SAT'in ilk gununden sonra dip garantisi yok: 1 ay icinde denemelerin %15-25'inde, 6 ay icinde %31-50'sinde fiyat %5'ten fazla daha dustu. Ortalama getiri SAT'tan sonra AL'dan sonrakinden dusuk CIKMADI (EUNL 6 ay: 8,6 / 5,5); yani sinyal bu fonlarda yonu iyi ayirt etmiyor. Hisselerde sinanmadi.

### 2.01.2027: AL VE TUT calismasi (simulasyon_tut.py; run 53297737695, gecici dal karar-tut)
- **Neden:** Bahri'nin amaci ilk acilista en karli yontemin onermesi. 1.01.2027 calismasi yontemleri %1-%5 zarar-kes ile sinadi; ekrandaki oneride stop yok. Ayrica o calismanin ayari Yuksek risk / 10 varlikti, ekrana yanlislikla "Orta, 5 varlik" yazilmisti (duzeltildi).
- **Ayar:** her ay baslayan 6 ay (39) ve 12 ay (33) pencere, Mayis 2023 - Aralik 2026; Orta, 5 varlik, 10.000 EUR, 1 EUR + %0,25; yalniz AL; satis yok.
- **12 ay ortalama / en kotu / sepeti gecme %:** trend_risk 19,2 / -12,7 / 52; esit_agirlik 18,6 / -56,3 / 42; dunya_endeksi 16,8 / 3,9 / 61; maks_sharpe 15,3 / -3,4 / 42; risk_paritesi 15,1 / -7,5 / 33; dengeli_sepet 14,9 / 7,7; min_varyans 12,2 / 0,8 / 30; kuresel 8,7 / -11,6 / 18; optima_skor 7,7 / -32,7 / 33; kategori_guvenceli 3,2 / -19,7 / 9; para piyasasi 2,6.
- **Karar (kural onceden sabitti):** hicbir yontem dort kosulun hepsini saglamadi (%60 kosulu) -> varsayilan Dengeli Sepet. Dunya Endeksi kosullari sagliyor ama tek varlik oldugu icin aday degil (Bahri). En iyi 3 pencere cikarilinca: trend_risk 14,4, sepet 14,0.
- Menudeki yontem sirasi bu calismaya gore yenilendi. Gecici dal birlestirilmez.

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

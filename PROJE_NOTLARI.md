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

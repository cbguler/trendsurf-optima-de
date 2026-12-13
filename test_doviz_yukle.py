"""Doviz varligi (XXX/EUR: 1 birim XXX'in avro fiyati) testleri: saf fonksiyonlar + yerel Postgres (EKRAN_TEST_DSN, ekran_test_verisi.py ile yuklenmis)."""
import datetime as dt
import inspect
import os
import sys

import pandas as pd
import psycopg2

import doviz_yukle as D
import evren_yukle
import fiyat_yukle
import kripto_yukle
import skor_hesapla as SH

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# ---- saf fonksiyonlar
ids = [D.kimlik(p) for p in D.PARALAR]
ok(len(set(ids)) == len(D.PARALAR) == 11 and min(ids) > 2_000_000_000 and max(ids) < 2_147_483_647, "11 para birimi, kimlikler benzersiz ve kripto/Xetra araliklarindan ayri, integer sinirinda")
ok(D.ad("USD") == "USD/EUR" and D.mnemonic("USD") == "USDEUR", "ad ve mnemonic: USD/EUR, USDEUR")
ok(D.yahoo_sembol("USDEUR") == "EURUSD=X" and D.yahoo_sembol("jpyeur") == "EURJPY=X" and D.para_kodu("AUDEUR") == "AUD", "Yahoo sembolu: USDEUR -> EURUSD=X (standart cift); para kodu")
ok(all(D.yahoo_sembol(x) is None for x in ("BTC", "XXXEUR", "USDTRY", "", None, "TRYEUR", "EURUSD")), "liste disi, EUR olmayan ve bos semboller Yahoo'ya gonderilmez (eski EURUSD yonu da)")
sat = D.enstruman_satirlari(dt.date(2026, 12, 13))
ok(all(s[4] == "FX" and s[1] == f"FX{s[2][:3]}EUR" and s[6] == "EUR" and s[2][:3] in D.PARALAR for s in sat) and len({s[1] for s in sat}) == 11, "enstruman satirlari: tur FX, isin benzersiz, currency = EUR")
ok(all(("'FX'" in inspect.getsource(m)) for m in (evren_yukle, fiyat_yukle, kripto_yukle)), "evren/fiyat/kripto yukleyicileri FX'i tanir (evren ve fiyat yukleyici FX'e dokunmaz, kripto kisit listesi FX icerir)")

# ---- veritabani
dsn = os.environ.get("EKRAN_TEST_DSN", "")
if not dsn:
    print("EKRAN_TEST_DSN yok: veritabani testleri atlandi")
else:
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    cur.execute("select count(*) from instruments where instrument_type = 'FX'")
    ok(cur.fetchone()[0] == 11, "test verisinde 11 FX enstrumani var")
    n1, f1 = D.yaz(cur)
    ok(n1 == 11 and f1 == 0, f"ikinci calisma idempotent: fiyat degisikligi yok ({f1})")
    cur.execute("select max(d) from prices where instrument_id = %s", (D.kimlik("USD"),))
    son = cur.fetchone()[0]
    cur.execute("select rate from fx_rates where currency='USD' and d=%s", (son,))
    eski = cur.fetchone()[0]
    cur.execute("update fx_rates set rate = rate * 1.01 where currency='USD' and d=%s", (son,))
    _, f2 = D.yaz(cur)
    cur.execute("select close from prices where instrument_id=%s and d=%s", (D.kimlik("USD"), son))
    yeni = cur.fetchone()[0]
    ok(f2 == 1 and abs(yeni - 1.0 / (eski * 1.01)) < 1e-5, f"ECB duzeltmesi son gunde yansir, fiyat = 1/kur ({f2} satir guncellendi)")
    cur.execute("delete from prices where instrument_id=%s and d > %s", (D.kimlik("USD"), son - dt.timedelta(days=6)))
    silinen = cur.rowcount
    _, f3 = D.yaz(cur)
    ok(silinen > 0 and f3 == silinen, f"eksik kalan son gunler artimli calismada geri yazilir ({silinen} silindi, {f3} yazildi)")
    # eski yon (fiyat = kur) kayitlari: tum gecmis 1/kur olarak yeniden yazilir; yeni yonde artimli kalir
    cur.execute("update prices set close = (select rate from fx_rates f where f.currency = 'USD' and f.d = prices.d)::real where instrument_id = %s", (D.kimlik("USD"),))
    cur.execute("select count(*) from prices where instrument_id = %s", (D.kimlik("USD"),))
    toplam_usd = cur.fetchone()[0]
    _, f4 = D.yaz(cur)
    cur.execute("select count(*) from prices p join fx_rates f on f.currency = 'USD' and f.d = p.d where p.instrument_id = %s and abs(p.close - 1.0 / f.rate) < 1e-5", (D.kimlik("USD"),))
    ok(f4 >= toplam_usd and cur.fetchone()[0] == toplam_usd, f"eski yon (fiyat = kur) algilanir ve tum gecmis 1/kur olarak yeniden yazilir ({f4} satir)")
    _, f5 = D.yaz(cur)
    ok(f5 == 0, "gecis sonrasi tekrar calisma idempotent")
    cur.execute("select count(*) from prices where instrument_id = %s and volume is not null", (D.kimlik("USD"),))
    ok(cur.fetchone()[0] == 0, "doviz fiyatlarinda hacim yok (NULL)")
    try:
        cur.execute("insert into instruments (instrument_id, isin, name, instrument_type, status, currency, first_seen, last_seen) values (1999999999,'X','x','XX','x','EUR',now(),now())")
        ok(False, "gecersiz tur reddedilmeli")
    except psycopg2.Error:
        conn.rollback()
        ok(True, "gecersiz enstruman turu hala reddedilir (kisit FX'i ekledi, gevsetmedi)")
    conn.rollback()
    # skor: FX'ler diger turlerle birlikte hesaplanir; sonuc 0-100 ve sinyal gecerli
    cur = conn.cursor()
    sonuc, hata = SH.hesapla_hepsi(cur)
    fx = [r for r in sonuc if r["instrument_id"] in set(ids)]
    ok(hata == 0 and len(fx) == 11 and all(r["durum"] == "ok" for r in fx), f"11 doviz de skorlanir ({len(fx)}), hata yok")
    ok(all(0 <= r["skor"] <= 100 and r["sinyal"] in ("AL", "SAT", "TUT_IZLE") for r in fx), "doviz skorlari 0-100, sinyal gecerli")
    ok(all(r["hacim_trendi"] == "YOK" and r["temel_var"] is False if "temel_var" in r else True for r in fx), "hacim yok -> hacim trendi YOK; temel veri yok")
    ok(SH.TURLER.get(D.kimlik("USD")) == "FX", "volatilite grubu: FX kendi grubunda (hisse/ETF ile karismaz)")
    conn.close()

print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
sys.exit(0 if all(SONUC) else 1)

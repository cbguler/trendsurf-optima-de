# -*- coding: utf-8 -*-
"""Doviz varligi: ECB gunluk referans kurlarini (fx_rates) EUR/XXX enstrumanlari olarak `instruments` + `prices` tablolarina yansitir.

Neden ayri enstruman: Optima Skor, sinyal, liste ve grafik altyapisi `instruments` + `prices` + `scores` uzerinde calisir (kripto ile ayni yol). Doviz
ayri bir veri kaynagi eklemez: fiyat = ECB'nin yayimladigi kur (1 EUR = `rate` yabanci para); hicbir kur uretilmez, capraz kur hesaplanmaz.
  * Liste (Bahri karari, 13.12.2026; TV listesinin EUR karsiligi): USD, GBP, CHF, JPY, AUD, CAD, NZD, NOK, SEK, DKK, CNY.
  * Kimlik: ID_TABAN + sira (sabit; Xetra kimlikleri ve kripto (2.000.000.000+) ile cakismaz). Tur 'FX', mnemonic 'EURUSD', ad 'EUR/USD',
    currency = kotasyon para birimi (fiyat 1 EUR'nun o paradaki degeridir), isin = 'FXEUR' + para (benzersiz anahtar; gercek ISIN degildir).
  * Hacim yoktur (NULL): skor motoru hacim duzeltmesini 'YOK' sayar. Fiyat satiri yalniz ECB'nin yayimladigi gunler icindir (hafta sonu yok).
  * Idempotent: ilk calismada saklama penceresindeki (10 yil) tum gecmis, sonrakilerde son kayitli gunden 10 gun geriden itibaren yazilir.
Mum (OHLC) verisi veritabanina YAZILMAZ; ekran secilen paritede Yahoo'dan (EURUSD=X) anlik ceker.
fx_yukle.py her ECB yuklemesinden sonra `yaz` cagirir."""
import datetime as dt

from saklama import kesim_tarihi

PARALAR = ("USD", "GBP", "CHF", "JPY", "AUD", "CAD", "NZD", "NOK", "SEK", "DKK", "CNY")
ID_TABAN = 2_100_000_000
GERI_GUN = 10
TURLER = "('CS','ETF','ETC','ETN','CRYPTO','FX')"


def kimlik(para):
    return ID_TABAN + PARALAR.index(para) + 1


def mnemonic(para):
    return "EUR" + para


def ad(para):
    return f"EUR/{para}"


def yahoo_sembol(mnem):
    """EURUSD -> EURUSD=X (Yahoo doviz sembolu). Yalniz 6 harfli EUR cifti kabul edilir; degilse None."""
    m = (mnem or "").upper()
    return m + "=X" if len(m) == 6 and m.startswith("EUR") and m[3:] in PARALAR else None


def yahoo_sembolu_mu(mnem):
    return yahoo_sembol(mnem) is not None


def enstruman_satirlari(bugun):
    return [(kimlik(p), f"FXEUR{p}", mnemonic(p), ad(p), "FX", "trading", p, "EU", True, bugun, bugun) for p in PARALAR]


SEMA_SQL = f"""
alter table instruments drop constraint if exists instruments_instrument_type_check;
alter table instruments add constraint instruments_instrument_type_check check (instrument_type in {TURLER});
"""


def yaz(cur, bugun=None):
    """instruments (FX) + prices (ECB kurlari). Tablolar yoksa (ornegin yalniz kur yuklenen ortam) bir sey yapmaz ve (0, 0) dondurur.
    Cagiran commit eder. Dondurur: (enstruman_sayisi, yazilan_fiyat_satiri)."""
    cur.execute("select to_regclass('instruments') is not null and to_regclass('prices') is not null")
    if not cur.fetchone()[0]:
        return 0, 0
    from psycopg2.extras import execute_values
    bugun = bugun or dt.datetime.now(dt.timezone.utc).date()
    cur.execute(SEMA_SQL)
    execute_values(cur, "insert into instruments (instrument_id, isin, mnemonic, name, instrument_type, status, currency, country, listed, first_seen, last_seen) "
                        "values %s on conflict (instrument_id) do update set name = excluded.name, mnemonic = excluded.mnemonic, currency = excluded.currency, "
                        "status = 'trading', listed = true, last_seen = excluded.last_seen, updated_at = now()", enstruman_satirlari(bugun))
    cur.execute("select instrument_id, max(d) from prices where instrument_id between %s and %s group by 1", (ID_TABAN + 1, ID_TABAN + len(PARALAR)))
    son = dict(cur.fetchall())
    kesim = kesim_tarihi(bugun)
    toplam = 0
    for p in PARALAR:
        iid = kimlik(p)
        esik = max(kesim, son[iid] - dt.timedelta(days=GERI_GUN)) if iid in son else kesim
        cur.execute("insert into prices (instrument_id, d, close, volume) select %s, d, rate, null from fx_rates where currency = %s and d >= %s "
                    "on conflict (instrument_id, d) do update set close = excluded.close where prices.close is distinct from excluded.close", (iid, p, esik))
        toplam += cur.rowcount
    return len(PARALAR), toplam

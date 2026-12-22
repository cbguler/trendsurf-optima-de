# -*- coding: utf-8 -*-
"""Doviz varligi: ECB gunluk referans kurlarini (fx_rates) XXX/EUR enstrumanlari ("1 birim XXX'in avro fiyati") olarak `instruments` + `prices` tablolarina yansitir.

Neden ayri enstruman: Optima Skor, sinyal, liste ve grafik altyapisi `instruments` + `prices` + `scores` uzerinde calisir (kripto ile ayni yol). Doviz
ayri bir veri kaynagi eklemez: ECB kuru 1 EUR = `rate` XXX oldugundan fiyat = 1 / rate (1 birim XXX kac EUR; TV'deki USD/TRY mantigi). Yon onemlidir:
    XXX'i satin alan icin deger XXX/EUR yukselince artar; skor, sinyal ve grafik bu seriden hesaplanir (13.12.2026'da EUR/XXX'ten duzeltildi). Kur uretilmez, capraz kur yoktur.
  * Liste (Bahri karari, 13.12.2026; TV listesinin EUR karsiligi): USD, GBP, CHF, JPY, AUD, CAD, NZD, NOK, SEK, DKK, CNY.
  * Kimlik: ID_TABAN + sira (sabit; Xetra kimlikleri ve kripto (2.000.000.000+) ile cakismaz). Tur 'FX', mnemonic 'USDEUR', ad 'USD/EUR',
    currency = 'EUR' (fiyat avro cinsindendir), isin = 'FX' + para + 'EUR' (benzersiz anahtar; gercek ISIN degildir).
  * Hacim yoktur (NULL): skor motoru hacim duzeltmesini 'YOK' sayar. Fiyat satiri yalniz ECB'nin yayimladigi gunler icindir (hafta sonu yok).
  * Idempotent: ilk calismada saklama penceresindeki (saklama.py) tum gecmis, sonrakilerde son kayitli gunden 10 gun geriden itibaren yazilir.
Mum (OHLC) verisi veritabanina YAZILMAZ; ekran secilen paritede Yahoo'dan EURUSD=X (Yahoo'nun standart cifti) ceker ve 1/x ile USD/EUR yonune cevirir.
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
    return para + "EUR"


def ad(para):
    return f"{para}/EUR"


def para_kodu(mnem):
    """USDEUR -> USD; doviz mnemonic'i degilse None."""
    m = (mnem or "").upper()
    return m[:3] if len(m) == 6 and m.endswith("EUR") and m[:3] in PARALAR else None


def yahoo_sembol(mnem):
    """USDEUR -> EURUSD=X (Yahoo'nun standart doviz sembolu; yonu ters, ekran 1/x ile cevirir). Doviz mnemonic'i degilse None."""
    p = para_kodu(mnem)
    return f"EUR{p}=X" if p else None


def yahoo_sembolu_mu(mnem):
    return yahoo_sembol(mnem) is not None


def enstruman_satirlari(bugun):
    return [(kimlik(p), f"FX{p}EUR", mnemonic(p), ad(p), "FX", "trading", "EUR", "EU", True, bugun, bugun) for p in PARALAR]


SEMA_SQL = f"""
alter table instruments drop constraint if exists instruments_instrument_type_check;
alter table instruments add constraint instruments_instrument_type_check check (instrument_type in {TURLER});
"""


def _eski_yon(cur, iid, para, gun):
    """Kayitli son fiyat kura (EUR/XXX) mi 1/kur'a (XXX/EUR) mi daha yakin? Kura yakinsa eski yon: gecmis yeniden yazilmali."""
    cur.execute("select p.close, f.rate from prices p join fx_rates f on f.d = p.d and f.currency = %s where p.instrument_id = %s and p.d = %s", (para, iid, gun))
    r = cur.fetchone()
    if not r or not r[1] or float(r[1]) <= 0:
        return False
    kapanis, kur = float(r[0]), float(r[1])
    return abs(kapanis - kur) < abs(kapanis - 1.0 / kur)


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
                        "values %s on conflict (instrument_id) do update set isin = excluded.isin, name = excluded.name, mnemonic = excluded.mnemonic, currency = excluded.currency, "
                        "status = 'trading', listed = true, last_seen = excluded.last_seen, updated_at = now()", enstruman_satirlari(bugun))
    cur.execute("select instrument_id, max(d) from prices where instrument_id between %s and %s group by 1", (ID_TABAN + 1, ID_TABAN + len(PARALAR)))
    son = dict(cur.fetchall())
    kesim = kesim_tarihi(bugun)
    toplam = 0
    for p in PARALAR:
        iid = kimlik(p)
        esik = max(kesim, son[iid] - dt.timedelta(days=GERI_GUN)) if iid in son else kesim
        if iid in son and _eski_yon(cur, iid, p, son[iid]):      # 13.12.2026 oncesi: fiyat kurdu (EUR/XXX); tum gecmis XXX/EUR olarak yeniden yazilir
            esik = kesim
        cur.execute("insert into prices (instrument_id, d, close, volume) select %s, d, (1.0 / rate)::real, null from fx_rates where currency = %s and rate > 0 and d >= %s "
                    "on conflict (instrument_id, d) do update set close = excluded.close where prices.close is distinct from excluded.close", (iid, p, esik))
        toplam += cur.rowcount
    return len(PARALAR), toplam

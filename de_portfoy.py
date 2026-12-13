# -*- coding: utf-8 -*-
"""Portfoyum (1. asama: pozisyonlar). Kullanici basina pozisyon satirlari (her alim bir satir, Turkiye'deki gibi) app_portfolio tablosunda tutulur;
tablo de_auth.SEMA_SQL ile kurulur, kullanici silinince satirlari da silinir. Tum tutarlar avro (EUR): birim maliyet kullanicidan EUR olarak alinir.
Yazma islemleri her zaman user_id ile sinirlidir (baska kullanicinin satiri okunmaz/degistirilmez/silinmez). Streamlit'e bagimli degildir."""
import datetime as dt
import re
from decimal import Decimal, InvalidOperation

import pandas as pd

import de_auth as A

VARLIK_SQL = """
select i.instrument_id, i.mnemonic, i.name, i.instrument_type as tur, i.currency, px.d as fiyat_tarihi,
       case when i.instrument_type = 'FX' then 1.0 / px.close
            when i.instrument_type = 'CRYPTO' or i.currency = 'EUR' then px.close
            else px.close / fp.rate end as price_eur
from instruments i
join lateral (select d, close from prices where instrument_id = i.instrument_id and close > 0 order by d desc limit 1) px on true
left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.d order by r.d desc limit 1) fp on true
where i.listed and (i.instrument_type in ('FX', 'CRYPTO') or i.currency = 'EUR' or fp.rate is not null)
order by i.instrument_type, i.name
"""

LISTE_SQL = """
select id, instrument_id, quantity::float8 as quantity, unit_cost_eur::float8 as unit_cost_eur, purchase_date, note, created_at
from app_portfolio where user_id = %s order by purchase_date, id
"""


def varliklar(url) -> pd.DataFrame:
    """Portfoye eklenebilecek, fiyati olan tum enstrumanlar (EUR fiyatiyla). Salt okunur."""
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute(VARLIK_SQL)
        d = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    finally:
        conn.close()
    d["price_eur"] = d["price_eur"].astype(float)
    return d


def sayi_oku(metin, dil="tr"):
    """Kullanici girdisini ondalik sayiya cevirir; gecersiz/bos -> None. tr/de: nokta binlik, virgul ondalik ('1.234,5' -> 1234.5; tek noktali '2.5' ondalik, tam uc haneli '3.325' binliktir);
    en: virgul binlik, nokta ondalik. Bilimsel gosterim ve isaretler kabul edilmez."""
    if metin is None:
        return None
    s = str(metin).strip().replace(" ", "")
    if not s or not re.fullmatch(r"[0-9.,]+", s):
        return None
    if dil == "en":
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1 or re.fullmatch(r"[1-9][0-9]{0,2}\.[0-9]{3}", s):
        s = s.replace(".", "")           # '1.234.567' ve '3.325' binlik ayiracidir (Turkce/Almanca yazimi); '2.5', '0.001' ondalik kalir
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    return float(v) if v.is_finite() else None


def dogrula(adet, maliyet, tarih, bugun=None):
    """None = gecerli; aksi halde hata kodu: 'adet', 'maliyet', 'tarih'."""
    bugun = bugun or dt.date.today()
    if adet is None or not adet > 0 or adet > 1e15:
        return "adet"
    if maliyet is None or maliyet < 0 or maliyet > 1e15:
        return "maliyet"
    if not isinstance(tarih, dt.date) or tarih > bugun or tarih < dt.date(1990, 1, 1):
        return "tarih"
    return None


def listele(url, kullanici_id) -> pd.DataFrame:
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        cur = conn.cursor()
        cur.execute(LISTE_SQL, (int(kullanici_id),))
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    finally:
        conn.close()


def ekle(url, kullanici_id, instrument_id, adet, maliyet, tarih, not_=""):
    """Dondurur: yeni satir kimligi; gecersiz girdide ValueError('adet'|'maliyet'|'tarih')."""
    h = dogrula(adet, maliyet, tarih)
    if h:
        raise ValueError(h)
    r = A._calistir(url, "insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date, note) values (%s, %s, %s, %s, %s, %s) returning id",
                    (int(kullanici_id), int(instrument_id), adet, maliyet, tarih, (not_ or "").strip()[:200] or None), "bir")
    return r["id"]


def guncelle(url, kullanici_id, satir_id, adet, maliyet, tarih, not_=""):
    """True: guncellendi; False: bu kullanicinin boyle bir satiri yok."""
    h = dogrula(adet, maliyet, tarih)
    if h:
        raise ValueError(h)
    r = A._calistir(url, "update app_portfolio set quantity = %s, unit_cost_eur = %s, purchase_date = %s, note = %s where id = %s and user_id = %s returning id",
                    (adet, maliyet, tarih, (not_ or "").strip()[:200] or None, int(satir_id), int(kullanici_id)), "bir")
    return r is not None


def sil(url, kullanici_id, satir_id):
    r = A._calistir(url, "delete from app_portfolio where id = %s and user_id = %s returning id", (int(satir_id), int(kullanici_id)), "bir")
    return r is not None


def degerle(poz: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    """Pozisyonlara guncel fiyat ve tutarlar ekler: maliyet = adet x birim maliyet, deger = adet x guncel EUR fiyat, kz = deger - maliyet, kz_pct.
    Fiyati bulunamayan (listeden cikmis) enstrumanda guncel/deger/kz NaN kalir."""
    if poz.empty:
        return poz.assign(mnemonic=None, name=None, tur=None, currency=None, price_eur=None, fiyat_tarihi=None, maliyet=None, deger=None, kz=None, kz_pct=None)
    d = poz.merge(var[["instrument_id", "mnemonic", "name", "tur", "currency", "price_eur", "fiyat_tarihi"]], on="instrument_id", how="left")
    d["maliyet"] = d["quantity"] * d["unit_cost_eur"]
    d["deger"] = d["quantity"] * d["price_eur"]
    d["kz"] = d["deger"] - d["maliyet"]
    d["kz_pct"] = (d["deger"] / d["maliyet"].where(d["maliyet"] > 0) - 1) * 100
    return d

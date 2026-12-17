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
select i.instrument_id, i.isin, i.mnemonic, i.name, i.instrument_type as tur, i.currency, px.d as fiyat_tarihi, px.d as price_date, px.close as price_raw,
       case when i.instrument_type = 'CRYPTO' or i.currency = 'EUR' then px.close
            else px.close / fp.rate end as price_eur
from instruments i
join lateral (select d, close from prices where instrument_id = i.instrument_id and close > 0 order by d desc limit 1) px on true
left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.d order by r.d desc limit 1) fp on true
where i.listed and (i.instrument_type = 'CRYPTO' or i.currency = 'EUR' or fp.rate is not null)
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


# ---------------------------------------------------------------- satislar (gerceklesen K/Z muhasebesi)
# Turkiye'deki gibi: satis kalici bir kayittir (app_sales); acik pozisyon (lot) kismen/tamamen azalir. Komisyon ve vergi ORAN degil, araci kurumun
# dekontundaki GERCEK EUR tutaridir (kullanici girer; varsayilan 0). Net K/Z = (satis fiyati - alis maliyeti) x adet - komisyon - vergi.
SATIS_SUTUNLAR = ["id", "instrument_id", "mnemonic", "name", "tur", "quantity", "buy_price_eur", "buy_date", "sell_price_eur", "sell_date", "fee_eur", "tax_eur", "gross_pl", "net_pl", "note"]
SATIS_SQL = ("select id, instrument_id, mnemonic, name, tur, quantity::float8, buy_price_eur::float8, buy_date, sell_price_eur::float8, sell_date, "
             "fee_eur::float8, tax_eur::float8, gross_pl::float8, net_pl::float8, note from app_sales where user_id = %s order by sell_date desc, id desc")


def satis_dogrula(adet, fiyat, tarih, komisyon, vergi, eldeki, alis_tarihi=None, bugun=None):
    """None = gecerli; aksi halde hata kodu: 'adet', 'fiyat', 'tarih', 'komisyon', 'vergi'. Satis tarihi bugunden ileri ve alis tarihinden once olamaz."""
    bugun = bugun or dt.date.today()
    if adet is None or not adet > 0 or adet > eldeki * (1 + 1e-9) + 1e-12:
        return "adet"
    if fiyat is None or fiyat < 0 or fiyat > 1e15:
        return "fiyat"
    if not isinstance(tarih, dt.date) or tarih > bugun or (alis_tarihi is not None and tarih < alis_tarihi):
        return "tarih"
    if komisyon is None or komisyon < 0 or komisyon > 1e15:
        return "komisyon"
    if vergi is None or vergi < 0 or vergi > 1e15:
        return "vergi"
    return None


def satis_hesapla(adet, alis, satis, komisyon, vergi):
    """(brut, net, alis_tutari, satis_tutari): brut = (satis - alis) x adet; net = brut - komisyon - vergi (2 ondalik)."""
    alis_t, satis_t = adet * alis, adet * satis
    brut = satis_t - alis_t
    return round(brut, 2), round(brut - komisyon - vergi, 2), round(alis_t, 2), round(satis_t, 2)


def sat(url, kullanici_id, satir_id, adet, fiyat, tarih, komisyon=0.0, vergi=0.0, not_="", kimlik=None):
    """Bir pozisyondan (kismen/tamamen) satis yapar: tek islemde satis kaydi eklenir, pozisyon azaltilir ya da (hepsi satildiysa) silinir.
    `kimlik`: {'mnemonic','name','tur'} (enstruman listeden cikarsa bile kayit okunabilsin diye saklanir).
    Dondurur {'ok': True, 'brut', 'net', 'sale_id'} ya da {'ok': False, 'hata': kod} (kodlar: bulunamadi, adet, fiyat, tarih, komisyon, vergi)."""
    conn = A._baglan(url)
    try:
        cur = conn.cursor()
        cur.execute("select instrument_id, quantity::float8, unit_cost_eur::float8, purchase_date from app_portfolio where id = %s and user_id = %s for update",
                    (int(satir_id), int(kullanici_id)))
        r = cur.fetchone()
        if not r:
            conn.rollback(); return {"ok": False, "hata": "bulunamadi"}
        iid, eldeki, maliyet, alis_t = r
        h = satis_dogrula(adet, fiyat, tarih, komisyon, vergi, eldeki, alis_t)
        if h:
            conn.rollback(); return {"ok": False, "hata": h}
        adet = min(adet, eldeki)
        brut, net, _a, _s = satis_hesapla(adet, maliyet, fiyat, komisyon, vergi)
        kimlik = kimlik or {}
        cur.execute("insert into app_sales (user_id, instrument_id, mnemonic, name, tur, quantity, buy_price_eur, buy_date, sell_price_eur, sell_date, fee_eur, tax_eur, gross_pl, net_pl, note) "
                    "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id",
                    (int(kullanici_id), iid, kimlik.get("mnemonic"), kimlik.get("name"), kimlik.get("tur"), adet, maliyet, alis_t, fiyat, tarih,
                     round(komisyon, 2), round(vergi, 2), brut, net, (not_ or "").strip()[:200] or None))
        sale_id = cur.fetchone()[0]
        kalan = round(eldeki - adet, 10)
        if kalan <= 1e-9:
            cur.execute("delete from app_portfolio where id = %s and user_id = %s", (int(satir_id), int(kullanici_id)))
        else:
            cur.execute("update app_portfolio set quantity = %s where id = %s and user_id = %s", (kalan, int(satir_id), int(kullanici_id)))
        conn.commit()
        return {"ok": True, "brut": brut, "net": net, "sale_id": sale_id}
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()


def satislar(url, kullanici_id) -> pd.DataFrame:
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        cur = conn.cursor()
        cur.execute(SATIS_SQL, (int(kullanici_id),))
        return pd.DataFrame(cur.fetchall(), columns=SATIS_SUTUNLAR)
    finally:
        conn.close()


def satis_sil(url, kullanici_id, sale_id, geri_ac=False):
    """Satis kaydini siler. geri_ac=True: satilan miktar, satistaki alis fiyati/tarihiyle YENI bir acik pozisyon (lot) olarak geri eklenir (yanlislikla satisi geri almak icin);
    False: yalniz muhasebe kaydi silinir. Dondurur True/False (kayit bu kullaniciya ait degil / yok)."""
    conn = A._baglan(url)
    try:
        cur = conn.cursor()
        cur.execute("select instrument_id, quantity, buy_price_eur, buy_date, note from app_sales where id = %s and user_id = %s for update", (int(sale_id), int(kullanici_id)))
        r = cur.fetchone()
        if not r:
            conn.rollback(); return False
        if geri_ac and r[0] is not None:
            cur.execute("insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date, note) values (%s,%s,%s,%s,%s,%s)", (int(kullanici_id), r[0], r[1], r[2], r[3], r[4]))
        cur.execute("delete from app_sales where id = %s and user_id = %s", (int(sale_id), int(kullanici_id)))
        conn.commit()
        return True
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()


def tarih_ozeti(df, bas=None, bit=None):
    """Tarih araligindaki (dahil) satislarin ozeti: {'islem','brut','komisyon','vergi','net'}."""
    if df.empty:
        return {"islem": 0, "brut": 0.0, "komisyon": 0.0, "vergi": 0.0, "net": 0.0}
    d = df
    if bas:
        d = d[d["sell_date"] >= bas]
    if bit:
        d = d[d["sell_date"] <= bit]
    return {"islem": int(len(d)), "brut": round(float(d["gross_pl"].sum()), 2), "komisyon": round(float(d["fee_eur"].sum()), 2),
            "vergi": round(float(d["tax_eur"].sum()), 2), "net": round(float(d["net_pl"].sum()), 2)}


def donem_ozeti(df, bicim):
    """Ay ('%Y-%m') ya da yil ('%Y') bazinda: donem, islem sayisi, komisyon, vergi, islem tutari (adet x satis fiyati), net K/Z; en yeni donem ustte."""
    kolonlar = ["donem", "islem", "komisyon", "vergi", "tutar", "net"]
    if df.empty:
        return pd.DataFrame(columns=kolonlar)
    d = df.copy()
    d["donem"] = pd.to_datetime(d["sell_date"]).dt.strftime(bicim)
    d["tutar"] = d["quantity"] * d["sell_price_eur"]
    o = d.groupby("donem").agg(islem=("net_pl", "count"), komisyon=("fee_eur", "sum"), vergi=("tax_eur", "sum"), tutar=("tutar", "sum"), net=("net_pl", "sum")).reset_index()
    for k in ("komisyon", "vergi", "tutar", "net"):
        o[k] = o[k].round(2)
    return o.sort_values("donem", ascending=False).reset_index(drop=True)[kolonlar]


# ---------------------------------------------------------------- sermaye ve nakit (para yatirma / cekme defteri)
# Sermaye sabit bir sayi degil, zamanla eklenip cikarilan bir hareket defteridir (Turkiye ile ayni tasarim). Nakit TURETILIR (kayitli bir bakiye yoktur):
# nakit = yatirilan - cekilen - TUM alimlarin maliyeti (acik pozisyonlar + satilmis olanlar) + satislardan net gelen tutar. Bilincli olarak negatife dusebilir
# (kayitsiz bir para yatirma olabilir; gercek durumu gostersin diye). Valor/takas gecikmesi modellenmez.
SERMAYE_SUTUNLAR = ["id", "tip", "amount_eur", "tx_date", "note"]


def sermaye_dogrula(tutar, tarih, bugun=None):
    """None = gecerli; aksi halde 'tutar' (sifirdan buyuk olmali) ya da 'tarih' (gelecek olamaz)."""
    bugun = bugun or dt.date.today()
    if tutar is None or not tutar > 0 or tutar > 1e15:
        return "tutar"
    if not isinstance(tarih, dt.date) or tarih > bugun or tarih < dt.date(1990, 1, 1):
        return "tarih"
    return None


def sermaye_ekle(url, kullanici_id, tip, tutar, tarih, not_=""):
    """tip: 'DEPOSIT' | 'WITHDRAWAL'. Tutar 2 ondaliga yuvarlanir. Dondurur yeni kayit id'si."""
    if tip not in ("DEPOSIT", "WITHDRAWAL"):
        raise ValueError("tip")
    return A._calistir(url, "insert into app_capital (user_id, tip, amount_eur, tx_date, note) values (%s,%s,%s,%s,%s) returning id",
                       (int(kullanici_id), tip, round(float(tutar), 2), tarih, (not_ or "").strip()[:200] or None), "bir")["id"]


def sermaye_listele(url, kullanici_id) -> pd.DataFrame:
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        cur = conn.cursor()
        cur.execute("select id, tip, amount_eur::float8, tx_date, note from app_capital where user_id = %s order by tx_date desc, id desc", (int(kullanici_id),))
        return pd.DataFrame(cur.fetchall(), columns=SERMAYE_SUTUNLAR)
    finally:
        conn.close()


def sermaye_sil(url, kullanici_id, kayit_id):
    """True: silindi; False: kayit yok ya da baska kullanicinin."""
    return A._calistir(url, "delete from app_capital where id = %s and user_id = %s returning id", (int(kayit_id), int(kullanici_id)), "bir") is not None


def nakit_hesapla(sermaye, acik_maliyet, satislar):
    """Saf hesap. sermaye: sermaye_listele ciktisi; acik_maliyet: acik pozisyonlarin toplam maliyeti (EUR); satislar: satislar() ciktisi.
    Dondurur {'yatirilan','cekilen','net_sermaye','alimlar','satis_geliri','nakit'}; alimlar = acik maliyet + satilanlarin alis maliyeti, satis_geliri = adet x satis fiyati - komisyon - vergi."""
    yat = float(sermaye.loc[sermaye["tip"] == "DEPOSIT", "amount_eur"].sum()) if not sermaye.empty else 0.0
    cek = float(sermaye.loc[sermaye["tip"] == "WITHDRAWAL", "amount_eur"].sum()) if not sermaye.empty else 0.0
    satilan_maliyet = float((satislar["quantity"] * satislar["buy_price_eur"]).sum()) if not satislar.empty else 0.0
    gelir = float((satislar["quantity"] * satislar["sell_price_eur"] - satislar["fee_eur"] - satislar["tax_eur"]).sum()) if not satislar.empty else 0.0
    alimlar = float(acik_maliyet) + satilan_maliyet
    return {"yatirilan": round(yat, 2), "cekilen": round(cek, 2), "net_sermaye": round(yat - cek, 2), "alimlar": round(alimlar, 2),
            "satis_geliri": round(gelir, 2), "nakit": round(yat - cek - alimlar + gelir, 2)}

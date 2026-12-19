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
select id, instrument_id, quantity::float8 as quantity, unit_cost_eur::float8 as unit_cost_eur, fee_eur::float8 as fee_eur, purchase_date, note, created_at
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


def dogrula(adet, maliyet, tarih, bugun=None, komisyon=0.0):
    """None = gecerli; aksi halde hata kodu: 'adet', 'maliyet', 'tarih', 'komisyon' (alim komisyonu, EUR; negatif olamaz)."""
    bugun = bugun or dt.date.today()
    if komisyon is None or not 0 <= komisyon <= 1e15:
        return "komisyon"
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


def ekle(url, kullanici_id, instrument_id, adet, maliyet, tarih, not_="", komisyon=0.0):
    """Dondurur: yeni satir kimligi; gecersiz girdide ValueError('adet'|'maliyet'|'tarih'|'komisyon'). komisyon: bu alim icin odenen GERCEK komisyon (EUR, varsayilan 0); maliyete ve nakde dahildir."""
    h = dogrula(adet, maliyet, tarih, komisyon=komisyon)
    if h:
        raise ValueError(h)
    r = A._calistir(url, "insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, fee_eur, purchase_date, note) values (%s, %s, %s, %s, %s, %s, %s) returning id",
                    (int(kullanici_id), int(instrument_id), adet, maliyet, round(float(komisyon), 2), tarih, (not_ or "").strip()[:200] or None), "bir")
    return r["id"]


def guncelle(url, kullanici_id, satir_id, adet, maliyet, tarih, not_="", komisyon=None):
    """True: guncellendi; False: bu kullanicinin boyle bir satiri yok. komisyon None: mevcut alim komisyonu korunur."""
    h = dogrula(adet, maliyet, tarih, komisyon=0.0 if komisyon is None else komisyon)
    if h:
        raise ValueError(h)
    r = A._calistir(url, "update app_portfolio set quantity = %s, unit_cost_eur = %s, purchase_date = %s, note = %s, fee_eur = coalesce(%s, fee_eur) where id = %s and user_id = %s returning id",
                    (adet, maliyet, tarih, (not_ or "").strip()[:200] or None, None if komisyon is None else round(float(komisyon), 2), int(satir_id), int(kullanici_id)), "bir")
    return r is not None


def sil(url, kullanici_id, satir_id):
    r = A._calistir(url, "delete from app_portfolio where id = %s and user_id = %s returning id", (int(satir_id), int(kullanici_id)), "bir")
    return r is not None


def degerle(poz: pd.DataFrame, var: pd.DataFrame) -> pd.DataFrame:
    """Pozisyonlara guncel fiyat ve tutarlar ekler: maliyet = adet x birim maliyet + alim komisyonu, deger = adet x guncel EUR fiyat, kz = deger - maliyet, kz_pct.
    Fiyati bulunamayan (listeden cikmis) enstrumanda guncel/deger/kz NaN kalir."""
    if poz.empty:
        return poz.assign(mnemonic=None, name=None, tur=None, currency=None, price_eur=None, fiyat_tarihi=None, maliyet=None, deger=None, kz=None, kz_pct=None)
    d = poz.merge(var[["instrument_id", "mnemonic", "name", "tur", "currency", "price_eur", "fiyat_tarihi"]], on="instrument_id", how="left")
    d["maliyet"] = d["quantity"] * d["unit_cost_eur"] + (d["fee_eur"].fillna(0.0) if "fee_eur" in d.columns else 0.0)      # maliyet = adet x birim maliyet + alim komisyonu
    d["deger"] = d["quantity"] * d["price_eur"]
    d["kz"] = d["deger"] - d["maliyet"]
    d["kz_pct"] = (d["deger"] / d["maliyet"].where(d["maliyet"] > 0) - 1) * 100
    return d


# ---------------------------------------------------------------- satislar (gerceklesen K/Z muhasebesi)
# Turkiye'deki gibi: satis kalici bir kayittir (app_sales); acik pozisyon (lot) kismen/tamamen azalir. Komisyon ve vergi ORAN degil, araci kurumun
# dekontundaki GERCEK EUR tutaridir (kullanici girer; varsayilan 0). Net K/Z = (satis fiyati - alis maliyeti) x adet - komisyon - vergi.
SATIS_SUTUNLAR = ["id", "instrument_id", "mnemonic", "name", "tur", "quantity", "buy_price_eur", "buy_date", "sell_price_eur", "sell_date", "fee_eur", "tax_eur", "buy_fee_eur", "gross_pl", "net_pl", "note"]
SATIS_SQL = ("select id, instrument_id, mnemonic, name, tur, quantity::float8, buy_price_eur::float8, buy_date, sell_price_eur::float8, sell_date, "
             "fee_eur::float8, tax_eur::float8, buy_fee_eur::float8, gross_pl::float8, net_pl::float8, note from app_sales where user_id = %s order by sell_date desc, id desc")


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


def satis_hesapla(adet, alis, satis, komisyon, vergi, alis_komisyon=0.0):
    """(brut, net, alis_tutari, satis_tutari): brut = (satis - alis) x adet; net = brut - alis komisyonu payi - satis komisyonu - vergi (2 ondalik)."""
    alis_t, satis_t = adet * alis, adet * satis
    brut = satis_t - alis_t
    return round(brut, 2), round(brut - alis_komisyon - komisyon - vergi, 2), round(alis_t, 2), round(satis_t, 2)


def alis_komisyon_payi(lot_komisyon, adet, eldeki):
    """Lotun alim komisyonundan satilan miktara dusen pay (2 ondalik): tam satista hepsi, kismi satista adet/eldeki orani; toplam komisyon korunur."""
    lot_komisyon = float(lot_komisyon or 0.0)
    if lot_komisyon <= 0:
        return 0.0
    if adet >= eldeki * (1 - 1e-9):
        return round(lot_komisyon, 2)
    return min(round(lot_komisyon * adet / eldeki, 2), round(lot_komisyon, 2))


def sat(url, kullanici_id, satir_id, adet, fiyat, tarih, komisyon=0.0, vergi=0.0, not_="", kimlik=None):
    """Bir pozisyondan (kismen/tamamen) satis yapar: tek islemde satis kaydi eklenir, pozisyon azaltilir ya da (hepsi satildiysa) silinir.
    `kimlik`: {'mnemonic','name','tur'} (enstruman listeden cikarsa bile kayit okunabilsin diye saklanir).
    komisyon / vergi: SATIS komisyonu ve vergisi (EUR); lotun alim komisyonundan satilan paya dusen kisim otomatik eklenir (net K/Z ve nakit buna gore). Dondurur {'ok': True, 'brut', 'net', 'sale_id'} ya da {'ok': False, 'hata': kod} (kodlar: bulunamadi, adet, fiyat, tarih, komisyon, vergi)."""
    conn = A._baglan(url)
    try:
        cur = conn.cursor()
        cur.execute("select instrument_id, quantity::float8, unit_cost_eur::float8, purchase_date, fee_eur::float8 from app_portfolio where id = %s and user_id = %s for update",
                    (int(satir_id), int(kullanici_id)))
        r = cur.fetchone()
        if not r:
            conn.rollback(); return {"ok": False, "hata": "bulunamadi"}
        iid, eldeki, maliyet, alis_t, lot_kom = r
        h = satis_dogrula(adet, fiyat, tarih, komisyon, vergi, eldeki, alis_t)
        if h:
            conn.rollback(); return {"ok": False, "hata": h}
        adet = min(adet, eldeki)
        alis_kom = alis_komisyon_payi(lot_kom, adet, eldeki)
        brut, net, _a, _s = satis_hesapla(adet, maliyet, fiyat, komisyon, vergi, alis_kom)
        kimlik = kimlik or {}
        cur.execute("insert into app_sales (user_id, instrument_id, mnemonic, name, tur, quantity, buy_price_eur, buy_date, sell_price_eur, sell_date, fee_eur, tax_eur, buy_fee_eur, gross_pl, net_pl, note) "
                    "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id",
                    (int(kullanici_id), iid, kimlik.get("mnemonic"), kimlik.get("name"), kimlik.get("tur"), adet, maliyet, alis_t, fiyat, tarih,
                     round(komisyon, 2), round(vergi, 2), alis_kom, brut, net, (not_ or "").strip()[:200] or None))
        sale_id = cur.fetchone()[0]
        kalan = round(eldeki - adet, 10)
        if kalan <= 1e-9:
            cur.execute("delete from app_portfolio where id = %s and user_id = %s", (int(satir_id), int(kullanici_id)))
        else:
            cur.execute("update app_portfolio set quantity = %s, fee_eur = %s where id = %s and user_id = %s", (kalan, round(float(lot_kom or 0.0) - alis_kom, 2), int(satir_id), int(kullanici_id)))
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
        cur.execute("select instrument_id, quantity, buy_price_eur, buy_date, note, buy_fee_eur from app_sales where id = %s and user_id = %s for update", (int(sale_id), int(kullanici_id)))
        r = cur.fetchone()
        if not r:
            conn.rollback(); return False
        if geri_ac and r[0] is not None:
            cur.execute("insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date, note, fee_eur) values (%s,%s,%s,%s,%s,%s,%s)", (int(kullanici_id), r[0], r[1], r[2], r[3], r[4], r[5]))
        cur.execute("delete from app_sales where id = %s and user_id = %s", (int(sale_id), int(kullanici_id)))
        conn.commit()
        return True
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()


def _kol(df, ad):
    """Sutun varsa kendisi, yoksa sifirlar (eski bicimli cerceveler icin)."""
    return df[ad].fillna(0.0) if ad in df.columns else pd.Series(0.0, index=df.index)


def tarih_ozeti(df, bas=None, bit=None):
    """Tarih araligindaki (dahil) satislarin ozeti: {'islem','brut','komisyon','vergi','net'}; komisyon = satis komisyonu + satilan paya dusen alim komisyonu (net = brut - komisyon - vergi)."""
    if df.empty:
        return {"islem": 0, "brut": 0.0, "komisyon": 0.0, "vergi": 0.0, "net": 0.0}
    d = df
    if bas:
        d = d[d["sell_date"] >= bas]
    if bit:
        d = d[d["sell_date"] <= bit]
    return {"islem": int(len(d)), "brut": round(float(d["gross_pl"].sum()), 2), "komisyon": round(float((d["fee_eur"] + _kol(d, "buy_fee_eur")).sum()), 2),
            "vergi": round(float(d["tax_eur"].sum()), 2), "net": round(float(d["net_pl"].sum()), 2)}


def donem_ozeti(df, bicim):
    """Ay ('%Y-%m') ya da yil ('%Y') bazinda: donem, islem sayisi, komisyon, vergi, islem tutari (adet x satis fiyati), net K/Z; en yeni donem ustte."""
    kolonlar = ["donem", "islem", "komisyon", "vergi", "tutar", "net"]
    if df.empty:
        return pd.DataFrame(columns=kolonlar)
    d = df.copy()
    d["donem"] = pd.to_datetime(d["sell_date"]).dt.strftime(bicim)
    d["tutar"] = d["quantity"] * d["sell_price_eur"]
    d["fee_eur"] = d["fee_eur"] + _kol(d, "buy_fee_eur")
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


def acik_maliyet(poz) -> float:
    """Acik pozisyonlarin (listele ciktisi) toplam maliyeti: adet x birim maliyet + kalan alim komisyonu (EUR)."""
    if poz is None or poz.empty:
        return 0.0
    return float((poz["quantity"] * poz["unit_cost_eur"] + _kol(poz, "fee_eur")).sum())


def nakit_hesapla(sermaye, acik_maliyet, satislar):
    """Saf hesap. sermaye: sermaye_listele ciktisi; acik_maliyet: acik pozisyonlarin toplam maliyeti, alim komisyonu DAHIL (EUR; bkz. acik_maliyet()); satislar: satislar() ciktisi.
    Dondurur {'yatirilan','cekilen','net_sermaye','alimlar','satis_geliri','nakit'}; alimlar = acik maliyet + satilanlarin alis maliyeti (alim komisyonlari dahil), satis_geliri = adet x satis fiyati - komisyon - vergi."""
    yat = float(sermaye.loc[sermaye["tip"] == "DEPOSIT", "amount_eur"].sum()) if not sermaye.empty else 0.0
    cek = float(sermaye.loc[sermaye["tip"] == "WITHDRAWAL", "amount_eur"].sum()) if not sermaye.empty else 0.0
    satilan_maliyet = float((satislar["quantity"] * satislar["buy_price_eur"] + _kol(satislar, "buy_fee_eur")).sum()) if not satislar.empty else 0.0
    gelir = float((satislar["quantity"] * satislar["sell_price_eur"] - satislar["fee_eur"] - satislar["tax_eur"]).sum()) if not satislar.empty else 0.0
    alimlar = float(acik_maliyet) + satilan_maliyet
    return {"yatirilan": round(yat, 2), "cekilen": round(cek, 2), "net_sermaye": round(yat - cek, 2), "alimlar": round(alimlar, 2),
            "satis_geliri": round(gelir, 2), "nakit": round(yat - cek - alimlar + gelir, 2)}


# ---------------------------------------------------------------- komisyon ve vergi ayari (kullanici basina; formlari doldurur, hicbir oran varsayilmaz: hepsi 0)
# Ayar app_users.ayar (jsonb) icinde 'komisyon_vergi' anahtariyla saklanir: {"kom": {"CS": {"oran": %, "sabit": EUR}, "FON": ..., "CRYPTO": ..., "FX": ...}, "vergi": %}.
# Komisyon = islem tutari x oran/100 + sabit (her emir icin; alim ve satista ayni kural). Vergi onerisi = max(0, brut K/Z - alim komisyonu payi - satis komisyonu) x vergi orani/100.
# Formlardaki tutarlar yalniz ONERIDIR; kullanici dekonttaki gercek tutari yazabilir.
AYAR_ANAHTAR = "komisyon_vergi"
KOMISYON_GRUPLARI = ("CS", "FON", "CRYPTO", "FX")
_TUR_GRUP = {"CS": "CS", "ETF": "FON", "ETC": "FON", "ETN": "FON", "CRYPTO": "CRYPTO", "FX": "FX"}


# Hazir aracı kurum secenekleri: yalniz kaynaktan dogrulanan emir ucretleri (hisse ve fon grubuna sabit EUR / emir olarak yazilir).
# Kaynak: finanz.de "Broker-Gebuehren 2026" (Trade Republic: 1 EUR Bestpreis, 2 EUR serbest borsa secimi - Trade Republic basin bildirisi 02.07.2026; Scalable Capital: 0,99 EUR EIX, 1,99 EUR gettex/Xetra).
# Ucretler zamanla degisir; kullanici dekonttaki gercek tutari yazabilir. Dogrulanmamis kurumlar ve kripto/doviz ucretleri bilerek yok.
ARACI_SECENEKLERI = {"tr_best": ("Trade Republic - Bestpreis", 1.00), "tr_serbest": ("Trade Republic - serbest borsa", 2.00),
                     "sc_eix": ("Scalable Capital - EIX", 0.99), "sc_gx": ("Scalable Capital - gettex / Xetra", 1.99)}
VERGI_MODLARI = ("elle", "de")          # elle: tek oran (varsayilan 0); de: Almanya profili (Abgeltungsteuer + Sparer-Pauschbetrag + kripto/doviz bir yil kurali)
KILISE_ORANLARI = (0, 8, 9)             # %, kilise vergisi: yok / Bayern ve Baden-Wuerttemberg / diger eyaletler
PAUSCH_TUTARLARI = (0, 1000, 2000)      # EUR, yillik Sparer-Pauschbetrag: yok / bekar / birlikte vergilendirilen evli cift
_FON_GRUPLARI = ("CS", "FON")           # Abgeltungsteuer'e giren gruplar
_OZEL_SATIS_GRUPLARI = ("CRYPTO", "FX")  # ozel satis kazanci (SS 23 EStG): bir yildan uzun elde tutulursa vergisiz


def ayar_bos():
    return {"kom": {g: {"oran": 0.0, "sabit": 0.0} for g in KOMISYON_GRUPLARI}, "vergi": 0.0, "mod": "elle", "kilise": 0, "pausch": 0, "araci": "elle"}


def _sayi_ok(x, ust):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if x == x and 0 <= x <= ust else None


def ayar_temizle(girdi):
    """Ayar sozlugunu dogrular/normallestirir: oran ve vergi 0-100 (%), sabit tutar 0-1.000.000 EUR. Gecersiz deger varsa None; eksik alanlar 0 sayilir."""
    if not isinstance(girdi, dict):
        return None
    cikti = ayar_bos()
    kom = girdi.get("kom") or {}
    for g in KOMISYON_GRUPLARI:
        k = kom.get(g) or {}
        oran, sabit = _sayi_ok(k.get("oran", 0.0), 100), _sayi_ok(k.get("sabit", 0.0), 1e6)
        if oran is None or sabit is None:
            return None
        cikti["kom"][g] = {"oran": oran, "sabit": sabit}
    v = _sayi_ok(girdi.get("vergi", 0.0), 100)
    if v is None:
        return None
    cikti["vergi"] = v
    mod, kilise, pausch, araci = girdi.get("mod", "elle"), girdi.get("kilise", 0), girdi.get("pausch", 0), girdi.get("araci", "elle")
    if mod not in VERGI_MODLARI or kilise not in KILISE_ORANLARI or pausch not in PAUSCH_TUTARLARI or (araci != "elle" and araci not in ARACI_SECENEKLERI):
        return None
    if isinstance(kilise, bool) or isinstance(pausch, bool):
        return None
    cikti["mod"], cikti["kilise"], cikti["pausch"], cikti["araci"] = mod, int(kilise), int(pausch), araci
    return cikti


def ayar_oku(kullanici_ayar):
    """Kullanicinin ayar jsonb'sinden komisyon/vergi ayarini okur; yok ya da bozuksa hepsi 0."""
    ham = (kullanici_ayar or {}).get(AYAR_ANAHTAR) if isinstance(kullanici_ayar, dict) else None
    return ayar_temizle(ham) or ayar_bos()


def komisyon_hesapla(tutar, tur, ayar):
    """Tur (CS/ETF/ETC/ETN/CRYPTO/FX) icin islem komisyonu onerisi (EUR, 2 ondalik); tutar <= 0 ya da bilinmeyen tur -> 0."""
    g = _TUR_GRUP.get(tur)
    if g is None or tutar is None or not tutar > 0:
        return 0.0
    k = (ayar or ayar_bos())["kom"][g]
    return round(float(tutar) * k["oran"] / 100.0 + k["sabit"], 2)


def vergi_oner(brut, alis_komisyon, satis_komisyon, ayar):
    """Satis vergisi onerisi (EUR): yalniz komisyonlar dusulmus karin vergi orani kadari; zararda 0."""
    oran = (ayar or ayar_bos())["vergi"]
    return round(max(0.0, float(brut) - float(alis_komisyon) - float(satis_komisyon)) * oran / 100.0, 2)


def abgeltungsteuer_orani(kilise=0):
    """Hisse/fon kari icin toplam vergi orani (%): Kapitalertragsteuer = 100 / (4 + kilise orani/100) (kilise vergisi varsa 25'ten duser), uzerine %5,5 Soli ve kilise vergisi.
    Kilise yok 26,375; %8 -> 27,82; %9 -> 27,99 (EStG SS 32d, resmi/kurum kaynaklari ile ayni)."""
    k = float(kilise) / 100.0
    kap = 100.0 / (4.0 + k)
    return kap * (1.0 + 0.055 + k)


def bir_yildan_uzun(alis_tarihi, satis_tarihi):
    """Ozel satis kazancinda 1 yillik sure: sure alis gununu izleyen gunde baslar ve bir yil sonraki ayni tarihin sonunda biter; satis bu gunden SONRA ise vergisiz."""
    try:
        son = alis_tarihi.replace(year=alis_tarihi.year + 1)
    except ValueError:                      # 29 Subat
        son = alis_tarihi.replace(year=alis_tarihi.year + 1, day=28)
    return satis_tarihi > son


def yil_taban(satislar, yil, gruplar=_FON_GRUPLARI):
    """Ayni takvim yilinda (satis tarihine gore) belirtilen gruplardaki satislarin vergi oncesi net kari (brut - alis payi - satis komisyonu = net K/Z + odenen vergi)."""
    if satislar is None or len(satislar) == 0:
        return 0.0
    top = 0.0
    for _, r in satislar.iterrows():
        if r["sell_date"].year == yil and _TUR_GRUP.get(r["tur"]) in gruplar:
            top += float(r["net_pl"]) + float(r["tax_eur"])
    return round(top, 2)


def vergi_profil_oner(ayar, tur, brut, alis_komisyon, satis_komisyon, alis_tarihi, satis_tarihi, satislar=None):
    """Satis vergisi onerisi: (tutar EUR, neden). mod 'elle': tek oran (vergi_oner). mod 'de' (Almanya profili):
    hisse/fon -> Abgeltungsteuer, o yil icindeki onceki satislara gore kalan Sparer-Pauschbetrag dusulerek (artimli hesap; zararda 0);
    kripto/doviz -> bir yildan uzun elde tutulduysa 0 (neden 'serbest'), degilse kisisel oran (ayarda 'vergi') ile (neden 'kisisel', oran 0 ise tutar 0);
    tanimsiz tur -> 0 (neden 'bilinmiyor'). Teilfreistellung (fon kismi muafiyeti), hisse zarar havuzu ve 1.000 EUR Freigrenze MODELLENMEZ."""
    ayar = ayar or ayar_bos()
    if ayar["mod"] != "de":
        return vergi_oner(brut, alis_komisyon, satis_komisyon, ayar), None
    g = _TUR_GRUP.get(tur)
    taban = float(brut) - float(alis_komisyon) - float(satis_komisyon)
    if g in _FON_GRUPLARI:
        onceki = yil_taban(satislar, satis_tarihi.year)
        p = float(ayar["pausch"])
        artim = max(0.0, onceki + taban - p) - max(0.0, onceki - p)
        return round(max(0.0, artim) * abgeltungsteuer_orani(ayar["kilise"]) / 100.0, 2), None
    if g in _OZEL_SATIS_GRUPLARI:
        if bir_yildan_uzun(alis_tarihi, satis_tarihi):
            return 0.0, "serbest"
        return round(max(0.0, taban) * ayar["vergi"] / 100.0, 2), "kisisel"
    return 0.0, "bilinmiyor"


def ayar_kaydet(url, kullanici_id, ayar):
    """Ayari dogrulayip kullanicinin ayar jsonb'sine yazar. Dondurur True; gecersizse False (hicbir sey yazilmaz)."""
    temiz = ayar_temizle(ayar)
    if temiz is None:
        return False
    A.tercih_kaydet(url, kullanici_id, ayar={AYAR_ANAHTAR: temiz})
    return True

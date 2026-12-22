"""Faz 1 - SEC EDGAR (resmi, ucretsiz, anahtarsiz) XBRL verisi: ABD/Kanada ISIN'li hisseler icin ozkaynak, net kar ve hisse sayisi.

Amac: Yahoo verisini resmi kaynakla karsilastirmak ve YAYIM TARIHINI (`filed`) elde etmek (Yahoo'daki as_of yayim tarihi degildir).
  * Eslestirme: Xetra ISIN -> ABD ticker (symbol_map ya da Yahoo ISIN aramasi) -> SEC company_tickers.json ile CIK;
    SEC sirket adi ile Xetra adi karsilastirilir, uyusmayan eslesme kabul edilmez. Sonuc `edgar_map` tablosunda.
  * Veri: data.sec.gov/api/xbrl/companyfacts/CIK##########.json; us-gaap StockholdersEquity (anlik), NetIncomeLoss (sureli),
    dei EntityCommonStockSharesOutstanding (kapak sayfasi hisse sayisi). Yalniz 10-K/10-Q/20-F/40-F ailesi, saklama penceresi (saklama.SAKLAMA_YIL).
    `edgar_facts`: her degerin donem sonu (as_of), baslangici, tutari, yayim tarihi (filed), formu.
  * SEC kurali: saniyede en fazla 10 istek ve iletisim bilgisi iceren User-Agent. Ortam degiskeni SEC_USER_AGENT
    ("Ad Soyad eposta" bicimi) zorunludur; yoksa calisma baslamaz.
  * Hicbir deger turetilmez; EDGAR'daki degerler oldugu gibi yazilir. Karsilastirma raporu Yahoo ile EDGAR'in uyumunu olcer.
Gereken ortam degiskenleri: NEON_DB_URL, SEC_USER_AGENT.
"""
import datetime as dt
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from saklama import SAKLAMA_YIL

TICKER_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
ISTEK_ARALIGI = 0.13          # sn; ~7,5 istek/sn (SEC siniri 10)
ESZAMANLI = 4
PARCA = 40
YIL_SINIRI = SAKLAMA_YIL
FORMLAR = {"10-K", "10-K/A", "10-KT", "10-Q", "10-Q/A", "20-F", "20-F/A", "40-F", "40-F/A"}
KAVRAMLAR = {("us-gaap", "StockholdersEquity", "USD"): 0,
             ("us-gaap", "NetIncomeLoss", "USD"): 1,
             ("dei", "EntityCommonStockSharesOutstanding", "shares"): 2}
SIFIR_TARIH = dt.date(1900, 1, 1)
ULKELER = ("US", "CA")

SEMA_SQL = """
create table if not exists edgar_map (
    instrument_id integer primary key,
    cik           integer not null,
    ticker        text,
    sec_name      text,
    resolved_on   date not null,
    how           text
);
alter table edgar_map add column if not exists how text;
create table if not exists edgar_facts (
    instrument_id integer  not null,
    concept       smallint not null,   -- 0 StockholdersEquity, 1 NetIncomeLoss, 2 EntityCommonStockSharesOutstanding
    as_of         date     not null,   -- donem sonu (anlik degerlerde olcum tarihi; hisse sayisinda kapak tarihi)
    start_d       date     not null default '1900-01-01',   -- sureli degerlerde donem baslangici
    value         double precision not null,
    filed         date     not null,   -- SEC'e yayim (dosyalama) tarihi
    form          text,
    primary key (instrument_id, concept, as_of, start_d, filed, value)
);
create table if not exists edgar_status (
    instrument_id integer primary key,
    status        text not null,       -- ok / no_map / no_data / error
    fetched_on    date,
    n_values      integer,
    note          text,
    updated_at    timestamptz default now()
);
create table if not exists edgar_ttm (
    instrument_id integer primary key,
    as_of         date not null,              -- son bildirilen donemin sonu
    value         double precision not null,  -- son 12 ay net kar (TURETILMIS: FY + YTD - onceki yil YTD)
    filed         date not null,              -- son donemin ILK bildirim (dosyalama) tarihi
    method        text not null,              -- FY ya da FY+YTD-YTDpy
    updated_at    timestamptz default now()
);
alter table edgar_ttm enable row level security;
alter table edgar_map enable row level security;
alter table edgar_facts enable row level security;
alter table edgar_status enable row level security;
"""


class Hiz:
    """Tum is parcaciklari icin ortak istek hizi sinirlayici."""
    def __init__(self, aralik):
        self.aralik, self.kilit, self.sonraki = aralik, threading.Lock(), 0.0

    def bekle(self):
        with self.kilit:
            simdi = time.monotonic()
            t = max(simdi, self.sonraki)
            self.sonraki = t + self.aralik
        if t > simdi:
            time.sleep(t - simdi)


HIZ = Hiz(ISTEK_ARALIGI)
_yerel = threading.local()


def _oturum(ua):
    s = getattr(_yerel, "s", None)
    if s is None:
        import requests
        s = _yerel.s = requests.Session()
        s.headers["User-Agent"] = ua
        s.headers["Accept-Encoding"] = "gzip, deflate"
    return s


def sec_getir(ua, url):
    """(durum_kodu, json|None); 429/5xx icin artan beklemeyle 5 deneme."""
    son = None
    for deneme in range(5):
        HIZ.bekle()
        try:
            r = _oturum(ua).get(url, timeout=(10, 90))
        except Exception as e:
            son = ("hata", type(e).__name__)
            time.sleep(3 * (deneme + 1))
            continue
        if r.status_code == 200:
            try:
                return 200, r.json()
            except Exception:
                return "hata", None
        if r.status_code == 404:
            return 404, None
        son = (r.status_code, None)
        time.sleep((20 if r.status_code in (403, 429) else 5) * (deneme + 1))
    return (son[0] if son else "hata"), None


def tarih(s):
    try:
        return dt.date.fromisoformat(s)
    except Exception:
        return None


def ayikla(j, bugun, yil=YIL_SINIRI):
    """companyfacts JSON -> [(concept, as_of, start_d, value, filed, form)] (tekil, son `yil` yil, izinli formlar)."""
    esik = bugun - dt.timedelta(days=365 * yil)
    cikti, goruldu = [], set()
    for (taksonomi, ad, birim), kod in KAVRAMLAR.items():
        liste = (((j.get("facts") or {}).get(taksonomi) or {}).get(ad) or {}).get("units", {}).get(birim) or []
        for x in liste:
            if x.get("form") not in FORMLAR:
                continue
            bitis, filed = tarih(x.get("end") or ""), tarih(x.get("filed") or "")
            val = x.get("val")
            if bitis is None or filed is None or val is None or bitis < esik:
                continue
            if isinstance(val, bool) or not isinstance(val, (int, float)) or val != val:
                continue
            baslangic = tarih(x.get("start") or "") or SIFIR_TARIH
            if kod == 1 and baslangic == SIFIR_TARIH:
                continue                      # net kar sureli olmali
            if kod != 1:
                baslangic = SIFIR_TARIH
            anahtar = (kod, bitis, baslangic, filed, float(val))
            if anahtar in goruldu:
                continue
            goruldu.add(anahtar)
            cikti.append((kod, bitis, baslangic, float(val), filed, x.get("form")))
    return cikti


def _sinif(as_of, start):
    n = (as_of - start).days
    if 350 <= n <= 380:
        return "FY"
    if 260 <= n <= 280:
        return "9M"
    if 170 <= n <= 190:
        return "6M"
    if 80 <= n <= 100:
        return "3M"
    return None


def ttm_hesapla(satirlar):
    """[(as_of, start, deger, filed)] net kar kayitlarindan son 12 ay net kar.
    Son donem yillik ise o deger; degilse YTD (3/6/9 ay) + onceki mali yil - onceki yilin ayni donem YTD'si (TURETILMIS).
    Eksik parca varsa None. Donuste (as_of, ttm, ilk_bildirim_tarihi, yontem)."""
    d = {}
    for as_of, bas, val, filed in satirlar:
        e = d.get((as_of, bas))
        if e is None:
            d[(as_of, bas)] = [val, filed, filed]
        else:
            if filed > e[1]:
                e[0], e[1] = val, filed
            if filed < e[2]:
                e[2] = filed
    ent = [(a, b, v[0], v[2], _sinif(a, b)) for (a, b), v in d.items()]
    ent = [x for x in ent if x[4]]
    if not ent:
        return None
    son = max(x[0] for x in ent)
    en_uzun = max((x for x in ent if x[0] == son), key=lambda x: (x[0] - x[1]).days)
    a, b, v, f, s = en_uzun
    if s == "FY":
        return (a, v, f, "FY")
    onceki_ytd = [x for x in ent if x[4] == s and abs((a - x[0]).days - 365) <= 8 and abs((b - x[1]).days - 365) <= 8]
    onceki_fy = [x for x in ent if x[4] == "FY" and abs((x[0] - (b - dt.timedelta(days=1))).days) <= 10]
    if not onceki_ytd or not onceki_fy:
        return None
    fy = max(onceki_fy, key=lambda x: x[0])
    return (a, fy[2] + v - onceki_ytd[0][2], f, "FY+YTD-YTDpy")


def cik_haritasi(j):
    """company_tickers.json -> {TICKER: (cik, baslik)}; '-' ve '.' yazimlari ikisi de aranir."""
    h = {}
    for v in (j or {}).values():
        try:
            t = str(v["ticker"]).upper()
            h[t] = (int(v["cik_str"]), str(v["title"]))
        except Exception:
            continue
    return h


def cik_bul(harita, ticker):
    if not ticker:
        return None
    t = ticker.upper()
    for aday in (t, t.replace(".", "-"), t.replace("-", ".")):
        if aday in harita:
            return harita[aday]
    return None


def ticker_adaylari(isin, yahoo_sembolu):
    """Once eslestirilmis Yahoo sembolu, yoksa Yahoo ISIN aramasi (Alman olmayan EQUITY kotasyonlari)."""
    import temel_yukle as T
    adaylar = []
    if yahoo_sembolu and "." not in yahoo_sembolu.replace("-", ""):
        adaylar.append(yahoo_sembolu)
    for q in T.aday_sec(T._ara(isin)):
        s = q.get("symbol") or ""
        base = s.split(".")[0] if s.count(".") == 1 and len(s.split(".")[1]) <= 2 else s
        if base and base not in adaylar and (q.get("exchange") in ("NYQ", "NMS", "NCM", "NGM", "NYSE", "NAS", "PCX", "ASE", "BTS", "TOR", "NEO", "CNQ")):
            adaylar.append(base)
    return adaylar[:4]


def ad_adaylari(ad, basliklar, en_fazla=4):
    """Xetra adinin ilk anlamli sozcugunu iceren SEC sirket basliklari (tekil CIK)."""
    import temel_yukle as T
    tok = None
    for x in (ad or "").replace("+", " ").replace("&", " ").replace(".", " ").replace("-", " ").split():
        n = T._norm(x)
        if len(n) >= 3 and n not in T.DURDURMA and not n.isdigit():
            tok = n[:5]
            break
    if not tok:
        return []
    out, gorulen = [], set()
    for cik, baslik, norm in basliklar:
        if tok in norm and cik not in gorulen:
            gorulen.add(cik)
            out.append((cik, None, baslik))
            if len(out) >= en_fazla:
                break
    return out


def coz(girdi, harita, basliklar):
    """(iid, isin, ad, yahoo_sembolu) -> ('ok', cik, ticker, sec_adi) | ('aday', [(cik, ticker, sec_adi)]) | ('yok', not).
    'aday': isim kontrolunu gecemedi ya da ticker bulunamadi; finansal dogrulamaya gonderilir."""
    import temel_yukle as T
    iid, isin, ad, ys = girdi
    adaylar = ticker_adaylari(isin, ys)
    bulunan = []
    for t in adaylar:
        b = cik_bul(harita, t)
        if not b:
            continue
        if T.isim_uyumlu(ad, b[1]):
            return ("ok", b[0], t, b[1])
        bulunan.append((b[0], t, b[1]))
    if not bulunan:
        bulunan = ad_adaylari(ad, basliklar)
    if bulunan:
        return ("aday", bulunan)
    return ("yok", "ABD borsasi ticker'i bulunamadi" if not adaylar else "SEC ticker listesinde yok")


def yahoo_referans(cur, idler):
    """{iid: {'eq': {as_of: deger}, 'ni': {as_of: [degerler]}}} - Yahoo USD ozkaynak (Q/A) ve yillik net kar."""
    ref = {i: {"eq": {}, "ni": {}} for i in idler}
    if not idler:
        return ref
    cur.execute("select f.instrument_id, k.name, f.ptype, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item "
                "where f.instrument_id = any(%s) and f.currency = 'USD' and ((k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A')) "
                "or (k.name in ('NetIncome', 'NetIncomeCommonStockholders') and f.ptype = 'A'))", (list(idler),))
    for iid, ad, pt, as_of, val in cur.fetchall():
        if ad == "StockholdersEquity":
            ref[iid]["eq"][as_of] = val
        else:
            ref[iid]["ni"].setdefault(as_of, []).append(val)
    return ref


def eslesme_say(degerler, ref):
    """EDGAR degerleri (ayikla ciktisi) ile Yahoo referansi ayni donem sonunda %0,5 icinde kac kez uyusuyor."""
    n = 0
    for kod, as_of, bas, val, _f, _form in degerler:
        if kod == 0:
            y = ref["eq"].get(as_of)
            if y and abs(val / y - 1) < 0.005:
                n += 1
        elif kod == 1 and 350 <= (as_of - bas).days <= 380:
            if any(y and abs(val / y - 1) < 0.005 for y in ref["ni"].get(as_of, [])):
                n += 1
    return n


def _sec_cek(girdi):
    ua, iid, cik = girdi
    kod, j = sec_getir(ua, FACTS_URL.format(cik=cik))
    return iid, kod, j


KIYAS_SQL = [
    ("OZKAYNAK: EDGAR son deger ile ayni donem sonundaki Yahoo (USD) ozkaynagi", """
with e as (select distinct on (instrument_id) instrument_id, as_of, value from edgar_facts where concept = 0
           order by instrument_id, as_of desc, filed desc),
y as (select f.instrument_id, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A') and f.currency = 'USD')
select count(*) as cift, count(*) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.005) as uyumlu_yuzde_yarim,
       count(*) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.05) as uyumlu_yuzde_bes,
       (select count(*) from e) as edgar_sirket
from e join y on y.instrument_id = e.instrument_id and y.as_of = e.as_of"""),
    ("OZKAYNAK: EDGAR'in en yeni donemi Yahoo'dakinden daha yeni mi", """
with e as (select distinct on (instrument_id) instrument_id, as_of from edgar_facts where concept = 0
           order by instrument_id, as_of desc),
y as (select f.instrument_id, max(f.as_of) as as_of from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A') group by 1)
select count(*) as sirket, count(*) filter (where e.as_of > y.as_of) as edgar_daha_yeni,
       count(*) filter (where e.as_of = y.as_of) as ayni, count(*) filter (where e.as_of < y.as_of) as yahoo_daha_yeni
from e join y using (instrument_id)"""),
    ("NET KAR (yillik): EDGAR FY NetIncomeLoss ile ayni donem sonundaki Yahoo yillik NetIncome / NetIncomeCommonStockholders", """
with e as (select distinct on (instrument_id, as_of) instrument_id, as_of, value from edgar_facts
           where concept = 1 and as_of - start_d between 350 and 380 order by instrument_id, as_of, filed desc),
y as (select f.instrument_id, f.as_of, f.value, k.name from fundamentals f join fundamental_items k on k.code = f.item
      where k.name in ('NetIncome', 'NetIncomeCommonStockholders') and f.ptype = 'A' and f.currency = 'USD')
select count(distinct (e.instrument_id, e.as_of)) as cift,
       count(distinct (e.instrument_id, e.as_of)) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.005) as uyumlu_yarim,
       count(distinct (e.instrument_id, e.as_of)) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.05) as uyumlu_bes
from e join y on y.instrument_id = e.instrument_id and y.as_of = e.as_of"""),
    ("HISSE SAYISI: EDGAR kapak sayfasi (son bildirim, tum siniflar toplami / en buyuk sinif) ile Yahoo OrdinarySharesNumber", """
with son as (select instrument_id, max(filed) as filed from edgar_facts where concept = 2 group by 1),
e as (select f.instrument_id, sum(f.value) as toplam, max(f.value) as en_buyuk, count(*) as n
      from (select distinct instrument_id, as_of, filed, value, concept from edgar_facts where concept = 2) f
      join son s on s.instrument_id = f.instrument_id and s.filed = f.filed group by 1),
y as (select distinct on (f.instrument_id) f.instrument_id, f.value from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'OrdinarySharesNumber' and f.ptype in ('Q', 'A') order by f.instrument_id, f.as_of desc)
select count(*) as cift,
       count(*) filter (where abs(e.toplam / y.value - 1) < 0.05) as toplam_5_yuzde,
       count(*) filter (where abs(e.en_buyuk / y.value - 1) < 0.05) as en_buyuk_5_yuzde,
       count(*) filter (where abs(e.toplam / y.value - 1) < 0.05 or abs(e.en_buyuk / y.value - 1) < 0.05) as ikisinden_biri,
       count(*) filter (where e.n > 1) as cok_sinif_gorunen
from e join y using (instrument_id)"""),
    ("NET KAR TTM (turetilmis): EDGAR TTM ile Yahoo TTM NetIncome (donem sonu 5 gun icinde)", """
select count(*) as cift, count(*) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.01) as uyumlu_yuzde_bir,
       count(*) filter (where abs(e.value / nullif(y.value, 0) - 1) < 0.05) as uyumlu_yuzde_bes,
       (select count(*) from edgar_ttm) as edgar_ttm_sirket, (select count(*) from edgar_ttm where method = 'FY') as yillik_donemde
from edgar_ttm e join (select distinct on (f.instrument_id) f.instrument_id, f.as_of, f.value from fundamentals f
      join fundamental_items k on k.code = f.item where k.name = 'NetIncome' and f.ptype = 'T' and f.currency = 'USD'
      order by f.instrument_id, f.as_of desc) y on y.instrument_id = e.instrument_id and abs(y.as_of - e.as_of) <= 5"""),
    ("YAYIM GECIKMESI (ILK bildirim tarihi - as_of, gun): ilk bildirimin form ailesine gore medyan ve %90", """
with ilk as (select instrument_id, as_of, min(filed) as filed, (array_agg(form order by filed))[1] as form
             from edgar_facts where concept = 0 group by 1, 2)
select case when form like '10-K%' or form like '20-F%' or form like '40-F%' then 'yillik' else 'ceyreklik' end as tur,
       count(*), percentile_cont(0.5) within group (order by filed - as_of) as medyan,
       percentile_cont(0.9) within group (order by filed - as_of) as yuzde90, max(filed - as_of) as en_uzun
from ilk where as_of >= current_date - 730 group by 1"""),
]

UYUMSUZ_SQL = [
    ("OZKAYNAK UYUMSUZ (>5%)", """
with e as (select distinct on (instrument_id) instrument_id, as_of, value from edgar_facts where concept = 0
           order by instrument_id, as_of desc, filed desc),
y as (select f.instrument_id, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A') and f.currency = 'USD')
select i.mnemonic, left(i.name, 22), e.as_of, e.value, y.value, round((e.value / nullif(y.value, 0))::numeric, 3)
from e join y on y.instrument_id = e.instrument_id and y.as_of = e.as_of join instruments i on i.instrument_id = e.instrument_id
where abs(e.value / nullif(y.value, 0) - 1) >= 0.05 order by abs(e.value / nullif(y.value, 0) - 1) desc limit 15"""),
    ("HISSE SAYISI UYUMSUZ (hicbiri %5 icinde degil)", """
with son as (select instrument_id, max(filed) as filed from edgar_facts where concept = 2 group by 1),
e as (select f.instrument_id, sum(f.value) as toplam, max(f.value) as en_buyuk, count(*) as n
      from (select distinct instrument_id, as_of, filed, value, concept from edgar_facts where concept = 2) f
      join son s on s.instrument_id = f.instrument_id and s.filed = f.filed group by 1),
y as (select distinct on (f.instrument_id) f.instrument_id, f.value from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'OrdinarySharesNumber' and f.ptype in ('Q', 'A') order by f.instrument_id, f.as_of desc)
select i.mnemonic, left(i.name, 22), e.toplam, e.en_buyuk, e.n, y.value, round((e.toplam / y.value)::numeric, 3)
from e join y using (instrument_id) join instruments i using (instrument_id)
where abs(e.toplam / y.value - 1) >= 0.05 and abs(e.en_buyuk / y.value - 1) >= 0.05
order by abs(e.toplam / y.value - 1) desc limit 15"""),
    ("BERKSHIRE / ALPHABET KONTROLU (hisse sayisi)", """
select i.mnemonic, left(i.name, 20), f.as_of, f.value, f.filed, f.form from edgar_facts f join instruments i using (instrument_id)
where f.concept = 2 and (i.name ilike 'BERKSHIRE%' or i.name ilike 'ALPHABET%') order by i.mnemonic, f.filed desc limit 10"""),
]



EK_SQL = [
    ("ESLESMEYEN", """
select i.mnemonic, i.isin, left(i.name, 24), s.status, left(coalesce(s.note, ''), 70)
from instruments i left join edgar_status s using (instrument_id) left join edgar_map m using (instrument_id)
where i.listed and i.instrument_type = 'CS' and left(i.isin, 2) in ('US', 'CA') and (m.instrument_id is null or s.status <> 'ok')
order by s.status, i.mnemonic"""),
    ("BERKSHIRE / ALPHABET / SHOPIFY", """
select i.mnemonic, left(i.name, 20), m.ticker, f.as_of, f.value, f.filed, f.form
from edgar_facts f join instruments i using (instrument_id) join edgar_map m using (instrument_id)
where f.concept = 2 and (i.name ilike 'BERKSHIRE%' or i.name ilike 'ALPHABET%' or i.name ilike 'SHOPIFY%')
order by i.mnemonic, f.filed desc limit 12"""),
    ("COK SINIFLI SIRKETLER: EDGAR'da hangi kavram var (kavram, adet)", """
select i.mnemonic, left(i.name, 18), m.ticker, m.how, array_agg(distinct f.concept order by f.concept), count(*)
from instruments i join edgar_map m using (instrument_id) left join edgar_facts f using (instrument_id)
where i.name ilike 'BERKSHIRE%' or i.name ilike 'ALPHABET%' or i.name ilike 'SHOPIFY%' or i.name ilike 'LIBERTY%' or i.name ilike 'LENNAR%'
group by 1, 2, 3, 4 order by 1"""),
    ("DOGRULAMAYLA ESLESENLER", """
select i.mnemonic, left(i.name, 22), m.ticker, left(m.sec_name, 24), m.how from edgar_map m join instruments i using (instrument_id)
where m.how like 'finansal%' order by i.mnemonic"""),
    ("YAHOO DAHA YENI OZKAYNAK (EDGAR'da en yeni donem eski)", """
with e as (select distinct on (instrument_id) instrument_id, as_of, form from edgar_facts where concept = 0
           order by instrument_id, as_of desc),
y as (select f.instrument_id, max(f.as_of) as as_of from fundamentals f join fundamental_items k on k.code = f.item
      where k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A') group by 1)
select i.mnemonic, left(i.name, 20), e.as_of, e.form, y.as_of, (select max(x.as_of) from edgar_facts x where x.instrument_id = e.instrument_id and x.concept = 1)
from e join y using (instrument_id) join instruments i using (instrument_id) where e.as_of < y.as_of order by y.as_of desc limit 12"""),
    ("EDGAR'DA OZKAYNAK HIC YOK", """
select count(*) from edgar_status s where s.status = 'ok' and not exists
    (select 1 from edgar_facts f where f.instrument_id = s.instrument_id and f.concept = 0)"""),
]


def rapor(cur):
    for baslik, sql in KIYAS_SQL:
        cur.execute(sql)
        kolonlar = [d[0] for d in cur.description]
        for r in cur.fetchall():
            print("KIYAS", baslik, dict(zip(kolonlar, r)))
    for baslik, sql in UYUMSUZ_SQL:
        cur.execute(sql)
        for r in cur.fetchall():
            print("  ", baslik, r)
    for baslik, sql in EK_SQL:
        cur.execute(sql)
        for r in cur.fetchall():
            print("  ", baslik, r)


def calistir(url, ua):
    import psycopg2
    from psycopg2.extras import execute_values
    import temel_yukle as T
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    conn.commit()
    bugun = dt.datetime.now(dt.timezone.utc).date()
    if os.environ.get("RAPOR_SADECE") == "1":
        rapor(cur)
        conn.close()
        return 0
    kod, tj = sec_getir(ua, TICKER_URL)
    if kod != 200:
        print(f"HATA: SEC ticker listesi alinamadi (HTTP {kod}). User-Agent kabul edilmemis olabilir; hicbir sey yazilmadi.")
        return 4
    harita = cik_haritasi(tj)
    import temel_yukle as T
    basliklar = [(int(v['cik_str']), str(v['title']), T._norm(str(v['title']))) for v in tj.values() if 'cik_str' in v and 'title' in v]
    print(f"SEC ticker listesi: {len(harita)} sembol")
    cur.execute("select i.instrument_id, i.isin, i.name, m.yahoo_symbol from instruments i "
                "left join symbol_map m using (instrument_id) where i.listed and i.instrument_type = 'CS' "
                "and left(i.isin, 2) in %s order by i.instrument_id", (ULKELER,))
    hisseler = cur.fetchall()
    cur.execute("select instrument_id, cik from edgar_map")
    mevcut = dict(cur.fetchall())
    print(f"ABD/Kanada ISIN'li hisse {len(hisseler)}; onceden eslesmis {len(mevcut)}")
    t0 = time.time()
    yok_say, sayim = {}, {"eslesti": 0}
    with ThreadPoolExecutor(max_workers=ESZAMANLI) as ex:
        # 1. eslestirme
        bekleyen = [h for h in hisseler if h[0] not in mevcut]
        for b in range(0, len(bekleyen), PARCA):
            parca = bekleyen[b:b + PARCA]
            sonuc = list(ex.map(lambda g: coz(g, harita, basliklar), parca))
            haritalar, durumlar, adayli = [], [], []
            for (iid, isin, ad, _ys), s in zip(parca, sonuc):
                if s[0] == "aday":
                    adayli.append((iid, s[1]))
                elif s[0] == "ok":
                    haritalar.append((iid, s[1], s[2], s[3][:80], bugun, "isim"))
                    mevcut[iid] = s[1]
                    sayim["eslesti"] += 1
                else:
                    durumlar.append((iid, "no_map", bugun, None, (s[1] or "")[:120]))
                    yok_say[s[1].split(":")[0]] = yok_say.get(s[1].split(":")[0], 0) + 1
            # finansal dogrulama: isim kontrolunu gecemeyen adaylar, Yahoo ile ayni donemde >= 2 deger uyusursa kabul edilir
            if adayli:
                ref = yahoo_referans(cur, [a[0] for a in adayli])
                cekilecek = sorted({c[0] for _i, ad_ in adayli for c in ad_})
                facts = {}
                for cik, kod_, j_ in ex.map(lambda c: (c, *sec_getir(ua, FACTS_URL.format(cik=c))), cekilecek):
                    facts[cik] = ayikla(j_, bugun) if kod_ == 200 and j_ else []
                for iid, ad_ in adayli:
                    en_iyi = max(((eslesme_say(facts.get(c[0], []), ref[iid]), c) for c in ad_), key=lambda z: z[0])
                    if en_iyi[0] >= 2:
                        c = en_iyi[1]
                        haritalar.append((iid, c[0], c[1], c[2][:80], bugun, f"finansal dogrulama ({en_iyi[0]} deger)"))
                        mevcut[iid] = c[0]
                        sayim["eslesti"] += 1
                        sayim["dogrulama"] = sayim.get("dogrulama", 0) + 1
                    else:
                        durumlar.append((iid, "no_map", bugun, None, ("aday dogrulanamadi: " + "; ".join(x[2][:25] for x in ad_))[:120]))
                        yok_say["aday dogrulanamadi"] = yok_say.get("aday dogrulanamadi", 0) + 1
            if haritalar:
                execute_values(cur, "insert into edgar_map (instrument_id, cik, ticker, sec_name, resolved_on, how) values %s "
                               "on conflict (instrument_id) do update set cik=excluded.cik, ticker=excluded.ticker, "
                               "sec_name=excluded.sec_name, resolved_on=excluded.resolved_on, how=excluded.how", haritalar)
            if durumlar:
                execute_values(cur, "insert into edgar_status (instrument_id, status, fetched_on, n_values, note) values %s "
                               "on conflict (instrument_id) do update set status=excluded.status, fetched_on=excluded.fetched_on, "
                               "note=excluded.note, updated_at=now()", durumlar)
            conn.commit()
        print(f"Eslestirme bitti: eslesen {len(mevcut)}; eslesmeyen nedenleri {json.dumps(yok_say, ensure_ascii=False)}; {time.time()-t0:.0f} sn")
        # 2. companyfacts
        hedef = [(ua, iid, cik) for iid, cik in sorted(mevcut.items())]
        satir, durum_say = 0, {}
        for b in range(0, len(hedef), PARCA):
            parca = hedef[b:b + PARCA]
            degerler, durumlar, ttmler = [], [], []
            for iid, kod, j in ex.map(_sec_cek, parca):
                if kod == 200 and j:
                    v = ayikla(j, bugun)
                    if v:
                        degerler += [(iid,) + x for x in v]
                        tt = ttm_hesapla([(x[1], x[2], x[3], x[4]) for x in v if x[0] == 1])
                        if tt:
                            ttmler.append((iid,) + tt)
                        durumlar.append((iid, "ok", bugun, len(v), None))
                        durum_say["ok"] = durum_say.get("ok", 0) + 1
                    else:
                        durumlar.append((iid, "no_data", bugun, 0, "us-gaap/dei degeri yok (IFRS ya da bos)"))
                        durum_say["no_data"] = durum_say.get("no_data", 0) + 1
                elif kod == 404:
                    durumlar.append((iid, "no_data", bugun, 0, "HTTP 404"))
                    durum_say["no_data"] = durum_say.get("no_data", 0) + 1
                else:
                    durumlar.append((iid, "error", bugun, None, f"HTTP {kod}"))
                    durum_say["error"] = durum_say.get("error", 0) + 1
            try:
                if degerler:
                    execute_values(cur, "insert into edgar_facts (instrument_id, concept, as_of, start_d, value, filed, form) "
                                   "values %s on conflict do nothing", [(d[0], d[1], d[2], d[3], d[4], d[5], d[6]) for d in degerler],
                                   page_size=5000)
                if ttmler:
                    execute_values(cur, "insert into edgar_ttm (instrument_id, as_of, value, filed, method) values %s "
                                   "on conflict (instrument_id) do update set as_of=excluded.as_of, value=excluded.value, "
                                   "filed=excluded.filed, method=excluded.method, updated_at=now()", ttmler)
                execute_values(cur, "insert into edgar_status (instrument_id, status, fetched_on, n_values, note) values %s "
                               "on conflict (instrument_id) do update set status=case when edgar_status.status='ok' and "
                               "excluded.status<>'ok' then edgar_status.status else excluded.status end, "
                               "fetched_on=excluded.fetched_on, "
                               "n_values=case when excluded.status='ok' then excluded.n_values else edgar_status.n_values end, "
                               "note=excluded.note, updated_at=now()", durumlar)
                conn.commit()
                satir += len(degerler)
            except Exception as e:
                conn.rollback()
                print("HATA: yazma basarisiz (parca geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
                return 1
            if (b // PARCA) % 4 == 3:
                cur.execute("select pg_database_size(current_database())/1048576.0")
                mb = cur.fetchone()[0]
                print(f"  facts {b+len(parca)}/{len(hedef)}  {time.time()-t0:.0f} sn  deger {satir}  veritabani {mb:.0f} MB  {durum_say}")
                if mb >= 900:
                    print("UYARI: veritabani 900 MB esigini asti; durduruldu.")
                    return 3
    cur.execute("select count(*), pg_total_relation_size('edgar_facts') from edgar_facts")
    n, boyut = cur.fetchone()
    cur.execute("select pg_database_size(current_database())")
    db = cur.fetchone()[0]
    print(f"TAMAM: {json.dumps(durum_say)}; eslesmeyen {len(hisseler) - len(mevcut)}; edgar_facts {n} satir, {boyut/1048576:.1f} MB; "
          f"veritabani {db/1048576:.1f} MB; sure {time.time()-t0:.0f} sn")
    rapor(cur)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## EDGAR ({bugun})\n\nEslesen {len(mevcut)}; edgar_facts {n} satir ({boyut/1048576:.1f} MB)\n")
    conn.close()
    return 0


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    if "@" not in ua:
        print("HATA: SEC_USER_AGENT tanimli degil ya da iletisim e-postasi icermiyor (SEC kurali: 'Ad Soyad eposta'); calisma baslamadi.")
        return 4
    return calistir(url, ua)


if __name__ == "__main__":
    sys.exit(main())

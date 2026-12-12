"""Faz 1 - F/K ve PD/DD (euro bazli) icin `valuation_current` gorunumunu olusturur ve saglik raporu basar.

Gorunum her okumada guncel veriden hesaplanir (zamanlama gerekmez). Kurallar (Bahri karari 12.11.2026 + 08.12.2026):
  * Fiyat: Xetra'daki son kapanis (prices). Xetra para birimi EUR degilse ECB kuruyla euroya cevrilir.
  * Piyasa degeri (mcap_eur) = fiyat_eur x hisse sayisi. Hisse sayisi: son donemin OrdinarySharesNumber'i, yoksa ShareIssued
    (kaynak `sh_src` sutununda). Hisse sayisi donem sonundaki degerdir, bugunku degil.
  * KAYNAK SECIMI (10.12.2026 karari): ABD/Kanada hisselerinde EDGAR varsa ve donemi Yahoo'dan en fazla 15 gun eski degilse EDGAR, yoksa Yahoo.
    EDGAR net kar TTM'i TURETILMISTIR (son FY + YTD - onceki yil YTD); kaynak sutunlari ni_src / eq_src / sh_src, yayim tarihleri
    ni_filed / eq_filed / sh_filed (yalniz EDGAR satirlarinda dolu). EDGAR degerleri USD'dir, ECB kuruyla euroya cevrilir.
  * Net kar (Yahoo): son TTM NetIncomeCommonStockholders (ayni donemde ya da daha yeniyse), yoksa TTM NetIncome (`ni_src`).
  * Ozkaynak: en son ceyreklik ya da yillik StockholdersEquity.
  * Mali tablo tutari, kendi para biriminden euroya, KENDI DONEM SONUNDAKI (as_of) ECB kuruyla cevrilir; o tarihte kur yoksa
    (hafta sonu, tatil) 10 gune kadar onceki en son kur alinir; daha eskiyse kur yok sayilir ve oran bos kalir (ornegin RUB 2022 sonrasi).
    Net kar TTM oldugu icin tek kurla (TTM donem sonu) cevrilir; ceyrek bazli ortalama kur KULLANILMAZ (yaklasik bir basitlestirme).
  * F/K = mcap_eur / net kar_eur (net kar <= 0 ise bos). PD/DD = mcap_eur / ozkaynak_eur (ozkaynak <= 0 ise bos).
  * Kalite bayraklari: adr_suspect (adinda ADR gecer; ADR orani bilinmedigi icin fiyat ile hisse sayisi uyusmayabilir),
    stale_price (son fiyat 7 gunden eski). Bayrakli satirlar HESAPTAN CIKARILMAZ, ekran/puanlama bunlari ayiklamalidir.
  * multi_class_suspect: ayni net kari paylasan (ayni sirketin farkli hisse siniflari) satirlarin piyasa degerleri %20'den fazla ayriliyorsa;
    extreme_value: F/K < 2 ya da > 200, PD/DD < 0,1 ya da > 100 (hata olmayabilir, tek seferlik kar/zarar olabilir);
    reliable: fiyat, hisse sayisi ve bayraklar (adr, eski fiyat, cok sinif) acisindan guvenilir. Ekran yalniz reliable satirlari kullanmalidir.
  * as_of yayim tarihi DEGILDIR (donem sonudur): bu gorunum yalniz "bugunku durum" icindir, geriye donuk test icin kullanilmaz.
Gereken ortam degiskeni: NEON_DB_URL.
"""
import os
import sys

GORUNUM_SQL = """
drop view if exists valuation_current;
create view valuation_current as
with
px as (
    select i.instrument_id, p.d as price_date, p.close
    from instruments i
    cross join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) p
),
ni_y as (
    select distinct on (f.instrument_id) f.instrument_id, f.as_of, f.currency, f.value, k.name as src
    from fundamentals f join fundamental_items k on k.code = f.item
    where f.ptype = 'T' and k.name in ('NetIncomeCommonStockholders', 'NetIncome')
    order by f.instrument_id, f.as_of desc, (k.name = 'NetIncome')
),
eq_y as (
    select distinct on (f.instrument_id) f.instrument_id, f.as_of, f.currency, f.value
    from fundamentals f join fundamental_items k on k.code = f.item
    where f.ptype in ('Q', 'A') and k.name = 'StockholdersEquity'
    order by f.instrument_id, f.as_of desc
),
sh_y as (
    select distinct on (f.instrument_id) f.instrument_id, f.as_of, f.value, k.name as src
    from fundamentals f join fundamental_items k on k.code = f.item
    where f.ptype in ('Q', 'A') and k.name in ('OrdinarySharesNumber', 'ShareIssued') and f.value > 0
    order by f.instrument_id, f.as_of desc, (k.name = 'ShareIssued')
),
ed_ni as (
    select instrument_id, as_of, value, filed from edgar_ttm
),
ed_eq as (
    select distinct on (instrument_id) instrument_id, as_of, value,
           min(filed) over (partition by instrument_id, as_of) as filed
    from edgar_facts where concept = 0 order by instrument_id, as_of desc, filed desc
),
ed_sh as (
    select instrument_id, max(as_of) as as_of, max(value) as value, max(filed) as filed
    from (select z.*, max(filed) over (partition by instrument_id) as mf, count(*) over (partition by instrument_id, filed) as n
          from (select distinct instrument_id, as_of, filed, value from edgar_facts where concept = 2 and value > 0) z) w
    where filed = mf and n = 1 group by instrument_id
),
-- Kaynak secimi: EDGAR (resmi, yayim tarihli) varsa ve donemi Yahoo'dan en fazla 15 gun eski degilse EDGAR, yoksa Yahoo.
ni as (
    select instrument_id, case when ke then e_as_of else y_as_of end as as_of, case when ke then 'USD' else y_cur end as currency,
           case when ke then e_val else y_val end as value,
           case when ke then 'EDGAR TTM (turetilmis)' else y_src end as src, case when ke then e_filed end as filed
    from (select coalesce(e.instrument_id, y.instrument_id) as instrument_id, e.as_of as e_as_of, e.value as e_val, e.filed as e_filed,
                 y.as_of as y_as_of, y.currency as y_cur, y.value as y_val, y.src as y_src,
                 (e.instrument_id is not null and (y.as_of is null or e.as_of >= y.as_of - 15)) as ke
          from ed_ni e full join ni_y y on y.instrument_id = e.instrument_id) z
),
eq as (
    select instrument_id, case when ke then e_as_of else y_as_of end as as_of, case when ke then 'USD' else y_cur end as currency,
           case when ke then e_val else y_val end as value, case when ke then 'EDGAR' else 'Yahoo' end as src,
           case when ke then e_filed end as filed
    from (select coalesce(e.instrument_id, y.instrument_id) as instrument_id, e.as_of as e_as_of, e.value as e_val, e.filed as e_filed,
                 y.as_of as y_as_of, y.currency as y_cur, y.value as y_val,
                 (e.instrument_id is not null and (y.as_of is null or e.as_of >= y.as_of - 15)) as ke
          from ed_eq e full join eq_y y on y.instrument_id = e.instrument_id) z
),
sh as (
    select instrument_id, case when ke then e_as_of else y_as_of end as as_of, case when ke then e_val else y_val end as value,
           case when ke then 'EDGAR kapak sayfasi' else y_src end as src, case when ke then e_filed end as filed
    from (select coalesce(e.instrument_id, y.instrument_id) as instrument_id, e.as_of as e_as_of, e.value as e_val, e.filed as e_filed,
                 y.as_of as y_as_of, y.value as y_val, y.src as y_src,
                 (e.instrument_id is not null and (y.as_of is null or e.as_of >= y.as_of - 15)) as ke
          from ed_sh e full join sh_y y on y.instrument_id = e.instrument_id) z
),
ham as (
select
    i.instrument_id, i.isin, i.mnemonic, i.name, i.currency as price_currency,
    px.price_date, px.close as price_raw,
    px.close / case when i.currency = 'EUR' then 1.0 else fp.rate end as price_eur,
    sh.value as shares, sh.src as sh_src, sh.as_of as sh_asof,
    px.close / case when i.currency = 'EUR' then 1.0 else fp.rate end * sh.value as mcap_eur,
    ni.currency as ni_currency, ni.as_of as ni_asof, ni.src as ni_src, ni.value as ni_raw,
    fn.rate as ni_fx, ni.value / fn.rate as ni_eur,
    eq.currency as eq_currency, eq.as_of as eq_asof, eq.value as eq_raw,
    fe.rate as eq_fx, eq.value / fe.rate as eq_eur,
    (i.name ~* '(^|[^A-Z])ADR([^A-Z]|$)') as adr_suspect,
    (px.price_date < current_date - 7) as stale_price,
    case when ni.value > 0 and fn.rate is not null and sh.value is not null and px.close is not null
              and (i.currency = 'EUR' or fp.rate is not null)
         then (px.close / case when i.currency = 'EUR' then 1.0 else fp.rate end * sh.value) / (ni.value / fn.rate) end as pe,
    case when eq.value > 0 and fe.rate is not null and sh.value is not null and px.close is not null
              and (i.currency = 'EUR' or fp.rate is not null)
         then (px.close / case when i.currency = 'EUR' then 1.0 else fp.rate end * sh.value) / (eq.value / fe.rate) end as pb,
    ni.filed as ni_filed, eq.src as eq_src, eq.filed as eq_filed, sh.filed as sh_filed
from instruments i
join px on px.instrument_id = i.instrument_id
left join ni on ni.instrument_id = i.instrument_id
left join eq on eq.instrument_id = i.instrument_id
left join sh on sh.instrument_id = i.instrument_id
left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.price_date
                   and r.d >= px.price_date - 10 order by r.d desc limit 1) fp on i.currency <> 'EUR'
left join lateral (select case when ni.currency = 'EUR' then 1.0 else
                       (select r.rate from fx_rates r where r.currency = ni.currency and r.d <= ni.as_of
                        and r.d >= ni.as_of - 10 order by r.d desc limit 1) end as rate) fn on true
left join lateral (select case when eq.currency = 'EUR' then 1.0 else
                       (select r.rate from fx_rates r where r.currency = eq.currency and r.d <= eq.as_of
                        and r.d >= eq.as_of - 10 order by r.d desc limit 1) end as rate) fe on true
where i.listed and i.instrument_type = 'CS'
),
grp as (
    -- Ayni sirketin farkli hisse siniflari ayni net kar / donem / para birimini paylasir; bu satirlarin piyasa degerleri birbirine
    -- yakin olmalidir (ornek Alphabet A ve C). Yahoo degerleri milyona yuvarlar; tesadufi esitligi elemek icin adin ilk 4 harfi de ayni olmali. %20'den fazla fark varsa Yahoo hisse sayisi bir sinifa aittir: supheli.
    select ham.*,
           count(*) over w as g_n, min(mcap_eur) over w as g_min, max(mcap_eur) over w as g_max
    from ham
    window w as (partition by (case when ni_raw is not null then ni_raw end), ni_asof, ni_currency, left(upper(name), 4))
)
select grp.*,
       (ni_raw is not null and g_n > 1 and g_min is not null and g_min > 0 and g_max / g_min > 1.2) as multi_class_suspect,
       (coalesce(pe, 0) > 200 or (pe is not null and pe < 2) or coalesce(pb, 0) > 100 or (pb is not null and pb < 0.1)) as extreme_value,
       (mcap_eur is not null and not adr_suspect and not stale_price
        and not (ni_raw is not null and g_n > 1 and g_min is not null and g_min > 0 and g_max / g_min > 1.2)) as reliable
from grp;
"""


def calistir(url):
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    import edgar_yukle
    cur.execute(edgar_yukle.SEMA_SQL)
    cur.execute(GORUNUM_SQL)
    conn.commit()
    cur.execute("select count(*), count(price_eur), count(shares), count(ni_eur), count(eq_eur), count(mcap_eur), count(pe), count(pb) "
                "from valuation_current")
    n, npx, nsh, nni, neq, nm, npe, npb = cur.fetchone()
    print(f"KAPSAM: hisse {n}; fiyat_eur {npx}; hisse sayisi {nsh}; net kar_eur {nni}; ozkaynak_eur {neq}; piyasa degeri {nm}; "
          f"F/K {npe}; PD/DD {npb}")
    cur.execute("select count(*) filter (where price_date < current_date - 7), max(price_date), min(price_date) from valuation_current")
    print("FIYAT TAZELIGI (7 gunden eski, en yeni, en eski):", cur.fetchone())
    cur.execute("select ni_currency, count(*), count(pe), count(*) filter (where ni_fx is null and ni_raw is not null) "
                "from valuation_current where ni_raw is not null group by 1 order by 2 desc")
    print("NET KAR PARA BIRIMI (para, adet, F/K olan, kuru bulunamayan):", cur.fetchall())
    cur.execute("select count(*) filter (where ni_raw <= 0), count(*) filter (where eq_raw <= 0), "
                "count(*) filter (where ni_raw is null), count(*) filter (where eq_raw is null), count(*) filter (where shares is null) "
                "from valuation_current")
    print("BOS NEDENLERI (net kar<=0, ozkaynak<=0, net kar yok, ozkaynak yok, hisse sayisi yok):", cur.fetchone())
    cur.execute("select eq_src, count(*) from valuation_current group by 1 order by 2 desc")
    print("OZKAYNAK KAYNAGI:", cur.fetchall())
    cur.execute("select count(*) filter (where ni_filed is not null), count(*) filter (where eq_filed is not null), "
                "count(*) filter (where sh_filed is not null), percentile_cont(0.5) within group (order by current_date - ni_filed), "
                "percentile_cont(0.5) within group (order by current_date - sh_filed) from valuation_current")
    print("EDGAR YAYIM TARIHLI (net kar, ozkaynak, hisse; medyan yas gun: net kar, hisse):", cur.fetchone())
    cur.execute("select sh_src, count(*) from valuation_current group by 1 order by 2 desc")
    print("HISSE KAYNAGI:", cur.fetchall())
    cur.execute("select ni_src, count(*) from valuation_current group by 1 order by 2 desc")
    print("NET KAR KAYNAGI:", cur.fetchall())
    cur.execute("select count(*) filter (where adr_suspect), count(*) filter (where adr_suspect and pe is not null), "
                "count(*) filter (where stale_price) from valuation_current")
    print("BAYRAKLAR (ADR suphesi, ADR ve F/K olan, eski fiyat):", cur.fetchone())
    cur.execute("select mnemonic, left(name,26), round((mcap_eur/1e9)::numeric,1), round(pe::numeric,1) from valuation_current "
                "where adr_suspect and mcap_eur is not null order by mcap_eur desc limit 12")
    for r in cur.fetchall():
        print("   ADR ORNEK", r)
    cur.execute("select count(*) filter (where multi_class_suspect), count(*) filter (where reliable), "
                "count(*) filter (where reliable and pe is not null), count(*) filter (where reliable and pb is not null), "
                "count(*) filter (where reliable and extreme_value), count(*) filter (where not reliable) from valuation_current")
    print("GUVENILIRLIK (cok sinif suphesi, guvenilir, guvenilir+F/K, guvenilir+PD/DD, guvenilir+uc deger, guvenilmez):", cur.fetchone())
    cur.execute("select mnemonic, left(name,24), round((mcap_eur/1e9)::numeric,2), round(pe::numeric,2), g_n from valuation_current "
                "where multi_class_suspect order by mcap_eur desc nulls last limit 30")
    for r in cur.fetchall():
        print("   COK SINIF SUPHESI", r)
    cur.execute("select isin, mnemonic, left(name,20), shares, round(price_eur::numeric,2), price_date, ni_raw from valuation_current "
                "where multi_class_suspect order by ni_raw, mcap_eur desc limit 24")
    for r in cur.fetchall():
        print("   SUPHE AYRINTI", r)
    cur.execute("select mnemonic, left(name,24), round((mcap_eur/1e9)::numeric,2), g_n, round((g_max/g_min)::numeric,2) from valuation_current "
                "where ni_raw is not null and g_n > 1 and not multi_class_suspect order by mcap_eur desc nulls last limit 12")
    for r in cur.fetchall():
        print("   COK SINIF TUTARLI", r)
    cur.execute("select percentile_cont(array[0.05,0.25,0.5,0.75,0.95]) within group (order by pe), "
                "(select percentile_cont(array[0.05,0.25,0.5,0.75,0.95]) within group (order by pb) from valuation_current) "
                "from valuation_current")
    pe_p, pb_p = cur.fetchone()
    print("F/K yuzdelikleri (5,25,50,75,95):", [round(x, 2) for x in pe_p])
    print("PD/DD yuzdelikleri (5,25,50,75,95):", [round(x, 2) for x in pb_p])
    cur.execute("select count(*) filter (where pe > 100), count(*) filter (where pe < 2), count(*) filter (where pb > 30), "
                "count(*) filter (where pb < 0.1) from valuation_current")
    print("UC DEGERLER (F/K>100, F/K<2, PD/DD>30, PD/DD<0.1):", cur.fetchone())
    cur.execute("select mnemonic, left(name,22), ni_currency, round((mcap_eur/1e9)::numeric,1), round(pe::numeric,1), round(pb::numeric,2), "
                "ni_asof, price_date from valuation_current where mcap_eur is not null order by mcap_eur desc limit 25")
    for r in cur.fetchall():
        print("   EN BUYUK", r)
    cur.execute("select mnemonic, left(name,22), ni_currency, round((mcap_eur/1e9)::numeric,2), round(pe::numeric,1), round(pb::numeric,2), "
                "shares, price_eur from valuation_current where pe is not null order by pe desc limit 8")
    for r in cur.fetchall():
        print("   EN YUKSEK F/K", r)
    cur.execute("select mnemonic, left(name,22), ni_currency, round((mcap_eur/1e9)::numeric,3), round(pe::numeric,2), round(pb::numeric,2), "
                "shares, price_eur from valuation_current where pe is not null order by pe asc limit 8")
    for r in cur.fetchall():
        print("   EN DUSUK F/K", r)
    cur.execute("select mnemonic, left(name,22), ni_currency, round((mcap_eur/1e9)::numeric,2), round(pb::numeric,2), shares, price_eur "
                "from valuation_current where pb is not null order by pb desc limit 6")
    for r in cur.fetchall():
        print("   EN YUKSEK PD/DD", r)
    cur.execute("select mnemonic, left(name,22), ni_currency, round((mcap_eur/1e9)::numeric,3), round(pb::numeric,3), shares, price_eur "
                "from valuation_current where pb is not null order by pb asc limit 6")
    for r in cur.fetchall():
        print("   EN DUSUK PD/DD", r)
    cur.execute("select mnemonic, left(name,22), ni_currency, ni_asof, ni_fx, round((mcap_eur/1e9)::numeric,2), round(pe::numeric,1) "
                "from valuation_current where ni_currency in ('USD','CHF','GBP','SEK','DKK') and pe is not null "
                "order by random() limit 10")
    for r in cur.fetchall():
        print("   YABANCI PARA ORNEK", r)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## valuation_current\n\nHisse {n}; F/K {npe}; PD/DD {npb}\n")
    conn.close()
    return 0


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    return calistir(url)


if __name__ == "__main__":
    sys.exit(main())

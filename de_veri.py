"""Faz 1 ekran - veri katmani. Yalniz OKUR (salt okunur oturum). Streamlit'e bagimli degildir; her fonksiyon (url, ...) alir ve pandas DataFrame dondurur.
Onbellekleme app.py'de st.cache_data ile yapilir. Tum tutarlar avro bazli valuation_current gorunumunden gelir (bkz. oran_hesapla.py)."""
import datetime as dt

import pandas as pd

CS = "CS"
FON_TURLERI = ("ETF", "ETC", "ETN")


def _sorgu(url, sql, params=None):
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute(sql, params)
        kolonlar = [c[0] for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=kolonlar)
    finally:
        conn.close()


OZET_SQL = """
select count(*) filter (where listed) as toplam,
       count(*) filter (where listed and instrument_type = 'CS') as hisse,
       count(*) filter (where listed and instrument_type = 'ETF') as etf,
       count(*) filter (where listed and instrument_type = 'ETC') as etc,
       count(*) filter (where listed and instrument_type = 'ETN') as etn,
       count(*) filter (where listed and instrument_type = 'CRYPTO') as kripto,
       (select max(last_date) from price_status) as son_fiyat,
       (select max(d) from fx_rates) as son_kur
from instruments
"""

HISSE_SQL = """
select v.instrument_id, v.isin, v.mnemonic, v.name, v.price_currency, v.price_date, v.price_eur, v.mcap_eur, v.pe, v.pb,
       v.adr_suspect, v.stale_price, v.multi_class_suspect, v.extreme_value, v.reliable,
       (v.ni_raw is null or v.eq_raw is null) as eksik_temel,
       v.ni_eur, v.eq_eur, v.shares, v.ni_asof, v.eq_asof, v.sh_asof, v.ni_src, v.eq_src, v.sh_src, v.price_raw,
       case when p1.close > 0 then (v.price_raw / p1.close - 1) * 100 end as d1,
       case when pm.close > 0 then (v.price_raw / pm.close - 1) * 100 end as m1,
       case when py.close > 0 then (v.price_raw / py.close - 1) * 100 end as y1
from valuation_current v
left join lateral (select close from prices where instrument_id = v.instrument_id and d < v.price_date order by d desc limit 1) p1 on true
left join lateral (select close from prices where instrument_id = v.instrument_id and d <= v.price_date - 30 order by d desc limit 1) pm on true
left join lateral (select close from prices where instrument_id = v.instrument_id and d <= v.price_date - 365 order by d desc limit 1) py on true
order by v.mcap_eur desc nulls last, v.name
"""

FON_SQL = """
select i.instrument_id, i.isin, i.mnemonic, i.name, i.instrument_type as tur, i.currency, px.d as price_date, px.close as price_raw,
       case when i.currency = 'EUR' then px.close else px.close / fx.rate end as price_eur,
       case when pr.close > 0 then (px.close / pr.close - 1) * 100 end as d1
from instruments i
left join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) px on true
left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.d order by r.d desc limit 1) fx on true
left join lateral (select close from prices where instrument_id = i.instrument_id and d < px.d order by d desc limit 1) pr on true
where i.listed and i.instrument_type = any(%s)
order by i.instrument_type, i.name
"""

KRIPTO_SQL = """
select i.instrument_id, i.isin, i.mnemonic, i.name, i.currency, px.d as price_date, px.close as price_raw, px.volume as ciro,
       case when pr.close > 0 then (px.close / pr.close - 1) * 100 end as d1
from instruments i
left join lateral (select d, close, volume from prices where instrument_id = i.instrument_id order by d desc limit 1) px on true
left join lateral (select close from prices where instrument_id = i.instrument_id and d < px.d order by d desc limit 1) pr on true
where i.listed and i.instrument_type = 'CRYPTO'
order by px.volume desc nulls last, i.name
"""

TEMETTU_LISTE_SQL = """
select s.instrument_id, s.isin, s.mnemonic, s.name, s.currency, s.instrument_type, s.price_date, s.price_raw, s.kur, t.ttm, t.n_pay, ls.son_d, ls.son_tutar
from (select i.instrument_id, i.isin, i.mnemonic, i.name, i.currency, i.instrument_type, px.d as price_date, px.close as price_raw,
             case when i.currency = 'EUR' then 1.0 else 1.0 / fx.rate end as kur
      from instruments i
      join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) px on true
      left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.d order by r.d desc limit 1) fx on true
      where i.listed and i.instrument_type in ('CS', 'ETF')) s
join lateral (select sum(a.amount)::float8 as ttm, count(*) as n_pay from corporate_actions a
              where a.instrument_id = s.instrument_id and a.kind = 'dividend' and a.d > greatest(s.price_date, current_date) - 365 and a.d <= greatest(s.price_date, current_date)) t on t.n_pay > 0
join lateral (select a.d as son_d, a.amount::float8 as son_tutar from corporate_actions a
              where a.instrument_id = s.instrument_id and a.kind = 'dividend' order by a.d desc limit 1) ls on true
order by t.ttm / nullif(s.price_raw, 0) desc nulls last, s.name
"""

TAKVIM_SQL = "select instrument_id, ex_date, pay_date, fetched_on from dividend_calendar where ex_date >= current_date"

IPO_SQL = """
select l.kayit_id, l.first_day, l.segment, l.tur, l.company, l.isin, l.symbol, l.country, l.sector, l.offering_start, l.offering_end, l.issuing_method,
       l.bb_low, l.bb_high, l.sub_price, l.first_price, l.placement_excl, l.placement_incl, l.placement_shares, l.new_shares, l.existing_shares,
       l.mcap_first, l.free_float_pct, l.chg_vs_issue, l.info, l.link, l.fetched_on,
       m.instrument_id, coalesce(m.mnemonic, l.symbol) as mnemonic, m.currency, m.price_date, m.price_raw, m.price_eur, m.d1
from ipo_listings l
left join lateral (
    select i.instrument_id, i.mnemonic, i.currency, px.d as price_date, px.close as price_raw,
           case when i.currency = 'EUR' then px.close else px.close / fx.rate end as price_eur,
           case when pr.close > 0 then (px.close / pr.close - 1) * 100 end as d1
    from instruments i
    left join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) px on true
    left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= px.d order by r.d desc limit 1) fx on true
    left join lateral (select close from prices where instrument_id = i.instrument_id and d < px.d order by d desc limit 1) pr on true
    where i.isin = l.isin and i.listed and i.instrument_type = 'CS' and px.d is not null
    order by (i.currency = 'EUR') desc, i.instrument_id
    limit 1) m on true
where l.first_day >= current_date - 730
order by l.first_day desc, l.company
"""

SKOR_SQL = """
select instrument_id, hesaplandi, fiyat_gunu, bayat, durum, gecmis_gun, rsi, ret1m, ret3m, vol, trend, ma20, ma20_oran, sma60_alti, ma50, macd, macd_sig, h52, l52, pos52, max_dd,
       hacim_trendi, hacim_orani, skor_duz, dd_duz, temel_var, pe as skor_pe, pb as skor_pb, dy, rsi_s, mom_s, vol_s, fk_s, pdd_s, tem_s,
       taban_skor, yas_kademe, yas_carpan, veri_sinirli, skor, sinyal
from scores
"""

SEMBOL_SQL = "select symbol from price_status where instrument_id = %s"

FIYAT_SQL = "select d, close, volume from prices where instrument_id = %s and d >= %s order by d"

TEMEL_GECMIS_SQL = """
select 'ni' as kalem, as_of, filed as yayim, value, 'EDGAR' as kaynak, 'USD' as para from edgar_ttm_hist where instrument_id = %(i)s
union all
select 'eq', as_of, filed, value, 'EDGAR', 'USD' from edgar_eq_hist where instrument_id = %(i)s
union all
select case when k.name in ('NetIncome', 'NetIncomeCommonStockholders') then 'ni' else 'eq' end, f.as_of, null::date, f.value, 'Yahoo', f.currency
from fundamentals f join fundamental_items k on k.code = f.item
where f.instrument_id = %(i)s and f.ptype = 'A' and k.name in ('NetIncome', 'StockholdersEquity')
order by 1, 2
"""

TEMETTU_SQL = ("select d, kind, amount, numerator, denominator from corporate_actions where instrument_id = %s order by d desc limit 60")

KUR_SQL = """
select currency, d, rate, lag_rate from (
    select currency, d, rate, lag(rate) over (partition by currency order by d) as lag_rate,
           row_number() over (partition by currency order by d desc) as rn
    from fx_rates where d >= (select max(d) from fx_rates) - 40) z
where rn = 1 order by currency
"""

KUR_GECMIS_SQL = "select d, rate from fx_rates where currency = %s and d >= %s order by d"

SAGLIK_SQL = {
    "gun": "select d, count(*) as adet from prices where d >= (select max(last_date) from price_status) - 20 group by 1 order by 1 desc limit 10",
    "durum": "select status, count(*) as adet from price_status group by 1 order by 2 desc",
    "temel": "select status, count(*) as adet from fundamentals_status group by 1 order by 2 desc",
    "db": "select pg_database_size(current_database()) / 1048576.0 as mb",
    "olcum": "select olculdu, db_bayt / 1048576.0 as mb, fiyat_satir from depo_olcum order by olculdu desc limit 12",
}


SURUM_SQL = """select (select max(hesaplandi) from scores)::text, (select date_trunc('hour', max(updated_at)) from price_status)::text, (select max(last_date) from price_status)::text,
       (select max(d) from fx_rates)::text"""


def veri_surumu(url):
    """Fiyat, skor ve kur verisinin surumu (tek kucuk satir); okunamazsa None (onbellek oldugu gibi kalir)."""
    try:
        return tuple(_sorgu(url, SURUM_SQL).iloc[0])
    except Exception:
        return None


def denetim(url):
    """Veri denetiminin son sonucu (veri_denetim.py) ya da None (henuz calismadi / okunamadi)."""
    try:
        d = _sorgu(url, "select zaman, son_gun, islem_gunu, tamamlanan, yahoo_bos, islem_yok, alarm, now() - zaman > interval '4 days' as eski from veri_denetim order by zaman desc limit 1")
        return None if d.empty else d.iloc[0].to_dict()
    except Exception:
        return None


def ozet(url):
    return _sorgu(url, OZET_SQL).iloc[0].to_dict()


def hisseler(url):
    return _sorgu(url, HISSE_SQL)


def fonlar(url):
    return _sorgu(url, FON_SQL, (list(FON_TURLERI),))


def doviz(url):
    """ECB kurlarindan turetilen XXX/EUR doviz enstrumanlari (tur 'FX'; fiyat = 1 birim XXX'in avro karsiligi): son fiyat, onceki fiyata gore gunluk degisim."""
    return _sorgu(url, FON_SQL, (["FX"],)).sort_values("instrument_id").reset_index(drop=True)       # kimlik sirasi = doviz_yukle.PARALAR (USD ilk)


def kripto_pazar(url, instrument_id):
    """Kripto enstrumani icin isin ('BITVAVO:BTC-EUR'); kripto degilse None."""
    d = _sorgu(url, "select isin from instruments where instrument_id = %s and instrument_type = 'CRYPTO'", (int(instrument_id),))
    return None if d.empty else d.iloc[0, 0]


def kripto(url):
    return _sorgu(url, KRIPTO_SQL)


def temettu_takvimi(url):
    """Gelecek (bugun ve sonrasi) hak edis gunu olan kayitlar: instrument_id, ex_date, pay_date, fetched_on. Tablo yoksa (is hic calismadiysa) bos cerceve."""
    try:
        return _sorgu(url, TAKVIM_SQL)
    except Exception:
        return pd.DataFrame({"instrument_id": pd.Series(dtype="int64"), "ex_date": [], "pay_date": [], "fetched_on": []})


HABER_LIMIT = 300                                                                                 # bir sayfa yuklemesinde okunan en cok haber (Neon veri cikisi icin sinirli)


def haber_akisi(url, saat=48, limit=HABER_LIMIT):
    """Son `saat` saatin haberleri (en yeni once) + kaynak durumlari. Tablo yoksa (haber_izle.py hic calismadiysa) bos cerceveler."""
    try:
        d = _sorgu(url, "select url, source, lang, published, title, summary, title_tr, summary_tr, title_de, summary_de, title_en, summary_en from news_feed "
                        "where published >= now() - make_interval(hours => %s) order by published desc limit %s", (int(saat), int(limit)))
    except Exception:
        d = pd.DataFrame()
    try:
        k = _sorgu(url, "select source, last_ok, last_count, last_error from news_source_status order by source")
    except Exception:
        k = pd.DataFrame()
    return d, k


def haber_goster(satir, dil):
    """Bir haber satiri icin gosterilecek (baslik, ozet, durum). durum: False = haber zaten secili dilde; True = secili dile cevrilmis; None = ceviri yok, orijinal gosterilir (ekran not duser).
    Ceviri yoksa uydurulmaz. Bos degerler pandas'ta None/NaN gelebilir: metin olmayan her sey bos sayilir."""
    def m(x):
        return x.strip() if isinstance(x, str) else ""
    if satir["lang"] == dil:
        return m(satir["title"]), m(satir["summary"]), False
    b = m(satir.get(f"title_{dil}"))
    if b:
        return b, m(satir.get(f"summary_{dil}")), True
    return m(satir["title"]), m(satir["summary"]), None


def ipo_listesi(url):
    """Son 24 ayda Frankfurt Borsasi'na gelen sirketler (Deutsche Borse 'Neue Unternehmen') + evrenimizde eslesen hissenin son fiyati (ISIN ile).
    Tablo yoksa (yukleme hic calismadiysa) bos cerceve."""
    try:
        d = _sorgu(url, IPO_SQL)
    except Exception:
        return pd.DataFrame()
    try:                                                                                          # Graham / Carpan (arz_deger_hesapla.py); tablo henuz yoksa sutunlar bos
        v = _sorgu(url, "select kayit_id, graham, carpan, donem as deger_donemi, neden as deger_neden from ipo_degerleme")
        d = d.merge(v, on="kayit_id", how="left")
    except Exception:
        d["graham"] = float("nan"); d["carpan"] = float("nan"); d["deger_donemi"] = None; d["deger_neden"] = None
    return d


def temettu_listesi(url):
    """Son 12 ayda temettu kaydi olan hisse/ETF'ler: 12 aylik toplam, odeme sayisi, son temettu gunu ve tutari (12 ay = son fiyat gununden geriye 365 gun)."""
    return _sorgu(url, TEMETTU_LISTE_SQL)


def skorlar(url):
    """scores tablosu (gunluk skor betigi yazar). Tablo henuz yoksa bos DataFrame doner."""
    try:
        return _sorgu(url, SKOR_SQL)
    except Exception:
        return pd.DataFrame()


def semboller(url):
    """{instrument_id: Yahoo sembolu} (price_status.symbol); anlik fiyat katmani icin."""
    d = _sorgu(url, "select instrument_id, symbol from price_status where symbol is not null")
    return {int(i): s for i, s in zip(d["instrument_id"], d["symbol"])}


def sembol(url, instrument_id):
    d = _sorgu(url, SEMBOL_SQL, (int(instrument_id),))
    return None if d.empty else d.iloc[0, 0]


def kapanis_gunleri(url, instrument_id, gunler):
    """Belirli gunlerin kayitli kapanis ve hacmi {gun: (kapanis, hacim)}; okunamazsa bos."""
    try:
        d = _sorgu(url, "select d, close, volume from prices where instrument_id = %s and d = any(%s)", (int(instrument_id), list(gunler)))
        return {r.d: (r.close, None if pd.isna(r.volume) else r.volume) for r in d.itertuples()}
    except Exception:
        return {}


def fiyat_gecmisi(url, instrument_id, gun):
    bas = dt.date.today() - dt.timedelta(days=gun)
    return _sorgu(url, FIYAT_SQL, (int(instrument_id), bas))


def temel_gecmisi(url, instrument_id):
    return _sorgu(url, TEMEL_GECMIS_SQL, {"i": int(instrument_id)})


def temettuler(url, instrument_id):
    return _sorgu(url, TEMETTU_SQL, (int(instrument_id),))


def kurlar(url):
    return _sorgu(url, KUR_SQL)


def kur_gecmisi(url, para, gun):
    return _sorgu(url, KUR_GECMIS_SQL, (para, dt.date.today() - dt.timedelta(days=gun)))


def saglik(url):
    """Saglik raporu tablolari sozlugu; tablo yoksa (ornegin depo_olcum henuz olusmadiysa) bos DataFrame."""
    cikti = {}
    for ad, sql in SAGLIK_SQL.items():
        try:
            cikti[ad] = _sorgu(url, sql)
        except Exception:
            cikti[ad] = pd.DataFrame()
    return cikti

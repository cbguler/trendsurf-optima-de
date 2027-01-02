# -*- coding: utf-8 -*-
"""Butce optimizasyonu icin evren okuyucu (YALNIZ OKUR). Streamlit'e bagimli degil; her fonksiyon (url) alir ve DataFrame dondurur."""
import pandas as pd

EVREN_SQL = """
select i.instrument_id, i.isin, i.mnemonic, i.name, i.instrument_type, i.product_group_desc, i.currency,
       px.d as fiyat_tarihi, px.close as son_fiyat,
       c.ort_ciro,
       s.skor, s.sinyal, s.bayat, s.rsi, s.ret1m, s.ret3m, s.vol, s.ma20_oran, s.sma60_alti, s.veri_sinirli, s.gecmis_gun,
       (case when i.instrument_type = 'CS' then coalesce(v.reliable, false) else true end) as guvenilir
from instruments i
left join lateral (select d, close from prices where instrument_id = i.instrument_id order by d desc limit 1) px on true
left join lateral (select avg(case when i.instrument_type = 'CRYPTO' then volume else close * volume end) as ort_ciro
                   from (select close, volume from prices where instrument_id = i.instrument_id order by d desc limit 20) z) c on true
left join scores s on s.instrument_id = i.instrument_id
left join valuation_current v on v.instrument_id = i.instrument_id
where i.listed and not (i.instrument_type = 'CRYPTO' and coalesce(i.mnemonic, '') ~ '^(EUR|USD)')      -- para tokenlari (kripto_yukle.PARA_ON_EK)
"""


def evren_oku(url) -> pd.DataFrame:
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute(EVREN_SQL)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    finally:
        conn.close()


def fiyat_gecmisi_oku(url, ids, takvim_gun=150) -> pd.DataFrame:
    """Klasik yontemlerin kovaryans hesabi icin kapanis gecmisi (YALNIZ OKUR): (tarih x instrument_id) DataFrame, son `takvim_gun` takvim gunu.
    Bolunme duzeltmesi simulasyondakiyle ayni (corporate_actions 'split'; seri duzeltilmemisse bolunme oncesi fiyatlar oranla carpilir).
    Takvim: hafta ici gunler; kripto disindaki enstrumanlarin en az %25'i fiyat girmis olmali (resmi tatiller elenir; esik burada CAGRILAN kume uzerindedir), bosluklar ileri doldurulur."""
    import psycopg2
    ids = [int(i) for i in ids]
    if not ids:
        return pd.DataFrame()
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute("select instrument_id, d, close::float8 from prices where instrument_id = any(%s) and d >= current_date - %s and close > 0 order by d", (ids, int(takvim_gun)))
        fiyat = pd.DataFrame(cur.fetchall(), columns=["instrument_id", "d", "close"])
        cur.execute("select instrument_id, d, numerator::float8, denominator::float8 from corporate_actions where kind = 'split' and d >= current_date - %s and instrument_id = any(%s)", (int(takvim_gun), ids))
        bolunme = [(int(a), b, c, d_) for a, b, c, d_ in cur.fetchall()]
        cur.execute("select instrument_id from instruments where instrument_type = 'CRYPTO' and instrument_id = any(%s)", (ids,))
        kripto = {int(r[0]) for r in cur.fetchall()}
    finally:
        conn.close()
    if fiyat.empty:
        return pd.DataFrame()
    if bolunme:
        from de_simulasyon import bolunme_duzelt
        fiyat, _ = bolunme_duzelt(fiyat, bolunme)
    fiyat["d"] = pd.to_datetime(fiyat["d"])
    P = fiyat.pivot_table(index="d", columns="instrument_id", values="close", aggfunc="last")
    kripto_disi = [c for c in P.columns if c not in kripto]
    sayi = P[kripto_disi].notna().sum(axis=1) if kripto_disi else P.notna().sum(axis=1)
    esit = 0.25 * (len(kripto_disi) or len(P.columns))
    P = P[(P.index.weekday < 5) & (sayi.reindex(P.index).values >= esit)]
    return P.ffill()

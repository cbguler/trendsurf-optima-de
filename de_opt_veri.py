# -*- coding: utf-8 -*-
"""Butce optimizasyonu icin evren okuyucu (YALNIZ OKUR). Streamlit'e bagimli degil; her fonksiyon (url) alir ve DataFrame dondurur."""
import pandas as pd

EVREN_SQL = """
select i.instrument_id, i.mnemonic, i.name, i.instrument_type, i.product_group_desc, i.currency,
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
where i.listed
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

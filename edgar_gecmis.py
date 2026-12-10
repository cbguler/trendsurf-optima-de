"""Faz 1 - EDGAR'dan YAYIM TARIHLI (point-in-time) gecmis ozkaynak ve net kar TTM serileri.

Girdi: `edgar_facts` (edgar_yukle.py). Cikti (hepsi turetilmis tablolar, her calismada yeniden uretilir):
  * edgar_eq_hist(instrument_id, as_of, value, filed): her donem sonu icin ILK bildirilen ozkaynak ve ilk bildirim tarihi.
  * edgar_ttm_hist(instrument_id, as_of, value, filed, method): her donem sonu icin, YALNIZ o tarihe kadar (filed <= ilk bildirim tarihi)
    bildirilmis verilerle hesaplanan son 12 ay net kar (TURETILMIS: FY ya da FY + YTD - onceki yil YTD; bkz. edgar_yukle.ttm_hesapla).
Geriye donuk test kurali: T tarihinde bilinen en son deger = `filed <= T` olan satirlar arasinda as_of'u en buyuk olan.
  select distinct on (instrument_id) * from edgar_ttm_hist where filed <= :T order by instrument_id, as_of desc, filed desc
Ilk bildirimden sonraki duzeltmeler (restatement) bu tablolara YANSIMAZ; guncel degerler `edgar_facts` icinde kalir.
Gereken ortam degiskeni: NEON_DB_URL.
"""
import os
import sys
import time

SEMA_SQL = """
create table if not exists edgar_eq_hist (
    instrument_id integer not null,
    as_of         date    not null,
    value         double precision not null,
    filed         date    not null,
    primary key (instrument_id, as_of)
);
create table if not exists edgar_ttm_hist (
    instrument_id integer not null,
    as_of         date    not null,
    value         double precision not null,
    filed         date    not null,
    method        text    not null,
    primary key (instrument_id, as_of)
);
create index if not exists edgar_eq_hist_filed on edgar_eq_hist (filed);
create index if not exists edgar_ttm_hist_filed on edgar_ttm_hist (filed);
alter table edgar_eq_hist enable row level security;
alter table edgar_ttm_hist enable row level security;
"""


def ozkaynak_gecmisi(satirlar):
    """[(as_of, deger, filed)] -> [(as_of, ilk bildirilen deger, ilk bildirim tarihi)] (donem sonuna gore tekil, sirali)."""
    ilk = {}
    for as_of, val, filed in satirlar:
        if filed < as_of:   # bildirimden sonraki doneme etiketlenmis (veri hatasi): yayim tarihi olamaz, atilir
            continue
        e = ilk.get(as_of)
        if e is None or filed < e[1]:
            ilk[as_of] = (val, filed)
    return [(a, v[0], v[1]) for a, v in sorted(ilk.items())]


def ttm_gecmisi(satirlar):
    """[(as_of, start, deger, filed)] net kar kayitlari -> [(as_of, ttm, filed, yontem)]: her donem sonu icin yalniz o donemin ilk bildirim
    tarihine kadar bilinen verilerle TTM. look-ahead yok: kullanilan her satirin filed'i hesaplanan satirin filed'ina esit ya da kucuk."""
    from edgar_yukle import ttm_hesapla
    satirlar = [s for s in satirlar if s[3] >= s[0]]   # yayim tarihi donem sonundan once olan veri hatalari atilir
    ilk = {}
    for as_of, bas, val, filed in satirlar:
        k = as_of
        if k not in ilk or filed < ilk[k]:
            ilk[k] = filed
    cikti = []
    for p in sorted(ilk):
        f_p = ilk[p]
        gorunen = [x for x in satirlar if x[0] <= p and x[3] <= f_p]
        t = ttm_hesapla(gorunen)
        if t and t[0] == p:
            cikti.append((p, t[1], t[2], t[3]))
    return cikti


def calistir(url):
    import psycopg2
    from psycopg2.extras import execute_values
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    conn.commit()
    cur.execute("select instrument_id from edgar_status where status = 'ok' order by instrument_id")
    idler = [r[0] for r in cur.fetchall()]
    cur.execute("select instrument_id, concept, as_of, start_d, value, filed from edgar_facts where concept in (0, 1) "
                "order by instrument_id")
    tum = {}
    for iid, kod, as_of, bas, val, filed in cur.fetchall():
        tum.setdefault(iid, ([], []))[kod].append((as_of, val, filed) if kod == 0 else (as_of, bas, val, filed))
    t0 = time.time()
    eq_satir, ttm_satir = [], []
    for iid in idler:
        eq, ni = tum.get(iid, ([], []))
        eq_satir += [(iid,) + x for x in ozkaynak_gecmisi(eq)]
        ttm_satir += [(iid,) + x for x in ttm_gecmisi(ni)]
    try:
        cur.execute("truncate edgar_eq_hist, edgar_ttm_hist")
        execute_values(cur, "insert into edgar_eq_hist (instrument_id, as_of, value, filed) values %s", eq_satir, page_size=5000)
        execute_values(cur, "insert into edgar_ttm_hist (instrument_id, as_of, value, filed, method) values %s", ttm_satir, page_size=5000)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("HATA: yazma basarisiz (geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
        return 1
    cur.execute("select pg_total_relation_size('edgar_eq_hist') + pg_total_relation_size('edgar_ttm_hist'), pg_total_relation_size('edgar_facts'), "
                "pg_database_size(current_database())")
    b, bf, db = cur.fetchone()
    print(f"TAMAM: ozkaynak serisi {len(eq_satir)} satir, TTM serisi {len(ttm_satir)} satir ({len(idler)} sirket); gecmis tablolar {b/1048576:.1f} MB; "
          f"edgar_facts {bf/1048576:.1f} MB; veritabani {db/1048576:.1f} MB; hesap suresi {time.time()-t0:.0f} sn")
    rapor(cur)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## EDGAR gecmis seriler\n\nOzkaynak {len(eq_satir)}; TTM {len(ttm_satir)}\n")
    conn.close()
    return 0


RAPOR_SQL = [
    ("TESHIS: yayim tarihi donem sonundan once olan satirlar", """
select 'ttm', i.mnemonic, h.as_of, h.filed, h.method, h.value from edgar_ttm_hist h join instruments i using (instrument_id) where h.filed < h.as_of
union all
select 'ozkaynak', i.mnemonic, h.as_of, h.filed, '', h.value from edgar_eq_hist h join instruments i using (instrument_id) where h.filed < h.as_of limit 10"""),
    ("TESHIS: gecikmesi 120 gunden uzun satirlar (sayi, en eski donem sonu, en yeni donem sonu)", """
select count(*), min(as_of), max(as_of), count(distinct instrument_id) from edgar_ttm_hist where filed - as_of > 120"""),
    ("TESHIS: gecikmesi 120 gunden uzun en uzun 8 TTM satiri", """
select i.mnemonic, h.as_of, h.filed, h.filed - h.as_of, h.method from edgar_ttm_hist h join instruments i using (instrument_id)
where h.filed - h.as_of > 120 order by h.filed - h.as_of desc limit 8"""),
    ("DERINLIK: en eski donem sonu ve sirket basina medyan donem sayisi", """
select min(as_of), max(as_of), count(distinct instrument_id),
       (select percentile_cont(0.5) within group (order by n) from (select count(*) n from edgar_ttm_hist group by instrument_id) z)
from edgar_ttm_hist"""),
    ("LOOK-AHEAD KONTROLU: yayim tarihi donem sonundan once olan satir (0 olmali)", """
select (select count(*) from edgar_ttm_hist where filed < as_of) + (select count(*) from edgar_eq_hist where filed < as_of)"""),
    ("YAYIM GECIKMESI (gun): ozkaynak ve TTM medyan / %90 / en uzun", """
select 'ozkaynak', percentile_cont(0.5) within group (order by filed - as_of), percentile_cont(0.9) within group (order by filed - as_of), max(filed - as_of)
from edgar_eq_hist where as_of >= current_date - 1500
union all
select 'ttm', percentile_cont(0.5) within group (order by filed - as_of), percentile_cont(0.9) within group (order by filed - as_of), max(filed - as_of)
from edgar_ttm_hist where as_of >= current_date - 1500"""),
    ("TUTARLILIK: en son TTM, edgar_ttm tablosu (guncel hesap) ile ayni mi", """
with son as (select distinct on (instrument_id) instrument_id, as_of, value from edgar_ttm_hist order by instrument_id, as_of desc)
select count(*), count(*) filter (where abs(s.value / nullif(t.value, 0) - 1) < 0.001), count(*) filter (where s.as_of = t.as_of)
from son s join edgar_ttm t using (instrument_id)"""),
    ("YAHOO KARSILASTIRMA: yillik donem (EDGAR FY) - Yahoo NetIncome ya da NetIncomeCommonStockholders'dan biri, 5 gun icinde: (donem sayisi, %1 icinde, %5 icinde)", """
select count(*), count(*) filter (where e1), count(*) filter (where e5) from (
  select h.instrument_id, h.as_of, bool_or(abs(h.value / nullif(y.value, 0) - 1) < 0.01) e1, bool_or(abs(h.value / nullif(y.value, 0) - 1) < 0.05) e5
  from edgar_ttm_hist h join (select f.instrument_id, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item
       where k.name in ('NetIncome', 'NetIncomeCommonStockholders') and f.ptype = 'A' and f.currency = 'USD') y
    on y.instrument_id = h.instrument_id and abs(y.as_of - h.as_of) <= 5
  where h.method = 'FY' group by h.instrument_id, h.as_of) z"""),
    ("YAHOO KARSILASTIRMA: TTM (Yahoo ceyreklik donemler, T) ile EDGAR TTM gecmisi (5 gun icinde)", """
select count(*), count(*) filter (where abs(h.value / nullif(y.value, 0) - 1) < 0.01), count(*) filter (where abs(h.value / nullif(y.value, 0) - 1) < 0.05)
from edgar_ttm_hist h join (select f.instrument_id, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item
     where k.name = 'NetIncome' and f.ptype = 'T' and f.currency = 'USD') y
  on y.instrument_id = h.instrument_id and abs(y.as_of - h.as_of) <= 5
where h.method <> 'FY'"""),
    ("YAHOO KARSILASTIRMA: ozkaynak gecmisi (ayni donem sonu)", """
select count(*), count(*) filter (where abs(h.value / nullif(y.value, 0) - 1) < 0.005), count(*) filter (where abs(h.value / nullif(y.value, 0) - 1) < 0.05)
from edgar_eq_hist h join (select f.instrument_id, f.as_of, f.value from fundamentals f join fundamental_items k on k.code = f.item
     where k.name = 'StockholdersEquity' and f.ptype in ('Q', 'A') and f.currency = 'USD') y
  on y.instrument_id = h.instrument_id and y.as_of = h.as_of"""),
]


def rapor(cur):
    for baslik, sql in RAPOR_SQL:
        cur.execute(sql)
        for r in cur.fetchall():
            print("RAPOR", baslik, r)
    cur.execute("select i.mnemonic, h.as_of, round((h.value / 1e9)::numeric, 2), h.filed, h.method, h.filed - h.as_of "
                "from edgar_ttm_hist h join instruments i using (instrument_id) where i.mnemonic = 'APC' order by h.as_of desc limit 8")
    for r in cur.fetchall():
        print("   ORNEK APPLE TTM (milyar USD)", r)
    cur.execute("select i.mnemonic, h.as_of, round((h.value / 1e9)::numeric, 2), h.filed from edgar_eq_hist h join instruments i using (instrument_id) "
                "where i.mnemonic = 'MSF' order by h.as_of desc limit 5")
    for r in cur.fetchall():
        print("   ORNEK MICROSOFT OZKAYNAK (milyar USD)", r)


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    return calistir(url)


if __name__ == "__main__":
    sys.exit(main())

"""Faz 1 - Temel veri: Xetra hisselerinin (CS) yillik, ceyreklik ve son-12-ay (TTM) mali tablo kalemlerini Neon'a yazar.

Kaynak: Yahoo fundamentals-timeseries ucu (Bahri karari, 12.11.2026; crumb gerektirmez). Sembol = Xetra mnemonic + ".DE".
Kurallar:
  * Degerler HAM saklanir: Yahoo'nun verdigi para biriminde (currencyCode) ve verdigi tutarla. Kurla CEVRILMEZ; yabanci para
    raporlayan sirketlerde EUR karsiligi oran hesaplanirken ECB referans kuruyla bulunur (ayri adim).
  * TUREVLER YOKTUR: gelir, hisse basi kar (EPS) burada hesaplanmaz. Yahoo'da TotalRevenue/BasicEPS/DilutedEPS su an gelmiyor;
    gelir = GrossProfit + CostOfRevenue turetmesi (ve EPS) skor asamasinda, "turetilmis" etiketiyle yapilacak.
  * Donem sonu tarihi (as_of) mali donemin bitis gunudur, YAYIN TARIHI DEGILDIR. Verinin bize ilk ulastigi gun first_seen'de tutulur
    (gelecekte sonradan-bilinen-veri hatasini onlemek icin kullanilacak). Gecmise donuk first_seen bilinmez (ilk yuklemede = bugun).
  * Idempotent: ayni veri tekrar yazilmaz; Yahoo degeri revize ederse deger guncellenir, last_changed degisir, first_seen kalir.
"""
import datetime as dt
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
URL = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym}"
# SADECE SONA EKLENIR: sira, veritabanindaki kalem kodudur.
KALEMLER = ["TotalRevenue", "BasicEPS", "DilutedEPS", "GrossProfit", "CostOfRevenue", "OperatingIncome", "NormalizedEBITDA",
            "PretaxIncome", "TaxProvision", "NetIncome", "NetIncomeCommonStockholders", "InterestExpense", "TotalAssets",
            "TotalLiabilitiesNetMinorityInterest", "StockholdersEquity", "TotalDebt", "CashAndCashEquivalents",
            "OrdinarySharesNumber", "ShareIssued", "OperatingCashFlow", "CapitalExpenditure", "FreeCashFlow", "CashDividendsPaid"]
KOD = {k: i for i, k in enumerate(KALEMLER)}
ONEKLER = {"annual": "A", "quarterly": "Q", "trailing": "T"}
ESZAMANLI = int(os.environ.get("TEMEL_ESZAMANLI", "6"))
BEKLEME_SN = float(os.environ.get("ISTEK_BEKLEME_SN", "0.35"))
PARCA = 60
DB_ESIK_MB = float(os.environ.get("DB_ESIK_MB", "900"))

SEMA_SQL = """
create table if not exists fundamental_items (
    code smallint primary key,
    name text not null unique
);
create table if not exists fundamentals (
    instrument_id integer not null,
    item          smallint not null,
    ptype         "char" not null,          -- A yillik, Q ceyreklik, T son 12 ay (TTM)
    as_of         date not null,            -- mali donem sonu (yayin tarihi DEGIL)
    span          text,                     -- Yahoo periodType: 3M, 6M, 9M, 12M, TTM
    currency      text,                     -- mali tablonun para birimi (Yahoo currencyCode)
    value         double precision not null,
    first_seen    date not null,            -- verinin bize ilk ulastigi gun
    last_changed  date not null,
    primary key (instrument_id, item, ptype, as_of)
);
create table if not exists fundamentals_status (
    instrument_id integer primary key,
    symbol        text,
    status        text not null,            -- ok / no_data / error
    fetched_on    date,
    n_values      integer,
    latest_q      date,
    latest_a      date,
    currency      text,
    note          text,
    updated_at    timestamptz not null default now()
);
alter table fundamental_items enable row level security;
alter table fundamentals enable row level security;
alter table fundamentals_status enable row level security;
"""


def ayristir(j):
    """Yahoo yanitindan [(item_kodu, ptype, as_of, span, currency, value)] uretir (tekrarlar tekillestirilir)."""
    sonuc = {}
    res = (((j or {}).get("timeseries") or {}).get("result")) or []
    for r in res:
        tipler = (r.get("meta") or {}).get("type") or []
        if not tipler or tipler[0] not in r:
            continue
        tip = tipler[0]
        for onek, pt in ONEKLER.items():
            if tip.startswith(onek):
                kalem = tip[len(onek):]
                break
        else:
            continue
        if kalem not in KOD:
            continue
        for e in r[tip] or []:
            if not e:
                continue
            rv = (e.get("reportedValue") or {}).get("raw")
            ad = e.get("asOfDate")
            if rv is None or not ad:
                continue
            try:
                v = float(rv)
                tarih = dt.date.fromisoformat(ad)
            except (TypeError, ValueError):
                continue
            if v != v or v in (float("inf"), float("-inf")):
                continue
            sonuc[(KOD[kalem], pt, tarih)] = (e.get("periodType"), e.get("currencyCode"), v)
    return [(k[0], k[1], k[2], v[0], v[1], v[2]) for k, v in sorted(sonuc.items())]


_yerel = threading.local()


def _getir(sym):
    import requests
    s = getattr(_yerel, "s", None)
    if s is None:
        s = _yerel.s = requests.Session()
        s.headers["User-Agent"] = UA
    time.sleep(BEKLEME_SN)
    tipler = [p + k for k in KALEMLER for p in ONEKLER]
    for deneme in range(5):
        try:
            r = s.get(URL.format(sym=sym), params={"type": ",".join(tipler), "period1": 1262304000,
                                                   "period2": int(time.time()) + 86400, "merge": "false",
                                                   "padTimeSeries": "false"}, timeout=(10, 60))
        except Exception:
            time.sleep(5 * (deneme + 1))
            continue
        if r.status_code == 200:
            try:
                return 200, r.json()
            except Exception:
                return "hata", None
        if r.status_code == 404:
            return 404, None
        time.sleep((30 if r.status_code == 429 else 5) * (deneme + 1))
    return "hata", None


def calistir(url):
    import psycopg2
    from psycopg2.extras import execute_values
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    execute_values(cur, "insert into fundamental_items (code, name) values %s on conflict (code) do nothing",
                   [(i, k) for i, k in enumerate(KALEMLER)])
    conn.commit()
    bugun = dt.datetime.now(dt.timezone.utc).date()
    cur.execute("select instrument_id, mnemonic from instruments where listed and mnemonic is not null "
                "and instrument_type = 'CS' order by instrument_id")
    hisseler = cur.fetchall()
    print(f"Hisse sayisi {len(hisseler)}, {len(KALEMLER)} kalem x 3 donem turu; eszamanli={ESZAMANLI}")
    sayim, satir, t0, ardisik = {}, 0, time.time(), 0
    span_say, para_say = {}, {}
    with ThreadPoolExecutor(max_workers=ESZAMANLI) as ex:
        for b in range(0, len(hisseler), PARCA):
            parca = hisseler[b:b + PARCA]
            yanit = list(ex.map(_getir, [m + ".DE" for _, m in parca]))
            degerler, durumlar = [], []
            for (iid, mn), (kod, j) in zip(parca, yanit):
                sym = mn + ".DE"
                if kod == 200:
                    v = ayristir(j)
                    if v:
                        q = [x[2] for x in v if x[1] == "Q"]
                        a = [x[2] for x in v if x[1] == "A"]
                        paralar = sorted({x[4] for x in v if x[4]})
                        degerler += [(iid, x[0], x[1], x[2], x[3], x[4], x[5], bugun, bugun) for x in v]
                        for x in v:
                            span_say[(x[1], x[3])] = span_say.get((x[1], x[3]), 0) + 1
                            para_say[x[4]] = para_say.get(x[4], 0) + 1
                        durumlar.append((iid, sym, "ok", bugun, len(v), max(q) if q else None, max(a) if a else None,
                                         "/".join(paralar) or None, None))
                        durum = "ok"
                    else:
                        durumlar.append((iid, sym, "no_data", bugun, 0, None, None, None, "bos yanit"))
                        durum = "no_data"
                    ardisik = 0
                elif kod == 404:
                    durumlar.append((iid, sym, "no_data", bugun, 0, None, None, None, "HTTP 404"))
                    durum = "no_data"
                    ardisik = 0
                else:
                    durumlar.append((iid, sym, "error", bugun, None, None, None, None, f"HTTP {kod}"))
                    durum = "error"
                    ardisik += 1
                sayim[durum] = sayim.get(durum, 0) + 1
            try:
                if degerler:
                    execute_values(cur, "insert into fundamentals (instrument_id, item, ptype, as_of, span, currency, value, "
                                   "first_seen, last_changed) values %s on conflict (instrument_id, item, ptype, as_of) do update "
                                   "set value=excluded.value, currency=excluded.currency, span=excluded.span, "
                                   "last_changed=excluded.last_changed where (fundamentals.value, fundamentals.currency) "
                                   "is distinct from (excluded.value, excluded.currency)", degerler, page_size=5000)
                    satir += len(degerler)
                execute_values(cur, "insert into fundamentals_status (instrument_id, symbol, status, fetched_on, n_values, "
                               "latest_q, latest_a, currency, note) values %s on conflict (instrument_id) do update set "
                               "symbol=excluded.symbol, status=case when fundamentals_status.status='ok' and excluded.status<>'ok' "
                               "then fundamentals_status.status else excluded.status end, "
                               "fetched_on=excluded.fetched_on, "
                               "n_values=case when excluded.status='ok' then excluded.n_values else fundamentals_status.n_values end, "
                               "latest_q=coalesce(excluded.latest_q, fundamentals_status.latest_q), "
                               "latest_a=coalesce(excluded.latest_a, fundamentals_status.latest_a), "
                               "currency=coalesce(excluded.currency, fundamentals_status.currency), "
                               "note=excluded.note, updated_at=now()", durumlar, page_size=1000)
                conn.commit()
            except Exception as e:
                conn.rollback()
                print("HATA: toplu yazma basarisiz (parca geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
                return 3 if any(k in str(e).lower() for k in ("disk", "size", "quota")) else 1
            if ardisik >= 20:
                print("UYARI: art arda 20 enstrumanda istek basarisiz (hiz siniri olabilir); durduruldu.")
                return 2
            if (b // PARCA) % 5 == 4:
                cur.execute("select pg_database_size(current_database())/1048576.0")
                mb = cur.fetchone()[0]
                print(f"  {b+len(parca)}/{len(hisseler)}  {time.time()-t0:.0f} sn  deger {satir}  veritabani {mb:.0f} MB  {sayim}")
                if mb >= DB_ESIK_MB:
                    print(f"UYARI: veritabani {mb:.0f} MB >= esik; durduruldu.")
                    return 3
    cur.execute("select count(*), pg_total_relation_size('fundamentals') from fundamentals")
    n, pb = cur.fetchone()
    cur.execute("select pg_database_size(current_database())")
    db = cur.fetchone()[0]
    print(f"TAMAM: {json.dumps(sayim)}; yazilan/guncellenen deger {satir}; toplam {n} satir; fundamentals {pb/1048576:.1f} MB "
          f"({pb/n if n else 0:.0f} bayt/satir); veritabani {db/1048576:.1f} MB; sure {time.time()-t0:.0f} sn")
    print("DONEM TURU/SPAN:", json.dumps({f"{k[0]}:{k[1]}": v for k, v in sorted(span_say.items(), key=lambda z: str(z))}))
    print("PARA BIRIMLERI:", json.dumps(para_say))
    cur.execute("select count(*) filter (where status='ok'), count(*) filter (where latest_q is not null), "
                "count(*) filter (where latest_a is not null), count(*) filter (where status<>'ok') from fundamentals_status")
    ok_, q_, a_, kotu = cur.fetchone()
    print(f"KAPSAM: ok {ok_}; ceyreklik veri {q_}; yillik veri {a_}; veri yok/hata {kotu}")
    cur.execute("select k.name, count(distinct f.instrument_id) from fundamentals f join fundamental_items k on k.code=f.item "
                "group by 1 order by 2 desc")
    for r in cur.fetchall():
        print("   KALEM", r)
    cur.execute("select status, note, count(*) from fundamentals_status where status<>'ok' group by 1,2 order by 3 desc")
    for r in cur.fetchall():
        print("   OK-DEGIL", r)
    cur.execute("select substr(i.isin,1,2), count(*) from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status<>'ok' group by 1 order by 2 desc limit 12")
    print("   OK-DEGIL ULKE:", cur.fetchall())
    cur.execute("select count(*) filter (where i.first_trading_date >= '2026-01-01'), "
                "count(*) filter (where i.first_trading_date < '2026-01-01'), "
                "count(*) filter (where i.status <> 'Active') from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status<>'ok'")
    print("   OK-DEGIL (2026'da kotasyon, oncesinden kotasyon, Active olmayan):", cur.fetchone())
    cur.execute("select s.symbol, i.isin, left(i.name,28) from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status<>'ok' and i.first_trading_date < '2026-01-01' order by random() limit 25")
    for r in cur.fetchall():
        print("   OK-DEGIL ORNEK", r)
    cur.execute("select count(*) from fundamentals_status s join prices_last l on false") if False else None
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## Temel veri ({bugun})\n\nHisse {len(hisseler)}; ok {ok_}; veri yok/hata {kotu}; satir {n}; "
                    f"fundamentals {pb/1048576:.1f} MB; veritabani {db/1048576:.1f} MB\n")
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

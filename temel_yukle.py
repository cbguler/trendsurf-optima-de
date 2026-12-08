"""Faz 1 - Temel veri: Xetra hisselerinin (CS) yillik, ceyreklik ve son-12-ay (TTM) mali tablo kalemlerini Neon'a yazar.

Kaynak: Yahoo fundamentals-timeseries ucu (Bahri karari, 12.11.2026; crumb gerektirmez). Sembol = Xetra mnemonic + ".DE".
Kurallar:
  * Degerler HAM saklanir: Yahoo'nun verdigi para biriminde (currencyCode) ve verdigi tutarla. Kurla CEVRILMEZ; yabanci para
    raporlayan sirketlerde EUR karsiligi oran hesaplanirken ECB referans kuruyla bulunur (ayri adim).
  * TUREVLER YOKTUR: gelir, hisse basi kar (EPS) burada hesaplanmaz. Yahoo'da TotalRevenue/BasicEPS/DilutedEPS su an gelmiyor;
    gelir = GrossProfit + CostOfRevenue turetmesi (ve EPS) skor asamasinda, "turetilmis" etiketiyle yapilacak.
  * Donem sonu tarihi (as_of) mali donemin bitis gunudur, YAYIN TARIHI DEGILDIR. Verinin bize ilk ulastigi gun first_seen'de tutulur
    (gelecekte sonradan-bilinen-veri hatasini onlemek icin kullanilacak). Gecmise donuk first_seen bilinmez (ilk yuklemede = bugun).
  * Xetra kodunda (.DE) veri yoksa sirketin ANA BORSA kodu ISIN aramasiyla bulunur (Alman borsalari disarida; Xetra adi ile Yahoo
    adi karsilastirilir, uyusmayan eslesme KABUL EDILMEZ). Bu yalniz mali tablo icindir; FIYAT her zaman Xetra fiyatidir.
    Eslesmeler `symbol_map` tablosunda tutulur.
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
create table if not exists symbol_map (
    instrument_id integer primary key,
    yahoo_symbol  text not null,
    exchange      text,
    matched_name  text,
    resolved_on   date not null
);
alter table symbol_map enable row level security;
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


ALMAN_BORSALAR = {"GER", "FRA", "STU", "BER", "DUS", "HAM", "MUN", "HAN", "XETRA", "GETTEX"}
ALMAN_SONEKLER = (".DE", ".F", ".SG", ".BE", ".DU", ".HM", ".MU", ".HA")
DURDURMA = {"the", "a", "ag", "se", "sa", "nv", "plc", "inc", "corp", "co", "ltd", "und", "de"}


def _norm(s):
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def isim_uyumlu(xetra_ad, yahoo_ad):
    """Xetra'nin kisaltilmis adinin ilk anlamli sozcugu (en az 3 harf) Yahoo adinda geciyor mu?"""
    yn = _norm(yahoo_ad)
    for tok in (xetra_ad or "").replace("+", " ").replace("&", " ").replace(".", " ").replace("-", " ").split():
        n = _norm(tok)
        if len(n) >= 3 and n not in DURDURMA and not n.isdigit():
            return n[:5] in yn
    return False


def aday_sec(quotes):
    """Arama sonucundan hisse (EQUITY) adaylarini, Alman borsalari disarida birakarak sirayla dondurur."""
    out = []
    for q in quotes or []:
        sym = q.get("symbol") or ""
        if q.get("quoteType") != "EQUITY" or not sym:
            continue
        if (q.get("exchange") or "").upper() in ALMAN_BORSALAR or sym.upper().endswith(ALMAN_SONEKLER):
            continue
        out.append(q)
    return out


def _ara(isin):
    import requests
    s = getattr(_yerel, "a", None)
    if s is None:
        s = _yerel.a = requests.Session()
        s.headers["User-Agent"] = UA
    time.sleep(BEKLEME_SN)
    for deneme in range(4):
        try:
            r = s.get("https://query2.finance.yahoo.com/v1/finance/search",
                      params={"q": isin, "quotesCount": 10, "newsCount": 0}, timeout=(10, 30))
        except Exception:
            time.sleep(5 * (deneme + 1))
            continue
        if r.status_code == 200:
            try:
                return r.json().get("quotes") or []
            except Exception:
                return []
        time.sleep((30 if r.status_code == 429 else 5) * (deneme + 1))
    return []


# Isim kontrolunde kisaltma farki yuzunden reddedilen, Xetra adi ile Yahoo adi karsilastirilarak ayni sirket oldugu elle dogrulanan ISIN'ler
# (08.12.2026): F5, Banco BPM, Monte dei Paschi, Richemont, International Paper, DO & CO, CF Industries.
ISIN_ONAYLI = {"US3156161024", "IT0005218380", "IT0005508921", "CH0210483332", "US4601461035", "AT0000818802", "US1252691001"}


def _coz(girdi):
    """(iid, isin, xetra_adi) -> ('ok', sembol, borsa, yahoo_adi, degerler) | ('yok'|'isim', not)"""
    iid, isin, ad = girdi
    adaylar = aday_sec(_ara(isin))
    if not adaylar:
        return ("yok", "ISIN aramasinda Alman olmayan hisse kotasyonu yok")
    isim_hata = None
    for q in adaylar[:3]:
        yahoo_ad = q.get("longname") or q.get("shortname") or ""
        if isin not in ISIN_ONAYLI and not isim_uyumlu(ad, yahoo_ad):
            isim_hata = f"isim uyusmuyor: {ad[:20]} / {yahoo_ad[:30]}"
            continue
        kod, j = _getir(q["symbol"])
        v = ayristir(j) if kod == 200 else []
        if v:
            return ("ok", q["symbol"], q.get("exchange"), yahoo_ad, v)
    return ("isim", isim_hata) if isim_hata else ("yok", "adayda mali tablo yok")


def _degerlendir(iid, sym, kod, j, bugun, degerler, durumlar, span_say, para_say, not_=None):
    """Bir enstrumanin yanitini degerler/durumlar listelerine isler; durum metnini dondurur."""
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
                             "/".join(paralar) or None, not_))
            return "ok"
        durumlar.append((iid, sym, "no_data", bugun, 0, None, None, None, "bos yanit"))
        return "no_data"
    if kod == 404:
        durumlar.append((iid, sym, "no_data", bugun, 0, None, None, None, "HTTP 404"))
        return "no_data"
    durumlar.append((iid, sym, "error", bugun, None, None, None, None, f"HTTP {kod}"))
    return "error"


def _yaz(cur, degerler, durumlar, haritalar=()):
    from psycopg2.extras import execute_values
    if degerler:
        execute_values(cur, "insert into fundamentals (instrument_id, item, ptype, as_of, span, currency, value, "
                       "first_seen, last_changed) values %s on conflict (instrument_id, item, ptype, as_of) do update "
                       "set value=excluded.value, currency=excluded.currency, span=excluded.span, "
                       "last_changed=excluded.last_changed where (fundamentals.value, fundamentals.currency) "
                       "is distinct from (excluded.value, excluded.currency)", degerler, page_size=5000)
    if haritalar:
        execute_values(cur, "insert into symbol_map (instrument_id, yahoo_symbol, exchange, matched_name, resolved_on) values %s "
                       "on conflict (instrument_id) do update set yahoo_symbol=excluded.yahoo_symbol, exchange=excluded.exchange, "
                       "matched_name=excluded.matched_name, resolved_on=excluded.resolved_on", list(haritalar))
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
    cur.execute("select instrument_id, mnemonic, isin, name from instruments where listed and mnemonic is not null "
                "and instrument_type = 'CS' order by instrument_id")
    hisseler = cur.fetchall()
    cur.execute("select instrument_id, yahoo_symbol from symbol_map")
    harita = dict(cur.fetchall())
    print(f"Hisse sayisi {len(hisseler)} (ana borsa kodu eslestirilmis: {len(harita)}), {len(KALEMLER)} kalem x 3 donem turu; "
          f"eszamanli={ESZAMANLI}")
    sayim, satir, t0, ardisik = {}, 0, time.time(), 0
    span_say, para_say, ikinci = {}, {}, []
    with ThreadPoolExecutor(max_workers=ESZAMANLI) as ex:
        # 1. asama: Xetra kodu (.DE) ya da onceden eslestirilmis ana borsa kodu
        for b in range(0, len(hisseler), PARCA):
            parca = hisseler[b:b + PARCA]
            semboller = [harita.get(iid) or (mn + ".DE") for iid, mn, _i, _n in parca]
            yanit = list(ex.map(_getir, semboller))
            degerler, durumlar = [], []
            for (iid, mn, isin, ad), sym, (kod, j) in zip(parca, semboller, yanit):
                not_ = f"ana borsa kodu: {sym}" if iid in harita else None
                durum = _degerlendir(iid, sym, kod, j, bugun, degerler, durumlar, span_say, para_say, not_)
                if durum == "no_data" and iid not in harita:
                    ikinci.append((iid, isin, ad))
                    durumlar.pop()                         # 2. asamada yeniden degerlendirilecek
                ardisik = ardisik + 1 if durum == "error" else 0
                if durum != "no_data" or iid in harita:
                    sayim[durum] = sayim.get(durum, 0) + 1
            try:
                _yaz(cur, degerler, durumlar)
                satir += len(degerler)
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
                print(f"  1. asama {b+len(parca)}/{len(hisseler)}  {time.time()-t0:.0f} sn  deger {satir}  veritabani {mb:.0f} MB  {sayim}")
                if mb >= DB_ESIK_MB:
                    print(f"UYARI: veritabani {mb:.0f} MB >= esik; durduruldu.")
                    return 3
        # 2. asama: .DE'de veri yoksa ISIN ile ana borsa kodunu bul (isim kontrolu ile)
        print(f"2. asama: {len(ikinci)} hisse icin ISIN ile ana borsa kodu araniyor")
        yok_say = {}
        for b in range(0, len(ikinci), PARCA):
            parca = ikinci[b:b + PARCA]
            sonuc = list(ex.map(_coz, parca))
            degerler, durumlar, haritalar = [], [], []
            for (iid, isin, ad), s in zip(parca, sonuc):
                if s[0] == "ok":
                    _, sym, borsa, yahoo_ad, v = s
                    j = {"timeseries": {"result": []}}
                    q = [x[2] for x in v if x[1] == "Q"]
                    a = [x[2] for x in v if x[1] == "A"]
                    paralar = sorted({x[4] for x in v if x[4]})
                    degerler += [(iid, x[0], x[1], x[2], x[3], x[4], x[5], bugun, bugun) for x in v]
                    for x in v:
                        span_say[(x[1], x[3])] = span_say.get((x[1], x[3]), 0) + 1
                        para_say[x[4]] = para_say.get(x[4], 0) + 1
                    durumlar.append((iid, sym, "ok", bugun, len(v), max(q) if q else None, max(a) if a else None,
                                     "/".join(paralar) or None, f"ana borsa kodu: {sym} ({borsa})"))
                    haritalar.append((iid, sym, borsa, yahoo_ad[:80], bugun))
                    sayim["ok"] = sayim.get("ok", 0) + 1
                    sayim["ana_borsa"] = sayim.get("ana_borsa", 0) + 1
                else:
                    durumlar.append((iid, None, "no_data", bugun, 0, None, None, None, ("ana borsa: " + (s[1] or ""))[:120]))
                    sayim["no_data"] = sayim.get("no_data", 0) + 1
                    yok_say[s[0]] = yok_say.get(s[0], 0) + 1
            try:
                _yaz(cur, degerler, durumlar, haritalar)
                satir += len(degerler)
                conn.commit()
            except Exception as e:
                conn.rollback()
                print("HATA: 2. asama yazma basarisiz (parca geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
                return 3 if any(k in str(e).lower() for k in ("disk", "size", "quota")) else 1
            print(f"  2. asama {b+len(parca)}/{len(ikinci)}  {time.time()-t0:.0f} sn  {sayim}")
    cur.execute("select count(*), pg_total_relation_size('fundamentals') from fundamentals")
    n, pb = cur.fetchone()
    cur.execute("select pg_database_size(current_database())")
    db = cur.fetchone()[0]
    print(f"TAMAM: {json.dumps(sayim)}; 2. asama bulunamayan nedenleri {json.dumps(yok_say)}; yazilan/guncellenen deger {satir}; "
          f"toplam {n} satir; fundamentals {pb/1048576:.1f} MB ({pb/n if n else 0:.0f} bayt/satir); veritabani {db/1048576:.1f} MB; "
          f"sure {time.time()-t0:.0f} sn")
    print("DONEM TURU/SPAN:", json.dumps({f"{k[0]}:{k[1]}": v for k, v in sorted(span_say.items(), key=lambda z: str(z))}))
    print("PARA BIRIMLERI:", json.dumps(para_say))
    cur.execute("select count(*) filter (where status='ok'), count(*) filter (where latest_q is not null), "
                "count(*) filter (where latest_a is not null), count(*) filter (where status<>'ok') from fundamentals_status")
    ok_, q_, a_, kotu = cur.fetchone()
    print(f"KAPSAM: ok {ok_}; ceyreklik veri {q_}; yillik veri {a_}; veri yok/hata {kotu}")
    cur.execute("select exchange, count(*) from symbol_map group by 1 order by 2 desc")
    print("ANA BORSA DAGILIMI:", cur.fetchall())
    cur.execute("select count(*) from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status='ok' and i.first_trading_date >= '2026-01-01'")
    print("2026'da kotasyon olup verisi olan:", cur.fetchone()[0])
    cur.execute("select note, count(*) from fundamentals_status where status<>'ok' group by 1 order by 2 desc")
    for r in cur.fetchall():
        print("   OK-DEGIL", r)
    cur.execute("select substr(i.isin,1,2), count(*) from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status<>'ok' group by 1 order by 2 desc limit 12")
    print("   OK-DEGIL ULKE:", cur.fetchall())
    cur.execute("select s.symbol, i.isin, left(i.name,28), s.note from fundamentals_status s join instruments i using (instrument_id) "
                "where s.status<>'ok' order by i.instrument_id limit 60")
    for r in cur.fetchall():
        print("   OK-DEGIL ORNEK", r)
    cur.execute("select i.isin, left(i.name,24), m.yahoo_symbol, m.exchange, left(m.matched_name,28) from symbol_map m "
                "join instruments i using (instrument_id) order by random() limit 20")
    for r in cur.fetchall():
        print("   ESLESME ORNEK", r)
    cur.execute("select k.name, count(distinct f.instrument_id) from fundamentals f join fundamental_items k on k.code=f.item "
                "group by 1 order by 2 desc")
    for r in cur.fetchall():
        print("   KALEM", r)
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

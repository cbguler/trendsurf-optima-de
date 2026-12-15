"""Gelecek temettu takvimi: temettu odeyen (son ~400 gunde kaydi olan) hisse/ETF'ler icin Yahoo'nun quoteSummary ucundan
(calendarEvents + summaryDetail) siradaki hak edis (ex) gunu ve odeme gununu ceker, `dividend_calendar` tablosuna yazar.
Ekran yalniz OKUR. Tutar YAZILMAZ: Yahoo gelecek tutari duyurmaz; uydurma/tahmin tutar gosterilmez.
Yahoo quoteSummary cerez + crumb ister (fc.yahoo.com -> /v1/test/getcrumb). Calistirma: YAZ=1 ise yazar, aksi halde yalniz RAPOR.
Ortam: NEON_DB_URL. Istege bagli: ESZAMANLI (varsayilan 6), LIMIT (ilk N sembol; 0 = hepsi)."""
import datetime as dt
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
OZET = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/{sym}"
CREMB = "https://query1.finance.yahoo.com/v1/test/getcrumb"

SEMA_SQL = """
create table if not exists dividend_calendar (
    instrument_id integer primary key,
    ex_date       date,
    pay_date      date,
    fetched_on    date not null
);
"""

ADAY_SQL = """
select i.instrument_id, ps.symbol
from instruments i
join price_status ps on ps.instrument_id = i.instrument_id and ps.symbol is not null
where i.listed and i.instrument_type in ('CS', 'ETF')
  and exists (select 1 from corporate_actions a where a.instrument_id = i.instrument_id and a.kind = 'dividend' and a.d > current_date - 400)
order by i.instrument_id
"""


def _tarih(x):
    """Yahoo {'raw': epoch, 'fmt': 'YYYY-MM-DD'} -> date | None. Gunu 'fmt'ten alir (borsa saat dilimi kaymasi olmasin); fmt yoksa epoch (UTC)."""
    if isinstance(x, dict):
        f = x.get("fmt")
        if isinstance(f, str) and len(f) == 10:
            try:
                return dt.date.fromisoformat(f)
            except ValueError:
                pass
        r = x.get("raw")
        if isinstance(r, (int, float)) and r > 0:
            return dt.datetime.fromtimestamp(r, dt.timezone.utc).date()
    return None


def ayristir(j):
    """quoteSummary yaniti -> (ex_date, pay_date) (ikisi de None olabilir); sonuc yoksa None."""
    res = (((j or {}).get("quoteSummary") or {}).get("result") or [None])[0]
    if not res:
        return None
    ce = res.get("calendarEvents") or {}
    sd = res.get("summaryDetail") or {}
    ex = _tarih(ce.get("exDividendDate")) or _tarih(sd.get("exDividendDate"))
    pay = _tarih(ce.get("dividendDate"))
    return ex, pay


def secilecek(ex, pay, bugun):
    """Yalniz bugun ya da sonrasi bir ex gunu 'gelecek' sayilir; gecmis ex gununde (son odeme) gelecek bilgisi YOK. pay_date ex'ten once ise atilir."""
    if ex is None or ex < bugun:
        return None
    if pay is not None and pay < ex:
        pay = None
    return ex, pay


def oturum_ac():
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    s.get("https://fc.yahoo.com", timeout=20, allow_redirects=True)           # cerez (404 doner, onemli degil)
    r = s.get(CREMB, timeout=20)
    if r.status_code != 200 or not r.text or "<" in r.text[:20]:
        raise RuntimeError(f"crumb alinamadi: HTTP {r.status_code} {r.text[:80]!r}")
    return s, r.text.strip()


def getir(s, crumb, sembol):
    """(durum, veri): durum 'ok' | 'http<kod>' | 'hata'."""
    try:
        r = s.get(OZET.format(sym=sembol), params={"modules": "calendarEvents,summaryDetail", "crumb": crumb}, timeout=20)
        if r.status_code != 200:
            return f"http{r.status_code}", None
        return "ok", ayristir(r.json())
    except Exception as e:
        return "hata", None


def main():
    import psycopg2
    from psycopg2.extras import execute_values
    yaz = os.environ.get("YAZ", "0") == "1"
    limit = int(os.environ.get("LIMIT", "0") or 0)
    esz = int(os.environ.get("ESZAMANLI", "6"))
    bugun = dt.datetime.now(dt.timezone.utc).date()
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}; bugun (UTC) {bugun}")
    conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(ADAY_SQL)
    adaylar = cur.fetchall()
    if limit:
        adaylar = adaylar[:limit]
    print(f"Aday (son 400 gunde temettusu olan) sembol: {len(adaylar)}")
    s, crumb = oturum_ac()
    print("Yahoo oturumu ve crumb alindi")
    t0 = time.time()
    durumlar, sonuc = {}, {}

    def is_(a):
        iid, sym = a
        time.sleep(0.15)
        d, v = getir(s, crumb, sym)
        return iid, sym, d, v

    with ThreadPoolExecutor(esz) as ex:
        for iid, sym, d, v in ex.map(is_, adaylar):
            durumlar[d] = durumlar.get(d, 0) + 1
            if d == "ok":
                sonuc[iid] = (sym, v)
    print(f"Cekim {time.time() - t0:.0f} sn; durumlar: {durumlar}")
    satir = []
    gelecek = 0
    for iid, (sym, v) in sonuc.items():
        ex_d, pay_d = (v or (None, None))
        sec = secilecek(ex_d, pay_d, bugun)
        if sec:
            gelecek += 1
        satir.append((iid, sec[0] if sec else None, sec[1] if sec else None, bugun))
    print(f"Yanit gelen {len(sonuc)}; gelecek ex gunu olan {gelecek}")
    ornek = [(sym, v) for iid, (sym, v) in sonuc.items() if v and v[0] and v[0] >= bugun][:12]
    print("Ornekler (sembol, (ex, odeme)):", ornek)
    ham = [(sym, v) for iid, (sym, v) in sonuc.items()][:5]
    print("Ilk 5 yanit (sembol, (ex, odeme)):", ham)
    if yaz and satir:
        cur.execute(SEMA_SQL)
        execute_values(cur, "insert into dividend_calendar (instrument_id, ex_date, pay_date, fetched_on) values %s "
                            "on conflict (instrument_id) do update set ex_date = excluded.ex_date, pay_date = excluded.pay_date, fetched_on = excluded.fetched_on", satir)
        print(f"dividend_calendar yazildi: {len(satir)} satir")
    elif yaz:
        print("Yazilacak satir yok")
    if not sonuc:
        print("UYARI: hic yanit alinamadi", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

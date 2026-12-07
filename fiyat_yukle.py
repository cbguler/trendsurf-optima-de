"""Faz 1 - Gunluk fiyat gecmisi: Xetra evrenindeki enstrumanlarin gunluk kapanis ve hacmini Neon'a yazar.

Kaynak: Yahoo chart ucu, sembol = Xetra mnemonic + ".DE" (Faz 0'da calistirici ve sandbox'tan dogrulandi).
Kurallar:
  * Fiyat Xetra'nin kendi para biriminde saklanir; kurla cevrilmez. Yahoo yaniti Xetra degilse ya da para birimi Xetra
    satirindan farkliysa o enstruman YAZILMAZ (durum 'mismatch'). Baska borsa fiyati Xetra fiyati yerine konmaz.
  * Gunluk veri icin period1/period2 kullanilir (range=max aylik doner). Kapanis oncesi calisirsa bugunun yarim mumu atilir.
  * Kapanis (close) Yahoo'da bolunmeye gore duzeltilmis, temettuye gore duzeltilmemistir; temettu ve bolunmeler ayri tabloda.
  * Idempotent ve devam edilebilir: ayni gun ikinci calistirma 'ok' olanlari atlar; sonraki gunlerde yalniz son ~10 gun yeniden
    cekilir (duzeltmeleri yakalamak icin). Veritabani DB_ESIK_MB'ye ulasirsa yazma durur (Neon ucretsiz sinir 1 GB).
"""
import datetime as dt
import json
import os
import sys
import time
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
TUR_SIRASI = {"CS": 0, "ETF": 1, "ETC": 2, "ETN": 3}
YENIDEN_CEKME_GUN = 10
DB_ESIK_MB = float(os.environ.get("DB_ESIK_MB", "900"))
BEKLEME_SN = float(os.environ.get("ISTEK_BEKLEME_SN", "0.35"))

SEMA_SQL = """
create table if not exists prices (
    instrument_id integer not null,
    d             date not null,
    close         real not null,
    volume        bigint,
    primary key (instrument_id, d)
);
create table if not exists corporate_actions (
    instrument_id integer not null,
    d             date not null,
    kind          text not null check (kind in ('dividend','split')),
    amount        real,
    numerator     real,
    denominator   real,
    primary key (instrument_id, d, kind)
);
create table if not exists price_status (
    instrument_id integer primary key,
    symbol        text,
    status        text not null,
    first_date    date,
    last_date     date,
    row_count     integer,
    fetched_on    date,
    note          text,
    updated_at    timestamptz not null default now()
);
alter table prices enable row level security;
alter table corporate_actions enable row level security;
alter table price_status enable row level security;
"""


def _gun(ts, gmtoffset):
    return dt.datetime.fromtimestamp(ts + (gmtoffset or 0), dt.timezone.utc).date()


def yahoo_ayristir(j, beklenen_para, bugun, kapanis_sonrasi):
    """Yahoo chart yanitindan {'durum','not','bars','dividends','splits'} uretir. bars: [(tarih, close, volume)]."""
    ch = (j or {}).get("chart") or {}
    res = (ch.get("result") or [None])[0]
    if not res:
        kod = (ch.get("error") or {}).get("code") or "sonuc yok"
        return dict(durum="no_data", **{"not": str(kod)[:80]}, bars=[], dividends=[], splits=[])
    meta = res.get("meta") or {}
    tam_ad, kisa_ad = (meta.get("fullExchangeName") or ""), (meta.get("exchangeName") or "")
    xetra = ("XETRA" in tam_ad.upper()) if tam_ad else (kisa_ad.upper() == "GER")
    if not xetra:
        return dict(durum="mismatch", **{"not": "borsa: " + (tam_ad or kisa_ad)[:60]}, bars=[], dividends=[], splits=[])
    if (meta.get("currency") or "").upper() != (beklenen_para or "").upper():
        return dict(durum="mismatch", **{"not": f"para birimi {meta.get('currency')} != {beklenen_para}"},
                    bars=[], dividends=[], splits=[])
    off = meta.get("gmtoffset") or 0
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    kap, hac = q.get("close") or [], q.get("volume") or []
    bars = {}
    for i, t in enumerate(ts):
        c = kap[i] if i < len(kap) else None
        if c is None:
            continue
        g = _gun(t, off)
        if g > bugun or (g == bugun and not kapanis_sonrasi):
            continue
        h = hac[i] if i < len(hac) else None
        bars[g] = (g, round(float(c), 4), int(h) if h is not None else None)
    ev = res.get("events") or {}
    div = [(_gun(e["date"], off), round(float(e["amount"]), 6)) for e in (ev.get("dividends") or {}).values()
           if e.get("amount") is not None and e.get("date")]
    spl = [(_gun(e["date"], off), float(e["numerator"]), float(e["denominator"])) for e in (ev.get("splits") or {}).values()
           if e.get("numerator") and e.get("denominator") and e.get("date")]
    if not bars:
        return dict(durum="no_data", **{"not": "bos seri"}, bars=[], dividends=div, splits=spl)
    return dict(durum="ok", **{"not": ""}, bars=sorted(bars.values()), dividends=sorted(set(div)), splits=sorted(set(spl)))


def ornekle(liste, adet):
    """Tur sirasini koruyarak her k'inci kaydi alir (pilot calisma icin temsili ornek). adet<=0: hepsi."""
    if adet <= 0 or adet >= len(liste):
        return list(liste)
    k = len(liste) / adet
    return [liste[int(i * k)] for i in range(adet)]


def indir(sess, sym, period1, period2):
    """(durum_kodu, json|None). 429/5xx icin artan beklemeyle 5 deneme."""
    son = None
    for deneme in range(5):
        try:
            r = sess.get(CHART.format(sym=sym), params={"period1": period1, "period2": period2, "interval": "1d",
                                                       "events": "div,split"}, timeout=(10, 60))
        except Exception as e:
            son = ("hata", type(e).__name__)
            time.sleep(5 * (deneme + 1))
            continue
        if r.status_code == 200:
            try:
                return 200, r.json()
            except Exception:
                return "hata", None
        if r.status_code == 404:
            return 404, None
        son = (r.status_code, None)
        if r.status_code == 429:
            time.sleep(30 * (deneme + 1))
        else:
            time.sleep(5 * (deneme + 1))
    return (son[0] if son else "hata"), None


def baglan(url):
    import psycopg2
    c = psycopg2.connect(url, connect_timeout=30)
    return c


def calistir(conn_url, pilot):
    import requests
    from psycopg2.extras import execute_values
    conn = baglan(conn_url)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    conn.commit()
    simdi = dt.datetime.now(BERLIN)
    bugun = simdi.date()
    kapanis_sonrasi = simdi.time() >= dt.time(17, 45)
    cur.execute("select instrument_id, mnemonic, currency, instrument_type from instruments "
                "where listed and mnemonic is not null")
    liste = sorted(cur.fetchall(), key=lambda r: (TUR_SIRASI.get(r[3], 9), r[0]))
    secili = ornekle(liste, pilot)
    cur.execute("select instrument_id, status, last_date, fetched_on from price_status")
    durum = {r[0]: r[1:] for r in cur.fetchall()}
    sess = requests.Session()
    sess.headers["User-Agent"] = UA
    print(f"Evren {len(liste)}, bu calismada {len(secili)} (pilot={pilot}); bugun {bugun}, kapanis sonrasi={kapanis_sonrasi}")
    sayim, tur_sayim, satir, atlanan, ardisik_429 = {}, {}, 0, 0, 0
    t0 = time.time()
    for n, (iid, mn, para, tur) in enumerate(secili, 1):
        d = durum.get(iid)
        if d and d[0] == "ok" and d[2] == bugun:
            atlanan += 1
            continue
        sym = mn + ".DE"
        p1 = 0
        if d and d[0] == "ok" and d[1]:
            p1 = int(dt.datetime.combine(d[1] - dt.timedelta(days=YENIDEN_CEKME_GUN), dt.time(0), dt.timezone.utc).timestamp())
        kod, j = indir(sess, sym, p1, int(time.time()) + 86400)
        if kod == 200:
            s = yahoo_ayristir(j, para, bugun, kapanis_sonrasi)
        elif kod == 404:
            s = dict(durum="no_data", **{"not": "HTTP 404"}, bars=[], dividends=[], splits=[])
        elif kod == 429:
            s = dict(durum="rate_limited", **{"not": "HTTP 429"}, bars=[], dividends=[], splits=[])
        else:
            s = dict(durum="error", **{"not": f"HTTP {kod}"}, bars=[], dividends=[], splits=[])
        ardisik_429 = ardisik_429 + 1 if s["durum"] == "rate_limited" else 0
        try:
            if s["durum"] == "ok":
                execute_values(cur, "insert into prices (instrument_id, d, close, volume) values %s "
                               "on conflict (instrument_id, d) do update set close=excluded.close, volume=excluded.volume",
                               [(iid, b[0], b[1], b[2]) for b in s["bars"]], page_size=2000)
                if s["dividends"]:
                    execute_values(cur, "insert into corporate_actions (instrument_id, d, kind, amount) values %s "
                                   "on conflict (instrument_id, d, kind) do update set amount=excluded.amount",
                                   [(iid, x[0], "dividend", x[1]) for x in s["dividends"]])
                if s["splits"]:
                    execute_values(cur, "insert into corporate_actions (instrument_id, d, kind, numerator, denominator) "
                                   "values %s on conflict (instrument_id, d, kind) do update set "
                                   "numerator=excluded.numerator, denominator=excluded.denominator",
                                   [(iid, x[0], "split", x[1], x[2]) for x in s["splits"]])
                cur.execute("select min(d), max(d), count(*) from prices where instrument_id=%s", (iid,))
                fd, ld, rc = cur.fetchone()
                satir += len(s["bars"])
            else:
                fd = ld = rc = None
                if d and d[0] == "ok":      # onceden basarili olan, bu sefer cekilemeyen: eski durum korunur
                    s["durum"] = "ok"
                    fd = ld = rc = None
            if s["durum"] == "ok" and fd is None:
                cur.execute("update price_status set note=%s, updated_at=now() where instrument_id=%s", ("son deneme basarisiz", iid))
            else:
                cur.execute("insert into price_status (instrument_id, symbol, status, first_date, last_date, row_count, "
                            "fetched_on, note) values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict (instrument_id) do update set "
                            "symbol=excluded.symbol, status=excluded.status, first_date=excluded.first_date, "
                            "last_date=excluded.last_date, row_count=excluded.row_count, fetched_on=excluded.fetched_on, "
                            "note=excluded.note, updated_at=now()",
                            (iid, sym, s["durum"], fd, ld, rc, bugun, s["not"] or None))
            conn.commit()
        except Exception as e:
            conn.rollback()
            print("HATA: yazma basarisiz:", type(e).__name__, str(e).splitlines()[0][:200])
            if "disk" in str(e).lower() or "size" in str(e).lower() or "quota" in str(e).lower():
                print("Depolama sinirina ulasilmis olabilir; durduruldu.")
                return 3
            s["durum"] = "error"
        sayim[s["durum"]] = sayim.get(s["durum"], 0) + 1
        k = (tur, s["durum"])
        tur_sayim[k] = tur_sayim.get(k, 0) + 1
        if ardisik_429 >= 3:
            print("UYARI: art arda 3 enstrumanda HTTP 429; calisma durduruldu (kayitlar korunur, sonra devam edilir).")
            return 2
        if n % 100 == 0:
            cur.execute("select pg_database_size(current_database())/1048576.0")
            mb = cur.fetchone()[0]
            print(f"  {n}/{len(secili)}  {time.time()-t0:.0f} sn  satir {satir}  veritabani {mb:.0f} MB  {sayim}")
            if mb >= DB_ESIK_MB:
                print(f"UYARI: veritabani {mb:.0f} MB >= esik {DB_ESIK_MB:.0f} MB; durduruldu.")
                return 3
        time.sleep(BEKLEME_SN)
    cur.execute("select count(*) from prices")
    toplam = cur.fetchone()[0]
    cur.execute("select pg_total_relation_size('prices'), pg_database_size(current_database())")
    pb, db = cur.fetchone()
    print(f"TAMAM: {json.dumps(sayim)}; atlanan {atlanan}; bu calismada yazilan satir {satir}; toplam satir {toplam}; "
          f"prices tablosu {pb/1048576:.1f} MB ({(pb/toplam if toplam else 0):.0f} bayt/satir), veritabani {db/1048576:.1f} MB; "
          f"sure {time.time()-t0:.0f} sn")
    cur.execute("select i.instrument_type, ps.status, count(*) from price_status ps join instruments i using (instrument_id) "
                "group by 1,2 order by 1,2")
    rows = cur.fetchall()
    for r in rows:
        print("  ", r)
    cur.execute("select i.instrument_type, ps.symbol, ps.status, ps.note from price_status ps "
                "join instruments i using (instrument_id) where ps.status <> 'ok' order by 1, 2 limit 400")
    for r in cur.fetchall():
        print("   OK-DEGIL", r)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## Fiyat gecmisi ({bugun})\n\nToplam satir {toplam}; prices {pb/1048576:.1f} MB; veritabani {db/1048576:.1f} MB\n\n"
                    "| Tur | Durum | Adet |\n|---|---|---|\n")
            for r in rows:
                f.write(f"| {r[0]} | {r[1]} | {r[2]} |\n")
    conn.close()
    return 0


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    pilot = os.environ.get("PILOT_LIMIT", "").strip()
    if not pilot and os.path.exists("fiyat_calistir.json"):
        pilot = str(json.load(open("fiyat_calistir.json")).get("limit", 0))
    return calistir(url, int(pilot or 0))


if __name__ == "__main__":
    sys.exit(main())

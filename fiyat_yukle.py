"""Faz 1 - Gunluk fiyat gecmisi: Xetra evrenindeki enstrumanlarin gunluk kapanis ve hacmini Neon'a yazar.

Kaynak: Yahoo chart ucu, sembol = Xetra mnemonic + ".DE" (Faz 0'da calistirici ve sandbox'tan dogrulandi).
Kurallar:
  * Fiyat Xetra'nin kendi para biriminde saklanir; kurla cevrilmez. Yahoo yaniti Xetra degilse ya da para birimi Xetra
    satirindan farkliysa o enstruman YAZILMAZ (durum 'mismatch'). Baska borsa fiyati Xetra fiyati yerine konmaz.
  * Gunluk veri icin period1/period2 kullanilir (range=max aylik doner). Kapanis oncesi calisirsa bugunun yarim mumu atilir.
  * Kapanis (close) Yahoo'da bolunmeye gore duzeltilmis, temettuye gore duzeltilmemistir; temettu ve bolunmeler ayri tabloda.
  * Idempotent ve devam edilebilir: bir enstruman, ayni gun kapanistan sonra zaten cekildiyse atlanir; sonraki gunlerde yalniz
    son ~10 gun yeniden cekilir (duzeltmeleri yakalamak icin). Fiyati gelmeyenler (no_data/mismatch) yalniz pazartesi yeniden
    denenir (FORCE_RETRY=1 ile her gun). Cekimler ESZAMANLI is parcacigiyla yapilir (GitHub ucretsiz dakika butcesi icin). Veritabani DB_ESIK_MB'ye ulasirsa yazma durur (Neon ucretsiz sinir 1 GB).
"""
import datetime as dt
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import de_gunici as GI
from saklama import kesim_tarihi

BERLIN = ZoneInfo("Europe/Berlin")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
TUR_SIRASI = {"CS": 0, "ETF": 1, "ETC": 2, "ETN": 3}
YENIDEN_CEKME_GUN = 10
DB_ESIK_MB = float(os.environ.get("DB_ESIK_MB", "900"))
BEKLEME_SN = float(os.environ.get("ISTEK_BEKLEME_SN", "0.35"))
ESZAMANLI = int(os.environ.get("FIYAT_ESZAMANLI", "6"))
PARCA = 60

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
alter table price_status add column if not exists after_close boolean;
alter table prices enable row level security;
alter table corporate_actions enable row level security;
alter table price_status enable row level security;
"""


def _gun(ts, gmtoffset):
    return dt.datetime.fromtimestamp(ts + (gmtoffset or 0), dt.timezone.utc).date()


def yahoo_ayristir(j, beklenen_para, bugun, kapanis_sonrasi):
    """Yahoo chart yanitindan {'durum','not','bars','dividends','splits','gunici'} uretir. bars: [(tarih, close, volume)]; gunici: [(tarih, o_bp, h_bp, l_bp)] (de_gunici.kodla)."""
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
    aci, yuk, dus = q.get("open") or [], q.get("high") or [], q.get("low") or []
    bars, gunici = {}, {}
    for i, t in enumerate(ts):
        c = kap[i] if i < len(kap) else None
        if c is None:
            continue
        g = _gun(t, off)
        if g > bugun or (g == bugun and not kapanis_sonrasi):
            continue
        h = hac[i] if i < len(hac) else None
        bars[g] = (g, round(float(c), 4), int(h) if h is not None else None)
        kod = GI.kodla(round(float(c), 4), aci[i] if i < len(aci) else None, yuk[i] if i < len(yuk) else None, dus[i] if i < len(dus) else None)
        if kod is not None:
            gunici[g] = (g,) + kod
    ev = res.get("events") or {}
    div = [(_gun(e["date"], off), round(float(e["amount"]), 6)) for e in (ev.get("dividends") or {}).values()
           if e.get("amount") is not None and e.get("date")]
    spl = [(_gun(e["date"], off), float(e["numerator"]), float(e["denominator"])) for e in (ev.get("splits") or {}).values()
           if e.get("numerator") and e.get("denominator") and e.get("date")]
    if not bars:
        return dict(durum="no_data", **{"not": "bos seri"}, bars=[], dividends=div, splits=spl)
    return dict(durum="ok", **{"not": ""}, bars=sorted(bars.values()), dividends=sorted(set(div)), splits=sorted(set(spl)), gunici=sorted(gunici.values()))


def ornekle(liste, adet):
    """Tur sirasini koruyarak her k'inci kaydi alir (pilot calisma icin temsili ornek). adet<=0: hepsi."""
    if adet <= 0 or adet >= len(liste):
        return list(liste)
    k = len(liste) / adet
    return [liste[int(i * k)] for i in range(adet)]


def hedef_mi(d, bugun, kapanis_sonrasi, pazartesi, zorla=False):
    """Bu enstruman bu calismada cekilmeli mi? d = (status, last_date, fetched_on, after_close) ya da None."""
    if d is None:
        return True
    durum, _son, cekildi, kapanis_sonrasi_mi = d
    bugun_cekildi = cekildi == bugun
    if durum == "ok":
        return not (bugun_cekildi and (bool(kapanis_sonrasi_mi) or not kapanis_sonrasi))
    if durum in ("no_data", "mismatch"):
        return not bugun_cekildi and (pazartesi or zorla)
    return True       # error / rate_limited: her zaman yeniden dene


_yerel = threading.local()


def _oturum():
    s = getattr(_yerel, "s", None)
    if s is None:
        import requests
        s = _yerel.s = requests.Session()
        s.headers["User-Agent"] = UA
    return s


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
        time.sleep((30 if r.status_code == 429 else 5) * (deneme + 1))
    return (son[0] if son else "hata"), None


def _getir(is_):
    sym, p1 = is_
    time.sleep(BEKLEME_SN)
    return indir(_oturum(), sym, p1, int(time.time()) + 86400)


def calistir(conn_url, pilot):
    import psycopg2
    from psycopg2.extras import execute_values
    conn = psycopg2.connect(conn_url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    cur.execute(GI.SEMA_SQL)
    conn.commit()
    simdi = dt.datetime.now(BERLIN)
    bugun = simdi.date()
    kapanis_sonrasi = simdi.time() >= dt.time(17, 45)
    pazartesi = bugun.weekday() == 0
    zorla = os.environ.get("FORCE_RETRY", "") == "1"
    cur.execute("select instrument_id, mnemonic, currency, instrument_type from instruments "
                "where listed and mnemonic is not null and instrument_type not in ('CRYPTO','FX')")
    liste = sorted(cur.fetchall(), key=lambda r: (TUR_SIRASI.get(r[3], 9), r[0]))
    secili = ornekle(liste, pilot)
    cur.execute("select instrument_id, status, last_date, fetched_on, after_close from price_status")
    durum = {r[0]: r[1:] for r in cur.fetchall()}
    hedefler = [r for r in secili if hedef_mi(durum.get(r[0]), bugun, kapanis_sonrasi, pazartesi, zorla)]
    atlanan = len(secili) - len(hedefler)
    print(f"Evren {len(liste)}, secili {len(secili)} (pilot={pilot}), cekilecek {len(hedefler)}, atlanan {atlanan}; "
          f"bugun {bugun} ({['Pzt','Sal','Car','Per','Cum','Cmt','Paz'][bugun.weekday()]}), kapanis sonrasi={kapanis_sonrasi}, "
          f"eszamanli={ESZAMANLI}")
    sayim, satir, ardisik_429 = {}, 0, 0
    t0 = time.time()
    islenen = 0
    with ThreadPoolExecutor(max_workers=ESZAMANLI) as ex:
        for b in range(0, len(hedefler), PARCA):
            parca = hedefler[b:b + PARCA]
            girdiler = []
            for iid, mn, para, tur in parca:
                d = durum.get(iid)
                p1 = int(dt.datetime.combine(kesim_tarihi(bugun), dt.time(0), dt.timezone.utc).timestamp())   # yeni enstruman: yalniz saklama penceresi
                if d and d[0] == "ok" and d[1]:
                    p1 = int(dt.datetime.combine(d[1] - dt.timedelta(days=YENIDEN_CEKME_GUN), dt.time(0),
                                                 dt.timezone.utc).timestamp())
                girdiler.append((mn + ".DE", p1))
            sonuclar = list(ex.map(_getir, girdiler))
            fiyat_satirlari, temettu_satirlari, bolunme_satirlari, durum_satirlari, not_satirlari = [], [], [], [], []
            gunici_kayit = {}
            for (iid, mn, para, tur), (sym, _p1), (kod, j) in zip(parca, girdiler, sonuclar):
                d = durum.get(iid)
                if kod == 200:
                    s = yahoo_ayristir(j, para, bugun, kapanis_sonrasi)
                elif kod == 404:
                    s = dict(durum="no_data", **{"not": "HTTP 404"}, bars=[], dividends=[], splits=[])
                elif kod == 429:
                    s = dict(durum="rate_limited", **{"not": "HTTP 429"}, bars=[], dividends=[], splits=[])
                else:
                    s = dict(durum="error", **{"not": f"HTTP {kod}"}, bars=[], dividends=[], splits=[])
                ardisik_429 = ardisik_429 + 1 if s["durum"] == "rate_limited" else 0
                if s["durum"] == "ok":
                    fiyat_satirlari += [(iid, x[0], x[1], x[2]) for x in s["bars"]]
                    gunici_kayit[iid] = [x for x in s.get("gunici", [])]
                    temettu_satirlari += [(iid, x[0], "dividend", x[1], None, None) for x in s["dividends"]]
                    bolunme_satirlari += [(iid, x[0], "split", None, x[1], x[2]) for x in s["splits"]]
                    durum_satirlari.append((iid, sym, "ok", s["bars"][0][0], s["bars"][-1][0], bugun, kapanis_sonrasi, None))
                elif d and d[0] == "ok":      # onceden basarili, bu sefer cekilemedi: eski durum ve veri korunur
                    not_satirlari.append((iid, "son deneme basarisiz: " + (s["not"] or "")))
                    s["durum"] = "ok"
                else:
                    durum_satirlari.append((iid, sym, s["durum"], None, None, bugun, kapanis_sonrasi, s["not"] or None))
                sayim[s["durum"]] = sayim.get(s["durum"], 0) + 1
                islenen += 1
            try:
                if fiyat_satirlari:
                    execute_values(cur, "insert into prices (instrument_id, d, close, volume) values %s "
                                   "on conflict (instrument_id, d) do update set close=excluded.close, volume=excluded.volume "
                                   "where prices.close is distinct from excluded.close "
                                   "or prices.volume is distinct from excluded.volume", fiyat_satirlari, page_size=5000)
                    satir += len(fiyat_satirlari)
                if temettu_satirlari or bolunme_satirlari:
                    execute_values(cur, "insert into corporate_actions (instrument_id, d, kind, amount, numerator, denominator) "
                                   "values %s on conflict (instrument_id, d, kind) do update set amount=excluded.amount, "
                                   "numerator=excluded.numerator, denominator=excluded.denominator "
                                   "where (corporate_actions.amount, corporate_actions.numerator, corporate_actions.denominator) "
                                   "is distinct from (excluded.amount, excluded.numerator, excluded.denominator)",
                                   temettu_satirlari + bolunme_satirlari, page_size=5000)
                if durum_satirlari:
                    execute_values(cur, "insert into price_status (instrument_id, symbol, status, first_date, last_date, "
                                   "fetched_on, after_close, note) values %s on conflict (instrument_id) do update set "
                                   "symbol=excluded.symbol, status=excluded.status, "
                                   "first_date=least(price_status.first_date, excluded.first_date), "
                                   "last_date=greatest(price_status.last_date, excluded.last_date), "
                                   "fetched_on=excluded.fetched_on, after_close=excluded.after_close, "
                                   "note=excluded.note, updated_at=now()", durum_satirlari, page_size=1000)
                if not_satirlari:
                    execute_values(cur, "update price_status ps set note=v.note, updated_at=now() from (values %s) as v(iid, note) "
                                   "where ps.instrument_id=v.iid", not_satirlari)
                conn.commit()
                try:        # gun ici veri YAN ISLEVDIR: hata fiyat yuklemesini durdurmaz
                    GI.toplu_yaz(cur, gunici_kayit)
                    conn.commit()
                except Exception as e2:
                    conn.rollback()
                    print("UYARI: gun ici veri yazilamadi (fiyatlar yazildi):", type(e2).__name__, str(e2).splitlines()[0][:160])
            except Exception as e:
                conn.rollback()
                print("HATA: toplu yazma basarisiz (bu parca geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
                if any(k in str(e).lower() for k in ("disk", "size", "quota")):
                    print("Depolama sinirina ulasilmis olabilir; durduruldu.")
                    return 3
                return 1
            if ardisik_429 >= 3:
                print("UYARI: art arda 3 enstrumanda HTTP 429; calisma durduruldu (kayitlar korunur, sonra devam edilir).")
                return 2
            if (b // PARCA) % 10 == 9:
                cur.execute("select pg_database_size(current_database())/1048576.0")
                mb = cur.fetchone()[0]
                print(f"  {islenen}/{len(hedefler)}  {time.time()-t0:.0f} sn  yeni/degisen satir {satir}  veritabani {mb:.0f} MB  {sayim}")
                if mb >= DB_ESIK_MB:
                    print(f"UYARI: veritabani {mb:.0f} MB >= esik {DB_ESIK_MB:.0f} MB; durduruldu.")
                    return 3
    cur.execute("update price_status ps set row_count=c.n from (select instrument_id, count(*) n from prices group by 1) c "
                "where ps.instrument_id=c.instrument_id and ps.status='ok' and ps.row_count is distinct from c.n")
    conn.commit()
    cur.execute("select count(*) from prices")
    toplam = cur.fetchone()[0]
    cur.execute("select pg_total_relation_size('prices'), pg_database_size(current_database())")
    pb, db = cur.fetchone()
    print(f"TAMAM: {json.dumps(sayim)}; atlanan {atlanan}; cekilen satir {satir}; toplam satir {toplam}; "
          f"prices {pb/1048576:.1f} MB ({(pb/toplam if toplam else 0):.0f} bayt/satir), veritabani {db/1048576:.1f} MB "
          f"(1024 MB sinirina {1024-db/1048576:.0f} MB kaldi); sure {time.time()-t0:.0f} sn")
    cur.execute("select i.instrument_type, ps.status, count(*) from price_status ps join instruments i using (instrument_id) "
                "group by 1,2 order by 1,2")
    rows = cur.fetchall()
    for r in rows:
        print("   DURUM", r)
    # Bayat veri: 'ok' ama son fiyat tarihi 6 gunden eski (tatil haric gecikme / kotasyon bitisi supheli)
    cur.execute("select count(*) from price_status where status='ok' and last_date < %s", (bugun - dt.timedelta(days=6),))
    bayat = cur.fetchone()[0]
    cur.execute("select max(d), count(*) filter (where d = (select max(d) from prices)) from prices")
    son_gun, son_gun_adet = cur.fetchone()
    print(f"SON FIYAT GUNU: {son_gun} ({son_gun_adet} enstruman); 6 gunden bayat 'ok' enstruman: {bayat}")
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## Fiyat guncelleme ({bugun})\n\nSon fiyat gunu {son_gun} ({son_gun_adet} enstruman); bayat {bayat}; "
                    f"toplam satir {toplam}; veritabani {db/1048576:.1f} MB\n\n| Tur | Durum | Adet |\n|---|---|---|\n")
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

"""Halka arz degerlemesi: son 24 ayin Halka Arz (NI) sirketleri icin Graham Degeri ve Carpan Bazli Deger (EUR / hisse) -> `ipo_degerleme`.
Ekran yalniz OKUR; Arz Fiyati bu iki degerle karsilastirilip renklendirilir (Turkiye uygulamasindaki Halka Arz sayfasi gibi).

Kaynak (hepsi bizim veritabanimizda, ucretsiz): Yahoo mali tablolari (`fundamentals`) + Yahoo sektoru (quoteSummary assetProfile -> `instrument_sector`).
Turkiye'deki KAP Fiyat Tespit Raporu gibi resmi bir degerleme belgesi DEGILDIR: ayni formuller bizim mali tablolarimizdan hesaplanir.

Yontem
  Donem       : halka arzdan ONCEKI son yillik mali tablo (as_of < ilk islem gunu, en cok 20 ay once). Halka arz gelirinin sisirdigi bilanco kullanilmaz.
  Graham      : sqrt(22,5 x hisse basi kar x hisse basi ozkaynak); hisse basi kar = net kar / hisse sayisi. Kar ya da ozkaynak <= 0 ise BOS.
  Carpan      : (EBITDA x sektor medyan EV/EBITDA - net borc) / hisse sayisi. Medyan: ayni Yahoo sektorundeki, EBITDA'si pozitif, mali tablo para birimi = islem para birimi
                olan hisselerin GUNCEL EV/EBITDA'si (piyasa degeri + borc - nakit). Finans sektoru ve 8'den az es degerli sektor icin BOS. Sonuc <= 0 ise BOS.
  Para birimi : mali tablo EUR degilse BOS (arz fiyati EUR; kur donusumu yapilmaz).
Hicbir deger uydurulmaz: veri yoksa hucre bos kalir, nedeni `neden` sutununda.

Calistirma: YAZ=1 ise yazar, aksi halde yalniz RAPOR. Ortam: NEON_DB_URL. Istege bagli: SEKTOR_YENILE_GUN (varsayilan 30), ESZAMANLI (varsayilan 6)."""
import datetime as dt
import math
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

GRAHAM_KATSAYI = 22.5
EN_AZ_ESDEGER = 8
CARPAN_ARALIK = (2.0, 60.0)          # makul EV/EBITDA araligi disindaki es degerler medyana girmez
FINANS = {"Financial Services"}
DONEM_EN_ESKI_GUN = 600

SEMA_SQL = """
create table if not exists instrument_sector (
    instrument_id integer primary key,
    sector        text,
    industry      text,
    fetched_on    date not null
);
create table if not exists ipo_degerleme (
    kayit_id        text primary key,
    graham          double precision,
    carpan          double precision,
    donem           date,
    para            text,
    sektor          text,
    medyan_carpan   double precision,
    esdeger_sayisi  integer,
    neden           text,
    hesaplandi      date not null
);
alter table instrument_sector enable row level security;
alter table ipo_degerleme enable row level security;
"""


# ---- saf hesap fonksiyonlari (testlenir) ----
def graham(net_kar, ozkaynak, hisse):
    """sqrt(22,5 x EPS x BVPS); veri eksikse ya da kar/ozkaynak <= 0 ise None."""
    if None in (net_kar, ozkaynak, hisse) or hisse <= 0:
        return None
    eps, bvps = net_kar / hisse, ozkaynak / hisse
    if eps <= 0 or bvps <= 0:
        return None
    return math.sqrt(GRAHAM_KATSAYI * eps * bvps)


def carpan_degeri(ebitda, medyan, borc, nakit, hisse):
    """(EBITDA x medyan - (borc - nakit)) / hisse; EBITDA <= 0, veri eksik ya da sonuc <= 0 ise None."""
    if None in (ebitda, medyan, borc, nakit, hisse) or hisse <= 0 or ebitda <= 0:
        return None
    v = (ebitda * medyan - (borc - nakit)) / hisse
    return v if v > 0 else None


def ev_ebitda(fiyat, hisse, borc, nakit, ebitda):
    """Guncel EV/EBITDA; makul aralik disi ya da veri eksikse None."""
    if None in (fiyat, hisse, borc, nakit, ebitda) or hisse <= 0 or fiyat <= 0 or ebitda <= 0:
        return None
    m = (fiyat * hisse + borc - nakit) / ebitda
    return m if CARPAN_ARALIK[0] <= m <= CARPAN_ARALIK[1] else None


def sektor_medyanlari(satirlar):
    """satirlar: [(sektor, ev_ebitda or None)] -> {sektor: (medyan, adet)}; finans ve en az es degeri olmayan sektorler atlanir."""
    gruplar = {}
    for sek, m in satirlar:
        if sek and m is not None and sek not in FINANS:
            gruplar.setdefault(sek, []).append(m)
    return {s: (statistics.median(v), len(v)) for s, v in gruplar.items() if len(v) >= EN_AZ_ESDEGER}


def yillik_donem_sec(as_ofler, ilk_gun, bugun_siniri=DONEM_EN_ESKI_GUN):
    """Halka arzdan once biten en yeni yillik donem (en cok `bugun_siniri` gun once); yoksa None."""
    uygun = [a for a in as_ofler if a < ilk_gun and (ilk_gun - a).days <= bugun_siniri]
    return max(uygun) if uygun else None


# ---- veri ----
def sektor_yenile(cur, yaz, gun):
    """Yahoo assetProfile'dan sektoru olmayan / `gun` gunden eski hisseler icin sektor ceker; {instrument_id: sektor} doner."""
    import temettu_takvim as T
    cur.execute("select instrument_id, sector from instrument_sector where fetched_on >= current_date - %s", (gun,))
    taze = dict(cur.fetchall())
    cur.execute("""select i.instrument_id, ps.symbol from instruments i
                   join price_status ps on ps.instrument_id = i.instrument_id and ps.symbol is not null
                   join fundamentals_status fs on fs.instrument_id = i.instrument_id and fs.status = 'ok'
                   where i.listed and i.instrument_type = 'CS' order by i.instrument_id""")
    eksik = [(i, s) for i, s in cur.fetchall() if i not in taze]
    print(f"Sektor: taze {len(taze)}, yenilenecek {len(eksik)}")
    yeni = {}
    if eksik:
        sess, crumb = T.oturum_ac()

        def al(a):
            iid, sym = a
            for deneme in range(3):
                try:
                    r = sess.get(T.OZET.format(sym=sym), params={"modules": "assetProfile", "crumb": crumb}, timeout=20)
                except Exception:
                    time.sleep(2)
                    continue
                if r.status_code == 200:
                    try:
                        p = ((r.json().get("quoteSummary") or {}).get("result") or [{}])[0].get("assetProfile") or {}
                        return iid, p.get("sector") or None, p.get("industry") or None
                    except Exception:
                        return iid, None, None
                if r.status_code in (429, 500, 502, 503):
                    time.sleep(3 * (deneme + 1))
                    continue
                return iid, None, None
            return None
        with ThreadPoolExecutor(int(os.environ.get("ESZAMANLI", "6"))) as ex:
            sonuc = [r for r in ex.map(al, eksik) if r]
        bugun = dt.datetime.now(dt.timezone.utc).date()
        yeni = {i: (s, ind) for i, s, ind in sonuc}
        print(f"Sektor cekildi: {len(sonuc)} (dolu {sum(1 for r in sonuc if r[1])})")
        if yaz and sonuc:
            from psycopg2.extras import execute_values
            execute_values(cur, "insert into instrument_sector (instrument_id, sector, industry, fetched_on) values %s "
                                "on conflict (instrument_id) do update set sector = excluded.sector, industry = excluded.industry, fetched_on = excluded.fetched_on",
                           [(i, s, ind, bugun) for i, s, ind in sonuc])
    harita = dict(taze)
    harita.update({i: v[0] for i, v in yeni.items()})
    return harita


def temel_son(cur, kalemler, ptipler):
    """{(instrument_id, kalem, ptype): (as_of, para, deger)} - her uclu icin en yeni donem."""
    cur.execute("""select distinct on (f.instrument_id, k.name, f.ptype) f.instrument_id, k.name, f.ptype, f.as_of, f.currency, f.value
                   from fundamentals f join fundamental_items k on k.code = f.item
                   where k.name = any(%s) and f.ptype = any(%s)
                   order by f.instrument_id, k.name, f.ptype, f.as_of desc""", (kalemler, ptipler))
    return {(i, k, p): (a, c, v) for i, k, p, a, c, v in cur.fetchall()}


def es_deger_carpanlari(cur, sektorler):
    """Evrendeki hisselerin guncel EV/EBITDA'si -> {sektor: (medyan, adet)}."""
    son = temel_son(cur, ["OrdinarySharesNumber", "ShareIssued", "NormalizedEBITDA", "TotalDebt", "CashAndCashEquivalents"], ["Q", "A", "T"])

    def en_yeni(iid, kalem, ptipler):
        adaylar = [son[(iid, kalem, p)] for p in ptipler if (iid, kalem, p) in son]
        return max(adaylar, key=lambda x: x[0]) if adaylar else None
    cur.execute("""select i.instrument_id, i.currency, px.close from instruments i
                   join lateral (select close from prices where instrument_id = i.instrument_id and d >= current_date - 14 order by d desc limit 1) px on true
                   where i.listed and i.instrument_type = 'CS'""")
    satirlar = []
    for iid, para, fiyat in cur.fetchall():
        sek = sektorler.get(iid)
        if not sek:
            continue
        h = en_yeni(iid, "OrdinarySharesNumber", "QA") or en_yeni(iid, "ShareIssued", "QA")
        e = son.get((iid, "NormalizedEBITDA", "T")) or son.get((iid, "NormalizedEBITDA", "A"))
        b, n = en_yeni(iid, "TotalDebt", "QA"), en_yeni(iid, "CashAndCashEquivalents", "QA")
        if not (h and e and b and n) or {h[1], e[1], b[1], n[1]} != {para}:                  # para birimleri islem para birimiyle ayni olmali (oran birimsiz ama fiyat ile carpiliyor)
            satirlar.append((sek, None))
            continue
        satirlar.append((sek, ev_ebitda(fiyat, h[2], b[2], n[2], e[2])))
    return sektor_medyanlari(satirlar)


def ipo_konulari(cur):
    cur.execute("""select l.kayit_id, l.company, l.first_day, l.sub_price, i.instrument_id, i.currency
                   from ipo_listings l
                   left join lateral (select instrument_id, currency from instruments i where i.isin = l.isin and i.listed and i.instrument_type = 'CS'
                                      order by (i.currency = 'EUR') desc, instrument_id limit 1) i on true
                   where l.tur = 'NI' and l.first_day >= current_date - 730 order by l.first_day desc""")
    return cur.fetchall()


def hesapla_hepsi(cur, sektorler):
    medyanlar = es_deger_carpanlari(cur, sektorler)
    print("Sektor medyan EV/EBITDA:", {s: (round(m, 1), n) for s, (m, n) in sorted(medyanlar.items())})
    cur.execute("""select f.instrument_id, k.name, f.as_of, f.currency, f.value from fundamentals f join fundamental_items k on k.code = f.item
                   where f.ptype = 'A' and k.name in ('NetIncome','StockholdersEquity','OrdinarySharesNumber','ShareIssued','NormalizedEBITDA','TotalDebt','CashAndCashEquivalents')
                   and f.instrument_id = any(%s)""", ([k[4] for k in ipo_konulari(cur) if k[4]] or [0],))
    yillik = {}
    for iid, ad, a, c, v in cur.fetchall():
        yillik.setdefault(iid, {}).setdefault(ad, {})[a] = (c, v)
    bugun = dt.datetime.now(dt.timezone.utc).date()
    cikti = []
    for kayit, sirket, ilk_gun, arz, iid, _para in ipo_konulari(cur):
        r = dict(kayit_id=kayit, sirket=sirket, graham=None, carpan=None, donem=None, para=None, sektor=None, medyan=None, adet=None, neden="ok")
        if not iid:
            r["neden"] = "evrende yok"
        elif iid not in yillik or "NetIncome" not in yillik[iid]:
            r["neden"] = "yillik veri yok"
        else:
            d = yillik_donem_sec(list(yillik[iid]["NetIncome"]), ilk_gun)
            y = yillik[iid]
            if not d or d not in y.get("StockholdersEquity", {}):
                r["neden"] = "halka arz oncesi yillik donem yok"
            else:
                r["donem"] = d
                r["para"] = y["NetIncome"][d][0]
                hisse = (y.get("OrdinarySharesNumber", {}).get(d) or y.get("ShareIssued", {}).get(d) or (None, None))[1]
                if r["para"] != "EUR":
                    r["neden"] = f"mali tablo {r['para']} (EUR degil)"
                elif not hisse:
                    r["neden"] = "hisse sayisi yok"
                else:
                    r["graham"] = graham(y["NetIncome"][d][1], y["StockholdersEquity"][d][1], hisse)
                    sek = sektorler.get(iid)
                    r["sektor"] = sek
                    notlar = []
                    if r["graham"] is None:
                        notlar.append("graham bos: kar/ozkaynak <= 0")
                    if sek in FINANS:
                        notlar.append("carpan bos: finans sektoru")
                    elif sek not in medyanlar:
                        notlar.append("carpan bos: sektor yok ya da es deger az")
                    else:
                        r["medyan"], r["adet"] = medyanlar[sek]
                        e, b, n = (y.get(k, {}).get(d) for k in ("NormalizedEBITDA", "TotalDebt", "CashAndCashEquivalents"))
                        r["carpan"] = carpan_degeri(e[1] if e else None, r["medyan"], b[1] if b else None, n[1] if n else None, hisse)
                        if r["carpan"] is None:
                            notlar.append("carpan bos: EBITDA/borc/nakit eksik ya da sonuc <= 0")
                    r["neden"] = "; ".join(notlar) or "ok"
        cikti.append(r)
    return cikti, bugun


def main():
    import psycopg2
    from psycopg2.extras import execute_values
    yaz = os.environ.get("YAZ", "0") == "1"
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}")
    conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
    conn.autocommit = True
    cur = conn.cursor()
    if yaz:
        cur.execute(SEMA_SQL)
    else:
        cur.execute("select to_regclass('instrument_sector') is not null")
        if not cur.fetchone()[0]:
            cur.execute("create temp table instrument_sector (instrument_id integer primary key, sector text, industry text, fetched_on date not null)")   # rapor modunda kalici tablo olusturulmaz
    sektorler = sektor_yenile(cur, yaz, int(os.environ.get("SEKTOR_YENILE_GUN", "30")))
    cikti, bugun = hesapla_hepsi(cur, sektorler)
    for r in cikti:
        f = lambda v: "-" if v is None else f"{v:.2f}"
        print(f"  {r['sirket'][:30]:30s} donem={r['donem']} {r['para']} sektor={r['sektor']} medyan={f(r['medyan'])}({r['adet']}) graham={f(r['graham'])} carpan={f(r['carpan'])} | {r['neden']}")
    dolu = sum(1 for r in cikti if r["graham"] is not None or r["carpan"] is not None)
    print(f"NI kayit: {len(cikti)}; en az bir deger hesaplanan: {dolu}")
    if not yaz:
        print("Rapor modu: hicbir sey yazilmadi.")
        return
    if not cikti:
        print("Kayit yok: yazilmadi.")
        return
    execute_values(cur, "insert into ipo_degerleme (kayit_id, graham, carpan, donem, para, sektor, medyan_carpan, esdeger_sayisi, neden, hesaplandi) values %s "
                        "on conflict (kayit_id) do update set graham = excluded.graham, carpan = excluded.carpan, donem = excluded.donem, para = excluded.para, "
                        "sektor = excluded.sektor, medyan_carpan = excluded.medyan_carpan, esdeger_sayisi = excluded.esdeger_sayisi, neden = excluded.neden, hesaplandi = excluded.hesaplandi",
                   [(r["kayit_id"], r["graham"], r["carpan"], r["donem"], r["para"], r["sektor"], r["medyan"], r["adet"], r["neden"], bugun) for r in cikti])
    print(f"Yazildi: {len(cikti)}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Gun ici (acilis / en yuksek / en dusuk) fiyat deposu. Streamlit'e bagimli degil; psycopg2 yalniz veritabani islevlerinde kullanilir.

Neden ayri ve kompakt: Neon ucretsiz plan sinirinda (1 GB) `prices` tablosuna uc sutun eklemek ya da satir basina ayri tablo (satir ~70 bayt) acmak yer
acisindan riskli; 10 yillik ~6,8 milyon gun icin ek satirlar yuzlerce MB tutardi. Burada ENSTRUMAN x YIL basina TEK satir tutulur; acilis/yuksek/dusuk,
o gunun KAPANISINA GORE baz puan (1/10.000) olarak 2 baytlik tamsayi dizilerinde saklanir (gun basina ~8 bayt, 10 yil icin tahmini ~60 MB; OLCULECEK).
  * o_bp = round((acilis / kapanis - 1) * 10000)          (isaretli)
  * h_bp = round((yuksek / kapanis - 1) * 10000)          (>= 0)
  * l_bp = round((1 - dusuk / kapanis) * 10000)           (>= 0)
  * smallint sinirina (+-32767 = +-%327,67) kirpilir. Bolunme duzeltmesi (kapanisin yeniden olceklenmesi) oranlari etkilemez.
Tablo: prices_intraday(instrument_id, yil, gun smallint[] (yilin gunu 1..366), o smallint[], h smallint[], l smallint[], primary key (instrument_id, yil))."""
import datetime as dt
import math

SEMA_SQL = """
create table if not exists prices_intraday (
    instrument_id integer not null,
    yil           smallint not null,
    gun           smallint[] not null,
    o             smallint[] not null,
    h             smallint[] not null,
    l             smallint[] not null,
    primary key (instrument_id, yil)
);
alter table prices_intraday enable row level security;
"""

SINIR = 32767


def _gecerli(x):
    return x is not None and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _kirp(x):
    return int(max(-SINIR, min(SINIR, round(x))))


def kodla(kapanis, acilis, yuksek, dusuk):
    """(o_bp, h_bp, l_bp) ya da None (kapanis ya da en az iki ucret gecersizse). Eksik tek deger kapanis sayilir.
    Yuksek/dusuk, kapanis ve acilisi kapsayacak sekilde duzeltilir (kaynaktaki tutarsizliklar: yuksek < kapanis vb.)."""
    if not _gecerli(kapanis):
        return None
    degerler = [acilis, yuksek, dusuk]
    if sum(1 for x in degerler if _gecerli(x)) < 2:
        return None
    a = acilis if _gecerli(acilis) else kapanis
    y = yuksek if _gecerli(yuksek) else max(a, kapanis)
    d = dusuk if _gecerli(dusuk) else min(a, kapanis)
    y = max(y, a, kapanis)
    d = min(d, a, kapanis)
    return (_kirp((a / kapanis - 1.0) * 10000.0), _kirp((y / kapanis - 1.0) * 10000.0), _kirp((1.0 - d / kapanis) * 10000.0))


def coz(kapanis, o_bp, h_bp, l_bp):
    """kodla'nin tersi: (acilis, yuksek, dusuk)."""
    return (kapanis * (1.0 + o_bp / 10000.0), kapanis * (1.0 + h_bp / 10000.0), kapanis * (1.0 - l_bp / 10000.0))


def yilin_gunu(d):
    return d.timetuple().tm_yday


def tarih_ve_yil(yil, gun):
    return dt.date(int(yil), 1, 1) + dt.timedelta(days=int(gun) - 1)


def birlestir(mevcut, yeni):
    """mevcut: (gun[], o[], h[], l[]) ya da None; yeni: {gun: (o, h, l)}. Ayni gun yenisiyle degisir. Dondurur gune gore sirali (gun, o, h, l) listeleri."""
    sozluk = {}
    if mevcut:
        for g, o, h, l in zip(*mevcut):
            sozluk[int(g)] = (int(o), int(h), int(l))
    sozluk.update(yeni)
    gunler = sorted(sozluk)
    return gunler, [sozluk[g][0] for g in gunler], [sozluk[g][1] for g in gunler], [sozluk[g][2] for g in gunler]


def gruplandir(satirlar):
    """satirlar: [(tarih, o_bp, h_bp, l_bp)] -> {yil: {yilin_gunu: (o, h, l)}}."""
    sonuc = {}
    for d, o, h, l in satirlar:
        sonuc.setdefault(d.year, {})[yilin_gunu(d)] = (int(o), int(h), int(l))
    return sonuc


def toplu_yaz(cur, kayitlar):
    """kayitlar: {instrument_id: [(tarih, o_bp, h_bp, l_bp), ...]}. Mevcut yil satirlariyla birlestirip yazar (tek sorguyla okur, toplu yazar).
    Dondurur yazilan (enstruman, yil) sayisi. Islem (commit) cagirana aittir."""
    from psycopg2.extras import execute_values
    if not kayitlar:
        return 0
    gruplar = {iid: gruplandir(s) for iid, s in kayitlar.items() if s}
    istek = [(iid, y) for iid, yillar in gruplar.items() for y in yillar]
    if not istek:
        return 0
    cur.execute("select instrument_id, yil, gun, o, h, l from prices_intraday where (instrument_id, yil) in %s", (tuple(istek),))
    mevcut = {(r[0], r[1]): (r[2], r[3], r[4], r[5]) for r in cur.fetchall()}
    satirlar = []
    for iid, yillar in gruplar.items():
        for y, yeni in yillar.items():
            g, o, h, l = birlestir(mevcut.get((iid, y)), yeni)
            satirlar.append((iid, y, g, o, h, l))
    execute_values(cur, "insert into prices_intraday (instrument_id, yil, gun, o, h, l) values %s "
                        "on conflict (instrument_id, yil) do update set gun = excluded.gun, o = excluded.o, h = excluded.h, l = excluded.l",
                   satirlar, template="(%s, %s, %s::smallint[], %s::smallint[], %s::smallint[], %s::smallint[])", page_size=500)
    return len(satirlar)


def oku(cur, ids, bas, bit):
    """[(instrument_id, tarih, o_bp, h_bp, l_bp)] (bas..bit arasi). Tablo yoksa bos liste."""
    cur.execute("select to_regclass('prices_intraday') is not null")
    if not cur.fetchone()[0]:
        return []
    cur.execute("select instrument_id, yil, gun, o, h, l from prices_intraday where instrument_id = any(%s) and yil between %s and %s",
                (list(ids), bas.year, bit.year))
    cikti = []
    for iid, yil, gun, o, h, l in cur.fetchall():
        for g, a, b, c in zip(gun, o, h, l):
            d = tarih_ve_yil(yil, g)
            if bas <= d <= bit:
                cikti.append((int(iid), d, int(a), int(b), int(c)))
    return cikti


def kapsam(cur):
    """Rapor: (satir sayisi, enstruman sayisi, en eski yil, en yeni yil, toplam gun, tablo+indeks MB)."""
    cur.execute("select to_regclass('prices_intraday') is not null")
    if not cur.fetchone()[0]:
        return None
    cur.execute("select count(*), count(distinct instrument_id), min(yil), max(yil), coalesce(sum(cardinality(gun)), 0), pg_total_relation_size('prices_intraday')/1048576.0 from prices_intraday")
    return cur.fetchone()

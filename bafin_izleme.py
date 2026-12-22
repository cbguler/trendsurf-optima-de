"""Faz 1 - BaFin duyuru izleyicisi (Turkiye'deki SPK bulten izlemenin Almanya karsiligi, elle calistirmada yalniz rapor + istege bagli tablo).
Akis: BaFin RSS (Massnahmen, Presse, Aufsicht; 3 deneme) -> bafin_motoru.siniflandir (AGIR/ORTA/BILGI) -> firma adi -> evren eslestirmesi (instruments, yalniz hisse).
Bu betik skora DOKUNMAZ; hisseyle eslesen AGIR/ORTA kararlar de_uyari.py'de kullanicinin onayina sunulur. Canli hat: haber_izle.py saatte bir saatlik() cagirir.
Fail-safe: RSS okunamazsa hicbir sey silinmez/yazilmaz, is basarisiz sayilmaz ama raporda gorunur. Ortam: NEON_DB_URL; YAZ=1 ise regulatory_alerts tablosuna yazar (varsayilan yalniz rapor).
Kaynak: haber_kaynaklari.py'deki BaFin kayitlari (kullanim kosullari: kaynak gosterilerek saklama serbest)."""
import hashlib
import os
import sys
import time

import feedparser
import psycopg2
import requests
from psycopg2.extras import execute_values

import bafin_motoru as B
from haber_kaynaklari import KAYNAKLAR

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}

SEMA_SQL = """
create table if not exists regulatory_alerts (
    alert_id     text primary key,
    kaynak       text not null,
    yayin        timestamptz,
    baslik       text not null,
    baglanti     text,
    siddet       text not null check (siddet in ('AGIR','ORTA','BILGI')),
    tur          text,
    firma        text,
    esles_durum  text not null,
    instrument_ids integer[] not null default '{}',
    ilk_gorulme  timestamptz not null default now()
);
create index if not exists regulatory_alerts_yayin_idx on regulatory_alerts (yayin desc);
alter table regulatory_alerts enable row level security;
"""


def feed_oku(url, deneme=3):
    for i in range(deneme):
        try:
            r = requests.get(url, headers=UA, timeout=45)
            if r.status_code == 200:
                d = feedparser.parse(r.content)
                if d.entries:
                    return d.entries
            print(f"  deneme {i + 1}: HTTP {r.status_code}")
        except Exception as e:
            print(f"  deneme {i + 1}: {type(e).__name__}")
        time.sleep(6)
    return None


def topla():
    kayitlar, basarisiz = {}, []
    for ad, url, dil, ulke, tur, mod in KAYNAKLAR:
        if not ad.startswith("BaFin"):
            continue
        e = feed_oku(url)
        if e is None:
            basarisiz.append(ad)
            continue
        for x in e:
            link = x.get("link") or ""
            baslik = (x.get("title") or "").strip()
            if not baslik:
                continue
            kimlik = hashlib.sha1((link or baslik).encode()).hexdigest()[:20]
            yayin = None
            if x.get("published_parsed"):
                import datetime as dt
                yayin = dt.datetime(*x.published_parsed[:6], tzinfo=dt.timezone.utc)
            kayitlar.setdefault(kimlik, {"alert_id": kimlik, "kaynak": ad, "yayin": yayin, "baslik": baslik, "baglanti": link,
                                         "ozet": x.get("summary") or ""})
    return list(kayitlar.values()), basarisiz


def siniflandir_eslestir(kayitlar, hisseler):
    """Kayitlara siddet, tur, firma ve evren eslesmesi ekler (saf)."""
    for k in kayitlar:
        siddet, tur = B.siniflandir(k["baslik"], k["ozet"])
        firma = B.firma_adi(k["baslik"])
        es = B.eslestir(firma, hisseler) if siddet != "BILGI" or tur != "tuketici_uyarisi" else {"durum": "yok", "idler": []}
        k.update(siddet=siddet, tur=tur, firma=firma, esles=es)
    return kayitlar


def tabloya_yaz(cur, kayitlar):
    cur.execute(SEMA_SQL)
    execute_values(cur, """insert into regulatory_alerts (alert_id, kaynak, yayin, baslik, baglanti, siddet, tur, firma, esles_durum, instrument_ids)
        values %s on conflict (alert_id) do update set siddet = excluded.siddet, tur = excluded.tur, firma = excluded.firma,
        esles_durum = excluded.esles_durum, instrument_ids = excluded.instrument_ids""",
                   [(k["alert_id"], k["kaynak"], k["yayin"], k["baslik"], k["baglanti"], k["siddet"], k["tur"], k["firma"] or None, k["esles"]["durum"], k["esles"]["idler"]) for k in kayitlar])


def saatlik(cur, simdi, saklama_gun=7):
    """haber_izle.py saatte bir cagirir. Yalniz YENI duyurular islenir (hisse listesi yalniz yeni duyuru varsa okunur: Neon aktarimi kucuk kalir).
    Dondurur: haber kaliplarina da bakilacak maddeler [(url, kaynak, dil, yayin, baslik, ozet)] (sahte site uyarilari ve eski kayitlar haric)."""
    kayitlar, basarisiz = topla()
    cur.execute(SEMA_SQL)
    cur.execute("select alert_id from regulatory_alerts where alert_id = any(%s)", ([k["alert_id"] for k in kayitlar],))
    var = {r[0] for r in cur.fetchall()}
    yeni = [k for k in kayitlar if k["alert_id"] not in var]
    if yeni:
        cur.execute("select instrument_id, name from instruments where listed and instrument_type = 'CS'")
        tabloya_yaz(cur, siniflandir_eslestir(yeni, cur.fetchall()))
    print(f"BaFin: {len(kayitlar)} duyuru okundu, {len(yeni)} yeni, hisseyle eslesen yeni {sum(1 for k in yeni if k['esles']['idler'])}; okunamayan kaynak: {basarisiz or 'yok'}")
    return [(k["baglanti"], k["kaynak"], "de", k["yayin"], k["baslik"], k["ozet"]) for k in kayitlar
            if k["yayin"] and (simdi - k["yayin"]).days < saklama_gun and k["baglanti"] and B.siniflandir(k["baslik"], k["ozet"])[1] != "tuketici_uyarisi"]


def guvenli_saatlik(cur, simdi):
    """BaFin hatti hata verirse haber akisi durmaz; bos liste doner."""
    try:
        return saatlik(cur, simdi)
    except Exception as e:
        print(f"BaFin hatti HATA (haber akisi etkilenmedi): {type(e).__name__}: {str(e)[:200]}")
        return []


def main():
    kayitlar, basarisiz = topla()
    print(f"BaFin kaynaklari: {len(kayitlar)} benzersiz kayit; okunamayan: {basarisiz or 'yok'}")
    if not kayitlar:
        print("UYARI: hic kayit yok (fail-safe: yazma yapilmadi)")
        return 0
    con = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
    con.autocommit = False
    cur = con.cursor()
    cur.execute("select instrument_id, name from instruments where listed and instrument_type = 'CS'")
    hisseler = cur.fetchall()
    print(f"evren: {len(hisseler)} hisse")
    sayac = {}
    siniflandir_eslestir(kayitlar, hisseler)
    for k in sorted(kayitlar, key=lambda z: z["yayin"] or 0, reverse=True):
        siddet, firma, es = k["siddet"], k["firma"], k["esles"]
        sayac[siddet] = sayac.get(siddet, 0) + 1
        ad = {i: n for i, n in hisseler}
        eslestirilen = ", ".join(f"{i}:{ad[i]}" for i in es["idler"]) if es["idler"] else "-"
        print(f"[{siddet:5}] {str(k['yayin'] or '')[:10]} {k['kaynak'][6:]:10} firma={firma or '-':28.28} esles={es['durum']:8} {eslestirilen[:70]} | {k['baslik'][:90]}")
    print("\nsiddet sayilari:", sayac)
    print("eslesen (tek/coklu/belirsiz):", sum(1 for k in kayitlar if k["esles"]["durum"] in ("tek", "coklu", "belirsiz")))
    if os.environ.get("YAZ") == "1":
        tabloya_yaz(cur, kayitlar)
        con.commit()
        print(f"regulatory_alerts: {len(kayitlar)} satir yazildi/guncellendi (hicbir satir silinmedi)")
    else:
        con.rollback()
        print("YAZ=0: yalniz rapor, tabloya yazilmadi")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

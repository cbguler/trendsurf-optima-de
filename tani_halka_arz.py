"""GECICI tani (salt-okunur): Halka Arz sayfasi icin veri kaynaklarinin kullanilabilirligini olcer. Kalici degil; main'e alinmaz."""
import os
import re
import sys

import psycopg2
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}


def db_bak():
    print("== 1) Xetra evreninde ilk islem tarihi (instruments.first_trading_date), hisseler (CS), listed")
    con = psycopg2.connect(os.environ["NEON_DB_URL"])
    con.set_session(readonly=True)
    c = con.cursor()
    c.execute("select count(*), count(first_trading_date), min(first_trading_date), max(first_trading_date) from instruments where instrument_type='CS' and listed")
    print("  CS listed: toplam, tarihi dolu, en eski, en yeni:", c.fetchone())
    c.execute("select extract(year from first_trading_date)::int y, count(*) from instruments where instrument_type='CS' and listed and first_trading_date is not null group by 1 order by 1 desc limit 12")
    print("  yillara gore (en yeni 12 yil):", c.fetchall())
    c.execute("""select i.name, i.isin, i.first_trading_date, i.country, i.currency, i.product_group, s.first_d, s.n
                 from instruments i
                 left join (select instrument_id, min(d) first_d, count(*) n from prices group by 1) s using (instrument_id)
                 where i.instrument_type='CS' and i.listed and i.first_trading_date >= current_date - 730
                 order by i.first_trading_date desc limit 40""")
    for r in c.fetchall():
        print("   ", r)
    c.execute("select count(*) from instruments where instrument_type='CS' and listed and first_trading_date >= current_date - 730")
    print("  son 730 gunde ilk islem gormus hisse sayisi:", c.fetchone()[0])
    con.close()


def bafin_bak():
    print("== 2) BaFin MVP izahname veritabani erisimi")
    base = "https://portal.mvp.bafin.de/database/VPInfo/"
    for ad, url in [("ana", base), ("harf O", base + "suche.do?nameEmittent=O&bereich=0"), ("harf O (bereich=3)", base + "suche.do?nameEmittent=O&bereich=3")]:
        try:
            r = requests.get(url, headers=UA, timeout=45)
            print(f"  {ad}: HTTP {r.status_code}, {len(r.text)} karakter, tip={r.headers.get('content-type')}")
            m = re.search(r"Stand der Daten:\s*([0-9.]+)", r.text)
            print("    Stand der Daten:", m.group(1) if m else None)
            print("    ilk 600 karakter (etiketsiz):", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))[:600])
            lnk = re.findall(r'href="([^"]*(?:prospekt|emittent|export|csv|xml)[^"]*)"', r.text, flags=re.I)
            print("    ilgili baglantilar (ilk 15):", lnk[:15])
        except Exception as e:
            print(f"  {ad}: HATA {type(e).__name__}: {str(e)[:150]}")


def bafin_liste():
    print("== 3) BaFin emittentsuche (harf O, bereich=3 = Wertpapier-Prospekte) tablo yapisi")
    base = "https://portal.mvp.bafin.de"
    r = requests.get(base + "/database/VPInfo/emittentsuche.do?nameEmittent=O&bereich=3&emittentSuche=true", headers=UA, timeout=45)
    r.encoding = r.apparent_encoding or "utf-8"
    print("  HTTP", r.status_code, len(r.text))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
    i = t.find("Emittent")
    print("  metin (icerik bolumu):", t[t.find("Stand der Daten"):][:1500])
    satir = re.findall(r'<tr[^>]*>.*?</tr>', r.text, flags=re.S)
    print("  tr sayisi:", len(satir))
    for x in satir[:6]:
        print("   TR:", re.sub(r"\s+", " ", x)[:350])
    lnk = re.findall(r'href="([^"]+)"', r.text)
    ilg = [l for l in lnk if "prospekt" in l.lower() or "anbieter" in l.lower() or "sort" in l.lower() or "-p=" in l or "d-" in l]
    print("  ilgili baglantilar (ilk 20):", ilg[:20])
    print("  CSV/XML:", [l for l in lnk if "csv" in l.lower() or "xml" in l.lower() or "export" in l.lower()][:6])


if __name__ == "__main__":
    for f in (db_bak, bafin_liste):
        try:
            f()
        except Exception as e:
            print(f"{f.__name__} HATA: {type(e).__name__}: {str(e)[:200]}")

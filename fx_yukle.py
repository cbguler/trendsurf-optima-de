"""Faz 1 - ECB gunluk euro referans kurlari (fx_rates).

Kaynak: Avrupa Merkez Bankasi, eurofxref-hist.zip (1999'dan bugune, tum para birimleri, gunluk, ucretsiz).
  * Kur birimi: 1 EUR = `rate` birim yabanci para (ECB'nin yayimladigi sekilde). Yabanci para tutarini euroya cevirmek icin
    tutar / rate yapilir.
  * ECB kurlari her TARGET is gunu ~16:00 CET'te yayimlar (referans kur 14:15 CET). Hafta sonu ve TARGET tatillerinde kur yoktur;
    oran hesabinda ilgili tarihten onceki en son kur kullanilir (sonraki adim).
  * 'N/A' hucreleri (o gun yayimlanmayan para birimi) atlanir. Euro (EUR) kendi karsisinda sabit 1'dir, tabloya yazilmaz.
  * Idempotent: ilk calismada tum gecmis, sonrakilerde son kayitli tarihten 10 gun geriden itibaren yazilir (ECB gecmis kurlari
    nadiren duzeltir); ayni deger tekrar yazilmaz.
  * Hicbir kur uretilmez ya da tahmin edilmez; yalniz ECB dosyasindakiler yazilir.
Gereken ortam degiskeni: NEON_DB_URL.
"""
import csv
import datetime as dt
import io
import os
import sys
import time
import zipfile

from saklama import kesim_tarihi
import doviz_yukle

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
UA = {"User-Agent": "Mozilla/5.0 (trendsurf-optima-de; veri-yukleme)"}
GERI_GUN = 10      # artimli calismada kac gun geriden yeniden yazilir
EN_AZ_GUN = 5000   # indirilen dosyada beklenen en az gun sayisi (1999'dan beri ~7.000)

SEMA_SQL = """
create table if not exists fx_rates (
    d        date             not null,
    currency char(3)          not null,
    rate     double precision not null,
    primary key (d, currency)
);
alter table fx_rates enable row level security;
drop index if exists fx_rates_currency_d;
"""


def ayristir(metin):
    """ECB CSV metni -> [(tarih, para, kur)]; N/A, bos ve sayi olmayan hucreler atlanir. Basliklar bozuksa ValueError."""
    okuyucu = csv.reader(io.StringIO(metin))
    try:
        baslik = [h.strip() for h in next(okuyucu)]
    except StopIteration:
        raise ValueError("bos dosya")
    if not baslik or baslik[0] != "Date" or "USD" not in baslik:
        raise ValueError(f"beklenmeyen baslik: {baslik[:5]}")
    paralar = [(i, h) for i, h in enumerate(baslik) if i > 0 and len(h) == 3 and h.isalpha()]
    cikti, gunler = [], 0
    for satir in okuyucu:
        if not satir or not satir[0].strip():
            continue
        try:
            d = dt.date.fromisoformat(satir[0].strip())
        except ValueError:
            continue
        gunler += 1
        for i, p in paralar:
            if i >= len(satir):
                continue
            h = satir[i].strip()
            if not h or h.upper() == "N/A":
                continue
            try:
                v = float(h)
            except ValueError:
                continue
            if v > 0 and v == v and v != float("inf"):
                cikti.append((d, p, v))
    return cikti, gunler


def indir():
    import requests
    son = None
    for _ in range(4):
        try:
            r = requests.get(URL, headers=UA, timeout=60)
            if r.status_code == 200:
                z = zipfile.ZipFile(io.BytesIO(r.content))
                return z.read(z.namelist()[0]).decode("utf-8-sig")
            son = f"HTTP {r.status_code}"
        except Exception as e:
            son = f"{type(e).__name__}: {e}"
        time.sleep(3)
    raise RuntimeError(f"ECB dosyasi indirilemedi: {son}")


def calistir(url):
    import psycopg2
    from psycopg2.extras import execute_values
    metin = indir()
    satirlar, gun = ayristir(metin)
    if gun < EN_AZ_GUN:
        print(f"HATA: dosyada yalniz {gun} gun var (en az {EN_AZ_GUN} bekleniyor); hicbir sey yazilmadi.")
        return 1
    en_yeni = max(x[0] for x in satirlar)
    yas = (dt.datetime.now(dt.timezone.utc).date() - en_yeni).days
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    conn.commit()
    cur.execute("select max(d) from fx_rates")
    mevcut = cur.fetchone()[0]
    esik = (mevcut - dt.timedelta(days=GERI_GUN)) if mevcut else kesim_tarihi(dt.datetime.now(dt.timezone.utc).date())
    yazilacak = [x for x in satirlar if x[0] >= esik]
    t0 = time.time()
    try:
        for b in range(0, len(yazilacak), 10000):
            execute_values(cur, "insert into fx_rates (d, currency, rate) values %s on conflict (d, currency) do update "
                           "set rate = excluded.rate where fx_rates.rate is distinct from excluded.rate",
                           yazilacak[b:b + 10000], page_size=10000)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("HATA: yazma basarisiz (geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
        return 1
    try:
        n_enst, n_fiyat = doviz_yukle.yaz(cur)
        conn.commit()
        print(f"Doviz varligi: {n_enst} enstruman, {n_fiyat} fiyat satiri yazildi/guncellendi")
    except Exception as e:
        conn.rollback()
        print("HATA: doviz enstrumanlari yazilamadi (kurlar yazildi):", type(e).__name__, str(e).splitlines()[0][:200])
        return 1
    cur.execute("select count(*), count(distinct currency), min(d), max(d), pg_total_relation_size('fx_rates') from fx_rates")
    n, npara, ilk, son, boyut = cur.fetchone()
    cur.execute("select pg_database_size(current_database())")
    db = cur.fetchone()[0]
    print(f"TAMAM: dosyada {gun} gun, {len(satirlar)} kur; bu calismada islenen {len(yazilacak)}; tabloda {n} satir, {npara} para birimi, "
          f"{ilk} .. {son}; fx_rates {boyut/1048576:.1f} MB; veritabani {db/1048576:.1f} MB; sure {time.time()-t0:.0f} sn")
    cur.execute("select currency, count(*), min(d), max(d) from fx_rates where currency in "
                "('USD','CHF','GBP','SEK','DKK','CNY','CAD','MYR','AUD','RUB','JPY','NOK') group by 1 order by 1")
    for r in cur.fetchall():
        print("   PARA", r)
    cur.execute("select d, rate from fx_rates where currency='USD' order by d desc limit 3")
    print("   USD son:", cur.fetchall())
    if yas > 7:
        print(f"UYARI: ECB'deki en yeni kur {en_yeni} ({yas} gun once); yayin gecikmis olabilir.")
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## ECB kurlari\n\nSatir {n}; para birimi {npara}; en yeni kur {son}; fx_rates {boyut/1048576:.1f} MB\n")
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

"""Getiri kiyaslamasi icin referans oranlari arsivler: ECB EUR-STR (gecelik faiz; Turkiye'deki repo karsiligi), ECB/Bundesbank hanehalki vadeli mevduat faizi (Almanya, <=1 yil, yeni is),
Bundesbank 2 yillik Alman devlet tahvili getirisi ve HICP Almanya enflasyon endeksi -> Neon `bench_rates` tablosu. Hepsi ucretsiz resmi kaynak, anahtar gerekmez.

Calistirma: YAZ=1 ise tabloya yazar, aksi halde yalniz RAPOR (kaynak erisimi ve son degerler; DB'ye dokunmaz). Ortam: NEON_DB_URL. Istege bagli: BASLANGIC (varsayilan 2025-01-01).
Kural: veri yalniz kaynaktaki gercek gozlemlerdir; bos/eksik gunler uretilmez (sabitleme/varsayim uygulama katmaninda, notla gosterilir)."""
import csv
import datetime as dt
import io
import os
import sys
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE benchmark archive)"}
ECB = "https://data-api.ecb.europa.eu/service/data/"
BBK = "https://api.statistiken.bundesbank.de/rest/data/"
# seri adi -> (ad, url sablonu, ayristirici, periyot). {bas}: baslangic (gunluk YYYY-MM-DD, aylik YYYY-MM)
SERILER = {
    "ESTR": ("ECB EUR-STR gecelik faiz (% yillik)", ECB + "EST/B.EU000A2X2A25.WT?startPeriod={bas}&format=csvdata", "ecb", "gunluk"),
    "MEVDUAT_DE": ("Almanya hanehalki vadeli mevduat faizi, vade <=1 yil, yeni is (% yillik; ECB MFI)", ECB + "MIR/M.DE.B.L22.F.R.A.2250.EUR.N?startPeriod={bas}&format=csvdata", "ecb", "aylik"),
    "BUND2Y": ("2 yillik Alman devlet tahvili getirisi (% yillik; Bundesbank)", BBK + "BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A?startPeriod={bas}&format=csv", "bbk", "gunluk"),
    "HICP_DE": ("HICP Almanya tuketici fiyat endeksi (2015=100; ECB ICP)", ECB + "ICP/M.DE.N.000000.4.INX?startPeriod={bas}&format=csvdata", "ecb", "aylik"),
}

SEMA_SQL = """
create table if not exists bench_rates (
    series     text not null,
    d          date not null,
    value      numeric(18,6) not null,
    updated_at timestamptz not null default now(),
    primary key (series, d)
)"""


def tarih_oku(s):
    """'2026-12-16' -> date; '2026-10' -> 2026-10-01; baska bicim -> None."""
    s = (s or "").strip()
    try:
        if len(s) == 10:
            return dt.date.fromisoformat(s)
        if len(s) == 7:
            return dt.date.fromisoformat(s + "-01")
    except ValueError:
        return None
    return None


def ecb_ayristir(metin):
    """ECB SDMX csvdata -> [(date, float)] (tarihe gore sirali; bos/gecersiz gozlem atlanir)."""
    satirlar = [x for x in (metin or "").strip().splitlines() if x.strip()]
    if len(satirlar) < 2:
        return []
    kol = next(csv.reader([satirlar[0]]))
    if "TIME_PERIOD" not in kol or "OBS_VALUE" not in kol:
        return []
    ti, ov = kol.index("TIME_PERIOD"), kol.index("OBS_VALUE")
    cikti = {}
    for r in csv.reader(satirlar[1:]):
        if len(r) <= max(ti, ov):
            continue
        d = tarih_oku(r[ti])
        try:
            v = float(r[ov])
        except ValueError:
            continue
        if d is not None and v == v:
            cikti[d] = v
    return sorted(cikti.items())


def bbk_ayristir(metin):
    """Bundesbank csv ('YYYY-MM-DD;2,95;flag', ondalik virgul, ust bilgi satirlari) -> [(date, float)]; '.' ya da bos deger atlanir."""
    cikti = {}
    for satir in (metin or "").splitlines():
        parca = satir.replace("\ufeff", "").strip().strip('"').split(";")
        if len(parca) < 2:
            continue
        d = tarih_oku(parca[0].strip().strip('"'))
        if d is None:
            continue
        try:
            cikti[d] = float(parca[1].strip().strip('"').replace(",", "."))
        except ValueError:
            continue
    return sorted(cikti.items())


AYRISTIRICI = {"ecb": ecb_ayristir, "bbk": bbk_ayristir}


def makul_mu(seri, deger):
    """Bariz bozuk gozlemleri eler: faiz serileri -5..30 %, endeks 50..500."""
    if seri == "HICP_DE":
        return 50 <= deger <= 500
    return -5 <= deger <= 30


def getir(url, deneme=3, bekle=3):
    """HTTP GET; ECB bazen 25 sn'den yavas yanit verir -> 90 sn zaman asimi, 3 deneme."""
    son = None
    for i in range(deneme):
        try:
            r = requests.get(url, headers=UA, timeout=90)
            if r.status_code == 200:
                return r.text
            son = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            son = f"{type(e).__name__}: {str(e)[:100]}"
        if i < deneme - 1:
            time.sleep(bekle)
    raise RuntimeError(son)


def topla(baslangic):
    """Tum serileri ceker. Dondurur ({seri: [(date, float)]}, {seri: hata metni})."""
    veri, hata = {}, {}
    for seri, (ad, sablon, ayr, periyot) in SERILER.items():
        bas = baslangic.isoformat() if periyot == "gunluk" else baslangic.strftime("%Y-%m")
        try:
            gozlem = [(d, v) for d, v in AYRISTIRICI[ayr](getir(sablon.format(bas=bas))) if makul_mu(seri, v)]
        except Exception as e:
            hata[seri] = str(e)[:150]
            continue
        if not gozlem:
            hata[seri] = "bos ya da ayristirilamayan yanit"
            continue
        veri[seri] = gozlem
    return veri, hata


def yaz(conn, veri):
    """Upsert; dondurur {seri: yazilan satir sayisi}."""
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    sonuc = {}
    for seri, gozlem in veri.items():
        for d, v in gozlem:
            cur.execute("insert into bench_rates (series, d, value) values (%s,%s,%s) on conflict (series, d) do update set value = excluded.value, updated_at = now()", (seri, d, v))
        sonuc[seri] = len(gozlem)
    conn.commit()
    return sonuc


def main():
    yaz_modu = os.environ.get("YAZ", "0") == "1"
    bas = tarih_oku(os.environ.get("BASLANGIC", "2025-01-01")) or dt.date(2025, 1, 1)
    print(f"Mod: {'YAZ' if yaz_modu else 'YALNIZ RAPOR'}; baslangic {bas}")
    veri, hata = topla(bas)
    for seri, (ad, *_r) in SERILER.items():
        if seri in veri:
            g = veri[seri]
            print(f"[TAMAM] {seri}: {len(g)} gozlem, {g[0][0]} .. {g[-1][0]}, son deger {g[-1][1]}  ({ad})")
        else:
            print(f"[HATA ] {seri}: {hata.get(seri)}  ({ad})")
    if not veri:
        print("Hicbir seri alinamadi."); return 1
    if yaz_modu:
        import psycopg2
        conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
        try:
            print("Yazildi:", yaz(conn, veri))
        finally:
            conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

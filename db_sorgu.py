"""Salt okunur teshis sorgulari (GitHub Actions icin). `sorgu/*.sql` dosyalarini sirayla calistirir, sonucu metin tablosu olarak yazar.
Guvenlik: oturum salt okunur; yalniz select/with/explain/show; kullanici/oturum tablolari ve sir iceren sutunlar yasak; baglanti dizesi asla yazdirilmaz
(hata metninden de ayiklanir). Sonuc satir sayisi sinirlidir."""
import glob
import os
import re
import sys

MAKS_SATIR = 200
ZAMAN_ASIMI_MS = 60000
IZINLI_BASLANGIC = ("select", "with", "explain", "show")
YASAK = re.compile(r"\b(app_users|app_sessions|pw_hash|token_hash|password|passwd|secret|api_key|apikey|connection_string)\b", re.I)


def parcala(metin):
    """SQL dosyasi -> deyimler. Satir yorumlari (--) atilir; ';' ile ayrilir (dize icindeki ';' desteklenmez: teshis sorgulari icin yeterli)."""
    sade = "\n".join(s.split("--", 1)[0] for s in metin.splitlines())
    return [d.strip() for d in sade.split(";") if d.strip()]


def denetle(deyim):
    """None: izinli; aksi halde ret nedeni (metin)."""
    ilk = deyim.lstrip("( \n\t").split(None, 1)[0].lower() if deyim.strip() else ""
    if ilk not in IZINLI_BASLANGIC:
        return f"yalniz {'/'.join(IZINLI_BASLANGIC)} deyimlerine izin var"
    if YASAK.search(deyim):
        return "kullanici/oturum tablolari ve sir iceren sutunlar sorgulanamaz"
    return None


def temizle(metin, url):
    """Hata/cikti metninden baglanti dizesi parcalarini ayiklar."""
    if not url:
        return metin
    parcalar = {url}
    m = re.match(r"^[a-z+]+://([^:/@]+)(?::([^@]*))?@([^/:?]+)", url)
    if m:
        parcalar.update(x for x in m.groups() if x and len(x) >= 3)
    for p in sorted(parcalar, key=len, reverse=True):
        metin = metin.replace(p, "***")
    return metin


def tablo_yaz(kolonlar, satirlar):
    govde = [[("" if v is None else str(v))[:120] for v in s] for s in satirlar]
    gen = [max([len(k)] + [len(s[i]) for s in govde]) for i, k in enumerate(kolonlar)]
    cizgi = " | ".join(k.ljust(gen[i]) for i, k in enumerate(kolonlar))
    return "\n".join([cizgi, "-+-".join("-" * g for g in gen)] + [" | ".join(s[i].ljust(gen[i]) for i in range(len(kolonlar))) for s in govde])


def calistir(url, dosyalar, cikti=print):
    import psycopg2
    sorun = 0
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute(f"set statement_timeout = {ZAMAN_ASIMI_MS}")
        for dosya in dosyalar:
            cikti(f"##### {dosya}")
            for k, deyim in enumerate(parcala(open(dosya, encoding="utf-8").read()), 1):
                cikti(f"--- deyim {k}: {' '.join(deyim.split())[:160]}")
                ret = denetle(deyim)
                if ret:
                    cikti(f"REDDEDILDI: {ret}"); sorun += 1; continue
                try:
                    cur.execute(deyim)
                    kolonlar = [c[0] for c in cur.description]
                    satirlar = cur.fetchmany(MAKS_SATIR + 1)
                    cikti(tablo_yaz(kolonlar, satirlar[:MAKS_SATIR]))
                    cikti(f"({min(len(satirlar), MAKS_SATIR)} satir" + (", sinira takildi" if len(satirlar) > MAKS_SATIR else "") + ")")
                except Exception as e:
                    cikti("HATA: " + temizle(str(e).splitlines()[0] if str(e) else type(e).__name__, url)); sorun += 1
    finally:
        conn.close()
    return sorun


if __name__ == "__main__":
    URL = os.environ.get("NEON_DB_URL", "")
    if not URL:
        print("NEON_DB_URL yok"); sys.exit(1)
    dosyalar = sorted(glob.glob("sorgu/*.sql"))
    if not dosyalar:
        print("sorgu/*.sql yok"); sys.exit(1)
    try:
        sys.exit(1 if calistir(URL, dosyalar, lambda m: print(temizle(m, URL))) else 0)
    except Exception as e:
        print("BAGLANTI/CALISMA HATASI: " + temizle(type(e).__name__ + ": " + (str(e).splitlines()[0] if str(e) else ""), URL)); sys.exit(1)

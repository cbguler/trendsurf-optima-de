"""Faz 1 - tso_de rolunun baglanti ve yalitim testi.

Beklenen: baglanti kurulur, rol tso_de, search_path de; de semasinda tablo
olusturup silebilir; public semasindaki (Turkiye) tablolari OKUYAMAZ.
Sifre yalnizca SUPABASE_DB_URL gizli degiskeninden okunur, ekrana yazilmaz.
"""
import os
import sys

import psycopg2

url = os.environ.get("SUPABASE_DB_URL", "").strip()
if not url:
    print("HATA: SUPABASE_DB_URL tanimli degil.")
    sys.exit(1)

sonuc = []


def kayit(ad, durum, ayrinti=""):
    sonuc.append((ad, durum, ayrinti))
    print(f"{'TAMAM' if durum else 'SORUN'} | {ad} | {ayrinti}")


try:
    conn = psycopg2.connect(url, connect_timeout=20)
except Exception as e:
    # mesajda sifre bulunmaz; yine de URL'yi yazdirmiyoruz
    print(f"HATA: baglanti kurulamadi: {type(e).__name__}: {str(e).splitlines()[0][:200]}")
    sys.exit(1)
conn.autocommit = True
c = conn.cursor()

c.execute("select current_user, current_setting('search_path'), version()")
kullanici, yol, surum = c.fetchone()
kayit("baglanti", True, surum.split(",")[0])
kayit("rol tso_de", kullanici == "tso_de", f"current_user={kullanici}")
kayit("search_path de", yol.strip().strip('"') == "de", f"search_path={yol}")

try:
    c.execute("create table de._baglanti_testi (id int primary key, not_ text)")
    c.execute("insert into de._baglanti_testi values (1, 'faz1')")
    c.execute("select not_ from de._baglanti_testi where id = 1")
    ok = c.fetchone()[0] == "faz1"
    c.execute("drop table de._baglanti_testi")
    kayit("de semasinda tablo olustur/yaz/oku/sil", ok)
except Exception as e:
    kayit("de semasinda tablo olustur/yaz/oku/sil", False, f"{type(e).__name__}: {str(e).splitlines()[0][:160]}")

# Yalitim: public semasindaki hicbir tablo okunamamali
c.execute("""select table_name from information_schema.tables
             where table_schema = 'public' and table_type = 'BASE TABLE' order by table_name""")
gorunen = [r[0] for r in c.fetchall()]
okunabilen = []
for t in gorunen:
    try:
        c.execute(f'select 1 from public."{t}" limit 1')
        c.fetchall()
        okunabilen.append(t)
    except Exception:
        pass
kayit("public tablolari okunamiyor", not okunabilen,
      f"{len(gorunen)} tablo adi gorunuyor; okunabilen: {okunabilen[:10]}")
try:
    c.execute("create table public._tso_de_yazma_denemesi (id int)")
    c.execute("drop table public._tso_de_yazma_denemesi")
    kayit("public semasina tablo olusturamiyor", False, "OLUSTURABILDI")
except Exception:
    kayit("public semasina tablo olusturamiyor", True)

c.execute("select pg_size_pretty(pg_database_size(current_database()))")
kayit("veritabani boyutu", True, c.fetchone()[0])
conn.close()

basarisiz = [s for s in sonuc if not s[1]]
p = os.environ.get("GITHUB_STEP_SUMMARY")
if p:
    with open(p, "a", encoding="utf-8") as f:
        f.write("## tso_de baglanti ve yalitim testi\n\n| Kontrol | Sonuc | Ayrinti |\n|---|---|---|\n")
        for ad, d, a in sonuc:
            f.write(f"| {ad} | {'TAMAM' if d else 'SORUN'} | {a} |\n")
sys.exit(1 if basarisiz else 0)

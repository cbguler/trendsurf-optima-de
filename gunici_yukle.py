# -*- coding: utf-8 -*-
"""Gun ici (acilis / en yuksek / en dusuk) fiyat GERI DOLDURMA (bir kez; sonra gunluk yukleyiciler kendiliginden yazar).
YALNIZ `prices_intraday` (ve kucuk `prices_intraday_durum`) tablosuna yazar; `prices` ve diger tablolara DOKUNMAZ.
  * Xetra evreni (CS/ETF/ETC/ETN): Yahoo chart ucu, saklama penceresinin basindan (saklama.kesim_tarihi) bugune; fiyat_yukle'deki indir/yahoo_ayristir yeniden kullanilir.
  * Kripto: Bitvavo gunluk mumlari (kripto_yukle.mumlari_cek, en fazla 1100 gun).
  * Doviz: gun ici veri YOK (ECB gunde bir referans kuru yayimlar); atlanir.
  * Devam edilebilir: `prices_intraday_durum`da kaydi olan enstruman atlanir (GUNICI_ZORLA=1 ile yeniden). Veritabani DB_ESIK_MB'ye ulasirsa durur.
Ortam: NEON_DB_URL (zorunlu), GUNICI_KAYNAK = yahoo | bitvavo | hepsi (varsayilan hepsi), GUNICI_LIMIT = en fazla N enstruman (0 = hepsi), GUNICI_YIL = kac yil geriye (varsayilan 10)."""
import datetime as dt
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import de_gunici as GI
import fiyat_yukle as F
import kripto_yukle as KR
from saklama import kesim_tarihi

DB_ESIK_MB = float(os.environ.get("DB_ESIK_MB", "900"))
PARCA = 60
YIL = int(os.environ.get("GUNICI_YIL", "10") or 10)       # kac yil geriye (en fazla saklama penceresi); yer kisitliysa kucultun

DURUM_SQL = """
create table if not exists prices_intraday_durum (
    instrument_id integer primary key,
    durum         text not null,
    ilk           date,
    son           date,
    adet          integer,
    kontrol       date not null
);
alter table prices_intraday_durum enable row level security;
"""


def _mb(cur):
    cur.execute("select pg_database_size(current_database())/1048576.0")
    return cur.fetchone()[0]


def yahoo(conn, cur, limit, zorla):
    import psycopg2  # noqa: F401
    simdi = dt.datetime.now(F.BERLIN)
    bugun = simdi.date()
    kapanis_sonrasi = simdi.time() >= dt.time(17, 45)
    cur.execute("select i.instrument_id, i.mnemonic, i.currency from instruments i join price_status ps using (instrument_id) "
                "where i.listed and i.mnemonic is not null and i.instrument_type not in ('CRYPTO','FX') and ps.status = 'ok' order by i.instrument_id")
    liste = cur.fetchall()
    cur.execute("select instrument_id from prices_intraday_durum")
    yapildi = {r[0] for r in cur.fetchall()}
    hedef = [r for r in liste if zorla or r[0] not in yapildi]
    if limit:
        hedef = hedef[:limit]
    bas = max(kesim_tarihi(bugun), dt.date(bugun.year - YIL, bugun.month, 1))
    p1 = int(dt.datetime.combine(bas, dt.time(0), dt.timezone.utc).timestamp())
    print(f"[yahoo] evren {len(liste)}, daha once yapilmis {len(yapildi)}, bu calismada {len(hedef)}; baslangic {bas}")
    t0, sayim, ardisik_429, islenen, gun_say = time.time(), {}, 0, 0, 0
    with ThreadPoolExecutor(max_workers=F.ESZAMANLI) as ex:
        for b in range(0, len(hedef), PARCA):
            parca = hedef[b:b + PARCA]
            sonuc = list(ex.map(F._getir, [(mn + ".DE", p1) for _iid, mn, _para in parca]))
            kayit, durum_satirlari = {}, []
            for (iid, mn, para), (kod, j) in zip(parca, sonuc):
                if kod == 200:
                    s = F.yahoo_ayristir(j, para, bugun, kapanis_sonrasi)
                elif kod == 429:
                    s = dict(durum="rate_limited", gunici=[])
                else:
                    s = dict(durum="no_data" if kod == 404 else "error", gunici=[])
                ardisik_429 = ardisik_429 + 1 if s["durum"] == "rate_limited" else 0
                sayim[s["durum"]] = sayim.get(s["durum"], 0) + 1
                islenen += 1
                if s["durum"] == "ok":
                    gi = s["gunici"]
                    kayit[iid] = gi
                    gun_say += len(gi)
                    durum_satirlari.append((iid, "ok" if gi else "bos", gi[0][0] if gi else None, gi[-1][0] if gi else None, len(gi), bugun))
                elif s["durum"] in ("no_data", "mismatch"):
                    durum_satirlari.append((iid, s["durum"], None, None, 0, bugun))     # kalici sonuc: tekrar denenmez (ZORLA ile denenir)
            if ardisik_429 >= 3:
                print("UYARI: art arda 3 enstrumanda HTTP 429; durduruldu (kayitlar korunur, tekrar calistirinca devam eder).")
                _yaz(conn, cur, kayit, durum_satirlari)
                return 2
            _yaz(conn, cur, kayit, durum_satirlari)
            if (b // PARCA) % 5 == 4 or b + PARCA >= len(hedef):
                mb = _mb(cur)
                print(f"  {islenen}/{len(hedef)}  {time.time() - t0:.0f} sn  gun {gun_say}  veritabani {mb:.0f} MB  {sayim}")
                if mb >= DB_ESIK_MB:
                    print(f"UYARI: veritabani {mb:.0f} MB >= esik {DB_ESIK_MB:.0f} MB; durduruldu.")
                    return 3
    return 0


def _yaz(conn, cur, kayit, durum_satirlari):
    from psycopg2.extras import execute_values
    try:
        GI.toplu_yaz(cur, kayit)
        if durum_satirlari:
            execute_values(cur, "insert into prices_intraday_durum (instrument_id, durum, ilk, son, adet, kontrol) values %s "
                                "on conflict (instrument_id) do update set durum=excluded.durum, ilk=excluded.ilk, son=excluded.son, adet=excluded.adet, kontrol=excluded.kontrol",
                           durum_satirlari)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("HATA: yazma basarisiz (bu parca geri alindi):", type(e).__name__, str(e).splitlines()[0][:200])
        raise


def bitvavo(conn, cur, limit, zorla):
    bugun_utc = dt.datetime.now(dt.timezone.utc).date()
    cur.execute("select instrument_id, isin from instruments where instrument_type = 'CRYPTO' and listed order by instrument_id")
    liste = [(iid, isin[len(KR.ISIN_ON_EK):]) for iid, isin in cur.fetchall() if isin and isin.startswith(KR.ISIN_ON_EK)]
    cur.execute("select instrument_id from prices_intraday_durum")
    yapildi = {r[0] for r in cur.fetchall()}
    hedef = [r for r in liste if zorla or r[0] not in yapildi]
    if limit:
        hedef = hedef[:limit]
    print(f"[bitvavo] evren {len(liste)}, daha once yapilmis {len(yapildi & {r[0] for r in liste})}, bu calismada {len(hedef)}")
    t0, kayit, durum_satirlari, gun_say = time.time(), {}, [], 0
    for k, (iid, market) in enumerate(hedef):
        mumlar = KR.mumlari_cek(market, None, bugun_utc)
        gi = KR.gunici_gunler(mumlar, bugun_utc)
        kayit[iid] = gi
        gun_say += len(gi)
        durum_satirlari.append((iid, "ok" if gi else "bos", gi[0][0] if gi else None, gi[-1][0] if gi else None, len(gi), bugun_utc))
        if len(kayit) >= 25 or k == len(hedef) - 1:
            _yaz(conn, cur, kayit, durum_satirlari)
            kayit, durum_satirlari = {}, []
            mb = _mb(cur)
            print(f"  {k + 1}/{len(hedef)}  {time.time() - t0:.0f} sn  gun {gun_say}  veritabani {mb:.0f} MB")
            if mb >= DB_ESIK_MB:
                print(f"UYARI: veritabani {mb:.0f} MB >= esik; durduruldu.")
                return 3
    return 0


def main():
    import psycopg2
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    kaynak = os.environ.get("GUNICI_KAYNAK", "hepsi").strip().lower()
    limit = int(os.environ.get("GUNICI_LIMIT", "0") or 0)
    zorla = os.environ.get("GUNICI_ZORLA", "") == "1"
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute(GI.SEMA_SQL)
    cur.execute(DURUM_SQL)
    conn.commit()
    print(f"Veritabani baslangicta {_mb(cur):.0f} MB (1024 MB sinirinda; durma esigi {DB_ESIK_MB:.0f})")
    kod = 0
    if kaynak in ("yahoo", "hepsi"):
        kod = yahoo(conn, cur, limit, zorla)
    if kod == 0 and kaynak in ("bitvavo", "hepsi"):
        kod = bitvavo(conn, cur, limit, zorla)
    k = GI.kapsam(cur)
    if k:
        print(f"KAPSAM: satir {k[0]}, enstruman {k[1]}, yil {k[2]}-{k[3]}, toplam gun {k[4]}, prices_intraday {k[5]:.1f} MB "
              f"({(k[5] * 1048576 / k[4]) if k[4] else 0:.1f} bayt/gun); veritabani {_mb(cur):.0f} MB")
    cur.execute("select durum, count(*) from prices_intraday_durum group by 1 order by 1")
    print("DURUM:", cur.fetchall())
    conn.close()
    return kod


if __name__ == "__main__":
    sys.exit(main())

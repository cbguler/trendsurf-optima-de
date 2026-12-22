"""Faz 1 - aylik temizlik: saklama.kesim_tarihi'nden eski satirlari siler (5 yillik pencere, her ayin 1'inde bir ay).
Varsayilan RAPOR modudur (hicbir sey silmez, tablo basina silinecek satir sayisini yazdirir). Silmek icin ortam degiskeni UYGULA=1.
Guvenlik: tek calismada toplam fiyat satirinin %40'indan fazlasi silinecekse durur (hata korumasi); bilincli ilk temizlik icin ZORLA=1.
DELETE dosya boyutunu kuculmez; bos sayfalar sonraki eklemelerde yeniden kullanilir (VACUUM ile isaretlenir).
Gereken ortam degiskeni: NEON_DB_URL."""
import datetime as dt
import os
import sys

from saklama import SILINEN_SQL, kesim_tarihi

# (tablo, tarih sutunu): bir enstruman/sirket bazli zaman serisi tablolari
TABLOLAR = [
    ("prices", "d"),
    ("corporate_actions", "d"),
    ("fx_rates", "d"),
    ("fundamentals", "as_of"),
    ("edgar_facts", "as_of"),
    ("edgar_eq_hist", "as_of"),
    ("edgar_ttm_hist", "as_of"),
]
GUVENLI_ORAN = 0.40


def guvenli_mi(silinecek, toplam, oran=GUVENLI_ORAN):
    """Toplam satirin `oran`indan fazlasini silmek bir hata belirtisidir."""
    return toplam == 0 or silinecek <= oran * toplam


def yil_araliklari(en_eski, kesim):
    """[en_eski, kesim) araligini yil yil boler: [(baslangic, bitis_haric)]. Buyuk silmeyi parcalara boler; kesim ayni yil icindeyse tek aralik."""
    cikti = []
    for y in range(en_eski.year, kesim.year + 1):
        b = max(dt.date(y, 1, 1), en_eski)
        e = min(dt.date(y + 1, 1, 1), kesim)
        if b < e:
            cikti.append((b, e))
    return cikti


def calistir(url, uygula, zorla, bugun=None):
    import psycopg2
    bugun = bugun or dt.datetime.now(dt.timezone.utc).date()
    kesim = kesim_tarihi(bugun)
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    print(f"KESIM TARIHI: {kesim} (bugun {bugun}); mod: {'UYGULA' if uygula else 'RAPOR (silmez)'}")
    plan = []
    for tab, kol in TABLOLAR:
        cur.execute(f"select count(*), count(*) filter (where {kol} < %s), min({kol}) from {tab}", (kesim,))
        toplam, silinecek, en_eski = cur.fetchone()
        plan.append((tab, kol, toplam, silinecek, en_eski))
        oran = silinecek / toplam * 100 if toplam else 0
        print(f"   {tab}: toplam {toplam}, silinecek {silinecek} (%{oran:.1f}), en eski {en_eski}")
    p_toplam, p_sil = plan[0][2], plan[0][3]
    if not guvenli_mi(p_sil, p_toplam) and not zorla:
        print(f"DURDU: fiyat satirlarinin %{p_sil / p_toplam * 100:.0f}'i silinecek (> %{GUVENLI_ORAN * 100:.0f}); bilincliyse ZORLA=1")
        conn.close()
        return 1
    if not uygula:
        conn.close()
        return 0
    cur.execute(SILINEN_SQL)
    conn.commit()
    for tab, kol, toplam, silinecek, en_eski in plan:
        if not silinecek:
            continue
        silinen = 0
        for b, e in yil_araliklari(en_eski, kesim):
            if tab == "prices":        # silme ve sayim ayni islemde: yarida kesilirse ikisi de geri alinir
                cur.execute("with s as (delete from prices where d >= %s and d < %s returning instrument_id, d), "
                            "y as (insert into prices_silinen select instrument_id, count(*), min(d) from s group by 1 on conflict (instrument_id) do update "
                            "set adet = prices_silinen.adet + excluded.adet, ilk = least(prices_silinen.ilk, excluded.ilk)) select count(*) from s", (b, min(e, kesim)))
                silinen += cur.fetchone()[0]
            else:
                cur.execute(f"delete from {tab} where {kol} >= %s and {kol} < %s", (b, min(e, kesim)))
                silinen += cur.rowcount
            conn.commit()
        print(f"SILINDI {tab}: {silinen} satir")
    cur.execute("select to_regclass('prices_intraday') is not null")
    if cur.fetchone()[0]:      # gun ici fiyat deposu yil bazlidir: kesim yilindan onceki yillar silinir (kesim yilinin kendisi kismen kalabilir, kucuk)
        cur.execute("delete from prices_intraday where yil < %s", (kesim.year,))
        print(f"SILINDI prices_intraday: {cur.rowcount} enstruman-yil")
        conn.commit()
    cur.execute("update price_status s set first_date = x.m, updated_at = now() from "
                "(select instrument_id, min(d) m from prices group by 1) x where x.instrument_id = s.instrument_id and s.first_date < %s", (kesim,))
    print(f"price_status.first_date guncellendi: {cur.rowcount} enstruman")
    conn.commit()
    conn.autocommit = True
    for tab, kol, toplam, silinecek, en_eski in plan:
        if silinecek:
            cur.execute(f"vacuum (analyze) {tab}")
    cur.execute("select pg_database_size(current_database())/1048576.0, pg_total_relation_size('prices')/1048576.0")
    db, pb = cur.fetchone()
    print(f"VERITABANI MB: {db:.1f} (fiyat tablosu dosyasi {pb:.1f}); DELETE sonrasi dosya kuculmez, bos alan yeniden kullanilir")
    conn.close()
    return 0


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    return calistir(url, os.environ.get("UYGULA") == "1", os.environ.get("ZORLA") == "1")


if __name__ == "__main__":
    sys.exit(main())

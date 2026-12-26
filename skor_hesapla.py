"""Faz 1 - gunluk Optima Skor hesabi: her enstruman icin skor_motoru.hesapla() calistirir, `scores` tablosuna yazar, dogrulama raporu basar.

Girdi: prices (son 300 kapanis + toplam kapanis sayisi), valuation_current (yalniz `reliable` satirlarda F/K ve PD/DD), corporate_actions
(temettu verimi = son 365 gundeki temettu toplami / son kapanis; para birimi KONTROL EDILMEDI, rapordaki dagilima bakilir).
Ortam: NEON_DB_URL (zorunlu); YAZ=1 ise tabloyu yazar (varsayilan: yalniz rapor); ADET_SINIR=N yalniz gelistirme icin ilk N enstruman.
"""
import datetime as dt
import os
import sys
import time

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

import saklama
import skor_motoru as S

PENCERE = 300
TURLER = {}   # instrument_id -> CS/ETF/ETC/ETN (volatilite grubu; veri_oku doldurur)
BAYAT_GUN = 7

SEMA_SQL = """
create table if not exists scores (
    instrument_id integer primary key,
    hesaplandi    timestamptz not null default now(),
    fiyat_gunu    date not null,
    bayat         boolean not null,
    durum         text not null,
    gecmis_gun    integer,
    close         real, rsi real, ret1m real, ret3m real, vol real, trend text,
    ma20 real, ma20_oran real, sma60_alti boolean, ma50 real, macd real, macd_sig real, h52 real, l52 real, pos52 real, max_dd real,
    hacim_trendi text, hacim_orani real, skor_duz smallint, dd_duz smallint,
    temel_var boolean, pe real, pb real, dy real,
    rsi_s smallint, mom_s smallint, vol_s smallint, fk_s smallint, pdd_s smallint, tem_s smallint,
    taban_skor real, yas_kademe smallint, yas_carpan real, veri_sinirli boolean, skor real, sinyal text
);
alter table scores add column if not exists ma20_oran real;
alter table scores add column if not exists sma60_alti boolean;
create index if not exists scores_skor_idx on scores (skor desc);
alter table scores enable row level security;
"""

SUTUNLAR = ["close", "rsi", "ret1m", "ret3m", "vol", "trend", "ma20", "ma20_oran", "sma60_alti", "ma50", "macd", "macd_sig", "h52", "l52", "pos52", "max_dd",
            "hacim_trendi", "hacim_orani", "skor_duz", "dd_duz", "temel_var", "pe", "pb", "dy", "rsi_s", "mom_s", "vol_s", "fk_s",
            "pdd_s", "tem_s", "taban_skor", "yas_kademe", "yas_carpan", "veri_sinirli", "skor", "sinyal"]


def _f(x):
    """numpy/NaN degerlerini psycopg2'nin kabul ettigi Python degerlerine cevirir."""
    if x is None:
        return None
    if hasattr(x, "item"):
        x = x.item()
    if isinstance(x, float) and x != x:
        return None
    return x


def veri_oku(cur, sinir=None):
    cur.execute("select instrument_id, instrument_type from instruments where listed order by instrument_id" + (f" limit {int(sinir)}" if sinir else ""))
    satir = cur.fetchall()
    idler = [r[0] for r in satir]
    global TURLER
    TURLER = {r[0]: r[1] for r in satir}
    cur.execute("select instrument_id, count(*) from prices group by 1")
    toplam = dict(cur.fetchall())
    silinen = saklama.silinen_adet(cur)                    # 5 yil kuraliyla silinenler de enstrumanin yasina sayilir
    toplam = {i: n + silinen.get(i, 0) for i, n in toplam.items()}
    cur.execute("select instrument_id, pe, pb from valuation_current where reliable")
    oran = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    cur.execute("""
        select a.instrument_id, sum(a.amount)::float8 from corporate_actions a
        join (select instrument_id, max(d) md from prices group by 1) m on m.instrument_id = a.instrument_id
        where a.kind = 'dividend' and a.d > m.md - 365 and a.d <= m.md group by 1""")
    temettu = dict(cur.fetchall())
    return idler, toplam, oran, temettu


def seriler(cur, idler):
    """Her enstruman icin son PENCERE kapanis (tarihe gore artan). Sunucu tarafli imlec: bellek tasmasin.
    Neon kotasi DISARI cikan bayti sayar: satir satir okumak her satirda enstruman no, tam tarih ve protokol basligi tasiyordu (~49 bayt/satir).
    Enstruman basina TEK satirda dizi olarak okunur, tarih yerine onceki gune fark gonderilir; degerler ayni (test_skor_oku.py)."""
    cur2 = cur.connection.cursor(name="skor_imleci")
    cur2.itersize = 500
    cur2.execute("""select instrument_id, min(d), array_agg(fark order by d), array_agg(close order by d), array_agg(volume order by d) from (
                      select instrument_id, d, close, volume, coalesce(d - lag(d) over (partition by instrument_id order by d), 0) as fark from (
                        select p.*, row_number() over (partition by instrument_id order by d desc) rn from prices p
                        where instrument_id = any(%s)) z where rn <= %s) y
                    group by instrument_id order by instrument_id""", (idler, PENCERE))
    for iid, ilk, fark, kapanis, hacim in cur2:
        gun, d = ilk, []
        for f in fark:
            gun += dt.timedelta(days=f)
            d.append(gun)
        yield iid, d, kapanis, hacim
    cur2.close()


def hesapla_hepsi(cur, sinir=None):
    """Iki gecis (Turkiye v2.0.7.441): (1) her enstrumanin yillik volatilitesi, enstruman turu (grup) basina ceyrek esikleri; (2) puanlama.
    Seriler bellekte tutulur (~5.000 x 300 deger)."""
    idler, toplam, oran, temettu = veri_oku(cur, sinir)
    veri = []
    for iid, d, c, v in seriler(cur, idler):
        veri.append((iid, d, c, v))
    ogeler = []
    for iid, d, c, v in veri:
        seri = pd.Series(c, dtype="float64").dropna()
        if S.donuk_mu(seri, pd.Series([None if x is None else float(x) for x in v], dtype="float64")):
            continue                                          # donmus seri (volatilite 0) esikleri asagi cekmesin
        vg = S.vol_gercek(pd.Series(c, dtype="float64"))      # yetersiz veride None: varsayilan/tahmin esik hesabina girmez
        if vg is not None:
            ogeler.append((TURLER.get(iid, "?"), vg))
    esikler = S.vol_esiklerini_hesapla(ogeler)
    print("volatilite esikleri (grup: q1, medyan, q3; uye):", {g: tuple(round(x, 1) for x in e) + (sum(1 for o in ogeler if o[0] == g),) for g, e in esikler.items()})
    sonuc, hata = [], 0
    for iid, d, c, v in veri:
        try:
            idx = pd.Index(d)
            close = pd.Series(c, index=idx, dtype="float64")
            vol = pd.Series([None if x is None else float(x) for x in v], index=idx, dtype="float64")
            pe, pb = oran.get(iid, (None, None))
            pe, pb = _f(pe), _f(pb)
            temel_var = (pe is not None) or (pb is not None)
            son = float(close.dropna().iloc[-1]) if close.notna().any() else None
            dy = (temettu.get(iid, 0.0) / son) if son else None
            r = S.hesapla(close, vol, pe=pe, pb=pb, dy=dy, has_fundamental=temel_var, gecmis_gun=toplam.get(iid), vol_esik=esikler.get(TURLER.get(iid)))
            r["instrument_id"], r["fiyat_gunu"] = iid, d[-1]
            if r["durum"] == "ok":
                r["dy"] = dy if temel_var else None
            sonuc.append(r)
        except Exception as e:
            hata += 1
            print(f"HATA enstruman {iid}: {type(e).__name__}: {e}")
    return sonuc, hata


def yaz(cur, sonuc, bugun):
    cur.execute(SEMA_SQL)
    satirlar = []
    for r in sonuc:
        bayat = (bugun - r["fiyat_gunu"]).days > BAYAT_GUN
        satirlar.append((r["instrument_id"], r["fiyat_gunu"], bayat, r["durum"], _f(r.get("gecmis_gun")), *[_f(r.get(k)) for k in SUTUNLAR]))
    cur.execute("delete from scores")
    execute_values(cur, "insert into scores (instrument_id, fiyat_gunu, bayat, durum, gecmis_gun, " + ", ".join(SUTUNLAR) + ") values %s", satirlar, page_size=1000)


def rapor(sonuc, hata, bugun):
    df = pd.DataFrame(sonuc)
    ok = df[df["durum"] == "ok"].copy()
    print(f"\nRAPOR ({bugun}): enstruman {len(df)}; hesaplanan {len(ok)}; yetersiz veri (22 gunden az) {int((df['durum'] == 'yetersiz_veri').sum())}; "
          f"donmus seri (20 gun ayni fiyat, hacim 0) {int((df['durum'] == 'donuk').sum())} {df.loc[df['durum'] == 'donuk', 'instrument_id'].tolist()[:20]}; hata {hata}")
    ok["bayat"] = ok["fiyat_gunu"].map(lambda x: (bugun - x).days > BAYAT_GUN)
    print(f"bayat fiyat (> {BAYAT_GUN} gun): {int(ok['bayat'].sum())}")
    print("skor dagilimi:", ok["skor"].describe(percentiles=[.1, .25, .5, .75, .9]).round(1).to_dict())
    print("sinyal sayilari:", ok["sinyal"].value_counts().to_dict())
    print("yas kademesi sayilari (0=<1y, 1=1-2y, 2=2-3y, 3=3y+):", ok["yas_kademe"].value_counts().sort_index().to_dict())
    print(f"temel veri olan: {int(ok['temel_var'].sum())}; F/K puani alan: {int((ok['fk_s'] > 0).sum())}; PD/DD puani alan: {int((ok['pdd_s'] > 0).sum())}; "
          f"temettu puani alan: {int((ok['tem_s'] > 0).sum())}")
    dy = ok["dy"].dropna()
    print(f"temettu verimi (temel verisi olanlar, n={len(dy)}): medyan {dy.median():.4f}; p90 {dy.quantile(.9):.4f}; p99 {dy.quantile(.99):.4f}; "
          f"> 0,08: {int((dy > .08).sum())}; > 0,30 (supheli): {int((dy > .30).sum())}; > 1,00: {int((dy > 1).sum())}")
    print("RSI/ret1m/vol medyan:", ok["rsi"].median(), round(ok["ret1m"].median(), 2), ok["vol"].median(), "; vol=30 varsayilani:", int((ok["vol"] == 30.0).sum()))
    print(f"RSI tam 50 (kisa seri varsayilani olabilir): {int((ok['rsi'] == 50.0).sum())}; RSI 100: {int((ok['rsi'] == 100.0).sum())}")
    print(f"MA20 orani bilinen {int(ok['ma20_oran'].notna().sum())}; 60g ortalama bilinen {int(ok['sma60_alti'].notna().sum())}; 3A getiri bilinen {int(ok['ret3m'].notna().sum())}; "
          f"AL aday (trend-risk uygun) {int(((ok['sma60_alti'] == False) & (ok['ret3m'] > 0)).sum())}")
    print("volatilite puani dagilimi (tur bazinda):", {t: ok[ok.instrument_id.map(TURLER) == t]["vol_s"].value_counts().sort_index().to_dict() for t in sorted(set(TURLER.values()))})
    print("trend:", ok["trend"].value_counts().to_dict(), "; hacim trendi:", ok["hacim_trendi"].value_counts().to_dict())
    print("duzeltmeler: hacim", ok["skor_duz"].value_counts().sort_index().to_dict(), "; maks. dusus", ok["dd_duz"].value_counts().sort_index().to_dict())
    kontrol = {
        "skor 0-100 disinda": int(((ok["skor"] < 0) | (ok["skor"] > 100)).sum()),
        "bilesen toplami tutarsiz (temelli)": int(((ok["temel_var"]) & ((ok["rsi_s"] + ok["mom_s"] + ok["vol_s"] + ok["fk_s"] + ok["pdd_s"] + ok["tem_s"]) != ok["taban_skor"].round(0))).sum()),
        "AL sinyali + veri sinirli": int((ok["veri_sinirli"] & ok["sinyal"].isin(S.AL_ETIKETLERI)).sum()),
        "sinyal SAT/AL/TUT_IZLE disinda": int((~ok["sinyal"].isin(["SAT", "AL", "TUT_IZLE"])).sum()),
        "SAT ama MA20 orani >= 0,98": int(((ok["sinyal"] == "SAT") & (ok["ma20_oran"] >= S.SAT_MA20_ORAN)).sum()),
        "AL ama 60g ortalama alti ya da 3A getiri <= 0": int(((ok["sinyal"] == "AL") & ((ok["sma60_alti"] != False) | ~(ok["ret3m"] > 0))).sum()),
        "sinyal bos": int(ok["sinyal"].isna().sum()),
    }
    print("TUTARLILIK KONTROLU (hepsi 0 olmali):", kontrol)
    return all(v == 0 for v in kontrol.values()) and hata == 0


def yedek_gereksiz(cur, olay=None, saat=12):
    """GitHub'in kendi zamanlayicisi (gecikmeli YEDEK) tetiklediyse ve cron-job.org calismasi tabloyu son `saat` saatte yazdiysa True.
    Ayni hesap ikinci kez yapilmaz: her calisma Neon'un aylik 5 GB aktarim kotasindan tahminen ~30 MB harcar ve uygulamanin onbellegini bosuna yeniletir."""
    if (os.environ.get("GITHUB_EVENT_NAME") if olay is None else olay) != "schedule":
        return False
    cur.execute("select to_regclass('scores') is not null")
    if not cur.fetchone()[0]:
        return False
    cur.execute("select coalesce(max(hesaplandi) > now() - make_interval(hours => %s), false) from scores", (saat,))
    return bool(cur.fetchone()[0])


def main():
    url = os.environ.get("NEON_DB_URL")
    if not url:
        print("NEON_DB_URL tanimli degil"); return 2
    yazilsin = os.environ.get("YAZ") == "1"
    sinir = os.environ.get("ADET_SINIR")
    t0 = time.time()
    conn = psycopg2.connect(url)
    conn.autocommit = False
    try:
        cur = conn.cursor()
        bugun = dt.date.today()
        if yazilsin and yedek_gereksiz(cur):
            print("YEDEK CALISMA ATLANDI: skorlar son 12 saatte zaten yazilmis"); return 0
        sonuc, hata = hesapla_hepsi(cur, sinir)
        print(f"hesap suresi: {time.time() - t0:.1f} sn")
        temiz = rapor(sonuc, hata, bugun)
        if yazilsin:
            if not temiz:
                print("TUTARLILIK KONTROLU basarisiz: tablo YAZILMADI"); conn.rollback(); return 1
            yaz(cur, [r for r in sonuc], bugun)
            conn.commit()
            cur.execute("select count(*), count(*) filter (where durum='ok'), max(fiyat_gunu) from scores")
            print("scores tablosu yazildi (satir, hesaplanan, en yeni fiyat gunu):", cur.fetchone())
        else:
            conn.rollback()
            print("YALNIZ RAPOR: tablo yazilmadi (YAZ=1 ile yazilir)")
        return 0 if temiz else 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())

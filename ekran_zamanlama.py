"""Faz 1 ekran - GERCEK veride (Neon) ekran sorgularinin dogrulugunu ve suresini olcer. Salt okunur. Gereken ortam degiskeni: NEON_DB_URL."""
import os
import sys
import time

import de_veri as V
import yahoo_ohlc as YO


def olc(ad, fn, *a):
    t0 = time.time()
    df = fn(*a)
    sure = time.time() - t0
    n = len(df) if hasattr(df, "__len__") else "-"
    print(f"SURE {ad}: {sure:.2f} sn, {n} satir")
    return df, sure


def main():
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil")
        return 1
    t0 = time.time()
    o = V.ozet(url)
    print(f"SURE ozet: {time.time() - t0:.2f} sn; {o}")
    h, s = olc("hisseler", V.hisseler, url)
    print(f"HISSE: {len(h)} satir, guvenilir {int(h['reliable'].sum())}, tekil id {h['instrument_id'].is_unique}, F/K dolu {int(h['pe'].notna().sum())}, PD/DD dolu {int(h['pb'].notna().sum())}, "
          f"1G dolu {int(h['d1'].notna().sum())}, 1A dolu {int(h['m1'].notna().sum())}, 1Y dolu {int(h['y1'].notna().sum())}")
    print("HISSE 1G % aralik (guvenilir):", h.loc[h["reliable"], "d1"].describe()[["min", "50%", "max"]].round(2).to_dict())
    f, _ = olc("fonlar", V.fonlar, url)
    print("FON turleri:", f["tur"].value_counts().to_dict(), "fiyatsiz:", int(f["price_date"].isna().sum()), "tekil:", f["instrument_id"].is_unique)
    iid = int(h.sort_values("mcap_eur", ascending=False, na_position="last")["instrument_id"].iloc[0])
    olc("fiyat_gecmisi 10 yil", V.fiyat_gecmisi, url, iid, 3700)
    th, _ = olc("temel_gecmisi", V.temel_gecmisi, url, iid)
    print("   en buyuk hissenin temel gecmisi:", th.groupby(["kalem", "kaynak"]).size().to_dict())
    olc("temettuler", V.temettuler, url, iid)
    k, _ = olc("kurlar", V.kurlar, url)
    print("KUR para birimi:", len(k), "en yeni:", k["d"].max(), "en eski son tarih:", k["d"].min())
    olc("kur_gecmisi USD", V.kur_gecmisi, url, "USD", 3700)
    t0 = time.time()
    sg = V.saglik(url)
    print(f"SURE saglik: {time.time() - t0:.2f} sn", {a: len(b) for a, b in sg.items()})
    sk, _ = olc("skorlar", V.skorlar, url)
    if sk.empty:
        print("SKOR: scores tablosu bos ya da yok")
    else:
        hh = h.merge(sk[["instrument_id", "durum", "skor", "sinyal", "bayat"]], on="instrument_id", how="left")
        print(f"SKOR: {len(sk)} satir, tekil id {sk['instrument_id'].is_unique}, hesaplanan {int((sk['durum'] == 'ok').sum())}, en yeni fiyat gunu {sk['fiyat_gunu'].max()}, "
              f"hesaplama zamani {sk['hesaplandi'].max()}")
        gv = hh[hh["reliable"]]
        print(f"SKOR-HISSE birlesimi: hisse satiri degismedi {len(hh) == len(h)}; guvenilir hisse {len(gv)}, skoru olan {int(gv['skor'].notna().sum())}, "
              f"bayat {int(gv['bayat'].fillna(False).astype(bool).sum())}; sinyaller {gv['sinyal'].value_counts().to_dict()}")
    # gercek Yahoo OHLC: en buyuk 2 hisse + 1 fon; kapanislar veritabaniyla karsilastirilir
    hs = h.sort_values("mcap_eur", ascending=False, na_position="last")
    adaylar = [("hisse", int(i)) for i in hs["instrument_id"].head(2)] + [("fon", int(i)) for i in f.dropna(subset=["price_date"])["instrument_id"].head(1)]
    for tur, iid in adaylar:
        sem = V.sembol(url, iid)
        t0 = time.time()
        o = YO.getir(sem, "2y") if sem else None
        sure = time.time() - t0
        if o is None:
            print(f"OHLC {tur} {iid} {sem}: ALINAMADI ({sure:.1f} sn)")
            continue
        db = V.fiyat_gecmisi(url, iid, 800).set_index("d")["close"]
        ort = o.set_index("d")["close"]
        ortak = db.index.intersection(ort.index)
        fark = ((db.loc[ortak].astype(float) - ort.loc[ortak]).abs() / ort.loc[ortak]).max() if len(ortak) else float("nan")
        print(f"OHLC {tur} {iid} {sem}: {len(o)} gun, {o['d'].min()} .. {o['d'].max()}, {sure:.1f} sn; veritabaniyla ortak gun {len(ortak)}, en buyuk goreli kapanis farki {fark:.6f}; "
              f"hacim dolu {int(o['volume'].notna().sum())}; yuksek>=dusuk {bool((o['high'] >= o['low']).all())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

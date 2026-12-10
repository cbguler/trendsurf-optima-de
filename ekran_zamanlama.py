"""Faz 1 ekran - GERCEK veride (Neon) ekran sorgularinin dogrulugunu ve suresini olcer. Salt okunur. Gereken ortam degiskeni: NEON_DB_URL."""
import os
import sys
import time

import de_veri as V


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
    return 0


if __name__ == "__main__":
    sys.exit(main())

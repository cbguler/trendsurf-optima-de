"""Faz 1 - Xetra evreni: tum islem goren enstrumanlari (hisse, ETF, ETC, ETN) instruments tablosuna yukler (Neon).

Kaynak: Deutsche Boerse "T7 Xetra - all tradable instruments" CSV (resmi liste, kimlik bilgisi gerekmez).
Kapsam (Bahri, 12.11.2026): hisse (CS), ETF (tahvil ETF'leri dahil), ETC, ETN. Sertifika, varant, vadeli islem ve
tek tek tahviller kapsam disidir. Fiyat/oran hesaplari bu betikte YOKTUR; yalniz enstruman kimligi ve listeleme durumu.

Guvenlik:
  * Veritabani yalnizca NEON_DB_URL (Almanya uygulamasinin Neon veritabani, public semasi) ile baglanir.
  * Liste beklenmedik sekilde kuculurse (< ASGARI_KAYIT) veya sutunlar degismisse HICBIR sey yazilmaz, cikis kodu 1.
  * Dosyada gorunmeyen enstruman silinmez, listed=false isaretlenir (gecmis ve baglantili veriler korunur).
  * Idempotent: ayni dosya ikinci kez calistirilirsa fark yoktur.
"""
import csv
import datetime as dt
import io
import json
import os
import sys

CSV_URL = os.environ.get("XETRA_LISTE_URL") or (
    "https://www.cashmarket.deutsche-boerse.com/resource/blob/1528/cfd30f825b3a8e92b470f8297a093d80/"
    "data/t7-xetr-allTradableInstruments.csv")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
KAPSAM_TURLERI = ("CS", "ETF", "ETC", "ETN")
ASGARI_KAYIT = 4000          # 07.12.2026'da 5.585; bunun altina dusmesi dosyanin bozuldugu anlamina gelir
GEREKLI_SUTUNLAR = ("Instrument", "ISIN", "Instrument ID", "WKN", "Mnemonic", "Instrument Type", "Instrument Status",
                    "Product Assignment Group", "Product Assignment Group Description", "Currency",
                    "Primary Market MIC Code", "Liquidity Class", "Regulatory Liquid Instrument",
                    "First Trading Date", "Last Trading Date")

SEMA_SQL = """
create table if not exists instruments (
    instrument_id       bigint primary key,
    isin                text not null,
    wkn                 text,
    mnemonic            text,
    name                text not null,
    instrument_type     text not null check (instrument_type in ('CS','ETF','ETC','ETN','CRYPTO','FX')),
    status              text not null,
    product_group       text,
    product_group_desc  text,
    currency            text not null,
    primary_market_mic  text,
    liquidity_class     smallint,
    regulatory_liquid   boolean,
    first_trading_date  date,
    last_trading_date   date,
    country             text,
    listed              boolean not null default true,
    first_seen          date not null,
    last_seen           date not null,
    updated_at          timestamptz not null default now()
);
create index if not exists instruments_isin_idx on instruments (isin);
create index if not exists instruments_type_idx on instruments (instrument_type) where listed;
create table if not exists universe_sync_log (
    id              bigserial primary key,
    run_at          timestamptz not null default now(),
    list_date       date,
    total           integer,
    by_type         jsonb,
    added           integer,
    unlisted        integer,
    relisted        integer,
    status_changed  integer,
    skipped_types   jsonb
);
-- Neon'da Data API yok; RLS ileride API acilirsa varsayilan olarak her seyi reddetsin diye acik tutulur.
alter table instruments enable row level security;
alter table universe_sync_log enable row level security;
"""


def _tarih_iso(s):
    s = (s or "").strip()
    return s if len(s) == 10 and s[4] == "-" else None


def _tamsayi(s):
    s = (s or "").strip()
    return int(s) if s.isdigit() else None


def ayristir(metin):
    """Xetra CSV metninden (liste_tarihi, kayitlar, atlanan_turler) uretir. Ilk iki satir ust bilgidir."""
    satirlar = metin.splitlines()
    if len(satirlar) < 4 or not satirlar[0].startswith("Market:") or "Date Last Update" not in satirlar[1]:
        raise ValueError("beklenen ust bilgi (Market / Date Last Update) bulunamadi")
    try:
        liste_tarihi = dt.datetime.strptime(satirlar[1].split(";")[1].strip(), "%d.%m.%Y").date()
    except Exception:
        raise ValueError("liste tarihi okunamadi: " + satirlar[1][:60])
    okuyucu = csv.DictReader(io.StringIO("\n".join(satirlar[2:])), delimiter=";")
    eksik = [s for s in GEREKLI_SUTUNLAR if s not in (okuyucu.fieldnames or [])]
    if eksik:
        raise ValueError("beklenen sutunlar yok: " + ", ".join(eksik))
    kayitlar, atlanan = {}, {}
    toplam = 0
    for r in okuyucu:
        toplam += 1
        tur = (r["Instrument Type"] or "").strip()
        if tur not in KAPSAM_TURLERI:
            atlanan[tur or "(bos)"] = atlanan.get(tur or "(bos)", 0) + 1
            continue
        iid = _tamsayi(r["Instrument ID"])
        isin = (r["ISIN"] or "").strip()
        if iid is None or not isin:
            atlanan["kimliksiz"] = atlanan.get("kimliksiz", 0) + 1
            continue
        kayitlar[iid] = dict(
            instrument_id=iid, isin=isin, wkn=(r["WKN"] or "").strip() or None,
            mnemonic=(r["Mnemonic"] or "").strip() or None, name=(r["Instrument"] or "").strip(),
            instrument_type=tur, status=(r["Instrument Status"] or "").strip(),
            product_group=(r["Product Assignment Group"] or "").strip() or None,
            product_group_desc=(r["Product Assignment Group Description"] or "").strip() or None,
            currency=(r["Currency"] or "").strip() or "EUR",
            primary_market_mic=(r["Primary Market MIC Code"] or "").strip() or None,
            liquidity_class=_tamsayi(r["Liquidity Class"]),
            regulatory_liquid={"Y": True, "N": False}.get((r["Regulatory Liquid Instrument"] or "").strip()),
            first_trading_date=_tarih_iso(r["First Trading Date"]),
            last_trading_date=_tarih_iso(r["Last Trading Date"]),
            country=isin[:2])
    return liste_tarihi, toplam, kayitlar, atlanan


def indir():
    import requests
    son = None
    for deneme in range(3):
        try:
            r = requests.get(CSV_URL, headers={"User-Agent": UA}, timeout=(10, 60))
            if r.status_code == 200 and r.content:
                return r.content.decode("utf-8", "replace")
            son = f"HTTP {r.status_code}"
        except Exception as e:
            son = f"{type(e).__name__}: {str(e)[:100]}"
    raise RuntimeError("Xetra listesi indirilemedi: " + str(son))


def yaz(conn, liste_tarihi, kayitlar, atlanan):
    from psycopg2.extras import execute_values
    c = conn.cursor()
    c.execute(SEMA_SQL)
    c.execute("select instrument_id, status, listed from instruments where instrument_type not in ('CRYPTO','FX')")
    mevcut = {r[0]: (r[1], r[2]) for r in c.fetchall()}
    yeni = [i for i in kayitlar if i not in mevcut]
    durum_degisti = [i for i in kayitlar if i in mevcut and mevcut[i][0] != kayitlar[i]["status"]]
    tekrar = [i for i in kayitlar if i in mevcut and not mevcut[i][1]]
    kayip = [i for i, (_, listed) in mevcut.items() if listed and i not in kayitlar]
    alanlar = ("instrument_id", "isin", "wkn", "mnemonic", "name", "instrument_type", "status", "product_group",
               "product_group_desc", "currency", "primary_market_mic", "liquidity_class", "regulatory_liquid",
               "first_trading_date", "last_trading_date", "country")
    degerler = [tuple(k[a] for a in alanlar) + (liste_tarihi, liste_tarihi) for k in kayitlar.values()]
    sutunlar = ", ".join(alanlar) + ", first_seen, last_seen"
    guncelle = ", ".join(f"{a}=excluded.{a}" for a in alanlar[1:]) + ", listed=true, last_seen=excluded.last_seen, updated_at=now()"
    execute_values(c, f"insert into instruments ({sutunlar}) values %s on conflict (instrument_id) do update set {guncelle}",
                   degerler, page_size=1000)
    if kayip:
        c.execute("update instruments set listed=false, updated_at=now() where instrument_id = any(%s)", (kayip,))
    tur_sayim = {}
    for k in kayitlar.values():
        tur_sayim[k["instrument_type"]] = tur_sayim.get(k["instrument_type"], 0) + 1
    c.execute("insert into universe_sync_log (list_date, total, by_type, added, unlisted, relisted, status_changed, "
              "skipped_types) values (%s,%s,%s,%s,%s,%s,%s,%s)",
              (liste_tarihi, len(kayitlar), json.dumps(tur_sayim), len(yeni), len(kayip), len(tekrar),
               len(durum_degisti), json.dumps(atlanan)))
    conn.commit()
    c.execute("select instrument_type, count(*) from instruments where listed and instrument_type not in ('CRYPTO','FX') group by 1 order by 1")
    db_sayim = {r[0]: r[1] for r in c.fetchall()}
    c.execute("select count(*) from instruments where instrument_type not in ('CRYPTO','FX')")
    db_toplam = c.fetchone()[0]
    return dict(db_listeli=db_sayim, db_toplam=db_toplam, toplam=len(kayitlar), tur=tur_sayim, yeni=len(yeni), listeden_cikan=len(kayip),
                tekrar_listelenen=len(tekrar), durum_degisen=len(durum_degisti))


def main():
    try:
        liste_tarihi, toplam, kayitlar, atlanan = ayristir(indir())
    except Exception as e:
        print("HATA:", e)
        return 1
    print(f"Liste tarihi {liste_tarihi}, dosyada {toplam} kayit, kapsamdaki {len(kayitlar)}; kapsam disi: {atlanan}")
    if toplam < ASGARI_KAYIT:
        print(f"HATA: dosya beklenenden cok kucuk ({toplam} < {ASGARI_KAYIT}); veritabanina yazilmadi.")
        return 1
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("KURU CALISMA (NEON_DB_URL yok): veritabanina yazilmadi.")
        return 0
    import psycopg2
    conn = psycopg2.connect(url, connect_timeout=20)
    try:
        s = yaz(conn, liste_tarihi, kayitlar, atlanan)
    except Exception as e:
        conn.rollback()
        print("HATA: yazma basarisiz, geri alindi:", type(e).__name__, str(e).splitlines()[0][:200])
        return 1
    finally:
        conn.close()
    print("TAMAM:", json.dumps(s, ensure_ascii=False))
    if s["db_listeli"] != s["tur"]:
        print("UYARI: veritabanindaki listeli sayilar dosyadakiyle ayni degil (onceki yukleme kalintisi olabilir).")
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"## Xetra evreni ({liste_tarihi})\n\n| Tur | Adet |\n|---|---|\n")
            for t, n in sorted(s["tur"].items()):
                f.write(f"| {t} | {n} |\n")
            f.write(f"\nToplam {s['toplam']}; yeni {s['yeni']}, listeden cikan {s['listeden_cikan']}, "
                    f"tekrar listelenen {s['tekrar_listelenen']}, durumu degisen {s['durum_degisen']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

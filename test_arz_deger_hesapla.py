"""arz_deger_hesapla.py testleri: saf hesap fonksiyonlari + yerel Postgres'te (ayri sema) uctan uca hesap. EKRAN_TEST_DSN yoksa DB kismi ATLANIR."""
import datetime as dt
import math
import os

import arz_deger_hesapla as A

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


# --- saf fonksiyonlar ---
kontrol(abs(A.graham(2e6, 8e6, 1e6) - math.sqrt(22.5 * 2 * 8)) < 1e-9, "graham: sqrt(22,5 x EPS x BVPS) = 18,97")
kontrol(A.graham(-1e6, 8e6, 1e6) is None and A.graham(1e6, -8e6, 1e6) is None and A.graham(1e6, 8e6, 0) is None and A.graham(None, 8e6, 1e6) is None, "graham: zarar / negatif ozkaynak / hisse yok -> bos")
kontrol(abs(A.carpan_degeri(10e6, 8, 5e6, 3e6, 10e6) - 7.8) < 1e-9, "carpan: (EBITDA x medyan - net borc) / hisse = 7,8")
kontrol(A.carpan_degeri(-1e6, 8, 0, 0, 1e6) is None and A.carpan_degeri(1e6, 8, 100e6, 0, 1e6) is None and A.carpan_degeri(1e6, None, 0, 0, 1e6) is None, "carpan: EBITDA<=0, sonuc<=0, medyan yok -> bos")
kontrol(abs(A.ev_ebitda(10, 1e6, 5e6, 3e6, 1.5e6) - 8.0) < 1e-9, "EV/EBITDA: (10 x 1m + 5m - 3m) / 1,5m = 8")
kontrol(A.ev_ebitda(10, 1e6, 0, 0, 1e4) is None and A.ev_ebitda(10, 1e6, 0, 0, -5) is None and A.ev_ebitda(None, 1e6, 0, 0, 5) is None, "EV/EBITDA: makul aralik disi / negatif / eksik -> yok")
med = A.sektor_medyanlari([("Industrials", float(i)) for i in range(2, 10)] + [("Technology", 5.0)] * 3 + [("Financial Services", 6.0)] * 20 + [("Industrials", None)])
kontrol(set(med) == {"Industrials"} and med["Industrials"] == (5.5, 8), f"sektor medyani: en az 8 es deger, finans ve az es degerli sektor atlanir ({med})")
kontrol(A.yillik_donem_sec([dt.date(2024, 12, 31), dt.date(2025, 12, 31)], dt.date(2025, 10, 9)) == dt.date(2024, 12, 31), "donem: halka arzdan ONCEKI son yillik donem")
kontrol(A.yillik_donem_sec([dt.date(2025, 12, 31)], dt.date(2025, 10, 9)) is None and A.yillik_donem_sec([dt.date(2022, 12, 31)], dt.date(2025, 10, 9)) is None, "donem: sonrasi ya da cok eski -> yok")

# --- uctan uca (ayri sema) ---
DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil (DB testleri)")
else:
    import psycopg2
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("drop schema if exists arztest cascade")
    cur.execute("create schema arztest")
    cur.execute("set search_path to arztest")
    cur.execute("""create table instruments (instrument_id bigint primary key, isin text, mnemonic text, name text, instrument_type text, currency text, listed boolean);
        create table prices (instrument_id integer, d date, close double precision, volume double precision);
        create table fundamental_items (code smallint primary key, name text unique);
        create table fundamentals (instrument_id integer, item smallint, ptype "char", as_of date, span text, currency text, value double precision, first_seen date, last_changed date);
        create table ipo_listings (kayit_id text primary key, first_day date, tur text, company text, isin text, sub_price double precision);""")
    kalem = ["NetIncome", "StockholdersEquity", "OrdinarySharesNumber", "ShareIssued", "NormalizedEBITDA", "TotalDebt", "CashAndCashEquivalents"]
    for i, k in enumerate(kalem):
        cur.execute("insert into fundamental_items values (%s, %s)", (i, k))
    kod = {k: i for i, k in enumerate(kalem)}
    bugun = dt.date.today()
    sek = {}

    def hisse(iid, isin, para="EUR"):
        cur.execute("insert into instruments values (%s, %s, %s, %s, 'CS', %s, true)", (iid, isin, f"H{iid}", f"Hisse {iid}", para))
        cur.execute("insert into prices values (%s, %s, 10, 1000)", (iid, bugun))

    def tablo(iid, ptype, as_of, para, **d):
        for k, v in d.items():
            cur.execute("insert into fundamentals values (%s, %s, %s, %s, null, %s, %s, %s, %s)", (iid, kod[k], ptype, as_of, para, v, bugun, bugun))
    # 10 es deger: fiyat 10, 1m hisse => mcap 10m; borc 5m, nakit 3m => EV 12m; EBITDA 1,5m => EV/EBITDA 8,0
    for i in range(1, 11):
        hisse(i, f"DE0PEER{i:05d}")
        tablo(i, "Q", dt.date(2026, 6, 30), "EUR", OrdinarySharesNumber=1e6, TotalDebt=5e6, CashAndCashEquivalents=3e6)
        tablo(i, "T", dt.date(2026, 6, 30), "EUR", NormalizedEBITDA=1.5e6)
        sek[i] = "Industrials"
    # halka arz ozneleri
    ilk = bugun - dt.timedelta(days=100)
    onceki = dt.date(bugun.year - 1, 12, 31)
    while onceki >= ilk:
        onceki = dt.date(onceki.year - 1, 12, 31)
    cur.execute("insert into ipo_listings values ('A', %s, 'NI', 'Saglikli AG', 'DE0IPOA00001', 10), ('B', %s, 'NI', 'Zararli AG', 'DE0IPOB00001', 10), ('C', %s, 'NI', 'Dolar AG', 'DE0IPOC00001', 10), "
                "('D', %s, 'NI', 'Evrende Yok AG', 'DE0IPOD00001', 10), ('E', %s, 'LI', 'Kote AG', 'DE0IPOE00001', null), ('F', %s, 'NI', 'Finans AG', 'DE0IPOF00001', 10), "
                "('G', %s, 'NI', 'Yalniz Sonrasi AG', 'DE0IPOG00001', 10)", (ilk,) * 7)
    for iid, isin, para in ((101, "DE0IPOA00001", "EUR"), (102, "DE0IPOB00001", "EUR"), (103, "DE0IPOC00001", "EUR"), (106, "DE0IPOF00001", "EUR"), (107, "DE0IPOG00001", "EUR")):
        hisse(iid, isin, para)
        sek[iid] = "Industrials"
    sek[106] = "Financial Services"
    # A: EPS 2, BVPS 8, EBITDA 10m, borc 5m, nakit 3m, 10m hisse -> graham 18,97; carpan (10m x 8 - 2m) / 10m = 7,8
    tablo(101, "A", onceki, "EUR", NetIncome=20e6, StockholdersEquity=80e6, OrdinarySharesNumber=10e6, NormalizedEBITDA=10e6, TotalDebt=5e6, CashAndCashEquivalents=3e6)
    tablo(101, "A", dt.date(onceki.year + 1, 12, 31), "EUR", NetIncome=999e6, StockholdersEquity=999e6, OrdinarySharesNumber=10e6)          # halka arzdan SONRA: kullanilmaz
    tablo(102, "A", onceki, "EUR", NetIncome=-5e6, StockholdersEquity=80e6, ShareIssued=10e6, NormalizedEBITDA=-1e6, TotalDebt=1e6, CashAndCashEquivalents=1e6)
    tablo(103, "A", onceki, "USD", NetIncome=20e6, StockholdersEquity=80e6, OrdinarySharesNumber=10e6)
    tablo(106, "A", onceki, "EUR", NetIncome=20e6, StockholdersEquity=80e6, OrdinarySharesNumber=10e6, NormalizedEBITDA=10e6, TotalDebt=5e6, CashAndCashEquivalents=3e6)
    tablo(107, "A", dt.date(onceki.year + 1, 12, 31), "EUR", NetIncome=20e6, StockholdersEquity=80e6, OrdinarySharesNumber=10e6)
    cikti, _ = A.hesapla_hepsi(cur, sek)
    r = {x["kayit_id"]: x for x in cikti}
    kontrol(set(r) == {"A", "B", "C", "D", "F", "G"}, "yalniz Halka Arz (NI) turu hesaplanir (LI atlanir)")
    kontrol(abs(r["A"]["graham"] - math.sqrt(22.5 * 2 * 8)) < 1e-9 and abs(r["A"]["carpan"] - 7.8) < 1e-9 and r["A"]["adet"] == 11 and r["A"]["medyan"] == 8.0, f"A: graham 18,97, carpan 7,8, medyan 8 / 11 es deger (10 es deger + halka arz sirketinin kendisi, EV/EBITDA 10,2) ({r['A']['graham']}, {r['A']['carpan']})")
    kontrol(r["A"]["donem"] == onceki, "A: halka arzdan onceki yillik donem kullanilir, sonrasi degil")
    kontrol(r["B"]["graham"] is None and r["B"]["carpan"] is None and "kar/ozkaynak" in r["B"]["neden"], f"B: zarar -> graham ve carpan bos ({r['B']['neden']})")
    kontrol(r["C"]["graham"] is None and "EUR degil" in r["C"]["neden"], "C: mali tablo USD -> bos")
    kontrol(r["D"]["neden"] == "evrende yok" and r["D"]["graham"] is None, "D: evrende yok -> bos")
    kontrol(r["F"]["graham"] is not None and r["F"]["carpan"] is None and "finans" in r["F"]["neden"], f"F: finans -> graham var, carpan bos ({r['F']['neden']})")
    kontrol(r["G"]["graham"] is None and r["G"]["neden"] == "halka arz oncesi yillik donem yok", "G: yalniz halka arz SONRASI donem var -> bos")
    cur.execute("drop schema arztest cascade")

print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

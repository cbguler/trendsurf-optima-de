"""Gelistirme araci (uretimde KULLANILMAZ): ekran sorgularini denemek icin yerel bir Postgres'e SENTETIK veri yukler.
Adlar ve degerler uydurmadir ("Musterbeispiel AG 01" ...), gercek piyasa verisi degildir. Kullanim: python ekran_test_verisi.py "<dsn>"
Gercek sema: yukleyicilerin SEMA_SQL'leri ve oran_hesapla.GORUNUM_SQL (ayni tanimlar)."""
import datetime as dt
import random
import sys

import doviz_yukle
import edgar_gecmis
import edgar_yukle
import evren_yukle
import fiyat_yukle
import fx_yukle
import oran_hesapla
import temel_yukle


def yukle(dsn, seed=7):
    import psycopg2
    from psycopg2.extras import execute_values
    rnd = random.Random(seed)
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    for modul in (evren_yukle, fiyat_yukle, fx_yukle, temel_yukle, edgar_yukle, edgar_gecmis):
        cur.execute(modul.SEMA_SQL)
    cur.execute("create table if not exists depo_olcum (olculdu timestamptz primary key default now(), db_bayt bigint not null, "
                "fiyat_satir bigint not null, son_fiyat_gunu date)")
    for tab in ("instruments", "prices", "price_status", "fx_rates", "fundamentals", "fundamental_items", "fundamentals_status",
                "corporate_actions", "edgar_facts", "edgar_ttm", "edgar_ttm_hist", "edgar_eq_hist", "depo_olcum"):
        cur.execute(f"truncate {tab}")
    bugun = dt.date.today()
    gunler = []
    d = bugun - dt.timedelta(days=3 * 365)
    while d <= bugun:
        if d.weekday() < 5:
            gunler.append(d)
        d += dt.timedelta(days=1)
    son_gun = gunler[-1]
    execute_values(cur, "insert into fundamental_items (code, name) values %s", [(i, k) for i, k in enumerate(temel_yukle.KALEMLER)])
    kod = temel_yukle.KOD
    enst = []   # (id, isin, mnemonic, name, tip, para)
    n = 0
    paralar = ["EUR"] * 24 + ["USD"] * 6 + ["CHF"] * 3 + ["GBP"] * 2
    for k in range(1, 36):
        n += 1
        ad = f"Musterbeispiel AG {k:02d}"
        if k == 5:
            ad = "Beispiel Holding ADR"
        enst.append((n, f"DE000TEST{n:04d}", f"MB{n:02d}", ad, "CS", paralar[(k - 1) % len(paralar)]))
    for k, tip in enumerate(["ETF"] * 6 + ["ETC"] * 3 + ["ETN"] * 3, 1):
        n += 1
        ad = f"Beispielfonds {tip} {k:02d}"
        if tip == "ETC":
            ad = {7: "Beispiel Xetra-Gold ETC", 8: "Beispiel Silver ETC", 9: "Beispiel Oil ETC"}[k]     # altin, gumus, maden disi emtia
        enst.append((n, f"IE00TEST{n:04d}", f"FN{n:02d}", ad, tip, "EUR"))
    for k in range(1, 5):
        n += 1
        enst.append((n, f"BITVAVO:CR{k}-EUR", f"CR{k}", f"Beispielcoin {k}", "CRYPTO", "EUR"))
    execute_values(cur, "insert into instruments (instrument_id, isin, mnemonic, name, instrument_type, status, currency, country, listed, first_seen, last_seen) values %s",
                   [(i, isin, m, ad, tip, "Active", para, "DE", True, bugun, bugun) for i, isin, m, ad, tip, para in enst])
    fiyatlar, durum = [], []
    fiyat_taban = {}
    for i, isin, m, ad, tip, para in enst:
        if i == 36 + 0 and False:
            continue
        taban = rnd.uniform(5, 300)
        bas = rnd.randint(0, 200) if i % 11 == 0 else 0     # bazi enstrumanlarin gecmisi kisa
        bitis = len(gunler) - (15 if i == 7 else 0)         # bir hissenin fiyati eski (stale)
        p = taban
        fiyat_taban[i] = taban
        for gi in range(bas, bitis):
            p *= 1 + rnd.gauss(0.0003, 0.015)
            fiyatlar.append((i, gunler[gi], round(p, 4), rnd.randint(1000, 900000)))
        durum.append((i, m + ".DE", "ok", gunler[bas], gunler[bitis - 1], bugun, True, None))
    n_fiyat_yok = len(enst)       # fiyatsiz bir ETC
    n += 1
    cur.execute("insert into instruments (instrument_id, isin, mnemonic, name, instrument_type, status, currency, country, listed, first_seen, last_seen) "
                "values (%s,%s,%s,%s,'ETC','Active','EUR','DE',true,%s,%s)", (n, f"DE000TEST{n:04d}", "FNX", "Beispiel ETC ohne Kurs", bugun, bugun))
    execute_values(cur, "insert into prices (instrument_id, d, close, volume) values %s", fiyatlar, page_size=5000)
    execute_values(cur, "insert into price_status (instrument_id, symbol, status, first_date, last_date, fetched_on, after_close, note) values %s", durum)
    # kurlar (1 EUR = x yabanci para)
    kur = {"USD": 1.08, "CHF": 0.96, "GBP": 0.86, "JPY": 160.0, "SEK": 11.2, "NOK": 11.6, "AUD": 1.65, "CAD": 1.47, "NZD": 1.78, "DKK": 7.46, "CNY": 7.8}
    kur_satir = []
    for para, r0 in kur.items():
        r = r0
        for g in gunler[-(3 * 260):]:
            r *= 1 + rnd.gauss(0, 0.004)
            kur_satir.append((g, para, round(r, 5)))
    execute_values(cur, "insert into fx_rates (d, currency, rate) values %s", kur_satir, page_size=5000)
    doviz_yukle.yaz(cur, bugun)                    # EUR/XXX doviz enstrumanlari + fiyatlar (fx_yukle'nin her yuklemeden sonra yaptigi)
    # temel veri: ilk 28 hisse icin (Yahoo benzeri); 29-35 eksik
    ful, durum_f = [], []
    hisseler = [e for e in enst if e[4] == "CS"]
    for i, isin, m, ad, tip, para in hisseler[:28]:
        sh = rnd.uniform(20e6, 900e6)
        ni0 = fiyat_taban[i] * sh / rnd.uniform(8, 35) * (kur.get(para, 1.0) if para != 'EUR' else 1.0)
        eq0 = ni0 * rnd.uniform(4, 14)
        for yil in (2023, 2024, 2025):
            ful.append((i, kod["NetIncome"], "A", dt.date(yil, 12, 31), "12M", para, ni0 * (0.8 + 0.1 * (yil - 2023)), bugun))
            ful.append((i, kod["StockholdersEquity"], "A", dt.date(yil, 12, 31), "12M", para, eq0 * (0.85 + 0.07 * (yil - 2023)), bugun))
        ful.append((i, kod["NetIncome"], "T", dt.date(2026, 9, 30), "TTM", para, ni0, bugun))
        ful.append((i, kod["StockholdersEquity"], "Q", dt.date(2026, 9, 30), "3M", para, eq0, bugun))
        ful.append((i, kod["OrdinarySharesNumber"], "Q", dt.date(2026, 9, 30), "3M", para, sh, bugun))
        durum_f.append((i, m + ".DE", "ok", bugun, 6, dt.date(2026, 9, 30), dt.date(2025, 12, 31), para, None))
    execute_values(cur, "insert into fundamentals (instrument_id, item, ptype, as_of, span, currency, value, first_seen, last_changed) values %s",
                   [x + (x[-1],) for x in ful])
    execute_values(cur, "insert into fundamentals_status (instrument_id, symbol, status, fetched_on, n_values, latest_q, latest_a, currency, note) values %s", durum_f)
    # iki hisse icin EDGAR (USD) verisi ve gecmis seriler; ayrica coklu sinif cifti (iki hisse ayni net kar)
    usd = [h for h in hisseler if h[5] == "USD"][:2]
    for i, isin, m, ad, tip, para in usd:
        ni0 = rnd.uniform(500e6, 3000e6)
        for q in range(12):
            donem = dt.date(2024 + q // 4, 3 * (q % 4) + 3, 28 if q % 4 in (0,) else 30)
            if donem > bugun:
                continue
            filed = donem + dt.timedelta(days=rnd.randint(28, 45))
            cur.execute("insert into edgar_eq_hist (instrument_id, as_of, value, filed) values (%s,%s,%s,%s) on conflict do nothing",
                        (i, donem, ni0 * 6 * (1 + 0.02 * q), filed))
            cur.execute("insert into edgar_ttm_hist (instrument_id, as_of, value, filed, method) values (%s,%s,%s,%s,%s) on conflict do nothing",
                        (i, donem, ni0 * (1 + 0.03 * q), filed, "FY" if donem.month == 12 else "FY+YTD-YTDpy"))
    # temettu ve bolunme
    ca = []
    for i, isin, m, ad, tip, para in hisseler[:20]:
        for yil in (2023, 2024, 2025, 2026):
            ca.append((i, dt.date(yil, 5, 15), "dividend", round(rnd.uniform(0.2, 3.0), 2), None, None))
    # ilk hisse son 12 ayda toplam 4 odeme yapar (dongudeki Mayis 2026 + asagidaki 3) ve bir ETF temettu oder (Temettu sayfasi testleri)
    for ay, gun, tutar in ((2, 14, 0.40), (8, 14, 0.40), (11, 13, 0.45)):
        ca.append((hisseler[0][0], dt.date(2026, ay, gun), "dividend", tutar, None, None))
    etf = [e for e in enst if e[4] == "ETF"][0]
    ca.append((etf[0], dt.date(2026, 6, 20), "dividend", 0.75, None, None))
    ca.append((hisseler[3][0], dt.date(2025, 7, 1), "split", None, 2.0, 1.0))
    execute_values(cur, "insert into corporate_actions (instrument_id, d, kind, amount, numerator, denominator) values %s", ca)
    # gelecek temettu takvimi (temettu_takvim.py'nin yazdigi tablo): ilk hisse 6 gun sonra, ikinci hisse 40 gun sonra, ucuncu gecmis tarihli (gelecek sayilmaz)
    cur.execute("drop table if exists dividend_calendar")
    cur.execute("create table dividend_calendar (instrument_id integer primary key, ex_date date, pay_date date, fetched_on date not null)")
    execute_values(cur, "insert into dividend_calendar values %s", [(hisseler[0][0], bugun + dt.timedelta(days=6), bugun + dt.timedelta(days=20), bugun),
                                                                     (hisseler[1][0], bugun + dt.timedelta(days=40), None, bugun),
                                                                     (hisseler[2][0], bugun - dt.timedelta(days=5), None, bugun)])
    # Halka Arz (halka_arz_yukle.py'nin yazdigi tablo): 2 halka arz (biri evrenimizde, biri degil), 1 borsaya kote (evrende), 1 cift kote (evrende degil), 1 pencere disi eski kayit
    import halka_arz_yukle as _H
    cur.execute("drop table if exists ipo_listings")
    cur.execute(_H.SEMA_SQL)
    _gun = lambda k: bugun - dt.timedelta(days=k)
    execute_values(cur, "insert into ipo_listings (kayit_id, first_day, segment, tur, company, isin, symbol, country, sector, offering_start, offering_end, issuing_method, bb_low, bb_high, "
                        "sub_price, first_price, placement_excl, placement_shares, new_shares, existing_shares, mcap_first, free_float_pct, chg_vs_issue, info, link, fetched_on) values %s",
                   [("9001", _gun(40), "Prime Standard", "NI", "Demo Halka Arz AG", hisseler[0][1], "DHA", "Germany", "Industrial", _gun(50), _gun(45), "Bookbuilding Procedure", 9.0, 11.0,
                     10.0, 11.0, 120e6, 12000000, 5000000, 7000000, 450e6, 35.5, 10.0, None, "https://example.invalid/demo-1", bugun),
                    ("9002", _gun(80), "Scale", "NI", "Demo Evren Disi SE", "DE000DEMO0001", "DES", "Germany", "Software", None, None, None, None, None,
                     20.0, 18.0, 30e6, None, None, None, 90e6, None, -10.0, "Demo not", "https://example.invalid/demo-2", bugun),
                    ("9003", _gun(20), "Scale", "LI", "Demo Kote AG", hisseler[1][1], "DKA", "Germany", "Retail", None, None, None, None, None,
                     None, 5.0, None, None, None, None, 20e6, None, None, None, "https://example.invalid/demo-3", bugun),
                    ("9004", _gun(100), "Prime Standard", "DL", "Demo Cift Kote N.V.", "NL000DEMO001", "DCK", "Netherlands", "Industrial", None, None, None, None, None,
                     None, 29.3, None, None, None, None, 1.0e9, None, None, None, "https://example.invalid/demo-4", bugun),
                    ("9005", _gun(900), "Scale", "NI", "Demo Eski AG", "DE000DEMO0005", "DEK", "Germany", "Retail", None, None, None, None, None,
                     8.0, 8.0, 10e6, None, None, None, 30e6, None, 0.0, None, "https://example.invalid/demo-5", bugun)])
    # Graham / Carpan (arz_deger_hesapla.py'nin yazdigi tablo): 9001 (arz 10) icin 20 ve 30 -> arz fiyati ikisinden de dusuk (yesil); 9002 icin yalniz Graham 15 (arz 20 -> kirmizi)
    import arz_deger_hesapla as _AD
    cur.execute("drop table if exists ipo_degerleme")
    cur.execute(_AD.SEMA_SQL)
    execute_values(cur, "insert into ipo_degerleme (kayit_id, graham, carpan, donem, para, sektor, medyan_carpan, esdeger_sayisi, neden, hesaplandi) values %s",
                   [("9001", 20.0, 30.0, _gun(600), "EUR", "Industrials", 7.5, 109, "ok", bugun), ("9002", 15.0, None, _gun(700), "EUR", "Technology", None, None, "carpan bos", bugun)])
    # Haber akisi (haber_izle.py'nin tablolari): 1) Almanca, tr+en cevirili; 2) Ingilizce, yalniz tr cevirili (de yok); 3) Almanca, cevirisiz; 4) Turkce; 5) 3 gun once
    import haber_izle as _HI
    cur.execute("drop table if exists news_feed"); cur.execute("drop table if exists news_source_status")
    cur.execute(_HI.SEMA_SQL)
    _s = lambda **k: (k["url"], k["kaynak"], k["lang"], k["pub"], bugun, k["b"], k.get("o"), k.get("btr"), k.get("otr"), k.get("bde"), k.get("ode"), k.get("ben"), k.get("oen"))
    import datetime as _dt
    _simdi = _dt.datetime.now(_dt.timezone.utc)
    execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary, title_tr, summary_tr, title_de, summary_de, title_en, summary_en) values %s", [
        _s(url="https://example.invalid/h1", kaynak="Demo Handelsblatt", lang="de", pub=_simdi - _dt.timedelta(minutes=5), b="Demo Zinsen steigen", o="Demo Zusammenfassung eins",
           btr="Demo faizler yukseliyor", otr="Demo ozet bir", ben="Demo rates rise", oen="Demo summary one"),
        _s(url="https://example.invalid/h2", kaynak="Demo BBC", lang="en", pub=_simdi - _dt.timedelta(minutes=30), b="Demo oil prices fall", o="Demo summary two",
           btr="Demo petrol fiyatlari dusuyor", otr="Demo ozet iki"),
        _s(url="https://example.invalid/h3", kaynak="Demo Handelsblatt", lang="de", pub=_simdi - _dt.timedelta(hours=2), b="Demo Ohne Uebersetzung", o="Demo ohne"),
        _s(url="https://example.invalid/h4", kaynak="Demo Eski", lang="de", pub=_simdi - _dt.timedelta(days=3), b="Demo drei Tage alt", o=None),
    ])
    execute_values(cur, "insert into news_source_status (source, last_try, last_ok, last_count, last_error) values %s",
                   [("Demo Handelsblatt", _simdi, _simdi, 20, None), ("Demo BBC", _simdi, _simdi, 36, None), ("Demo Eski", _simdi, _simdi - _dt.timedelta(days=2), 0, "HTTP 403")])
    cur.execute("insert into depo_olcum (olculdu, db_bayt, fiyat_satir, son_fiyat_gunu) values (now() - interval '1 day', 700000000, 9000000, %s), (now(), 705000000, 9004000, %s)",
                (son_gun, son_gun))
    cur.execute("update instruments set isin = 'IE00B4L5Y983' where instrument_id = 36")      # Dunya Endeksi fonu (de_optimizasyon.ENDEKS_ISIN)
    cur.execute("update instruments set isin = 'DE000A0S9GB0' where instrument_id = 42")      # Dengeli Sepet: altin
    cur.execute("update instruments set isin = 'LU0290358497' where instrument_id = 41")      # Dengeli Sepet: para piyasasi
    for _no, _isin in ((37, "IE00B4L5YC18"), (38, "IE00B3F81R35"), (39, "IE00B1FZS350"), (40, "IE00B4WXJJ64")):      # Dengeli Sepet: gelismekte olan ulkeler, sirket tahvili, gayrimenkul, devlet tahvili
        cur.execute("update instruments set isin = %s where instrument_id = %s", (_isin, _no))
    for _no, _k in ((36, .5), (38, .5), (39, .1), (40, .35)):      # birim fiyatlar gercek fonlarin duzeyine yakin olsun (1.000 EUR ile sepet kurulabilsin)
        cur.execute("update prices set close = close * %s where instrument_id = %s", (_k, _no))
    cur.execute(oran_hesapla.GORUNUM_SQL)
    conn.commit()
    cur.execute("select count(*), count(*) filter (where reliable), count(pe), count(pb) from valuation_current")
    sonuc = cur.fetchone()
    conn.close()
    return sonuc


if __name__ == "__main__":
    print("yuklendi (hisse, guvenilir, F/K, PD/DD):", yukle(sys.argv[1]))

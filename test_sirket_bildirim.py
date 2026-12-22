"""sirket_bildirim.py testleri (ag yok; EKRAN_TEST_DSN varsa yerel Postgres'te ayri semada yazma akisi)."""
import datetime as dt
import os

import de_i18n as I
import sirket_bildirim as S

n = ok = 0


def kontrol(k, ad):
    global n, ok
    n += 1; ok += bool(k)
    print(("TAMAM  " if k else "HATA   ") + ad)


D = dt.date
J = {"filings": {"recent": {
    "accessionNumber": ["0000320193-26-000101", "0000320193-26-000100", "0000320193-26-000099", "0000320193-26-000098", "0000320193-26-000097", "0000320193-26-000096", "bozuk"],
    "filingDate": ["2026-12-21", "2026-12-20", "2026-12-19", "2026-12-18", "2026-12-17", "2026-10-01", "tarih-degil"],
    "acceptanceDateTime": ["2026-12-21T21:30:12.000Z", "x", "2026-12-19T10:00:00.000Z", "2026-12-18T10:00:00.000Z", "2026-12-17T10:00:00.000Z", "2026-10-01T10:00:00.000Z", ""],
    "form": ["8-K", "8-K/A", "4", "NT 10-Q", "8-K", "8-K", "8-K"],
    "items": ["2.02,9.01", "4.02,5.02", "", "", "9.01", "1.03", ""],
    "primaryDocument": ["a8k.htm", "b.htm", "c.xml", "", "e.htm", "f.htm", "g.htm"]}}}
r = S.ayikla(J, 320193, D(2026, 11, 22))
kontrol([x[0][-3:] for x in r] == ["101", "100", "098"], "yalniz bilinen formlar; yalniz ek (9.01), Form 4, eski ve bozuk kayit atlanir")
kontrol(r[0][1:4] == ("8-K", ["sonuclar"], D(2026, 12, 21)) and r[0][4] == dt.datetime(2026, 12, 21, 21, 30, 12, tzinfo=dt.timezone.utc), "8-K kalemi, tarih ve kabul saati")
kontrol(r[0][5] == "https://www.sec.gov/Archives/edgar/data/320193/000032019326000101/a8k.htm", "belge adresi")
kontrol(r[1][1] == "8-K/A" and r[1][2] == ["tablo_guvenilmez", "yonetim"] and r[1][4] is None, "duzeltme formu ve okunamayan saat")
kontrol(r[2][2] == ["gecikme"] and r[2][5].endswith("/000032019326000098/"), "gec bildirim formu; belgesiz adres klasore gider")
kontrol(S.ayikla(None, 1, D(2026, 1, 1)) == [] and S.ayikla({"filings": {}}, 1, D(2026, 1, 1)) == [], "bos/bozuk yanit")
tur = set(S.KALEM.values()) | set(S.FORM.values())
kontrol(all(I.t("sec_" + k, d) != "sec_" + k for k in tur for d in ("tr", "de", "en")) and S.RISK <= tur, "butun turlerin 3 dilde adi var")
kontrol(S.guvenli_saatlik(None, None, None) is None and S.guvenli_saatlik(None, dt.datetime.now(), "x") is None, "iletisim bilgisi yoksa ya da hata olursa akis durmaz")
DSN = os.environ.get("EKRAN_TEST_DSN")
if DSN:
    import psycopg2
    c = psycopg2.connect(DSN); k = c.cursor()
    k.execute("create temp table app_portfolio (user_id int, instrument_id int); create temp table edgar_map (instrument_id int, cik int)")
    k.execute("insert into app_portfolio values (1, 10), (2, 10), (1, 11), (1, 12), (1, 13); insert into edgar_map values (10, 320193), (11, 320193), (12, 999), (14, 5)")
    k.execute("create temp table sirket_bildirim (instrument_id int, kimlik text, form text, kalemler text[] default '{}', tarih date, kabul timestamptz, url text, primary key (instrument_id, kimlik))")
    k.execute("insert into sirket_bildirim values (10, 'eski', '8-K', '{diger}', '2026-10-01', null, 'x')")
    cagri = []

    def getir(ua, u):
        cagri.append((ua, u)); return (200, J) if "320193" in u else (404, None)
    simdi = dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.timezone.utc)
    a = S.saatlik(k, simdi, "Ad eposta", getir)
    b = S.saatlik(k, simdi, "Ad eposta", getir)
    k.execute("select instrument_id, count(*) from pg_temp.sirket_bildirim group by 1 order by 1")
    kontrol(a == (3, 1, 6) and b == (3, 1, 0) and k.fetchall() == [(10, 3), (11, 3)], f"ayni sirket bir kez okunur, tekrar yazilmaz, eski silinir {a} {b}")
    kontrol(len(cagri) == 4 and cagri[0][1].endswith("CIK0000320193.json"), "sirket basina tek istek")
    c.rollback(); c.close()
print(f"{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

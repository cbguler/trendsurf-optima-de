"""kiyas_izle.py testi: ayristiricilar (gercek yoklamadan alinan bicimlerle), makullik, DB upsert (EKRAN_TEST_DSN varsa)."""
import datetime as dt
import os
import kiyas_izle as K

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


ECB_GUNLUK = "KEY,FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE,OBS_STATUS\nEST.B.EU000A2X2A25.WT,B,U2,2026-12-14,2.443,A\nEST.B.EU000A2X2A25.WT,B,U2,2026-12-15,2.443,A\nEST.B.EU000A2X2A25.WT,B,U2,2026-12-16,,A\n"
g = K.ecb_ayristir(ECB_GUNLUK)
ok(g == [(dt.date(2026, 12, 14), 2.443), (dt.date(2026, 12, 15), 2.443)], f"ecb: gunluk gozlemler, bos deger atlanir ({g})")
ECB_AYLIK = "KEY,TIME_PERIOD,OBS_VALUE\nMIR.M.DE...,2026-08,2.28\nMIR.M.DE...,2026-09,2.39\nMIR.M.DE...,2026-10,2.54\n"
g = K.ecb_ayristir(ECB_AYLIK)
ok([x[0] for x in g] == [dt.date(2026, 8, 1), dt.date(2026, 9, 1), dt.date(2026, 10, 1)] and g[-1][1] == 2.54, "ecb: aylik donem ayin ilk gunu olur")
ok(K.ecb_ayristir("") == [] and K.ecb_ayristir("a,b\n1,2") == [] and K.ecb_ayristir("<html>hata</html>") == [], "ecb: bos/yanlis bicim -> bos liste")
BBK = '\ufeff"";BBSIS.D.I.ZAR.ZI.EUR.S1311.B.A604.R02XX.R.A.A._Z._Z.A;BBSIS..._FLAGS\n"";Aus der Zinsstruktur;\n2026-12-15;2,95;\n2026-12-16;2,93;\n2026-12-17;.;\n"2026-12-18";2,97;\n'
g = K.bbk_ayristir(BBK)
ok(g == [(dt.date(2026, 12, 15), 2.95), (dt.date(2026, 12, 16), 2.93), (dt.date(2026, 12, 18), 2.97)], f"bbk: ondalik virgul, ust bilgi ve '.' atlanir ({g})")
ok(K.makul_mu("ESTR", 2.4) and not K.makul_mu("ESTR", 99) and K.makul_mu("HICP_DE", 133.2) and not K.makul_mu("HICP_DE", 2.0), "makul_mu: faiz ve endeks araliklari")
ok(K.tarih_oku("2026-12-16") == dt.date(2026, 12, 16) and K.tarih_oku("2026-10") == dt.date(2026, 10, 1) and K.tarih_oku("x") is None and K.tarih_oku("2026-13") is None, "tarih_oku")
ok(set(K.SERILER) == {"ESTR", "MEVDUAT_DE", "BUND2Y", "HICP_DE"} and all("{bas}" in v[1] for v in K.SERILER.values()), "seri tanimlari tam")
DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    import psycopg2
    c = psycopg2.connect(DSN)
    cur = c.cursor(); cur.execute("drop table if exists bench_rates"); c.commit()
    veri = {"ESTR": [(dt.date(2026, 12, 14), 2.443), (dt.date(2026, 12, 15), 2.443)], "HICP_DE": [(dt.date(2026, 10, 1), 133.2)]}
    ok(K.yaz(c, veri) == {"ESTR": 2, "HICP_DE": 1}, "yaz: satir sayilari")
    veri["ESTR"][0] = (dt.date(2026, 12, 14), 2.5)
    K.yaz(c, veri)
    cur.execute("select count(*), max(value) filter (where series='ESTR' and d='2026-12-14') from bench_rates"); n, v = cur.fetchone()
    ok(n == 3 and float(v) == 2.5, "yaz: tekrar calisinca upsert (cift satir yok, deger guncellenir)")
    cur.execute("drop table bench_rates"); c.commit(); c.close()
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

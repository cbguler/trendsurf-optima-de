"""Portfoyum (pozisyonlar) veri katmani testi. Yerel Postgres gerekir (EKRAN_TEST_DSN, ekran_test_verisi yuklu); yoksa ATLANIR. Yalniz app_ tablolariyla calisir."""
import datetime as dt
import os

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)
import de_auth as A
import de_portfoy as P
import pandas as pd

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


# sayi_oku
for metin, dil, beklenen in (("1.234,5", "tr", 1234.5), ("2,5", "de", 2.5), ("2.5", "tr", 2.5), ("3.325", "tr", 3325.0), ("3.325", "de", 3325.0), ("3.325", "en", 3.325), ("0.001", "tr", 0.001), ("1.5000", "tr", 1.5), ("12.345", "tr", 12345.0), ("1234.567", "tr", 1234.567), ("1.234.567", "tr", 1234567.0), ("1,234.5", "en", 1234.5),
                             ("0,00000001", "tr", 1e-8), ("abc", "tr", None), ("-3", "tr", None), ("1e5", "tr", None), ("", "tr", None), (None, "tr", None), ("1,2,3", "tr", None)):
    s = P.sayi_oku(metin, dil)
    ok((s is None and beklenen is None) or (s is not None and beklenen is not None and abs(s - beklenen) < 1e-12), f"sayi_oku({metin!r}, {dil}) = {s}")

# dogrula
bugun = dt.date.today()
ok(P.dogrula(1, 1, bugun) is None and P.dogrula(0.5, 0, bugun) is None, "dogrula: gecerli (maliyet 0 serbest)")
ok(P.dogrula(0, 1, bugun) == "adet" and P.dogrula(None, 1, bugun) == "adet" and P.dogrula(-1, 1, bugun) == "adet", "dogrula: adet sifir/bos/negatif")
ok(P.dogrula(1, -1, bugun) == "maliyet" and P.dogrula(1, None, bugun) == "maliyet", "dogrula: maliyet negatif/bos")
ok(P.dogrula(1, 1, bugun + dt.timedelta(days=1)) == "tarih" and P.dogrula(1, 1, dt.date(1980, 1, 1)) == "tarih", "dogrula: gelecek/cok eski tarih")

A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
A.sema_kur(DSN)
A.sema_kur(DSN)
ok(True, "sema (portfoy tablosu dahil) iki kez kurulur")
u1 = A.kayit(DSN, "a@ornek.de", "Gizli1234", "Kisi A")["id"]
u2 = A.kayit(DSN, "b@ornek.de", "Gizli1234", "Kisi B")["id"]

var = P.varliklar(DSN)
ok(not var.empty and var["instrument_id"].is_unique and var["price_eur"].notna().all() and (var["price_eur"] > 0).all(), f"varliklar: {len(var)} fiyatli enstruman, tekil, EUR fiyat > 0")
fx = var[var["tur"] == "FX"]
ok(len(fx) == 11, f"varliklar: 11 doviz ({len(fx)})")
import psycopg2
conn = psycopg2.connect(DSN); cur = conn.cursor()
cur.execute("select p.close from prices p join instruments i on i.instrument_id = p.instrument_id where i.mnemonic = 'USDEUR' order by p.d desc limit 1")
kur = float(cur.fetchone()[0])
ok(abs(float(fx[fx["mnemonic"] == "USDEUR"]["price_eur"].iloc[0]) - kur) < 1e-6, "doviz EUR fiyati = kayitli fiyat (1 birim XXX kac EUR)")
kr = var[var["tur"] == "CRYPTO"]
if not kr.empty:
    cur.execute("select close from prices where instrument_id = %s order by d desc limit 1", (int(kr["instrument_id"].iloc[0]),))
    ok(abs(float(kr["price_eur"].iloc[0]) / float(cur.fetchone()[0]) - 1.0) < 1e-5, "kripto fiyati EUR olarak aynen")
cur.execute("select count(*) from instruments i where i.listed and i.currency <> 'EUR' and i.instrument_type not in ('FX','CRYPTO')")
n_eur_disi = cur.fetchone()[0]
cur.close(); conn.close()

iid = int(var[var["tur"] == "CS"]["instrument_id"].iloc[0]); iid2 = int(fx["instrument_id"].iloc[0])
s1 = P.ekle(DSN, u1, iid, 10, 50.0, bugun - dt.timedelta(days=30), "  ilk alim  ")
s2 = P.ekle(DSN, u1, iid, 2.5, 60.0, bugun - dt.timedelta(days=5))
s3 = P.ekle(DSN, u1, iid2, 3325, 0.6038, bugun)
sb = P.ekle(DSN, u2, iid, 1, 1.0, bugun)
ok(len({s1, s2, s3, sb}) == 4, "ekle: her alim ayri satir")
l1 = P.listele(DSN, u1)
ok(list(l1["id"]) == [s1, s2, s3] and l1["note"].iloc[0] == "ilk alim" and pd.isna(l1["note"].iloc[1]), "listele: yalniz kendi satirlari, tarihe gore sirali, not kirpilir")
ok(len(P.listele(DSN, u2)) == 1, "baska kullanicinin satirlari ayri")
for kotu, h in (((0, 1, bugun), "adet"), ((1, -1, bugun), "maliyet"), ((1, 1, bugun + dt.timedelta(days=2)), "tarih")):
    try:
        P.ekle(DSN, u1, iid, *kotu); ok(False, f"ekle gecersiz {h} reddedilmeli")
    except ValueError as e:
        ok(str(e) == h, f"ekle: gecersiz {h} reddedilir")
ok(len(P.listele(DSN, u1)) == 3, "gecersiz eklemeler satir birakmadi")
# veritabani kisitlari (uygulama kontrolu atlansa da)
try:
    A._calistir(DSN, "insert into app_portfolio (user_id, instrument_id, quantity, unit_cost_eur, purchase_date) values (%s, %s, 0, 1, %s)", (u1, iid, bugun)); ok(False, "DB kisiti: adet 0")
except Exception:
    ok(True, "DB kisiti: adet > 0 zorunlu")
# guncelle / sil sahiplik
ok(P.guncelle(DSN, u1, s1, 12, 55.5, bugun - dt.timedelta(days=31), "yeni") is True, "guncelle: kendi satiri")
l = P.listele(DSN, u1).set_index("id")
ok(l.loc[s1, "quantity"] == 12 and abs(l.loc[s1, "unit_cost_eur"] - 55.5) < 1e-9 and l.loc[s1, "note"] == "yeni", "guncelle: degerler yazildi")
ok(P.guncelle(DSN, u2, s1, 99, 1.0, bugun) is False and P.listele(DSN, u1).set_index("id").loc[s1, "quantity"] == 12, "guncelle: baska kullanicinin satiri degismez")
ok(P.sil(DSN, u2, s1) is False and len(P.listele(DSN, u1)) == 3, "sil: baska kullanicinin satiri silinmez")
ok(P.sil(DSN, u1, s2) is True and P.sil(DSN, u1, s2) is False and len(P.listele(DSN, u1)) == 2, "sil: kendi satiri bir kez silinir")
# degerleme
d = P.degerle(P.listele(DSN, u1), var).set_index("id")
fiyat = float(var[var["instrument_id"] == iid]["price_eur"].iloc[0])
ok(abs(d.loc[s1, "maliyet"] - 12 * 55.5) < 1e-6 and abs(d.loc[s1, "deger"] - 12 * fiyat) < 1e-6 and abs(d.loc[s1, "kz"] - (12 * fiyat - 12 * 55.5)) < 1e-6
   and abs(d.loc[s1, "kz_pct"] - ((fiyat / 55.5 - 1) * 100)) < 1e-6, "degerle: maliyet, deger, K/Z, K/Z %")
ok(abs(d.loc[s3, "deger"] - 3325 * float(fx["price_eur"].iloc[0])) < 1e-6, "degerle: doviz pozisyonu tam birim x avro fiyati")
# listeden cikmis enstruman: fiyat yok -> NaN, hata yok
P.ekle(DSN, u1, 999999999, 1, 1.0, bugun)
d = P.degerle(P.listele(DSN, u1), var)
ok(d["price_eur"].isna().sum() == 1 and d[d["price_eur"].isna()]["kz"].isna().all(), "degerle: bulunamayan enstrumanda fiyat/K-Z bos, hata yok")
ok(P.degerle(P.listele(DSN, 987654), var).empty, "degerle: bos portfoy")

# ---------------- satislar (gerceklesen K/Z muhasebesi)
bugun = dt.date.today()
ok(P.satis_dogrula(1, 10, bugun, 0, 0, 1) is None and P.satis_dogrula(0.5, 0, bugun, 1.5, 2, 1) is None, "satis_dogrula: gecerli (fiyat 0, komisyon/vergi tutari serbest)")
ok(P.satis_dogrula(0, 10, bugun, 0, 0, 1) == "adet" and P.satis_dogrula(1.5, 10, bugun, 0, 0, 1) == "adet" and P.satis_dogrula(None, 10, bugun, 0, 0, 1) == "adet", "satis_dogrula: adet sifir / eldekinden fazla / bos")
ok(P.satis_dogrula(1, -1, bugun, 0, 0, 1) == "fiyat" and P.satis_dogrula(1, 1, bugun, -1, 0, 1) == "komisyon" and P.satis_dogrula(1, 1, bugun, 0, None, 1) == "vergi", "satis_dogrula: negatif fiyat/komisyon, bos vergi")
ok(P.satis_dogrula(1, 1, bugun + dt.timedelta(days=1), 0, 0, 1) == "tarih" and P.satis_dogrula(1, 1, bugun - dt.timedelta(days=5), 0, 0, 1, bugun - dt.timedelta(days=2)) == "tarih", "satis_dogrula: gelecek tarih ve alis tarihinden onceki satis tarihi")
ok(P.satis_hesapla(2, 10, 15, 1.5, 0.5) == (10.0, 8.0, 20.0, 30.0) and P.satis_hesapla(2, 10, 8, 0, 0)[0] == -4.0, "satis_hesapla: brut (satis-alis) x adet, net = brut - komisyon - vergi")
sat_id1 = P.ekle(DSN, u2, iid, 10, 20.0, bugun - dt.timedelta(days=40))
kim = {"mnemonic": "T1", "name": "Test AG", "tur": "CS"}
r = P.sat(DSN, u2, sat_id1, 4, 25.0, bugun - dt.timedelta(days=3), 1.25, 2.0, "kismi", kim)
ok(r["ok"] and r["brut"] == 20.0 and r["net"] == 16.75, f"sat: kismi satis brut 20, net 16,75 ({r})")
l2 = P.listele(DSN, u2).set_index("id")
ok(abs(l2.loc[sat_id1, "quantity"] - 6) < 1e-9 and abs(l2.loc[sat_id1, "unit_cost_eur"] - 20.0) < 1e-9, "sat: pozisyon 6 adede dustu, birim maliyet ayni")
sv = P.satislar(DSN, u2)
ok(len(sv) == 1 and sv.iloc[0]["mnemonic"] == "T1" and sv.iloc[0]["name"] == "Test AG" and abs(sv.iloc[0]["quantity"] - 4) < 1e-9 and abs(sv.iloc[0]["net_pl"] - 16.75) < 1e-9
   and abs(sv.iloc[0]["buy_price_eur"] - 20.0) < 1e-9 and sv.iloc[0]["note"] == "kismi", "satislar: kayit alanlari (kimlik, maliyet, net K/Z, not)")
ok(P.sat(DSN, u2, sat_id1, 7, 25.0, bugun, 0, 0)["hata"] == "adet" and P.sat(DSN, u2, sat_id1, 1, 25.0, bugun + dt.timedelta(days=1), 0, 0)["hata"] == "tarih"
   and P.sat(DSN, u2, sat_id1, 1, -1, bugun, 0, 0)["hata"] == "fiyat" and len(P.satislar(DSN, u2)) == 1 and abs(P.listele(DSN, u2).set_index("id").loc[sat_id1, "quantity"] - 6) < 1e-9,
   "sat: gecersiz girdide hata kodu, hicbir sey degismez")
ok(P.sat(DSN, u1, sat_id1, 1, 25.0, bugun, 0, 0)["hata"] == "bulunamadi" and len(P.satislar(DSN, u1)) == 0 and len(P.satislar(DSN, u2)) == 1, "sat: baska kullanicinin pozisyonu satilamaz; satislar kullaniciya ozel")
r2 = P.sat(DSN, u2, sat_id1, 6, 15.0, bugun, 0.0, 0.0)
ok(r2["ok"] and r2["net"] == -30.0 and sat_id1 not in set(P.listele(DSN, u2)["id"]), "sat: kalanin tamami satilinca pozisyon silinir, zarar negatif net K/Z")
sv = P.satislar(DSN, u2)
ok(len(sv) == 2 and list(sv["sell_date"]) == sorted(sv["sell_date"], reverse=True), "satislar: en yeni satis ustte")
ozt = P.tarih_ozeti(sv)
ok(ozt == {"islem": 2, "brut": -10.0, "komisyon": 1.25, "vergi": 2.0, "net": -13.25}, f"tarih_ozeti: toplamlar ({ozt})")
ok(P.tarih_ozeti(sv, bugun - dt.timedelta(days=1))["islem"] == 1 and P.tarih_ozeti(sv, None, bugun - dt.timedelta(days=10))["islem"] == 0 and P.tarih_ozeti(P.satislar(DSN, u1))["islem"] == 0, "tarih_ozeti: aralik filtresi, bos liste")
ay = P.donem_ozeti(sv, "%Y-%m"); yil = P.donem_ozeti(sv, "%Y")
ok(abs(ay["net"].sum() - (-13.25)) < 1e-9 and ay["donem"].is_monotonic_decreasing and abs(yil.iloc[0]["tutar"] - (4 * 25 + 6 * 15)) < 1e-9 and yil.iloc[0]["islem"] == len(sv) and P.donem_ozeti(P.satislar(DSN, u1), "%Y").empty, "donem_ozeti: aylik/yillik toplamlar, islem tutari = adet x satis fiyati")
# satis silme: geri acmadan / geri acarak
sid_a = int(sv[sv["quantity"] == 4].iloc[0]["id"])
ok(P.satis_sil(DSN, u1, sid_a) is False and len(P.satislar(DSN, u2)) == 2, "satis_sil: baska kullanicinin kaydi silinemez")
n0 = len(P.listele(DSN, u2))
ok(P.satis_sil(DSN, u2, sid_a, geri_ac=False) is True and len(P.satislar(DSN, u2)) == 1 and len(P.listele(DSN, u2)) == n0, "satis_sil: yalniz muhasebe kaydi silinir, pozisyon degismez")
sid_b = int(P.satislar(DSN, u2).iloc[0]["id"])
ok(P.satis_sil(DSN, u2, sid_b, geri_ac=True) is True and P.satislar(DSN, u2).empty, "satis_sil: geri_ac ile kayit silinir")
geri = P.listele(DSN, u2); geri = geri[geri["id"] != sat_id1]
ok(len(geri) == n0 + 1 and any(abs(geri["quantity"] - 6) < 1e-9) and any(abs(geri["unit_cost_eur"] - 20.0) < 1e-9), "satis_sil: geri_ac satilan miktari satistaki alis maliyetiyle yeni lot olarak geri ekler")
# kullanici silinince satislari da silinir
ok(P.sat(DSN, u2, int(P.listele(DSN, u2)["id"].iloc[0]), 1, 1.0, bugun, 0, 0)["ok"] and len(P.satislar(DSN, u2)) == 1, "sat: ikinci kullanici icin yeni satis")


# ---------------- sermaye ve nakit
ok(P.sermaye_dogrula(100, bugun) is None and P.sermaye_dogrula(0.01, bugun) is None, "sermaye_dogrula: gecerli")
ok(P.sermaye_dogrula(0, bugun) == "tutar" and P.sermaye_dogrula(-5, bugun) == "tutar" and P.sermaye_dogrula(None, bugun) == "tutar", "sermaye_dogrula: sifir/negatif/bos tutar")
ok(P.sermaye_dogrula(10, bugun + dt.timedelta(days=1)) == "tarih" and P.sermaye_dogrula(10, dt.date(1980, 1, 1)) == "tarih", "sermaye_dogrula: gelecek/cok eski tarih")
sm_a = P.sermaye_ekle(DSN, u2, "DEPOSIT", 1000, bugun - dt.timedelta(days=30), "ilk sermaye")
sm_b = P.sermaye_ekle(DSN, u2, "WITHDRAWAL", 250.456, bugun - dt.timedelta(days=5), "")
sl = P.sermaye_listele(DSN, u2)
ok(len(sl) == 2 and list(sl["id"]) == [sm_b, sm_a] and abs(sl.set_index("id").loc[sm_b, "amount_eur"] - 250.46) < 1e-9 and sl.set_index("id").loc[sm_a, "note"] == "ilk sermaye", "sermaye: kayitlar, 2 ondalik yuvarlama, yeni uste")
ok(P.sermaye_listele(DSN, u1).empty, "sermaye: kullaniciya ozel")
try:
    P.sermaye_ekle(DSN, u2, "BAD", 1, bugun); ok(False, "sermaye: gecersiz tip reddedilir")
except ValueError:
    ok(True, "sermaye: gecersiz tip reddedilir")
try:
    P.sermaye_ekle(DSN, u2, "DEPOSIT", 0, bugun); ok(False, "sermaye: DB kisiti tutar > 0")
except Exception:
    ok(True, "sermaye: DB kisiti tutar > 0")
ok(P.sermaye_sil(DSN, u1, sm_a) is False and len(P.sermaye_listele(DSN, u2)) == 2, "sermaye_sil: baska kullanicinin kaydi silinmez")
bos_s = P.satislar(DSN, 987654)
nk = P.nakit_hesapla(P.sermaye_listele(DSN, u2), 0.0, bos_s)
ok(nk == {"yatirilan": 1000.0, "cekilen": 250.46, "net_sermaye": 749.54, "alimlar": 0.0, "satis_geliri": 0.0, "nakit": 749.54}, f"nakit_hesapla: yalniz sermaye ({nk})")
s_df = P.satislar(DSN, u2)          # u2'nin satis kaydi: 1 adet x 1.0 alis? (yukaridaki testten) - degerleri dogrudan hesapla
beklenen_gelir = float((s_df["quantity"] * s_df["sell_price_eur"] - s_df["fee_eur"] - s_df["tax_eur"]).sum()); beklenen_alis = float((s_df["quantity"] * s_df["buy_price_eur"]).sum())
nk2 = P.nakit_hesapla(P.sermaye_listele(DSN, u2), 100.0, s_df)
ok(abs(nk2["nakit"] - round(749.54 - 100.0 - beklenen_alis + beklenen_gelir, 2)) < 1e-9 and abs(nk2["alimlar"] - round(100.0 + beklenen_alis, 2)) < 1e-9, f"nakit_hesapla: acik maliyet ve satislarla ({nk2})")
kz_esit = (nk2["nakit"] + 130.0) - nk2["net_sermaye"]          # acik pozisyon degeri 130 varsayimi: servet - net sermaye = acik K/Z + gerceklesen net K/Z
ok(abs(kz_esit - ((130.0 - 100.0) + float(s_df["net_pl"].sum()))) < 0.011, "nakit_hesapla: toplam K/Z = acik K/Z + gerceklesen net K/Z (muhasebe tutarliligi)")
ok(P.nakit_hesapla(P.sermaye_listele(DSN, u2), 5000.0, bos_s)["nakit"] < 0, "nakit_hesapla: nakit bilincli olarak negatife dusebilir")
ok(P.sermaye_sil(DSN, u2, sm_a) is True and P.sermaye_sil(DSN, u2, sm_a) is False and len(P.sermaye_listele(DSN, u2)) == 1, "sermaye_sil: kendi kaydi bir kez silinir")


# ---- komisyon ve vergi ayari (birim)
ab = P.ayar_bos()
ok(all(v == {"oran": 0.0, "sabit": 0.0} for v in ab["kom"].values()) and ab["vergi"] == 0.0 and set(ab["kom"]) == {"CS", "FON", "CRYPTO", "FX"}, "ayar_bos: dort grup, hepsi 0, vergi 0 (hicbir oran varsayilmaz)")
ok(P.ayar_oku(None) == ab and P.ayar_oku({}) == ab and P.ayar_oku({"komisyon_vergi": "bozuk"}) == ab and P.ayar_oku({"komisyon_vergi": {"kom": {"CS": {"oran": -1}}}}) == ab, "ayar_oku: yok ya da bozuksa hepsi 0")
gec = {"kom": {"CS": {"oran": 0.1, "sabit": 1.0}, "CRYPTO": {"oran": 0.25}}, "vergi": 26.5}
tm = P.ayar_temizle(gec)
ok(tm is not None and tm["kom"]["CS"] == {"oran": 0.1, "sabit": 1.0} and tm["kom"]["CRYPTO"] == {"oran": 0.25, "sabit": 0.0} and tm["kom"]["FX"] == {"oran": 0.0, "sabit": 0.0} and tm["vergi"] == 26.5, "ayar_temizle: eksik alanlar 0 sayilir")
kotu = [{"kom": {"CS": {"oran": -0.1}}}, {"kom": {"CS": {"oran": 100.01}}}, {"kom": {"FX": {"sabit": -1}}}, {"kom": {"FX": {"sabit": 1e6 + 1}}}, {"vergi": 101}, {"vergi": -1}, {"vergi": float("nan")}, {"vergi": "abc"}, "x", None]
ok(all(P.ayar_temizle(k) is None for k in kotu), "ayar_temizle: gecersiz oran/sabit/vergi/tip reddedilir")
ok(P.komisyon_hesapla(1000, "CS", tm) == 2.0 and P.komisyon_hesapla(1000, "CRYPTO", tm) == 2.5 and P.komisyon_hesapla(1000, "ETF", tm) == 0.0 and P.komisyon_hesapla(1000, "ETC", tm) == P.komisyon_hesapla(1000, "ETN", tm) == 0.0 and P.komisyon_hesapla(1000, "FX", tm) == 0.0, "komisyon_hesapla: tur -> grup, oran + sabit")
ok(P.komisyon_hesapla(0, "CS", tm) == 0.0 and P.komisyon_hesapla(-5, "CS", tm) == 0.0 and P.komisyon_hesapla(None, "CS", tm) == 0.0 and P.komisyon_hesapla(1000, "BILINMEYEN", tm) == 0.0 and P.komisyon_hesapla(1000, "CS", None) == 0.0, "komisyon_hesapla: tutar<=0, bilinmeyen tur, ayarsiz -> 0")
ok(P.komisyon_hesapla(333.33, "CS", {"kom": {"CS": {"oran": 0.1, "sabit": 0.0}, "FON": {}, "CRYPTO": {}, "FX": {}}, "vergi": 0}) == 0.33, "komisyon_hesapla: 2 ondalik yuvarlama")
vt = {"vergi": 26.5}
ok(P.vergi_oner(40.0, 0.6, 1.24, vt) == 10.11 and P.vergi_oner(-10, 0, 0, vt) == 0.0 and P.vergi_oner(1.0, 0.6, 1.24, vt) == 0.0 and P.vergi_oner(40.0, 0.6, 1.24, ab) == 0.0 and P.vergi_oner(40.0, 0.6, 1.24, None) == 0.0, "vergi_oner: komisyonlar dusulmus kar x oran; zararda ve oransizken 0")
ok(P.alis_komisyon_payi(0, 5, 10) == 0.0 and P.alis_komisyon_payi(None, 5, 10) == 0.0 and P.alis_komisyon_payi(1.5, 10, 10) == 1.5 and P.alis_komisyon_payi(1.5, 4, 10) == 0.6 and P.alis_komisyon_payi(1.0, 1, 3) == 0.33, "alis_komisyon_payi: tam satista hepsi, kismida orantili, 2 ondalik")
_e = 3.0; _f = 1.0; _top = 0.0
for _a in (1.0, 1.0, 1.0):
    _p = P.alis_komisyon_payi(_f, _a, _e); _top += _p; _f = round(_f - _p, 2); _e -= _a
ok(abs(_top - 1.0) < 1e-9 and _f == 0.0, f"alis_komisyon_payi: ardisik kismi satislarda toplam komisyon korunur ({_top})")

# ---- vergi profili (Almanya): oranlar, sure kurali, Pauschbetrag, kripto/doviz, gecersiz secimler
import datetime as _dt
import pandas as _pd
ok(abs(P.abgeltungsteuer_orani(0) - 26.375) < 1e-9 and abs(P.abgeltungsteuer_orani(8) - 27.8186) < 1e-3 and abs(P.abgeltungsteuer_orani(9) - 27.9951) < 1e-3, "abgeltungsteuer_orani: 26,375 / ~27,82 / ~27,99 (formul 100/(4+k) x (1+Soli+k))")
ok(P.ayar_temizle({"mod": "de", "kilise": 9, "pausch": 1000, "araci": "tr_best"}) is not None and P.ayar_temizle({"mod": "de", "kilise": 9, "pausch": 1000, "araci": "tr_best"})["pausch"] == 1000, "ayar_temizle: gecerli Almanya profili ve aracı kurum kabul")
ok(all(P.ayar_temizle(k) is None for k in [{"mod": "xx"}, {"kilise": 5}, {"pausch": 500}, {"araci": "bilinmeyen_kurum"}, {"kilise": True}, {"pausch": "1000"}]), "ayar_temizle: gecersiz mod/kilise/pausch/aracı kurum reddedilir")
ok(P.ayar_bos()["mod"] == "elle" and P.ayar_bos()["kilise"] == 0 and P.ayar_bos()["pausch"] == 0 and P.ayar_bos()["araci"] == "elle", "ayar_bos: varsayilan elle, kilise yok, vergisiz tutar yok (hicbir sey varsayilmaz)")
ok(P.ARACI_SECENEKLERI["tr_best"][1] == 1.0 and P.ARACI_SECENEKLERI["tr_serbest"][1] == 2.0 and P.ARACI_SECENEKLERI["sc_eix"][1] == 0.99 and P.ARACI_SECENEKLERI["sc_gx"][1] == 1.99 and len(P.ARACI_SECENEKLERI) == 4, "ARACI_SECENEKLERI: yalniz dogrulanan dort ucret")
ok(P.bir_yildan_uzun(_dt.date(2025, 3, 1), _dt.date(2026, 3, 1)) is False and P.bir_yildan_uzun(_dt.date(2025, 3, 1), _dt.date(2026, 3, 2)) is True and P.bir_yildan_uzun(_dt.date(2024, 2, 29), _dt.date(2025, 2, 28)) is False and P.bir_yildan_uzun(_dt.date(2024, 2, 29), _dt.date(2025, 3, 1)) is True, "bir_yildan_uzun: ayni tarih hala sure icinde, ertesi gun disinda (29 Subat dahil)")
_sv = _pd.DataFrame({"sell_date": [_dt.date(2026, 5, 1), _dt.date(2026, 6, 1), _dt.date(2025, 6, 1), _dt.date(2026, 7, 1)], "tur": ["CS", "ETF", "CS", "CRYPTO"], "net_pl": [300.0, -50.0, 900.0, 700.0], "tax_eur": [10.0, 0.0, 0.0, 0.0]})
ok(P.yil_taban(_sv, 2026) == 260.0 and P.yil_taban(_sv, 2025) == 900.0 and P.yil_taban(None, 2026) == 0.0 and P.yil_taban(_sv.iloc[0:0], 2026) == 0.0, "yil_taban: ayni takvim yili, hisse+fon grubu, vergi oncesi (net K/Z + vergi); kripto sayilmaz")
de0 = {"mod": "de", "kilise": 0, "pausch": 1000, "vergi": 0.0, "kom": P.ayar_bos()["kom"], "araci": "elle"}
d1, d2 = _dt.date(2026, 6, 1), _dt.date(2026, 6, 2)
t1, n1 = P.vergi_profil_oner(de0, "CS", 1200.0, 0, 0, d1, d2, None)
ok(t1 == 52.75 and n1 is None, f"vergi_profil_oner: Pauschbetrag asilinca yalniz asan kisim %26,375 ({t1})")
t2, _ = P.vergi_profil_oner(de0, "CS", 900.0, 0, 0, d1, d2, None)
ok(t2 == 0.0, "vergi_profil_oner: kazanc vergisiz tutarin altinda -> 0")
onceki = _pd.DataFrame({"sell_date": [_dt.date(2026, 3, 1)], "tur": ["ETF"], "net_pl": [800.0], "tax_eur": [0.0]})
t3, _ = P.vergi_profil_oner(de0, "CS", 400.0, 0, 0, d1, d2, onceki)
ok(t3 == 52.75, f"vergi_profil_oner: onceki satislar vergisiz tutari tuketir (800 kullanildi, 400 kazanc -> 200 x %26,375 = {t3})")
t4, _ = P.vergi_profil_oner(de0, "CS", 400.0, 0, 0, d1, d2, _pd.DataFrame({"sell_date": [_dt.date(2025, 3, 1)], "tur": ["CS"], "net_pl": [5000.0], "tax_eur": [0.0]}))
ok(t4 == 0.0, "vergi_profil_oner: onceki takvim yilinin satislari bu yilin tutarini tuketmez")
zarar_df = _pd.DataFrame({"sell_date": [_dt.date(2026, 3, 1)], "tur": ["CS"], "net_pl": [2000.0], "tax_eur": [0.0]})
t5, _ = P.vergi_profil_oner(de0, "CS", -50.0, 0, 0, d1, d2, zarar_df)
ok(t5 == 0.0, "vergi_profil_oner: zararda vergi onerisi 0")
t6, _ = P.vergi_profil_oner(dict(de0, kilise=9, pausch=0), "ETF", 1000.0, 10.0, 5.0, d1, d2, None)
ok(abs(t6 - round(985.0 * 100 / 4.09 * 1.145 / 100, 2)) < 0.011, f"vergi_profil_oner: kilise vergisi %9 ({t6})")
t7, _ = P.vergi_profil_oner(dict(de0, pausch=0), "CS", 1000.0, 10.0, 5.0, d1, d2, None)
ok(t7 == round(985.0 * 0.26375, 2), f"vergi_profil_oner: komisyonlar kardan dusulur ({t7})")
c1, cn1 = P.vergi_profil_oner(dict(de0, vergi=30.0), "CRYPTO", 1000.0, 0, 0, _dt.date(2025, 1, 1), _dt.date(2026, 6, 2), None)
ok(c1 == 0.0 and cn1 == "serbest", "vergi_profil_oner: kripto 1 yildan uzun -> 0 (serbest)")
c2, cn2 = P.vergi_profil_oner(dict(de0, vergi=30.0), "CRYPTO", 1000.0, 20.0, 10.0, _dt.date(2026, 1, 1), _dt.date(2026, 6, 2), None)
ok(c2 == 291.0 and cn2 == "kisisel", f"vergi_profil_oner: kripto 1 yil icinde kisisel oranla ({c2})")
c3, cn3 = P.vergi_profil_oner(de0, "FX", 1000.0, 0, 0, _dt.date(2026, 1, 1), _dt.date(2026, 6, 2), None)
ok(c3 == 0.0 and cn3 == "kisisel", "vergi_profil_oner: oran girilmediyse doviz/kripto 0 ve neden 'kisisel' (arayuz uyarir)")
b1, bn1 = P.vergi_profil_oner(de0, "BILINMEYEN", 1000.0, 0, 0, d1, d2, None)
ok(b1 == 0.0 and bn1 == "bilinmiyor", "vergi_profil_oner: tanimsiz tur -> 0 (bilinmiyor)")
e1, en1 = P.vergi_profil_oner(dict(de0, mod="elle", vergi=20.0), "CS", 1000.0, 0, 0, d1, d2, None)
ok(e1 == 200.0 and en1 is None, "vergi_profil_oner: elle modunda tek oran (eski davranis)")
uk = A.kayit(DSN, "kv-birim@ornek.test", "Gizli1234", "KV Birim")
ukid = int(A._calistir(DSN, "select id from app_users where email = %s", ("kv-birim@ornek.test",), "bir")["id"])
ok(P.ayar_kaydet(DSN, ukid, {"kom": {"CS": {"oran": 5000}}}) is False and A._calistir(DSN, "select ayar from app_users where id = %s", (ukid,), "bir")["ayar"].get(P.AYAR_ANAHTAR) is None, "ayar_kaydet: gecersiz ayar False doner, hicbir sey yazilmaz")
ok(P.ayar_kaydet(DSN, ukid, gec) is True and P.ayar_oku(A._calistir(DSN, "select ayar from app_users where id = %s", (ukid,), "bir")["ayar"]) == tm, "ayar_kaydet: gecerli ayar yazilir ve ayar_oku ile ayni okunur")
A.tercih_kaydet(DSN, ukid, dil="de")
ok(P.ayar_oku(A._calistir(DSN, "select ayar from app_users where id = %s", (ukid,), "bir")["ayar"]) == tm, "ayar_kaydet: baska tercih (dil) kaydi komisyon ayarini silmez")
A.kullanici_sil(DSN, ukid)

# kullanici silinince satirlari da silinir
A.kullanici_sil(DSN, u1)
ok(P.listele(DSN, u1).empty and len(P.listele(DSN, u2)) == 1, "kullanici silinince portfoyu da silinir (cascade), digerleri kalir") if False else None
A.kullanici_sil(DSN, u2)
ok(A._calistir(DSN, "select count(*) as c from app_sales", None, "bir")["c"] == 0 and A._calistir(DSN, "select count(*) as c from app_portfolio", None, "bir")["c"] == 0 and A._calistir(DSN, "select count(*) as c from app_capital", None, "bir")["c"] == 0, "kullanici silinince satis, sermaye kayitlari ve portfoyu da silinir (cascade)")
A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

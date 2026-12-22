"""haber_kalip.py testleri: saf eslestirme + tohum butunlugu + yerel Postgres'te (ayri sema) kuyruk akisi. EKRAN_TEST_DSN yoksa DB kismi ATLANIR."""
import datetime as dt
import os

import haber_kalip as K

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


def anahtarlar(baslik, dil, ozet="", d=None):
    return {kk for kk, _ in K.eslesenler(d if d is not None else D, baslik, ozet, dil)}


# ---- normalize ----
kontrol(K.normalize("  Ad-Hoc-Mitteilung \n der  EZB ") == "ad hoc mitteilung der ezb", "normalize: kucuk harf, tire bosluk, bosluk tekleme")
kontrol(K.normalize("Maßnahmen") == "massnahmen", "normalize: casefold ß -> ss")
kontrol(K.normalize("Moody\u2019s") == "moody's" and K.normalize(None) == "", "normalize: tipografik kesme isareti, bos girdi")

# ---- tohum butunlugu ----
anah = [k["kalip_key"] for k in K.TOHUM]
kontrol(len(anah) == len(set(anah)) == 9, f"tohum: 9 benzersiz kalip ({len(anah)})")
kontrol(all(k["yon_ipucu"] in K.YONLER for k in K.TOHUM), "tohum: yon_ipucu gecerli")
kontrol(all(k["kelimeler"].get("de") and k["kelimeler"].get("en") for k in K.TOHUM), "tohum: her kalipta Almanca ve Ingilizce kelime var")
kontrol(all(len(set(map(K.normalize, v))) == len(v) for k in K.TOHUM for v in k["kelimeler"].values()), "tohum: bir kalip/dil icinde tekrar eden kelime yok")
kontrol(all(k.get("aciklama") and k.get("dayanak") for k in K.TOHUM), "tohum: her kalibin aciklamasi ve dayanagi var")
yonler = {k["kalip_key"]: k["yon_ipucu"] for k in K.TOHUM}
kontrol(yonler["yonetici_alim"] == "olumlu" and yonler["yonetici_satim"] == "olumsuz" and yonler["kredi_notu_dusurme"] == "olumsuz" and yonler["aciga_satis_yasagi"] == "olumsuz",
        "tohum: literaturde tutarli yonu olan turler olumlu/olumsuz")
kontrol(yonler["ezb_faiz"] == "belirsiz" and yonler["enerji_petrol"] == "belirsiz" and yonler["ad_hoc_duyuru"] == "belirsiz" and yonler["kripto_duzenleme"] == "belirsiz",
        "tohum: yonu basliktan cikarilamayan turler belirsiz")
kontrol(not any("puan" in k or "etki" in k for k in K.TOHUM), "tohum: etki puani tohumlanmaz (siddeti kullanici secer)")

D = K.derle(K.TOHUM)
kontrol(set(D) == set(anah), "derle: tum tohum kaliplari derlenir")
kontrol(K.derle([{"kalip_key": "x", "ad": "x", "kelimeler": {"de": [], "en": ["  "]}}]) == {}, "derle: kelimesiz kalip atlanir")

# ---- eslestirme: dil kapisi ve kelime siniri ----
kontrol(anahtarlar("Das war ein guter Tag an der Börse", "de") == set(), "eslesme: Almanca 'war' (= was) jeopolitik sayilmaz (dil kapisi)")
kontrol("jeopolitik" in anahtarlar("War in Ukraine escalates", "en"), "eslesme: Ingilizce 'war' jeopolitik")
kontrol(anahtarlar("Regulator issues warning to banks", "en") == set(), "eslesme: Ingilizce 'warning' icindeki 'war' eslesmez (kelime siniri)")
kontrol("jeopolitik" in anahtarlar("Wars and sanctions weigh on markets", "en"), "eslesme: Ingilizce cogul eki ('wars')")
kontrol("jeopolitik" in anahtarlar("Kriegsangst drückt den Dax", "de"), "eslesme: Almanca bilesik sozcuk kok olarak ('Kriegsangst')")
kontrol(anahtarlar("Ölpreise steigen", "de") == {"enerji_petrol"}, "eslesme: Almanca ek ve umlaut ('Ölpreise')")
kontrol(anahtarlar("Krieg treibt den Ölpreis", "de") == {"jeopolitik", "enerji_petrol"}, "eslesme: bir haber birden fazla kalibe eslesir")
kontrol(anahtarlar("Dax schließt freundlich", "de") == set(), "eslesme: ilgisiz haber eslesmez")
kontrol(anahtarlar("Stiftung Trias: Du kriegst das Haus, ich die Miete", "de") == set(), "eslesme: '=krieg' tam sozcuk, 'kriegst' (gunluk dil) jeopolitik sayilmaz")
kontrol(all("jeopolitik" in anahtarlar(b, "de") for b in ("Der Krieg in der Ukraine", "Ukraine-Krieg: Sanktionen verschärft", "Kriegsangst an den Märkten", "Handelskrieg eskaliert")),
        "eslesme: Krieg, Ukraine-Krieg, Kriegs-, Handelskrieg jeopolitik")
kontrol(anahtarlar("EZB-Aufseherin warnt vor IT-Angriffen auf Banken", "de") == set() and anahtarlar("Cyber-attacks on banks rise", "en") == set(), "eslesme: siber saldiri jeopolitik sayilmaz")
kontrol(anahtarlar("EZB wählt Design der neuen Euro-Banknoten aus", "de") == set() and anahtarlar("ECB wage tracker at 2.7% in 2027", "en") == set(),
        "eslesme: yalniz 'EZB'/'ECB' gecmesi ezb_faiz sayilmaz (merkez bankasi yayinlarinin her haberi eslesmesin)")
kontrol(anahtarlar("EZB-Rat hebt Leitzinsen an", "de") == {"ezb_faiz"} and "ezb_faiz" in anahtarlar("Monetary policy decisions", "en"), "eslesme: faiz karari basliklari ezb_faiz")
kontrol("jeopolitik" in anahtarlar("Drone attack hits oil terminal", "en") and "jeopolitik" in anahtarlar("Russian missile strike", "en"), "eslesme: Ingilizce drone attack / missile strike")
kontrol(anahtarlar("Starship-Rakete von SpaceX startet erneut", "de") == set() and anahtarlar("Telekom baut Rechenzentrum auf US-Militärkaserne", "de") == set() and anahtarlar("Erneute Eskalation in Berlin: Polizisten verletzt", "de") == set(),
        "eslesme: SpaceX roketi, kisla ve polis olayi jeopolitik sayilmaz")
kontrol("jeopolitik" in anahtarlar("Raketenbeschuss auf Charkiw", "de") and "jeopolitik" in anahtarlar("Israel startet Militärschlag", "de"), "eslesme: Raketenbeschuss, Militaerschlag jeopolitik")
kontrol(anahtarlar("Titel", "de", ozet="Die EZB hebt den Leitzins an") == {"ezb_faiz"}, "eslesme: ozet de taranir")
kontrol(anahtarlar("Ad-hoc-Mitteilung: Gewinnwarnung bei Konzern", "de") == {"ad_hoc_duyuru"}, "eslesme: 'Ad-hoc' tireli yazim")
kontrol(anahtarlar("Moody's stuft Frankreich herab", "de") == {"kredi_notu_dusurme"}, "eslesme: Moody's (kesme isaretli)")
kontrol("kredi_notu_dusurme" in anahtarlar("S&P Global Ratings downgrades Italy", "en"), "eslesme: S&P Global Ratings / downgrade")
kontrol("aciga_satis_yasagi" in anahtarlar("BaFin verbietet Leerverkäufe", "de") and "aciga_satis_yasagi" in anahtarlar("Leerverkaufsverbot verlängert", "de"),
        "eslesme: Leerverkauf ve Leerverkäufe")
kontrol("aciga_satis_yasagi" in anahtarlar("Short-selling ban extended", "en"), "eslesme: Ingilizce tireli 'short-selling ban'")
kontrol("kripto_duzenleme" in anahtarlar("Krypto-Regulierung: EU zieht die Zügel an", "de") and "kripto_duzenleme" in anahtarlar("Kryptoregulierung kommt", "de"),
        "eslesme: Krypto-Regulierung tireli ve bitisik")
kontrol(anahtarlar("Vorstandschef kauft Aktien für zwei Millionen Euro", "de") == {"yonetici_alim"}, "eslesme: 'Vorstandschef kauft' yalniz alim")
kontrol(anahtarlar("Vorstand verkauft Aktien nach Rekordhoch", "de") == {"yonetici_satim"}, "eslesme: 'Vorstand verkauft' yalniz satim (kauft/verkauft karismaz)")
kontrol(anahtarlar("CEO sells shares ahead of results", "en") == {"yonetici_satim"} and anahtarlar("CEO buys shares worth $2m", "en") == {"yonetici_alim"},
        "eslesme: Ingilizce CEO sells / buys")
kontrol(anahtarlar("Insider buying lifts shares", "en") == {"yonetici_alim"}, "eslesme: 'insider buying'")
bulunan = dict(K.eslesenler(D, "EZB-Rat hebt Leitzinsen an", "", "de"))
kontrol(bulunan == {"ezb_faiz": ["leitzinsen"]}, f"eslesme: eslesen kelimeler doner ({bulunan})")
kontrol(K.eslesenler(D, "Titel", "Zusammenfassung", "fr") == [] and K.eslesenler(D, "Titel", "x", "tr") == [], "eslesme: kelimesi olmayan dilde (fr, tr) eslesme yok")
kontrol(K.eslesenler({}, "Krieg", "", "de") == [], "eslesme: kalip yoksa (fail-safe) hicbir sey eslesmez")

# ---- tara / rapor ----
t0 = dt.datetime(2026, 12, 21, 12, 0, tzinfo=dt.timezone.utc)
maddeler = [
    ("https://ex.de/1", "Handelsblatt", "de", t0, "Krieg treibt den Ölpreis", ""),
    ("https://ex.de/2", "BBC Business", "en", t0, "Oil prices jump as war escalates", "Brent crude rises"),
    ("https://ex.de/3", "Spiegel", "de", t0, "Dax schließt freundlich", ""),
]
ts = K.tara(maddeler, D)
kontrol(sorted((t[0], t[1]) for t in ts) == sorted([("jeopolitik", "https://ex.de/1"), ("enerji_petrol", "https://ex.de/1"), ("jeopolitik", "https://ex.de/2"), ("enerji_petrol", "https://ex.de/2")]),
        f"tara: dogru (kalip, url) ciftleri ({len(ts)} tespit)")
kontrol(all(len(t) == 6 and t[5] == t0 for t in ts), "tara: satir bicimi (kalip, url, kaynak, baslik, eslesen, yayin)")
r = K.rapor_satirlari(ts, D)
kontrol(len(r) >= len(D) and any("jeopolitik" in x and "2 madde" in x for x in r) and any("Handelsblatt" in x for x in r), "rapor_satirlari: kalip basina sayi ve ornek baslik")

# ---- guvenli_uygula: hata haber akisini durdurmaz ----
class Bozuk:
    def execute(self, *a, **k): raise RuntimeError("veritabani yok")
kontrol(K.guvenli_uygula(Bozuk(), maddeler, t0) is None, "guvenli_uygula: veritabani hatasi yakalanir, None doner, firlatmaz")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil (DB testleri)")
else:
    import psycopg2
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("drop schema if exists kaliptest cascade")
    cur.execute("create schema kaliptest")
    cur.execute("set search_path to kaliptest")
    s = K.uygula(cur, maddeler, t0)
    kontrol(s == (9, 9, 4, 4, 0), f"uygula: ilk kurulumda 9 kalip tohumlanir, 4 tespit yazilir ({s})")
    cur.execute("select count(*) from haber_kaliplari")
    kk = cur.fetchone()[0]
    cur.execute("select count(*) from haber_kalip_kelime")
    kel = cur.fetchone()[0]
    beklenen_kelime = sum(len(v) for k in K.TOHUM for v in k["kelimeler"].values())
    kontrol(kk == 9 and kel == beklenen_kelime, f"uygula: kalip ve kelime satirlari tohumla ayni ({kk}, {kel}/{beklenen_kelime})")
    s2 = K.uygula(cur, maddeler, t0)
    kontrol(s2 == (0, 9, 4, 0, 0), f"uygula: ikinci tur tohumlamaz, ayni tespitleri tekrar yazmaz ({s2})")
    cur.execute("select durum, count(*) from haber_tespit group by durum")
    kontrol(cur.fetchall() == [("bekliyor", 4)], "kuyruk: yeni tespitler 'bekliyor' durumunda")
    # yeni haber yalniz yeni satir ekler
    s3 = K.uygula(cur, maddeler + [("https://ex.de/4", "FAZ", "de", t0, "Vorstand verkauft Aktien", "")], t0)
    kontrol(s3[3] == 1, f"kuyruk: yeni haber yalniz 1 yeni satir ekler ({s3[3]})")
    # pasif kalip taranmaz
    cur.execute("update haber_kaliplari set aktif = false where kalip_key = 'jeopolitik'")
    s4 = K.uygula(cur, [("https://ex.de/5", "BBC", "en", t0, "War escalates", "")], t0)
    kontrol(s4[1] == 8 and s4[2] == 0, f"pasif kalip: yuklenmez ve eslesmez ({s4})")
    cur.execute("update haber_kaliplari set aktif = true where kalip_key = 'jeopolitik'")
    # yonetici kelime ekleme: tohumlama doluyken tohumun ustune yazilmaz
    cur.execute("insert into haber_kalip_kelime (kalip_key, dil, kelime) values ('jeopolitik', 'de', 'blockade')")
    s5 = K.uygula(cur, [("https://ex.de/6", "Spiegel", "de", t0, "Blockade der Häfen", "")], t0)
    kontrol(s5[0] == 0 and s5[3] == 1, f"yonetici duzenlemesi: eklenen kelime hemen eslesir, tohum ustune yazmaz ({s5})")
    # kelime gecisi: onceden (eski kelimelerle) tohumlanmis veritabani
    cur.execute("create schema kaliptest2"); cur.execute("set search_path to kaliptest2")
    cur.execute(K.SEMA_SQL); K.tohumla(cur)
    for d_, ks in K.JEO_YENI.items():
        cur.execute("delete from haber_kalip_kelime where kalip_key = 'jeopolitik' and dil = %s and kelime = any(%s)", (d_, ks))
    for d_, ks in K.JEO_ESKI.items():
        for k_ in ks:
            cur.execute("insert into haber_kalip_kelime (kalip_key, dil, kelime) values ('jeopolitik', %s, %s)", (d_, k_))
    eskiler = [("https://ex.de/r1", "Welt", "de", t0, "SpaceX-Raketenmanöver geglückt", ""), ("https://ex.de/r2", "n-tv", "de", t0, "Umbau der US-Militärkaserne", ""),
               ("https://ex.de/r3", "BBC", "en", t0, "War escalates", "")]
    ilk = K.tespitleri_yaz(cur, K.tara(eskiler, K.derle(K.kaliplari_yukle(cur))))
    cur.execute("update haber_tespit set durum = 'reddedildi' where haber_url = 'https://ex.de/r2'")
    g1 = K.kelime_gecisi(cur)
    cur.execute("select haber_url from haber_tespit order by 1")
    kontrol(ilk == 3 and g1 == (5, 1) and [r[0] for r in cur.fetchall()] == ["https://ex.de/r2", "https://ex.de/r3"], f"kelime gecisi: 5 genis kelime kalkar, yalniz yanlis BEKLEYEN tespit silinir, karara baglanan korunur ({ilk}, {g1})")
    cur.execute("select count(*) from haber_kalip_kelime")
    kontrol(cur.fetchone()[0] == beklenen_kelime, "kelime gecisi: sonuc tohumla ayni kelime sayisi")
    cur.execute("insert into haber_kalip_kelime (kalip_key, dil, kelime) values ('jeopolitik', 'de', 'rakete')")
    kontrol(K.kelime_gecisi(cur) == (0, 0), "kelime gecisi: ikinci calistirma etkisiz, sonradan elle eklenen kelime silinmez")
    cur.execute("drop schema kaliptest2 cascade"); cur.execute("set search_path to kaliptest")
    # eski bekleyenler silinir, onaylanan korunur
    eski = t0 - dt.timedelta(days=K.TESPIT_SAKLAMA_GUN + 1)
    cur.execute("update haber_tespit set tespit_zamani = %s where haber_url in ('https://ex.de/1', 'https://ex.de/2')", (eski,))
    cur.execute("update haber_tespit set durum = 'onaylandi' where haber_url = 'https://ex.de/1' and kalip_key = 'jeopolitik'")
    silinen = K.eski_tespitleri_sil(cur, t0)
    cur.execute("select count(*) from haber_tespit where haber_url = 'https://ex.de/1' and durum = 'onaylandi'")
    korunan = cur.fetchone()[0]
    kontrol(silinen == 3 and korunan == 1, f"temizlik: eski 'bekliyor' silinir (3), 'onaylandi' korunur ({silinen}, {korunan})")
    # kalip silinince kelime ve tespit zincirleme silinir
    cur.execute("delete from haber_kaliplari where kalip_key = 'enerji_petrol'")
    cur.execute("select (select count(*) from haber_kalip_kelime where kalip_key = 'enerji_petrol'), (select count(*) from haber_tespit where kalip_key = 'enerji_petrol')")
    kontrol(cur.fetchone() == (0, 0), "cascade: kalip silinince kelime ve tespit satirlari da silinir")
    # gecersiz yon reddedilir
    try:
        cur.execute("insert into haber_kaliplari (kalip_key, ad, yon_ipucu) values ('x', 'x', 'belki')")
        kontrol(False, "sema: gecersiz yon_ipucu reddedilmeli")
    except psycopg2.errors.CheckViolation:
        kontrol(True, "sema: gecersiz yon_ipucu reddedilir")
    cur.execute("drop schema kaliptest cascade")

print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

"""haber_dogrula.py testleri: saf fonksiyonlar + yerel Postgres'te (ayri sema) dogrulama akisi, sahte Gemini ile (ag yok). EKRAN_TEST_DSN yoksa DB kismi ATLANIR."""
import datetime as dt
import json
import os

import haber_dogrula as D
import haber_izle as H
import haber_kalip as K

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


simdi = dt.datetime(2026, 12, 22, 9, 0, tzinfo=dt.timezone.utc)


def h(kaynak, baslik="", ozet="", dil="de", ajans=None):
    return {"kaynak": kaynak, "baslik": baslik, "ozet": ozet, "dil": dil, "ajans": ajans}


# ---- ajans ve benzerlik ----
kontrol(D.ajans_bul("X", "Berlin (dpa/AFX) - Text") == "dpa" and D.ajans_bul("X", "FRANKFURT (dpa-AFX) - T") == "dpa" and D.ajans_bul("X", "(Reuters) - Oil") == "reuters", "ajans: dpa, dpa-AFX, Reuters")
kontrol(D.ajans_bul("Die Kapazitaet der PA", "apart sdafg") is None and D.ajans_bul("Papa", "") is None, "ajans: sozcuk ici harfler ajans sayilmaz")
kontrol(D.ajans_bul("X", "", "https://www.tagesspiegel.de/wirtschaft/dpa-x-1.html") == "dpa", "ajans: adresten dpa")
A = "Die Europäische Zentralbank erhöht den Leitzins überraschend um einen Viertelpunkt auf 2,75 Prozent"
kontrol(D.benzer(A, A + " wie erwartet") == 1.0 and D.benzer(A, "Bundesregierung beschließt neues Rentenpaket nach langem Streit in Berlin") < 0.2 and D.benzer("Kurz", "Kurz") == 0.0, "benzerlik: kopya, farkli, kisa metin")

# ---- bagimsizlik ----
kontrol(D.bagimsizlik([h("Spiegel Wirtschaft"), h("Manager Magazin Finanzen"), h("taz Oekonomie")]) == (2, False), "bagimsizlik: ayni sahip tek kaynak")
kontrol(D.bagimsizlik([h("Spiegel Wirtschaft", ajans="dpa"), h("taz Oekonomie", ajans="dpa"), h("NZZ Wirtschaft", ajans="dpa")]) == (1, False), "bagimsizlik: ayni ajans tek kaynak")
kontrol(D.bagimsizlik([h("Spiegel Wirtschaft", A), h("taz Oekonomie", A), h("NZZ Wirtschaft", "EZB strafft: Notenbank hebt Zinsen trotz schwacher Konjunktur weiter an")]) == (2, False), "bagimsizlik: ayni metin tek kaynak")
kontrol(D.bagimsizlik([h("Spiegel Wirtschaft"), h("Bild"), h("NPR Business"), h("Euronews"), h("Handelsblatt Finanzen")]) == (1, False), "bagimsizlik: sayilmayan kaynaklar esigi doldurmaz")
kontrol(D.bagimsizlik([h("EZB Basin")]) == (0, True), "bagimsizlik: resmi kaynak isaretlenir")

# ---- cumle denetimi ----
kontrol(D.cumle_denetle("Faiz 2,75'e çıktı.", "Zins auf 2.75 Prozent") == "Faiz 2,75'e çıktı.", "cumle: sayi haberde var (2,75 = 2.75)")
kontrol(D.cumle_denetle("Faiz 25 baz puan arttı.", "Zins auf 2,75 Prozent") is None and D.cumle_denetle("", "x") is None and D.cumle_denetle(None, "x") is None, "cumle: haberde olmayan sayi veya bos cumle atilir")

# ---- cevap cozumleme ----
ts = [{"n": 1, "kalip_key": "ezb_faiz", "kaynak": "taz Oekonomie", "baslik": A, "ozet": ""}, {"n": 2, "kalip_key": "jeopolitik", "kaynak": "NZZ Wirtschaft", "baslik": "Krieg", "ozet": ""},
      {"n": 3, "kalip_key": "ezb_faiz", "kaynak": "SRF Wirtschaft", "baslik": A, "ozet": ""}]
ol = [{"id": 7, "kalip_key": "jeopolitik", "tanim": "x"}]
olay = {"id": "N1", "category": "ezb_faiz", "label": "ECB raises rate", "severity": "high", "tr": "AMB faizi 2,75'e çıkardı.", "de": "EZB erhöht auf 9,99.", "en": "ECB raises to 2.75."}
s, y = D.cevabi_cozumle({"items": [{"n": 1, "match": True, "event": "N1"}, {"n": 2, "match": True, "event": "E7", "reverse": True, "reason": "ateskes"}, {"n": 3, "match": True, "event": "N1"}, {"n": 9, "match": True, "event": "N1"}], "events": [olay]}, ts, ol)
kontrol(s[1]["olay"] == ("N", "N1") and s[2] == {"uygun": True, "olay": ("E", 7), "ters": True, "gerekce": "ateskes"} and set(s) == {1, 2, 3}, "cevap: yeni ve bilinen olay, bilinmeyen satir numarasi atilir")
kontrol(y["N1"]["cumle_tr"] and y["N1"]["cumle_de"] is None and y["N1"]["siddet"] == "yuksek" and y["N1"]["n"] == [1, 3], "cevap: uydurma sayili Almanca cumle atilir, digerleri kalir")
s, y = D.cevabi_cozumle({"items": [{"n": 1, "match": True, "event": "E7"}, {"n": 2, "match": "yes", "event": "E7"}, {"n": 3, "match": True, "event": "N4"}]}, ts, ol)
kontrol(s == {} and y == {}, "cevap: yanlis kategorideki olay, gecersiz match ve tanimsiz etiket cevapsiz sayilir")
kontrol(D.cevabi_cozumle({"items": "x", "events": {"N1": 1}}, ts, ol) == ({}, {}), "cevap: bozuk yapi hata firlatmaz")


class Y:
    def __init__(self, veri=None, kod=200, ham=None):
        self.status_code, self._v = kod, {"candidates": [{"content": {"parts": [{"text": ham if ham is not None else json.dumps(veri)}]}}]}

    def json(self): return self._v


def _patla(*a, **k): raise TimeoutError("anahtar-gizli")


kontrol(D.gemini_json("x", "k", lambda *a, **k: Y(kod=429)) == (None, "HTTP 429") and D.gemini_json("x", "k", lambda *a, **k: Y(ham="[1"))[1].startswith("gecersiz")
        and D.gemini_json("x", "k", _patla) == (None, "TimeoutError"), "gemini: 429, bozuk JSON ve zaman asimi yakalanir")
_sira = [Y(kod=503), Y({"items": []})]
_hep = []
kontrol(D.gemini_json("x", "k", lambda *a, **k: _sira.pop(0), 0) == ({"items": []}, None) and D.gemini_json("x", "k", lambda *a, **k: _hep.append(1) or Y(kod=503), 0) == (None, "HTTP 503") and len(_hep) == 2,
        "gemini: 503'te bir kez yeniden denenir, ikinci 503'te birakilir")
kontrol(D.gemini_json("x", "k", lambda *a, **k: Y(ham='```json\n{"items": []}\n```'))[0] == {"items": []}, "gemini: kod blogu icindeki JSON okunur")
kontrol(D.kota_gunu(dt.datetime(2026, 12, 22, 7, 59, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 21) and D.kota_gunu(dt.datetime(2026, 12, 22, 8, 0, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 22), "kota gunu: Pasifik gece yarisi")
kontrol(D.GUNLUK_BUTCE == 120 and not {"Bild", "Handelsblatt Finanzen", "Euronews"} & set(D._AI_KAYNAK) and "EZB Basin" in D._AI_KAYNAK, "butce 120; baslik kaynaklari yapay zekaya gitmez")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil (DB testleri)")
else:
    import psycopg2
    from psycopg2.extras import execute_values
    conn = psycopg2.connect(DSN); conn.autocommit = True
    cur = conn.cursor()
    cur.execute("drop schema if exists dogrulatest cascade"); cur.execute("create schema dogrulatest"); cur.execute("set search_path to dogrulatest")
    cur.execute(H.SEMA_SQL); cur.execute(K.SEMA_SQL); K.tohumla(cur)

    def ekle(satirlar):
        """[(url, kaynak, baslik, ozet, kalip, saat once)]"""
        execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary) values %s",
                       [(u, k, "de", simdi - dt.timedelta(hours=s), simdi, b, o) for u, k, b, o, _kk, s in satirlar])
        K.tespitleri_yaz(cur, [(kk, u, k, b, "x", simdi - dt.timedelta(hours=s)) for u, k, b, _o, kk, s in satirlar])

    cagrilar = []

    def sahte(secici):
        def istek(url, headers, json, timeout):
            cagrilar.append(json["contents"][0]["parts"][0]["text"])
            return secici(cagrilar[-1])
        return istek

    def tek_olay(metin):                                                                          # 'faiz' gecen her satir ayni olay; bilinen olay varsa ona baglar, digerleri elenir
        import re
        bilinen = re.search(r"^(E\d+) \(ezb_faiz\)", metin, re.M)
        satir = re.findall(r"^\[(\d+)\] category=(\w+)[^\n]*\n\s+title: ([^\n]*)", metin, re.M)
        return Y({"items": [{"n": int(a), "match": "Leitzins" in b, "event": bilinen.group(1) if bilinen else "N1"} for a, _k, b in satir], "events": [{**olay, "de": "EZB erhöht."}]})

    ekle([("u1", "taz Oekonomie", A, "", "ezb_faiz", 1), ("u2", "Spiegel Wirtschaft", "Leitzins steigt: Notenbank reagiert auf hartnäckige Teuerung", "2,75", "ezb_faiz", 2),
          ("u3", "Bild", "Leitzins!", "", "ezb_faiz", 1), ("u4", "NZZ Wirtschaft", "Kommentar zur Geldpolitik", "", "ezb_faiz", 3), ("u5", "SRF Wirtschaft", "Leitzins alt", "", "ezb_faiz", 60)])
    kontrol(D.dogrula(cur, simdi, None)["butce"].endswith("GEMINI_API_KEY yok") and not cagrilar, "anahtar yok: cagri yapilmaz, tespit reddedilmez")
    r = D.dogrula(cur, simdi, "k", sahte(tek_olay))
    kontrol((r["uygun"], r["elendi"], r["yeni_olay"], r["dogrulanan"]) == (2, 1, 1, 0) and len(cagrilar) == 1, f"akis: 2 uygun, 1 elenen, 1 olay, 2 kaynakla DOGRULANMAZ ({r})")
    cur.execute("select haber_url, ai_durum from haber_tespit order by 1")
    kontrol(cur.fetchall() == [("u1", "uygun"), ("u2", "uygun"), ("u3", "atlandi"), ("u4", "elendi"), ("u5", "atlandi")], "akis: baslik kaynagi ve 48 saatten eski haber atlanir")
    cur.execute("select yon, bagimsiz, dogrulandi, durum, cumle_tr is not null from haber_olay")
    kontrol(cur.fetchall() == [("belirsiz", 2, False, "bekliyor", True)], "olay: yon kalibin literatur ipucundan (ezb_faiz belirsiz)")
    kontrol(D.dogrula(cur, simdi, "k", sahte(tek_olay))["uygun"] == 0 and len(cagrilar) == 1, "ikinci tur: bekleyen yoksa cagri yapilmaz")
    ekle([("u6", "Manager Magazin Finanzen", "Leitzins rauf, Anleger ratlos: Folgen für Sparer und Depots", "", "ezb_faiz", 0)])
    D.dogrula(cur, simdi, "k", sahte(tek_olay))
    cur.execute("select count(*), max(bagimsiz), bool_or(dogrulandi) from haber_olay")
    kontrol(cur.fetchone() == (1, 2, False), "ayni sahip: Manager Magazin, Spiegel'in yaninda yeni kaynak sayilmaz; bilinen olaya baglanir")
    ekle([("u7", "Die Presse Wirtschaft", "Währungshüter überraschen Märkte mit höherem Leitzins in Frankfurt", "", "ezb_faiz", 0)])
    r = D.dogrula(cur, simdi, "k", sahte(tek_olay))
    cur.execute("select bagimsiz, dogrulandi, dogrulama_zamani = %s from haber_olay", (simdi,))
    kontrol(cur.fetchone() == (3, True, True) and r["dogrulanan"] == 1, "ucuncu bagimsiz kaynak: olay dogrulanir")
    # resmi kaynak tek basina
    cur.execute("delete from haber_olay")
    ekle([("u8", "EZB Basin", "Leitzins Beschluss", "", "ezb_faiz", 0)])
    D.dogrula(cur, simdi, "k", sahte(tek_olay))
    cur.execute("select bagimsiz, resmi, dogrulandi from haber_olay")
    kontrol(cur.fetchall() == [(0, True, True)], "resmi kaynak: tek basina dogrular")
    # ters yon
    ekle([("u9", "NZZ Wirtschaft", "Waffenstillstand vereinbart", "", "jeopolitik", 0)])
    D.dogrula(cur, simdi, "k", sahte(lambda m: Y({"items": [{"n": 1, "match": True, "reverse": True, "event": "N1"}], "events": [{**olay, "category": "jeopolitik"}]})))
    cur.execute("select yon from haber_olay where kalip_key = 'jeopolitik'")
    kontrol(cur.fetchall() == [("belirsiz",)], "ters olay (ateskes): olumsuz ipucu uygulanmaz, yon belirsiz")
    # hata: tespit reddedilmez
    ekle([("u10", "NZZ Wirtschaft", "Leitzins neu", "", "ezb_faiz", 0)])
    r = D.dogrula(cur, simdi, "k", sahte(lambda m: Y(kod=429)))
    cur.execute("select ai_durum, ai_deneme from haber_tespit where haber_url = 'u10'")
    kontrol(cur.fetchone() == (None, 0) and "HTTP 429" in r["butce"] and "1 hata" in r["butce"], f"429: tespit beklemede kalir, deneme hakki yanmaz ({r['butce']})")
    for _ in range(3):
        D.dogrula(cur, simdi, "k", sahte(lambda m: Y(ham="bozuk")))
    D.dogrula(cur, simdi, "k", sahte(lambda m: Y(ham="bozuk")))
    cur.execute("select ai_durum, ai_deneme from haber_tespit where haber_url = 'u10'")
    kontrol(cur.fetchone() == ("atlandi", 3), "gecersiz cevap: 3 denemeden sonra atlanir (sonsuz dongu yok)")
    # butce ve parti
    once = len(cagrilar)
    ekle([(f"p{i}", "NZZ Wirtschaft", f"Kommentar {i}", "", "ezb_faiz", 0) for i in range(50)])
    D.dogrula(cur, simdi, "k", sahte(tek_olay))
    kontrol(len(cagrilar) - once == 3, "tur basina en cok 3 cagri")
    cur.execute("update haber_ai_sayac set cagri = 119 where tur = 'dogrulama'")
    once = len(cagrilar)
    r = D.dogrula(cur, simdi, "k", sahte(tek_olay))
    kontrol(len(cagrilar) - once == 1 and D.dogrula(cur, simdi, "k", sahte(tek_olay))["butce"].startswith("120/120"), f"butce: 120. cagridan sonra durur ({r['butce']})")
    b = D.Butce(cur, "ceviri", 2, simdi)
    kontrol([b.al(), b.al(), b.al()] == [True, True, False] and "2/2" in b.ozet(), "ceviri butcesi ayri sayilir")
    b2 = D.Butce(cur, "ceviri", 5, simdi)
    kontrol(H.gemini_toplu([("u", "b", "")], "tr", "k", lambda *a, **k: Y(kod=429), b2) == {} and b2.al() is False, "ceviri: 429'dan sonra bu turda Gemini'ye yeniden gidilmez")
    # fail-safe ve 30 gun
    cur.execute("select id from haber_olay limit 1")
    cur.execute("update haber_olay set son_yayin = %s", (simdi - dt.timedelta(days=31),))
    cur.execute("update haber_olay set durum = 'onaylandi' where kalip_key = 'jeopolitik'")
    D.dogrula(cur, simdi, None)
    cur.execute("select kalip_key from haber_olay")
    kontrol(cur.fetchall() == [("jeopolitik",)], "temizlik: 30 gunden eski bekleyen olay silinir, onaylanan korunur")
    cur.execute("drop schema dogrulatest cascade")


class Bozuk:
    def execute(self, *a): raise RuntimeError("veritabani yok")


kontrol(D.guvenli_dogrula(Bozuk(), simdi, "k") is None, "fail-safe: veritabani hatasi haber akisini durdurmaz")
print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

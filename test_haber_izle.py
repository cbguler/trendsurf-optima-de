"""haber_izle.py testleri: saf fonksiyonlar + yerel Postgres'te (ayri sema) ceviri akisi. EKRAN_TEST_DSN yoksa DB kismi ATLANIR."""
import datetime as dt
import os

import feedparser

import haber_izle as H

n = ok = 0


def kontrol(kosul, ad):
    global n, ok
    n += 1
    ok += bool(kosul)
    print(("TAMAM  " if kosul else "HATA   ") + ad)


simdi = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
kontrol(H.temizle("  <p>Merhaba &amp; <b>dunya</b></p>\n\n iki  ") == "Merhaba & dunya iki", "temizle: etiket, varlik kodu ve bosluk")
uz = H.temizle("kelime " * 100, 50)
kontrol(len(uz) <= 53 and uz.endswith("...") and not uz[:-3].endswith(" "), f"temizle: kelime sinirinda keser ({uz!r})")
kontrol(H.temizle(None) == "" and H.temizle("") == "", "temizle: bos girdi")

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
<item><title>Yeni haber &amp; baslik</title><link>https://ex.de/a</link><description>&lt;p&gt;Ozet &lt;b&gt;metni&lt;/b&gt;&lt;/p&gt;</description><pubDate>Thu, 17 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Ayni link tekrar</title><link>https://ex.de/a</link><pubDate>Thu, 17 Dec 2026 10:01:00 GMT</pubDate></item>
<item><title>Eski haber</title><link>https://ex.de/old</link><pubDate>Mon, 01 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Tarihsiz haber</title><link>https://ex.de/nodate</link></item>
<item><title>Gelecek tarihli</title><link>https://ex.de/future</link><pubDate>Fri, 18 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Linksiz</title><pubDate>Thu, 17 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Basligi ozetle ayni</title><link>https://ex.de/same</link><description>Basligi ozetle ayni</description><pubDate>Thu, 17 Dec 2026 09:00:00 GMT</pubDate></item>
</channel></rss>"""
m = H.maddeleri_cikar(feedparser.parse(RSS), "Kaynak", "de", simdi, 7)
kontrol([x[0] for x in m] == ["https://ex.de/a", "https://ex.de/same"], f"maddeleri_cikar: yinelenen, eski, tarihsiz, gelecek tarihli ve linksiz atlanir ({[x[0] for x in m]})")
kontrol(m[0][4] == "Yeni haber & baslik" and m[0][5] == "Ozet metni" and m[0][3] == dt.datetime(2026, 12, 17, 10, 0, tzinfo=dt.timezone.utc), "maddeleri_cikar: baslik, ozet ve UTC zaman damgasi")
kontrol(m[1][5] == "", "maddeleri_cikar: ozet basligin aynisiysa bos")
kontrol(H.hedef_diller("de") == ["tr", "en"] and H.hedef_diller("en") == ["tr", "de"], "hedef_diller: kaynak dili haric iki dil")


class Sahte:
    def __init__(self, kaynak, hedef): self.k, self.h = kaynak, hedef
    def translate(self, metin):
        if "BOZUK" in metin:
            raise RuntimeError("TranslationNotFound")
        return f"[{self.k}>{self.h}] {metin}"


r = H.cevir_madde(Sahte, "de", "Titel", "Zusammenfassung")
kontrol(r == {"tr": ("[de>tr] Titel", "[de>tr] Zusammenfassung"), "en": ("[de>en] Titel", "[de>en] Zusammenfassung")}, "cevir_madde: Almanca -> tr ve en")
r = H.cevir_madde(Sahte, "en", "BOZUK baslik", "iyi ozet")
kontrol(r["tr"] == (None, "[en>tr] iyi ozet") and r["de"] == (None, "[en>de] iyi ozet"), "cevir_madde: bozuk baslik tek basina atlanir, ozet yine cevrilir")
r = H.cevir_madde(lambda k, h: (_ for _ in ()).throw(RuntimeError("yok")), "de", "x", "y")
kontrol(r == {"tr": (None, None), "en": (None, None)}, "cevir_madde: cevirici kurulamazsa her sey None, hata firlatmaz")

# ---- gemini_toplu ----
class SahteYanit:
    def __init__(self, kod, govde): self.status_code, self._g = kod, govde
    def json(self): return self._g


def _yanit(metin): return SahteYanit(200, {"candidates": [{"content": {"parts": [{"text": metin}]}}]})


gor = {}
def istek_iyi(url, headers=None, json=None, timeout=None):
    gor["anahtar_basliga"] = headers.get("x-goog-api-key"); gor["url"] = url; gor["istem"] = json["contents"][0]["parts"][0]["text"]
    return _yanit('```json\n{"t": {"1": {"title": "Baslik bir", "summary": "Ozet bir"}, "2": {"title": "Baslik iki", "summary": "uydurma ozet"}}}\n```')
r = H.gemini_toplu([("u1", "T1", "S1"), ("u2", "T2", "")], "tr", "ANAHTAR", istek_iyi)
kontrol(r == {"u1": ("Baslik bir", "Ozet bir"), "u2": ("Baslik iki", None)}, f"gemini_toplu: json ayristirilir, ozeti olmayana ozet uydurulmaz ({r})")
kontrol(gor["anahtar_basliga"] == "ANAHTAR" and "ANAHTAR" not in gor["url"] and "Turkish" in gor["istem"], "gemini_toplu: anahtar yalniz basliktadir (URL'de yok), hedef dil istemde")
kontrol(H.gemini_toplu([("u", "T", "")], "tr", "K", lambda *a, **k: SahteYanit(429, {})) == {}, "gemini_toplu: 429 -> bos")
kontrol(H.gemini_toplu([("u", "T", "")], "tr", "K", lambda *a, **k: _yanit("json degil")) == {}, "gemini_toplu: bozuk cevap -> bos")
kontrol(H.gemini_toplu([("u", "T", "")], "tr", "K", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ag"))) == {}, "gemini_toplu: ag hatasi -> bos")
kontrol(H.gemini_toplu([("u", "T", "")], "tr", None) == {} and H.gemini_toplu([], "tr", "K") == {}, "gemini_toplu: anahtar veya madde yoksa istek atilmaz")

# ---- kaynak listesi (dogrulanmis listeden) ----
from haber_kaynaklari import KAYNAKLAR as _DOG, YASAK_ULKELER
adlar = [k[0] for k in H.KAYNAKLAR]
kontrol(len(H.KAYNAKLAR) == len(_DOG) - 3 == 41 and len(set(adlar)) == 41, f"kaynak listesi: dogrulanmis listeden BaFin disinda 41 kaynak, tekrar yok ({len(H.KAYNAKLAR)})")
kontrol(not any(a.startswith("BaFin") for a in adlar) and "Zeit" not in adlar and "MarketWatch" not in adlar and "Investing.com DE" not in adlar, "kaynak listesi: BaFin kendi hattinda; Zeit ve Investing.com listede yok")
kontrol(all(k[3] in ("ozel", "kamu", "merkez", "kuresel") for k in H.KAYNAKLAR) and {k[3] for k in H.KAYNAKLAR} == {"ozel", "kamu", "merkez", "kuresel"}, "kaynak listesi: grup alani gecerli")
kontrol(set(H.BASLIK_KAYNAKLARI) == {"FAZ Wirtschaft", "Welt Wirtschaft", "n-tv Wirtschaft", "Bild", "Le Figaro Economie", "Le Monde Economie", "Franceinfo Economie", "BFM Business", "CNBC Markets", "RTE Business",
                                         "WDR Wirtschaft", "Der Standard Wirtschaft", "ORF News", "Euronews",
                                         "Handelsblatt Finanzen", "Tagesschau Wirtschaft", "DW Wirtschaft", "Sueddeutsche Wirtschaft", "BBC Business", "NPR Business", "Yle News"},
        f"kaynak listesi: 21 baslik-modu kaynagi ({sorted(H.BASLIK_KAYNAKLARI)})")
kontrol(all(k[4] in ("tam", "baslik") for k in H.KAYNAKLAR) and not any(_DOG_ulke in YASAK_ULKELER for _DOG_ulke in (k[3] for k in _DOG)), "kaynak listesi: mod gecerli; Yunanistan/Israil kokenli kaynak yok")
kontrol(all(v in adlar for v in H.ESKI_AD.values()) and not set(H.KALDIRILAN) & set(adlar), "kaynak gecisi: eski ad eslemesinin hedefleri listede, kaldirilanlar listede degil")

import io, unittest.mock as _mock
class _Yanit:
    status_code = 200
    content = b"""<rss version="2.0"><channel><item><title>Titel A</title><link>https://ex.de/a</link><description>Kurzfassung A</description><pubDate>Thu, 17 Dec 2026 11:00:00 +0000</pubDate></item></channel></rss>"""
with _mock.patch("requests.get", return_value=_Yanit()):
    _d1, _m1, _ = H.kaynagi_oku("X", "https://ex.de/feed", "de", simdi, 7)
    _d2, _m2, _ = H.kaynagi_oku("X", "https://ex.de/feed", "de", simdi, 7, "baslik")
kontrol(_m1[0][5] == "Kurzfassung A" and _m2[0][5] == "" and _m2[0][4] == "Titel A", f"baslik modu: ozet atilir, baslik ve baglanti kalir ({_m2[0][4]!r}, {_m2[0][5]!r})")

class _Dpa(_Yanit):
    content = b"""<rss version="2.0"><channel><item><title>Ajans</title><link>https://www.tagesspiegel.de/wirtschaft/dpa-ajans-metni-1.html</link><pubDate>Thu, 17 Dec 2026 11:00:00 +0000</pubDate></item>
    <item><title>Eigen</title><link>https://www.tagesspiegel.de/wirtschaft/eigener-text-2.html</link><pubDate>Thu, 17 Dec 2026 10:00:00 +0000</pubDate></item></channel></rss>"""
with _mock.patch("requests.get", return_value=_Dpa()):
    _d3, _m3, _ = H.kaynagi_oku("Tagesspiegel Wirtschaft", "https://ex.de/feed", "de", simdi, 7)
    _d4, _m4, _ = H.kaynagi_oku("X", "https://ex.de/feed", "de", simdi, 7)
kontrol([m[4] for m in _m3] == ["Eigen"] and len(_m4) == 2, "atlanan adres: Tagesspiegel'in dpa metinleri alinmaz, kendi haberi alinir; diger kaynaklar etkilenmez")

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil (DB testleri)")
else:
    import psycopg2
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("drop schema if exists haberlertest cascade")
    cur.execute("create schema haberlertest")
    cur.execute("set search_path to haberlertest")
    cur.execute(H.SEMA_SQL)
    from psycopg2.extras import execute_values
    satirlar = [(f"https://ex.de/{i}", "K", "de" if i % 2 == 0 else "en", simdi - dt.timedelta(minutes=i), simdi, f"Baslik {i}", f"Ozet {i}") for i in range(6)]
    satirlar.append(("https://ex.de/eski", "K", "de", simdi - dt.timedelta(days=3), simdi, "Eski", "x"))          # 2 gunden eski: cevrilmez
    satirlar.append(("https://ex.de/tr", "K", "tr", simdi, simdi, "Turkce", "x"))
    execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary) values %s", satirlar)
    denenen, alinan = H.cevir_bekleyenler(cur, simdi, 4, Sahte)
    kontrol(denenen == 4, f"ceviri akisi: limit 4 -> 4 madde denendi ({denenen})")
    cur.execute("select url, title_tr, title_de, title_en, summary_tr from news_feed order by published desc, url")
    d = {x[0]: x[1:] for x in cur.fetchall()}
    kontrol(d["https://ex.de/tr"] == (None, "[tr>de] Turkce", "[tr>en] Turkce", None), f"ceviri akisi: Turkce kaynak yalniz de ve en'e cevrilir ({d['https://ex.de/tr']})")
    kontrol(d["https://ex.de/0"] == ("[de>tr] Baslik 0", None, "[de>en] Baslik 0", "[de>tr] Ozet 0"), f"ceviri akisi: Almanca madde tr ve en alir ({d['https://ex.de/0']})")
    kontrol(d["https://ex.de/1"] == ("[en>tr] Baslik 1", "[en>de] Baslik 1", None, "[en>tr] Ozet 1"), f"ceviri akisi: Ingilizce madde tr ve de alir ({d['https://ex.de/1']})")
    kontrol(d["https://ex.de/5"] == (None, None, None, None), "ceviri akisi: limit disinda kalan (en eski) madde bu turda cevrilmez")
    cur.execute("select title_tr is null, title_de is null from news_feed where url = 'https://ex.de/eski'")
    kontrol(cur.fetchone() == (True, True), "ceviri akisi: 2 gunden eski madde cevrilmez")
    # ikinci tur kalanlari ceviriyor; Turkce kaynak hic aday olmaz degil: tr kaynagi de/en eksigi nedeniyle aday
    H.cevir_bekleyenler(cur, simdi, 50, Sahte)
    cur.execute("select count(*) from news_feed where published >= %s and ((lang <> 'tr' and title_tr is null) or (lang <> 'de' and title_de is null) or (lang <> 'en' and title_en is null))", (simdi - dt.timedelta(days=2),))
    kontrol(cur.fetchone()[0] == 0, "ceviri akisi: ikinci turda eksik kalmaz")
    # bozuk madde 3 denemeden sonra birakilir
    cur.execute("insert into news_feed (url, source, lang, published, fetched_at, title) values ('https://ex.de/bozuk', 'K', 'de', %s, %s, 'BOZUK')", (simdi, simdi))
    for _ in range(5):
        H.cevir_bekleyenler(cur, simdi, 50, Sahte)
    cur.execute("select translate_tries from news_feed where url = 'https://ex.de/bozuk'")
    kontrol(cur.fetchone()[0] == 3, "ceviri akisi: cevrilemeyen madde en cok 3 kez denenir")
    # gemini yolu: anahtar varsa toplu cevirir, eksik kalan tek tek cevirmene duser
    cur.execute("delete from news_feed")
    execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary) values %s",
                   [("https://ex.de/g1", "K", "de", simdi, simdi, "Titel 1", "Zusammenfassung 1"), ("https://ex.de/g2", "K", "en", simdi - dt.timedelta(minutes=1), simdi, "Title 2", "")])
    def gem(url, headers=None, json=None, timeout=None):
        istem = json["contents"][0]["parts"][0]["text"]
        if "German" in istem:
            return SahteYanit(500, {})  # Almanca hedef: Gemini hatasi -> tek tek cevirmene dusmeli
        if "Turkish" in istem:
            return _yanit('{"t": {"1": {"title": "G-tr 1", "summary": "G-tr ozet 1"}, "2": {"title": "G-tr 2", "summary": ""}}}')
        return _yanit('{"t": {"1": {"title": "G-en 1", "summary": "G-en sum 1"}}}')  # Ingilizce hedef: yalniz Almanca madde (1) icin, 2. zaten Ingilizce
    den, al = H.cevir_bekleyenler(cur, simdi, 50, Sahte, "K", gem)
    cur.execute("select url, title_tr, summary_tr, title_de, title_en from news_feed order by url")
    g = {x[0]: x[1:] for x in cur.fetchall()}
    kontrol(g["https://ex.de/g1"] == ("G-tr 1", "G-tr ozet 1", None, "G-en 1"), f"gemini yolu: TR ve EN toplu gelir ({g['https://ex.de/g1']})")
    kontrol(g["https://ex.de/g2"][0] == "G-tr 2" and g["https://ex.de/g2"][2] == "[en>de] Title 2", f"gemini yolu: Almanca hedefte Gemini hata verince tek tek cevirmen devreye girer ({g['https://ex.de/g2']})")
    # baslik-modu kaynaklari cevirmene/Gemini'ye gitmez (haric_kaynaklar)
    cur.execute("delete from news_feed")
    execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary) values %s",
                   [("https://ex.de/h1", "Bild", "de", simdi, simdi, "Bild Titel", ""), ("https://ex.de/h2", "Handelsblatt", "de", simdi, simdi, "HB Titel", "HB Ozet")])
    den, al = H.cevir_bekleyenler(cur, simdi, 50, Sahte, haric_kaynaklar=["Bild"])
    cur.execute("select source, title_tr is null from news_feed order by source")
    kontrol(cur.fetchall() == [("Bild", True), ("Handelsblatt", False)] and den == 1, f"haric kaynak: 'Bild' cevrilmez, digeri cevrilir (denenen {den})")
    den0, _ = H.cevir_bekleyenler(cur, simdi, 50, Sahte, haric_kaynaklar=[])
    kontrol(den0 == 1, "haric kaynak: bos liste hicbir kaynagi dislamaz (Bild simdi aday)")
    # kaynak gecisi
    cur.execute("delete from news_feed")
    cur.execute("insert into news_source_status (source, last_try, last_ok, last_count) values ('Zeit', %s, %s, 1), ('EZB Basin', %s, %s, 1), ('Eskici', %s, %s, 1)", (simdi, simdi, simdi, simdi, simdi, simdi))
    execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary, title_tr, summary_tr) values %s",
                   [("https://ex.de/z1", "Zeit", "de", simdi, simdi, "Zeit", "x", None, None),
                    ("https://ex.de/mw", "MarketWatch", "en", simdi, simdi, "MW", "x", None, None),
                    ("https://ex.de/hb", "EZB", "de", simdi, simdi, "HB", "x", "HB tr", "x tr"),
                    ("https://ex.de/f1", "FAZ Wirtschaft", "de", simdi, simdi, "FAZ", "faz ozet", "FAZ tr", "faz ozet tr"),
                    ("https://ex.de/bd", "Bild", "de", simdi, simdi, "Bild", "bild ozet", None, None)])
    g = H.kaynak_gecisi(cur)
    cur.execute("select url, source, summary, title_tr from news_feed order by url")
    r = {x[0]: x[1:] for x in cur.fetchall()}
    kontrol("https://ex.de/z1" not in r and "https://ex.de/mw" not in r and r["https://ex.de/hb"] == ("EZB Basin", "x", "HB tr"), f"kaynak gecisi: Zeit ve MarketWatch silinir, eski ad yeni ada gecer, gecmis ve ceviri korunur ({r.get('https://ex.de/hb')})")
    kontrol(r["https://ex.de/f1"] == ("FAZ Wirtschaft", "", None) and r["https://ex.de/bd"] == ("Bild", "", None), "kaynak gecisi: baslik modu satirlarinin ozet ve cevirisi temizlenir (daha once yapay zekaya gitmisse)")
    cur.execute("select source from news_source_status order by source")
    kontrol(cur.fetchall() == [("EZB Basin",)], "kaynak gecisi: listede olmayan kaynak durum kayitlari silinir")
    kontrol(g == (1, 2, 2), f"kaynak gecisi: (adi degisen, silinen, temizlenen) = (1, 2, 2) ({g})")
    kontrol(H.kaynak_gecisi(cur) == (0, 0, 0), "kaynak gecisi: ikinci calistirma hicbir satiri etkilemez (idempotent)")
    cur.execute("drop schema haberlertest cascade")

print(f"\n{ok}/{n} TAMAM")
raise SystemExit(0 if ok == n else 1)

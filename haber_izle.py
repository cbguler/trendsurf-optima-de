"""Haber akisi: Almanya piyasasi icin ucretsiz RSS kaynaklarini okur, `news_feed` tablosuna yazar, baslik/ozeti ucretsiz cevirmenle TR/DE/EN'e cevirir.
Ekran (SonDakika Haberleri sayfasi) yalniz OKUR. Turkiye uygulamasindaki haber_izleme.py'nin ilk katmani. Kalip suzgeci ve 'bekliyor' kuyrugu haber_kalip.py'dedir (Faz B, skora etkisiz); AI dogrulama ve 3 kaynak kurali haber_dogrula.py'dedir (Faz C2); onay/Optima Skor
katmanlari sonraki adimlardir.

Kurallar
  - Yalniz ucretsiz, herkese acik RSS kaynaklari. Haberin TAMAMI kazinmaz/gosterilmez: yalniz kaynagin RSS'te verdigi baslik ve kisa ozet + kaynaga link.
  - Kaynak secimi Bahri'nin karari (17 Aralik 2026): Almanca ozel basin, kamu yayincisi ve merkez bankalari, kuresel Ingilizce. Yunanistan/Israil mensheli kaynak aday degildir.
  - Hicbir deger uydurulmaz: cevrilemeyen baslik/ozet bos kalir, ekran orijinal dili gosterir ve bunu not eder.
  - Bir kaynagin hatasi digerlerini durdurmaz; her kaynagin son durumu `news_source_status` tablosuna yazilir.
  - Cevirmen anahtar gerektirmez (deep-translator, Google Translate genel web arayuzu): gayri resmidir, sinirlanabilir; bu yuzden her turda en cok CEVIRI_LIMIT madde cevrilir,
    kalanlar sonraki turlarda (en yeni once) cevrilir, bir madde en cok 3 kez denenir.

Calistirma: YAZ=1 ise yazar, aksi halde yalniz RAPOR (kaynak erisimi ve cevirmen denemesi; DB'ye dokunmaz). Ortam: NEON_DB_URL. Istege bagli: CEVIRI_LIMIT (varsayilan 40), SAKLAMA_GUN (7)."""
import calendar
import datetime as dt
import html as _html
import os
import re
import time

UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaDE/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}
OZET_UZUNLUK = 400
DILLER = ("tr", "de", "en")

from haber_kaynaklari import ATLANAN_ADRES, KAYNAKLAR as DOGRULANMIS


def kaynak_listesi(dogrulanmis=None):
    """Tek kaynak: haber_kaynaklari.py (dogrulanmis liste). [(ad, url, dil, grup, mod)]. BaFin kayitlari kendi hattindadir (bafin_izleme.py), burada okunmaz.
    grup yalniz ekranda bilgi icindir: ozel / kamu / merkez / kuresel. mod: 'tam' veya 'baslik' (baslik: yalniz baslik+baglanti saklanir, ozet saklanmaz, yapay zekaya/cevirmene GONDERILMEZ)."""
    cikti = []
    for ad, url, dil, ulke, tur, mod in (DOGRULANMIS if dogrulanmis is None else dogrulanmis):
        if ad.startswith("BaFin"):
            continue
        grup = "kamu" if tur == "kamu_yayinci" else "merkez" if tur == "resmi" else "ozel" if ulke == "DE" else "kuresel"
        cikti.append((ad, url, dil, grup, mod))
    return cikti


KAYNAKLAR = kaynak_listesi()
BASLIK_KAYNAKLARI = [k[0] for k in KAYNAKLAR if k[4] == "baslik"]

# Eski haber_izle listesindeki adlarin dogrulanmis listedeki karsiligi (bir kerelik gecis: eski satirlarin kaynak adi guncellenir, gecmis ve ceviriler korunur)
ESKI_AD = {"Handelsblatt": "Handelsblatt Finanzen", "FAZ": "FAZ Wirtschaft", "Süddeutsche Zeitung": "Sueddeutsche Wirtschaft", "Spiegel": "Spiegel Wirtschaft",
           "Tagesschau (ARD)": "Tagesschau Wirtschaft", "EZB": "EZB Basin", "CNBC": "CNBC Markets"}
# Dogrulanmis listede OLMAYANLAR: Zeit (robots.txt tum botlara yasak), Investing.com DE (listede yok), MarketWatch (robots.txt tum botlara yasak, 22.12.2026); satirlari ve durum kayitlari silinir
KALDIRILAN = ["Zeit", "Investing.com DE", "MarketWatch"]


SEMA_SQL = """
create table if not exists news_feed (
    url            text primary key,
    source         text not null,
    lang           text not null,
    published      timestamptz not null,
    fetched_at     timestamptz not null,
    title          text not null,
    summary        text,
    title_tr       text,
    summary_tr     text,
    title_de       text,
    summary_de     text,
    title_en       text,
    summary_en     text,
    translate_tries integer not null default 0
);
create index if not exists news_feed_published_idx on news_feed (published desc);
create table if not exists news_source_status (
    source      text primary key,
    last_try    timestamptz not null,
    last_ok     timestamptz,
    last_count  integer,
    last_error  text
);
alter table news_feed enable row level security;
alter table news_source_status enable row level security;
"""


# ---- saf fonksiyonlar (testlenir) ----
def temizle(metin, uzunluk=None):
    """HTML etiketlerini ve varlik kodlarini temizler, bosluklari tekler; uzunluk verilmisse kelime sinirinda keser (sonuna ... ekler)."""
    if not metin:
        return ""
    s = re.sub(r"<[^>]+>", " ", str(metin))
    s = _html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    if uzunluk and len(s) > uzunluk:
        kes = s[:uzunluk].rsplit(" ", 1)[0].rstrip(" ,;:.-")
        s = (kes or s[:uzunluk]) + "..."
    return s


def tarih_cozumle(giris, simdi):
    """feedparser girdisinden UTC zaman damgasi; yoksa None. Gelecekteki (1 saatten fazla) tarih gecersiz sayilir."""
    for alan in ("published_parsed", "updated_parsed"):
        t = giris.get(alan)
        if t:
            try:
                d = dt.datetime.fromtimestamp(calendar.timegm(t), dt.timezone.utc)
            except Exception:
                continue
            return d if d <= simdi + dt.timedelta(hours=1) else None
    return None


def maddeleri_cikar(feed, kaynak, dil, simdi, saklama_gun=7):
    """feedparser sonucundan [(url, kaynak, dil, yayin, baslik, ozet)]; baslik/link olmayan ve saklama suresinden eski maddeler atlanir. Tarihsiz madde atlanir (uydurma yok)."""
    cikti, goruldu = [], set()
    for g in feed.entries:
        url = (g.get("link") or g.get("id") or "").strip()
        baslik = temizle(g.get("title"))
        if not url or not baslik or url in goruldu:
            continue
        yayin = tarih_cozumle(g, simdi)
        if yayin is None or (simdi - yayin).days >= saklama_gun:
            continue
        ozet = temizle(g.get("summary") or g.get("description"), OZET_UZUNLUK)
        if ozet.lower() == baslik.lower():
            ozet = ""
        goruldu.add(url)
        cikti.append((url, kaynak, dil, yayin, baslik, ozet))
    return cikti


def hedef_diller(kaynak_dili):
    return [d for d in DILLER if d != kaynak_dili]


def cevir_madde(cevirici_uret, dil, baslik, ozet, hedefler=None):
    """Bir maddeyi kaynak dilinden diger iki dile cevirir: {hedef: (baslik, ozet)}. Her cevirinin kendi try/except'i vardir; basarisiz olan None kalir.
    cevirici_uret(kaynak, hedef) -> nesne.translate(metin)"""
    sonuc = {}
    for hedef in (hedefler or hedef_diller(dil)):
        try:
            c = cevirici_uret(dil, hedef)
        except Exception:
            sonuc[hedef] = (None, None)
            continue
        b = o = None
        try:
            b = (c.translate(baslik) or "").strip() or None
        except Exception:
            b = None
        if ozet:
            try:
                o = (c.translate(ozet) or "").strip() or None
            except Exception:
                o = None
        sonuc[hedef] = (b, o)
    return sonuc


_KOD = {"tr": "tr-TR", "de": "de-DE", "en": "en-GB"}
_ADLAR = {"tr": "Turkce", "de": "Almanca", "en": "Ingilizce"}
_KAPALI = set()  # bu calismada kotasi dolan/engellenen saglayicilar


class ZincirCevirici:
    """Ucretsiz tek-metin cevirmen zinciri: MyMemory (GitHub sunucularindan calisiyor; gunluk kota var, MYMEMORY_EMAIL tanimliysa kota artar), olmazsa Google (GitHub IP'lerinden
    cogu zaman 429 doner). Bir saglayici kota/engel hatasi verirse bu calisma boyunca kapatilir. Kota doldugunda MyMemory hata yerine uyari METNI dondurur; o metin ceviri sayilmaz."""

    def __init__(self, kaynak, hedef):
        self.kaynak, self.hedef = kaynak, hedef

    def translate(self, metin):
        from deep_translator import GoogleTranslator, MyMemoryTranslator
        if "mymemory" not in _KAPALI:
            try:
                c = MyMemoryTranslator(source=_KOD[self.kaynak], target=_KOD[self.hedef], email=os.environ.get("MYMEMORY_EMAIL") or None).translate(metin)
                if c and "MYMEMORY WARNING" not in c.upper() and "QUERY LENGTH LIMIT" not in c.upper():
                    return c
                _KAPALI.add("mymemory")
            except Exception:
                _KAPALI.add("mymemory")
        if "google" not in _KAPALI:
            try:
                return GoogleTranslator(source=self.kaynak, target=self.hedef).translate(metin)
            except Exception:
                _KAPALI.add("google")
        raise RuntimeError("ceviri saglayicisi yok")


def varsayilan_cevirici(kaynak, hedef):
    return ZincirCevirici(kaynak, hedef)


def gemini_toplu(maddeler, hedef, api_key, istek=None, butce=None):
    """Bir hedef dile TEK istekle toplu ceviri (Gemini ucretsiz kota; TV'deki anahtarla ayni). maddeler: [(url, baslik, ozet)] -> {url: (baslik, ozet)}.
    Her hata durumunda bos sozluk doner (cagiran tek tek cevirmene duser). Anahtar yalniz ortamdan gelir, yazdirilmaz."""
    import json
    if not maddeler or not api_key:
        return {}
    if istek is None:
        import requests
        istek = requests.post
    satirlar = []
    for i, (_u, b, o) in enumerate(maddeler):
        satirlar.append(f"{i + 1}. TITLE: {b}")
        if o:
            satirlar.append(f"   SUMMARY: {o}")
    ad = {"tr": "Turkish", "de": "German", "en": "English"}[hedef]
    prompt = (f"Translate the following news titles and (if present) summaries into {ad}.\n\n" + "\n".join(satirlar) +
              "\n\nRULES: translate only, add no commentary and no information that is not in the text; keep proper names in their common form; keep titles short; "
              'leave "summary" empty ("") where no summary was given. Answer ONLY with JSON: {"t": {"1": {"title": "...", "summary": "..."}, "2": {...}}}')
    try:
        r = istek("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                  headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=60)
        if r.status_code != 200:
            print(f"Gemini ceviri ({hedef}): HTTP {r.status_code}; bu turda yedek cevirmene gecildi")
            if butce is not None:
                butce.hata(f"HTTP {r.status_code}")
            return {}
        metin = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip().replace("```json", "").replace("```", "").strip()
        veri = json.loads(metin).get("t", {})
    except Exception as e:
        print(f"Gemini ceviri ({hedef}): {type(e).__name__}; bu parti yedek cevirmene dustu")
        return {}
    sonuc = {}
    for i, (u, _b, o) in enumerate(maddeler):
        c = veri.get(str(i + 1))
        if not isinstance(c, dict):
            continue
        bt = str(c.get("title", "") or "").strip()[:300]
        ot = str(c.get("summary", "") or "").strip()[:500] if o else ""
        if bt:
            sonuc[u] = (bt, ot or None)
    return sonuc


# ---- veri ----
def kaynagi_oku(ad, url, dil, simdi, saklama_gun, mod="tam"):
    """(durum, [madde], hata). Hata durumunda madde listesi bos ve hata metni dolu. mod='baslik': ozet atilir (yalniz baslik ve baglanti)."""
    import feedparser
    import requests
    try:
        r = requests.get(url, headers=UA, timeout=20)
    except Exception as e:
        return "hata", [], f"{type(e).__name__}"
    if r.status_code != 200:
        return "hata", [], f"HTTP {r.status_code}"
    try:
        feed = feedparser.parse(r.content)
    except Exception as e:
        return "hata", [], f"ayristirma: {type(e).__name__}"
    maddeler = maddeleri_cikar(feed, ad, dil, simdi, saklama_gun)
    if ad in ATLANAN_ADRES:
        maddeler = [m for m in maddeler if not re.search(ATLANAN_ADRES[ad], m[0])]
    if mod == "baslik":
        maddeler = [(u, k, d, y, b, "") for u, k, d, y, b, _o in maddeler]
    if not feed.entries:
        return "hata", [], "madde yok"
    return "ok", maddeler, None


def cevir_bekleyenler(cur, simdi, limit, cevirici_uret, gemini_anahtar=None, gemini_istek=None, haric_kaynaklar=(), butce=None):
    """Son 2 gunun, ceviri eksigi olan ve 3 kereden az denenen maddelerini (en yeni once, en cok `limit` tane) cevirir.
    Once (anahtar varsa) hedef dil basina toplu Gemini istegi (20'serli), eksik kalanlar tek tek ucretsiz cevirmen zinciriyle. (denenen madde, alinan baslik cevirisi) doner."""
    cur.execute("""select url, lang, title, summary from news_feed
                   where translate_tries < 3 and published >= %s and source <> all(%s)
                     and ((lang <> 'tr' and title_tr is null) or (lang <> 'de' and title_de is null) or (lang <> 'en' and title_en is null))
                   order by published desc limit %s""", (simdi - dt.timedelta(days=2), list(haric_kaynaklar), limit))
    adaylar = cur.fetchall()
    cevrilen = 0
    for hedef in DILLER:
        cur.execute(f"select url, lang, title, summary from news_feed where url = any(%s) and lang <> %s and title_{hedef} is null", ([a[0] for a in adaylar], hedef))
        eksik = cur.fetchall()
        alinan = {}
        if gemini_anahtar:
            for i in range(0, len(eksik), 20):
                if butce is not None and not butce.al():
                    break
                parca = [(u, b, o) for u, _d, b, o in eksik[i:i + 20]]
                alinan.update(gemini_toplu(parca, hedef, gemini_anahtar, gemini_istek, butce))
        for u, dil, b, o in eksik:
            if u not in alinan:
                bt, ot = cevir_madde(cevirici_uret, dil, b, o, [hedef]).get(hedef, (None, None))
                if bt:
                    alinan[u] = (bt, ot)
        for u, (bt, ot) in alinan.items():
            cur.execute(f"update news_feed set title_{hedef} = %s, summary_{hedef} = %s where url = %s", (bt, ot, u))
            cevrilen += 1
    if adaylar:
        cur.execute("update news_feed set translate_tries = translate_tries + 1 where url = any(%s)", ([a[0] for a in adaylar],))
    return len(adaylar), cevrilen


def kaynak_gecisi(cur):
    """Idempotent gecis (her turda calisir, ilk turdan sonra satir etkilemez): eski kaynak adlarini yeni adlara cevirir, listeden cikanlari siler,
    'baslik' kaynaklarinin (yalniz baslik ve baglanti) saklanmis ozet ve cevirilerini temizler. Bildirilen: (adi degisen, silinen, temizlenen) satir sayisi."""
    adi = 0
    for eski, yeni in ESKI_AD.items():
        cur.execute("update news_feed set source = %s where source = %s", (yeni, eski))
        adi += cur.rowcount
    cur.execute("delete from news_feed where source = any(%s)", (KALDIRILAN,))
    silinen = cur.rowcount
    cur.execute("delete from news_source_status where source <> all(%s)", ([k[0] for k in KAYNAKLAR],))
    cur.execute("""update news_feed set summary = '', title_tr = null, summary_tr = null, title_de = null, summary_de = null, title_en = null, summary_en = null
                   where source = any(%s) and (summary <> '' or title_tr is not null or title_de is not null or title_en is not null)""", (BASLIK_KAYNAKLARI,))
    temiz = cur.rowcount
    if adi or silinen or temiz:
        print(f"Kaynak gecisi: {adi} satirin kaynak adi guncellendi, {silinen} satir listeden cikan kaynaktan silindi, {temiz} baslik-modu satirinin ozet/cevirisi temizlendi")
    return adi, silinen, temiz


def main():
    yaz = os.environ.get("YAZ", "0") == "1"
    limit = int(os.environ.get("CEVIRI_LIMIT", "40"))
    saklama = int(os.environ.get("SAKLAMA_GUN", "7"))
    simdi = dt.datetime.now(dt.timezone.utc)
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}; simdi (UTC) {simdi:%Y-%m-%d %H:%M}; ceviri limiti {limit}; saklama {saklama} gun")
    tum, durumlar = [], []
    for ad, url, dil, _grup, mod in KAYNAKLAR:
        d, maddeler, hata = kaynagi_oku(ad, url, dil, simdi, saklama, mod)
        yeni = max((m[3] for m in maddeler), default=None)
        print(f"  {ad:20s} {d:5s} madde={len(maddeler):3d} en_yeni={yeni:%Y-%m-%d %H:%M}" if yeni else f"  {ad:20s} {d:5s} madde={len(maddeler):3d} {hata or ''}")
        tum.extend(maddeler)
        durumlar.append((ad, d, len(maddeler), hata))
    print(f"Toplam madde: {len(tum)}; basarili kaynak: {sum(1 for x in durumlar if x[1] == 'ok')}/{len(durumlar)}")
    if not yaz:
        for m in (next((m for m in tum if m[2] == "de"), None), next((m for m in tum if m[2] == "en"), None)):
            if not m:
                continue
            for hedef in hedef_diller(m[2]):
                try:
                    cikti = varsayilan_cevirici(m[2], hedef).translate(m[4])
                    print(f"Cevirmen denemesi {m[2]}>{hedef}: {m[4][:50]!r} -> {(cikti or 'BOS')[:60]!r}")
                except Exception as e:
                    print(f"Cevirmen denemesi {m[2]}>{hedef} BASARISIZ: {type(e).__name__}: {str(e)[:200]}")
        import haber_kalip as K
        derlenmis = K.derle(K.TOHUM)
        tespitler = K.tara(tum, derlenmis)
        print(f"Kalip suzgeci (rapor, tohum kaliplari; hicbir sey yazilmaz): {len(derlenmis)} kalip, {len(tespitler)} eslesme")
        for satir in K.rapor_satirlari(tespitler, derlenmis):
            print(satir)
        import haber_dogrula as D
        ornek = [(m[0], m[4], m[5]) for m in tum if m[2] == "de" and m[1] not in BASLIK_KAYNAKLARI][:3]
        if os.environ.get("GEMINI_API_KEY"):
            print(f"Gemini ceviri denemesi (de>tr, {len(ornek)} madde): {[v[0][:70] for v in gemini_toplu(ornek, 'tr', os.environ['GEMINI_API_KEY']).values()]}")
        D.rapor(tespitler, tum, {k["kalip_key"]: k["ad"] for k in K.TOHUM}, simdi, os.environ.get("GEMINI_API_KEY") or None)
        print("Rapor modu: hicbir sey yazilmadi.")
        return
    if not any(x[1] == "ok" for x in durumlar):
        print("Hicbir kaynak okunamadi: yazilmadi.")
        raise SystemExit(1)
    import psycopg2
    from psycopg2.extras import execute_values
    conn = psycopg2.connect(os.environ["NEON_DB_URL"], connect_timeout=30)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SEMA_SQL)
    if tum:
        execute_values(cur, "insert into news_feed (url, source, lang, published, fetched_at, title, summary) values %s on conflict (url) do nothing",
                       [(u, k, d, y, simdi, b, o) for u, k, d, y, b, o in tum])
    execute_values(cur, "insert into news_source_status (source, last_try, last_ok, last_count, last_error) values %s "
                        "on conflict (source) do update set last_try = excluded.last_try, last_count = excluded.last_count, last_error = excluded.last_error, "
                        "last_ok = coalesce(excluded.last_ok, news_source_status.last_ok)",
                   [(ad, simdi, simdi if d == "ok" else None, n, hata) for ad, d, n, hata in durumlar])
    kaynak_gecisi(cur)
    import haber_kalip as K
    resmi = []
    if simdi.minute < 10:                                                                         # saatte bir: BaFin kararlari ve portfoylerdeki ABD/Kanada sirketlerinin SEC bildirimleri
        import bafin_izleme
        import sirket_bildirim
        resmi = bafin_izleme.guvenli_saatlik(cur, simdi)
        sirket_bildirim.guvenli_saatlik(cur, simdi, os.environ.get("SEC_USER_AGENT") or None)
    K.guvenli_uygula(cur, tum + resmi, simdi)
    import haber_dogrula as D
    D.guvenli_dogrula(cur, simdi, os.environ.get("GEMINI_API_KEY") or None)                      # ceviriden ONCE: gunluk kotada oncelik dogrulamada
    cur.execute("delete from news_feed where published < %s", (simdi - dt.timedelta(days=saklama),))
    cur.execute(D.SAYAC_SQL)                                                                      # dogrulama katmani hata vermis olsa da sayac tablosu bulunsun
    butce = D.Butce(cur, "ceviri", D.CEVIRI_BUTCE, simdi)
    adaylar, cevrilen = cevir_bekleyenler(cur, simdi, limit, varsayilan_cevirici, os.environ.get("GEMINI_API_KEY") or None, haric_kaynaklar=BASLIK_KAYNAKLARI, butce=butce)
    print(f"Gemini ceviri butcesi: {butce.ozet()}")
    cur.execute("select count(*), count(*) filter (where title_tr is not null or lang = 'tr') from news_feed")
    toplam, trli = cur.fetchone()
    print(f"Yazildi. Tabloda {toplam} madde (Turkce baslikli {trli}); bu turda {adaylar} madde cevrilmeye denendi, {cevrilen} baslik cevirisi alindi.")


if __name__ == "__main__":
    main()

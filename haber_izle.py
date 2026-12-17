"""Haber akisi: Almanya piyasasi icin ucretsiz RSS kaynaklarini okur, `news_feed` tablosuna yazar, baslik/ozeti ucretsiz cevirmenle TR/DE/EN'e cevirir.
Ekran (SonDakika Haberleri sayfasi) yalniz OKUR. Turkiye uygulamasindaki haber_izleme.py'nin ilk katmani; anahtar kelime isareti, AI dogrulama ve onay/Optima Skor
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

# (ad, url, dil, grup). Grup yalniz ekranda bilgi icindir: ozel / kamu / merkez / kuresel
KAYNAKLAR = [
    ("Handelsblatt", "https://feeds.cms.handelsblatt.com/finanzen", "de", "ozel"),
    ("FAZ", "https://www.faz.net/rss/aktuell/finanzen/", "de", "ozel"),
    ("Süddeutsche Zeitung", "https://rss.sueddeutsche.de/rss/Wirtschaft", "de", "ozel"),
    ("Spiegel", "https://www.spiegel.de/wirtschaft/index.rss", "de", "ozel"),
    ("Zeit", "https://newsfeed.zeit.de/wirtschaft/index", "de", "ozel"),
    ("Investing.com DE", "https://de.investing.com/rss/news.rss", "de", "ozel"),
    ("Tagesschau (ARD)", "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "de", "kamu"),
    ("Bundesbank", "https://www.bundesbank.de/service/rss/de/633288/feed.rss", "de", "merkez"),
    ("EZB", "https://www.ecb.europa.eu/rss/press.html", "en", "merkez"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "en", "kuresel"),
    ("Sky News Business", "https://feeds.skynews.com/feeds/rss/business.xml", "en", "kuresel"),
    ("NPR Business", "https://feeds.npr.org/1006/rss.xml", "en", "kuresel"),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664", "en", "kuresel"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "en", "kuresel"),
]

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


def cevir_madde(cevirici_uret, dil, baslik, ozet):
    """Bir maddeyi kaynak dilinden diger iki dile cevirir: {hedef: (baslik, ozet)}. Her cevirinin kendi try/except'i vardir; basarisiz olan None kalir.
    cevirici_uret(kaynak, hedef) -> nesne.translate(metin)"""
    sonuc = {}
    for hedef in hedef_diller(dil):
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


def varsayilan_cevirici(kaynak, hedef):
    from deep_translator import GoogleTranslator
    return GoogleTranslator(source=kaynak, target=hedef)


# ---- veri ----
def kaynagi_oku(ad, url, dil, simdi, saklama_gun):
    """(durum, [madde], hata). Hata durumunda madde listesi bos ve hata metni dolu."""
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
    if not feed.entries:
        return "hata", [], "madde yok"
    return "ok", maddeler, None


def cevir_bekleyenler(cur, simdi, limit, cevirici_uret):
    """Son 2 gunun, ceviri eksigi olan ve 3 kereden az denenen maddelerini (en yeni once, en cok `limit` tane) cevirir. (denenen, alinan baslik cevirisi sayisi) doner."""
    cur.execute("""select url, lang, title, summary from news_feed
                   where translate_tries < 3 and published >= %s
                     and ((lang <> 'tr' and title_tr is null) or (lang <> 'de' and title_de is null) or (lang <> 'en' and title_en is null))
                   order by published desc limit %s""", (simdi - dt.timedelta(days=2), limit))
    adaylar = cur.fetchall()
    cevrilen = 0
    for url, dil, baslik, ozet in adaylar:
        r = cevir_madde(cevirici_uret, dil, baslik, ozet)
        sets, vals = ["translate_tries = translate_tries + 1"], []
        for hedef, (b, o) in r.items():
            if b:
                sets.append(f"title_{hedef} = %s")
                vals.append(b)
                cevrilen += 1
            if o:
                sets.append(f"summary_{hedef} = %s")
                vals.append(o)
        cur.execute(f"update news_feed set {', '.join(sets)} where url = %s", vals + [url])
    return len(adaylar), cevrilen


def main():
    yaz = os.environ.get("YAZ", "0") == "1"
    limit = int(os.environ.get("CEVIRI_LIMIT", "40"))
    saklama = int(os.environ.get("SAKLAMA_GUN", "7"))
    simdi = dt.datetime.now(dt.timezone.utc)
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}; simdi (UTC) {simdi:%Y-%m-%d %H:%M}; ceviri limiti {limit}; saklama {saklama} gun")
    tum, durumlar = [], []
    for ad, url, dil, _grup in KAYNAKLAR:
        d, maddeler, hata = kaynagi_oku(ad, url, dil, simdi, saklama)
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
    cur.execute("delete from news_feed where published < %s", (simdi - dt.timedelta(days=saklama),))
    adaylar, cevrilen = cevir_bekleyenler(cur, simdi, limit, varsayilan_cevirici)
    cur.execute("select count(*), count(*) filter (where title_tr is not null or lang = 'tr') from news_feed")
    toplam, trli = cur.fetchone()
    print(f"Yazildi. Tabloda {toplam} madde (Turkce baslikli {trli}); bu turda {adaylar} madde cevrilmeye denendi, {cevrilen} baslik cevirisi alindi.")


if __name__ == "__main__":
    main()

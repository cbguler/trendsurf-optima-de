"""Haber kalip sistemi, Faz B (Turkiye haber_izleme.py kalip katmaninin Almanya/AB karsiligi).
Kapsam: kalip tablolari, anahtar kelime suzgeci, "bekliyor" kuyrugu. Bu modul Optima Skoruna ve ekrana DOKUNMAZ; yalniz kuyruga yazar.
Yapay zeka dogrulamasi (Faz C), onay penceresi ve skor etkisi (Faz D) sonraki adimlardir.

Tasarim kararlari (HABER_ETKI_LITERATUR.md'ye dayanir; "yon_ipucu" yalniz literaturde TUTARLI yon bulunan turlerde olumlu/olumsuz, digerlerinde belirsiz):
  - Etki puani/yuzdesi TOHUMLANMAZ: literatur sabit bir katsayi vermiyor, siddeti kullanici onay sirasinda secer (Faz D).
  - Kelime eslestirme dile gore calisir: Almanca kelimeler yalniz Almanca, Ingilizce kelimeler yalniz Ingilizce habere uygulanir
    (Almanca "war" = "was" oldugu icin dilleri karistirmak yanlis eslesme uretir).
  - Almanca: kelime kok olarak aranir (ek ve bilesik sozcuklere izin verir: "Oelpreis" -> "Oelpreise"); Ingilizce: yalniz cogul (kelime, kelimes).
  - '=' on ekli kelime TAM SOZCUK aranir ("=krieg": "Krieg" eslesir, "kriegst" eslesmez).
  - Metin eslesmeden once kucultulur (casefold), tireler bosluga cevrilir ("Ad-hoc" = "ad hoc"), bosluklar tekler.
  - Fail-safe: veritabani/kalip okunamazsa hicbir haber eslesmez ("her seyi yakala" degil "hicbir sey yakalama" yonunde yanilir); haber akisi etkilenmez.
Tablolar: haber_kaliplari, haber_kalip_kelime, haber_tespit (kuyruk). Tohum yalniz haber_kaliplari BOSSA yazilir (yonetici duzenlemelerinin ustune yazilmaz)."""
import datetime as dt
import re

YONLER = ("olumlu", "olumsuz", "belirsiz")
TESPIT_SAKLAMA_GUN = 30  # onaylanmamis ("bekliyor") tespitler bu sureden sonra silinir; onaylanan/reddedilenler korunur

SEMA_SQL = """
create table if not exists haber_kaliplari (
    kalip_key  text primary key,
    ad         text not null,
    aciklama   text,
    yon_ipucu  text not null default 'belirsiz' check (yon_ipucu in ('olumlu', 'olumsuz', 'belirsiz')),
    dayanak    text,
    aktif      boolean not null default true,
    olusturma  timestamptz not null default now()
);
create table if not exists haber_kalip_kelime (
    id         serial primary key,
    kalip_key  text not null references haber_kaliplari (kalip_key) on delete cascade,
    dil        text not null,
    kelime     text not null,
    unique (kalip_key, dil, kelime)
);
create table if not exists haber_tespit (
    id             bigserial primary key,
    kalip_key      text not null references haber_kaliplari (kalip_key) on delete cascade,
    haber_url      text not null,
    haber_kaynak   text not null,
    baslik         text not null,
    eslesen        text,
    yayin          timestamptz not null,
    tespit_zamani  timestamptz not null default now(),
    durum          text not null default 'bekliyor' check (durum in ('bekliyor', 'onaylandi', 'reddedildi')),
    unique (kalip_key, haber_url)
);
create index if not exists haber_tespit_durum_idx on haber_tespit (durum, tespit_zamani desc);
alter table haber_kaliplari enable row level security;
alter table haber_kalip_kelime enable row level security;
alter table haber_tespit enable row level security;
"""

LIT = "HABER_ETKI_LITERATUR.md"

# Baslangic kaliplari. yon_ipucu: literaturde tutarli yon varsa olumlu/olumsuz, yoksa belirsiz. Anahtar kelimeler benim secimimdir (kaynakli degil);
# bilincli olarak genis tutuldu (suzgec), asil ayrim Faz C'deki dogrulama ve kullanici onayindadir.
TOHUM = [
    {
        "kalip_key": "ezb_faiz",
        "ad": "Merkez bankası faiz kararı (EZB, Fed, BoE)",
        "yon_ipucu": "belirsiz",
        "aciklama": "Başlıktaki faiz artırımı veya indirimi sözcüğünden hisse yönü çıkarılamaz: ECB duyurularının yaklaşık yüzde 47'sinde faiz ve hisse sürprizi aynı yönde hareket ediyor "
                    "(merkez bankasının ekonomik görünüm bilgisi). Yön yalnızca kullanıcı onayıyla belirlenir.",
        "dayanak": f"{LIT}, Para Politikası Haberleri: Altavilla ve ark. 2019; Jarociński ve Karadi 2020",
        "kelimeler": {
            "de": ["zinsentscheid", "zinssenkung", "zinserhöhung", "zinsanhebung", "zinsschritt", "leitzins", "zinswende", "geldpolitik"],
            "en": ["fomc", "federal reserve", "fed", "lagarde", "interest rate decision", "rate cut", "rate hike", "bank of england", "monetary policy"],
        },
    },
    {
        "kalip_key": "kredi_notu_dusurme",
        "ad": "Kredi notu düşürme veya negatif görünüm",
        "yon_ipucu": "olumsuz",
        "aciklama": "Devlet kredi notu indirimlerinin faiz ve CDS üzerindeki olumsuz etkisi AB verisinde tutarlı (etki yaklaşık 6 aya kadar sürdü). Kalıp aynı sözcüklerle analistlerin "
                    "hisse indirimlerini de yakalayabilir; bu ayrım Faz C'deki doğrulamada yapılır.",
        "dayanak": f"{LIT}, Kredi Notu Haberleri: Afonso, Furceri ve Gomes 2012",
        "kelimeler": {
            "de": ["ratingherabstufung", "herabstufung", "herabgestuft", "abgestuft", "bonitätsnote", "kreditwürdigkeit", "ratingagentur", "ausblick negativ", "ausblick gesenkt",
                   "rating gesenkt", "moody's", "fitch", "s&p global"],
            "en": ["downgrade", "downgraded", "credit rating", "sovereign rating", "rating cut", "negative outlook", "moody's", "fitch", "s&p global ratings"],
        },
    },
    {
        "kalip_key": "aciga_satis_yasagi",
        "ad": "Açığa satış yasağı veya kısıtlaması (BaFin, ESMA)",
        "yon_ipucu": "olumsuz",
        "aciklama": "Açığa satış yasakları yasaklanan hisseyi desteklemiyor; alım-satım farkını açıyor (küçük şirketlerde daha fazla) ve fiyat keşfini yavaşlatıyor.",
        "dayanak": f"{LIT}, Düzenleyici Müdahaleler: Beber ve Pagano 2013; Beber ve ark. 2020",
        "kelimeler": {
            "de": ["leerverkauf", "leerverkäuf"],
            "en": ["short selling", "short sale ban", "short seller", "naked short", "short position"],
        },
    },
    {
        "kalip_key": "yonetici_alim",
        "ad": "Yönetici veya insider hisse alımı (Directors' Dealings)",
        "yon_ipucu": "olumlu",
        "aciklama": "Yönetici alımları sonrasında pozitif anormal getiri gözlendi (Almanya, 2002-04 örneği; büyüklük örnekleme özgü).",
        "dayanak": f"{LIT}, Şirket Duyuruları: Betzer ve Theissen 2009",
        "kelimeler": {
            "de": ["insiderkauf", "insiderkäuf", "insider kauft", "insider kaufen", "vorstand kauft", "vorstandschef kauft", "vorstandschefin kauft", "chef kauft aktien",
                   "aufsichtsrat kauft", "aufsichtsratschef kauft", "manager kaufen aktien", "führungskräfte kaufen"],
            "en": ["insider buying", "insider buy", "insiders buy", "ceo buying", "ceo buy", "chairman buy", "director buy", "directors buy", "executive buy"],
        },
    },
    {
        "kalip_key": "yonetici_satim",
        "ad": "Yönetici veya insider hisse satımı (Directors' Dealings)",
        "yon_ipucu": "olumsuz",
        "aciklama": "Yönetici satımları sonrasında negatif anormal getiri gözlendi (Almanya, 2002-04 örneği; denetim kurulu başkanı satışı en güçlü sinyaldi). Büyüklük örnekleme özgü.",
        "dayanak": f"{LIT}, Şirket Duyuruları: Betzer ve Theissen 2009",
        "kelimeler": {
            "de": ["insiderverkauf", "insiderverkäuf", "insider verkauft", "insider verkaufen", "vorstand verkauft", "vorstandschef verkauft", "chef verkauft aktien",
                   "aufsichtsrat verkauft", "aufsichtsratschef verkauft", "führungskräfte verkaufen"],
            "en": ["insider selling", "insider sell", "insiders sell", "ceo sell", "ceo selling", "director sell", "executive sell"],
        },
    },
    {
        "kalip_key": "jeopolitik",
        "ad": "Jeopolitik gerilim, savaş veya yaptırım",
        "yon_ipucu": "olumsuz",
        "aciklama": "Jeopolitik risk artışları hisse endekslerinde düşüşle ilişkili (kanıt ağırlıklı ABD; Avrupa'ya özgü büyüklük zayıf). Sektör yönleri belirlenemedi; "
                    "yön ipucu yalnızca geniş hisse endeksi için geçerlidir.",
        "dayanak": f"{LIT}, Jeopolitik ve Enerji Şokları: Caldara ve Iacoviello 2022",
        "kelimeler": {
            "de": ["=krieg", "=kriege", "=krieges", "kriegsangst", "kriegsgefahr", "kriegsgebiet", "kriegsrisiko", "kriegsfolge", "kriegsende", "kriegsverlauf", "kriegsausbruch", "ukrainekrieg", "handelskrieg", "zollkrieg", "angriffskrieg", "luftangriff", "raketenangriff", "drohnenangriff", "terroranschlag",
                   "invasion", "raketenbeschuss", "militärschlag", "militäreinsatz", "militäroffensive", "waffenstillstand", "sanktion", "nahostkonflikt", "bewaffneter konflikt", "geopolit"],
            "en": ["war", "military attack", "armed attack", "drone attack", "missile attack", "terror attack", "terrorist attack", "invasion", "missile strike", "military strike", "military action", "military operation", "ceasefire", "airstrike",
                   "air strike", "sanction", "escalation", "armed conflict", "military conflict", "geopolitical", "geopolitics"],
        },
    },
    {
        "kalip_key": "enerji_petrol",
        "ad": "Petrol ve doğal gaz haberi",
        "yon_ipucu": "belirsiz",
        "aciklama": "Petrol haberlerinde etkinin işareti şokun kaynağına (arz mı, talep mi) bağlı; başlıktaki fiyat artışı sözcüğünden yön çıkarılamaz.",
        "dayanak": f"{LIT}, Jeopolitik ve Enerji Şokları: Kilian ve Park 2009; Park ve Ratti 2008",
        "kelimeler": {
            "de": ["ölpreis", "erdöl", "rohöl", "opec", "hormus", "gaspreis", "erdgas", "energiekrise", "pipeline", "raffinerie", "ölförder"],
            "en": ["oil price", "crude oil", "crude", "opec", "brent", "strait of hormuz", "gas price", "natural gas", "energy crisis", "pipeline", "refinery", "oil supply"],
        },
    },
    {
        "kalip_key": "kripto_duzenleme",
        "ad": "Kripto düzenleme, yasak veya borsa olayı",
        "yon_ipucu": "belirsiz",
        "aciklama": "Kripto düzenleme haberlerinde yön haberin türüne bağlı: yasa dışı sayma ve menkul kıymet hukuku olumsuz, özel yasal çerçeve olumlu (küresel örnek, Avrupa'ya özgü değil).",
        "dayanak": f"{LIT}, Düzenleyici Müdahaleler: Auer ve Claessens 2018 (BIS)",
        "kelimeler": {
            "de": ["kryptoregulier", "krypto regulier", "kryptoverbot", "krypto verbot", "mica", "bitcoin verbot", "kryptobörse", "krypto börse"],
            "en": ["crypto regulation", "crypto ban", "crypto crackdown", "sec lawsuit", "sec sues", "mica", "stablecoin regulation", "bitcoin ban", "exchange collapse",
                   "exchange hack", "bitcoin hack"],
        },
    },
    {
        "kalip_key": "ad_hoc_duyuru",
        "ad": "Şirket ad-hoc duyurusu (kâr uyarısı, öngörü, devralma)",
        "yon_ipucu": "belirsiz",
        "aciklama": "Ad-hoc duyurularında (MAR madde 17) mutlak fiyat tepkisi büyük ve yaklaşık 90 dakikada tamamlanıyor; literatür olumlu-olumsuz ayrımı yapmadı, yön haber içeriğinden belirlenir.",
        "dayanak": f"{LIT}, Şirket Duyuruları: Muntermann ve Güttler 2007",
        "kelimeler": {
            "de": ["ad hoc", "adhoc", "gewinnwarnung", "prognose gesenkt", "prognose angehoben", "prognosesenkung", "prognoseerhöhung", "übernahmeangebot", "kapitalerhöhung",
                   "insolvenzantrag", "dividende gestrichen", "dividendenkürzung"],
            "en": ["profit warning", "guidance cut", "cuts guidance", "raises guidance", "takeover bid", "capital increase", "insolvency filing", "dividend cut",
                   "files for insolvency", "files for bankruptcy"],
        },
    },
]


# ---- saf fonksiyonlar (testlenir) ----
def normalize(metin):
    """Kucuk harf (casefold: ß -> ss), tipografik kesme isaretini duzlestir, tireleri bosluga cevir, bosluklari tekle."""
    s = str(metin or "").casefold()
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"[-\u2010-\u2015]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _kelime_kalibi(kelime, dil):
    """Bir kelimenin regex parcasi. '=' on eki: TAM SOZCUK (ek/bilesik yok; ornek '=krieg' -> 'kriegst' eslesmez). Aksi halde Almanca kok (\\w* ekli), Ingilizce cogul (s?)."""
    k = normalize(kelime)
    tam = k.startswith("=")
    govde = r"\s+".join(re.escape(p) for p in k.lstrip("=").split(" ") if p)
    if not govde:
        return ""
    if tam:
        return govde + r"\b"
    return govde + (r"s?\b" if dil == "en" else r"\w*")


def derle(kaliplar):
    """kaliplar: [{kalip_key, ad, yon_ipucu, kelimeler: {dil: [kelime]}}] -> {kalip_key: {ad, yon_ipucu, regex: {dil: derlenmis}}}. Kelimesi olmayan dil/kalip atlanir."""
    sonuc = {}
    for k in kaliplar:
        regex = {}
        for dil, kelimeler in (k.get("kelimeler") or {}).items():
            parcalar = [p for p in (_kelime_kalibi(x, dil) for x in kelimeler) if p]
            if not parcalar:
                continue
            regex[dil] = re.compile(r"\b(?:" + "|".join(parcalar) + ")", re.UNICODE)
        if regex:
            sonuc[k["kalip_key"]] = {"ad": k.get("ad", k["kalip_key"]), "yon_ipucu": k.get("yon_ipucu", "belirsiz"), "regex": regex}
    return sonuc


def eslesenler(derlenmis, baslik, ozet, dil):
    """Bir haberin eslestigi kaliplar: [(kalip_key, [eslesen kelimeler])]. Yalniz haberin KENDI dilindeki kelimeler uygulanir."""
    metin = normalize(f"{baslik or ''} {ozet or ''}")
    bulunan = []
    for kk, k in derlenmis.items():
        rx = k["regex"].get(dil)
        if not rx:
            continue
        kelimeler = []
        for m in rx.finditer(metin):
            w = m.group(0)
            if w not in kelimeler:
                kelimeler.append(w)
        if kelimeler:
            bulunan.append((kk, kelimeler[:5]))
    return bulunan


def tara(maddeler, derlenmis):
    """maddeler: [(url, kaynak, dil, yayin, baslik, ozet)] -> [(kalip_key, url, kaynak, baslik, eslesen, yayin)]."""
    sonuc = []
    for url, kaynak, dil, yayin, baslik, ozet in maddeler:
        for kk, kelimeler in eslesenler(derlenmis, baslik, ozet, dil):
            sonuc.append((kk, url, kaynak, baslik, ", ".join(kelimeler), yayin))
    return sonuc


def rapor_satirlari(tespitler, derlenmis, ornek=3):
    """Kalip basina eslesen madde sayisi ve ilk `ornek` baslik (rapor modu ve Actions logu icin)."""
    satirlar = []
    for kk, k in derlenmis.items():
        mine = [t for t in tespitler if t[0] == kk]
        satirlar.append(f"  {kk:20s} [{k['yon_ipucu']:8s}] {len(mine):3d} madde")
        for t in mine[:ornek]:
            satirlar.append(f"      - {t[2]}: {t[3][:90]}  ({t[4]})")
    return satirlar


# ---- veritabani (cursor ile) ----
def tohumla(cur, tohum=None):
    """haber_kaliplari BOSSA tohumu yazar; doluysa hicbir sey yapmaz. Yazilan kalip sayisini doner."""
    tohum = TOHUM if tohum is None else tohum
    cur.execute("select count(*) from haber_kaliplari")
    if cur.fetchone()[0] > 0:
        return 0
    from psycopg2.extras import execute_values
    for k in tohum:
        cur.execute("insert into haber_kaliplari (kalip_key, ad, aciklama, yon_ipucu, dayanak) values (%s, %s, %s, %s, %s) on conflict (kalip_key) do nothing",
                    (k["kalip_key"], k["ad"], k.get("aciklama"), k.get("yon_ipucu", "belirsiz"), k.get("dayanak")))
        satirlar = [(k["kalip_key"], dil, kelime) for dil, kelimeler in k["kelimeler"].items() for kelime in kelimeler]
        if satirlar:
            execute_values(cur, "insert into haber_kalip_kelime (kalip_key, dil, kelime) values %s on conflict do nothing", satirlar)
    return len(tohum)


# 22.12.2026 kelime duzeltmesi: tohum yalniz BOS tabloya yazildigi icin, daha once tohumlanmis veritabanina ayrica tasinir (kelime_gecisi).
JEO_ESKI = {"de": ["rakete", "militär", "eskalation"], "en": ["missile", "military"]}
JEO_YENI = {"de": ["raketenbeschuss", "militärschlag", "militäreinsatz", "militäroffensive"], "en": ["missile strike", "military strike", "military action", "military operation"]}


def kelime_gecisi(cur):
    """TEK SEFERLIK: jeopolitik kalibinin genis kelimelerini somut ifadelerle degistirir ve genis kelimelerle dusmus BEKLEYEN tespitleri siler (onaylanan/reddedilen korunur;
    hala gecerli olan haber akistaysa ayni turda yeniden bulunur). Yeni kelime zaten varsa hicbir sey yapmaz; boylece sonradan elle yapilan duzenlemeler ezilmez. (silinen kelime, silinen tespit) doner."""
    cur.execute("select 1 from haber_kaliplari where kalip_key = 'jeopolitik'")
    if cur.fetchone() is None:
        return 0, 0
    cur.execute("select 1 from haber_kalip_kelime where kalip_key = 'jeopolitik' and dil = 'de' and kelime = 'raketenbeschuss'")
    if cur.fetchone() is not None:
        return 0, 0
    kelime = 0
    for dil, eski in JEO_ESKI.items():
        cur.execute("delete from haber_kalip_kelime where kalip_key = 'jeopolitik' and dil = %s and kelime = any(%s)", (dil, eski))
        kelime += cur.rowcount
    for dil, yeni in JEO_YENI.items():
        for k in yeni:
            cur.execute("insert into haber_kalip_kelime (kalip_key, dil, kelime) values ('jeopolitik', %s, %s) on conflict do nothing", (dil, k))
    cur.execute("delete from haber_tespit where kalip_key = 'jeopolitik' and durum = 'bekliyor' and eslesen ~* %s", ("^(" + "|".join(x for v in JEO_ESKI.values() for x in v) + ")",))
    print(f"Kelime gecisi (jeopolitik): {kelime} genis kelime kaldirildi, {cur.rowcount} bekleyen tespit silindi")
    return kelime, cur.rowcount


def kaliplari_yukle(cur):
    """Aktif kaliplar ve kelimeleri (2 kucuk sorgu). Yapi derle() girdisiyle aynidir."""
    cur.execute("select kalip_key, ad, yon_ipucu from haber_kaliplari where aktif order by olusturma, kalip_key")
    kaliplar = {r[0]: {"kalip_key": r[0], "ad": r[1], "yon_ipucu": r[2], "kelimeler": {}} for r in cur.fetchall()}
    if kaliplar:
        cur.execute("select kalip_key, dil, kelime from haber_kalip_kelime order by id")
        for kk, dil, kelime in cur.fetchall():
            if kk in kaliplar:
                kaliplar[kk]["kelimeler"].setdefault(dil, []).append(kelime)
    return list(kaliplar.values())


def tespitleri_yaz(cur, tespitler):
    """Kuyruga ekler ('bekliyor'); (kalip, url) cifti zaten varsa atlanir. Yeni eklenen satir sayisini doner."""
    if not tespitler:
        return 0
    from psycopg2.extras import execute_values
    sonuc = execute_values(cur, "insert into haber_tespit (kalip_key, haber_url, haber_kaynak, baslik, eslesen, yayin) values %s "
                                "on conflict (kalip_key, haber_url) do nothing returning id", tespitler, fetch=True)
    return len(sonuc)


def eski_tespitleri_sil(cur, simdi, gun=TESPIT_SAKLAMA_GUN):
    """Yalniz hala 'bekliyor' olan eski tespitleri siler; onaylanan ve reddedilenler korunur."""
    cur.execute("delete from haber_tespit where durum = 'bekliyor' and tespit_zamani < %s", (simdi - dt.timedelta(days=gun),))
    return cur.rowcount


def uygula(cur, maddeler, simdi):
    """Sema -> (bos ise) tohum -> kaliplari yukle -> maddeleri tara -> kuyruga yaz -> eskileri sil. (tohumlanan, aktif kalip, bulunan, yeni, silinen) doner."""
    cur.execute(SEMA_SQL)
    tohumlanan = tohumla(cur)
    kelime_gecisi(cur)
    derlenmis = derle(kaliplari_yukle(cur))
    tespitler = tara(maddeler, derlenmis)
    yeni = tespitleri_yaz(cur, tespitler)
    silinen = eski_tespitleri_sil(cur, simdi)
    return tohumlanan, len(derlenmis), len(tespitler), yeni, silinen


def guvenli_uygula(cur, maddeler, simdi):
    """uygula() hata verirse haber akisini DURDURMAZ: hata yazilir, hicbir tespit yazilmaz (None doner)."""
    try:
        s = uygula(cur, maddeler, simdi)
    except Exception as e:
        print(f"Kalip katmani HATA (haber akisi etkilenmedi, bu turda tespit yok): {type(e).__name__}: {str(e)[:200]}")
        return None
    print(f"Kalip katmani: aktif kalip {s[1]}, eslesen {s[2]}, kuyruga yeni {s[3]}, silinen eski bekleyen {s[4]}" + (f"; ilk kurulum, {s[0]} kalip tohumlandi" if s[0] else ""))
    return s

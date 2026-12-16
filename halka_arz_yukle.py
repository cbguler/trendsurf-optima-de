"""Halka Arz / yeni borsaya gelenler: Deutsche Borse (Frankfurter Wertpapierboerse) 'Neue Unternehmen' (New Companies) resmi istatistik listesi
-> Neon `ipo_listings` tablosu. Kaynak: cashmarket.deutsche-boerse.com (Regulierter Markt ve Open Market, tum yeni sirketler; ucretsiz, resmi).
Liste sayfasi (50'lik sayfa) son girisleri verir; her giris icin sirket detay sayfasi duz metin olarak okunur (ISIN, arz fiyati, arz hacmi, ...).
Ekran yalniz OKUR. Eksik alan bos birakilir (uydurma/tahmin yok). Calistirma: YAZ=1 ise yazar, aksi halde yalniz RAPOR.
Fail-safe: liste/detay okunamazsa veya hic giris ayristirilamazsa hicbir sey yazilmaz.
Ortam: NEON_DB_URL. Istege bagli: GUN (kac gun geriye; varsayilan 800), LIMIT (ilk N giris; 0 = hepsi)."""
import datetime as dt
import html as _html
import os
import re
import sys
import time

KOK = "https://www.cashmarket.deutsche-boerse.com"
LISTE = KOK + "/cash-en/Data-Tech/statistics/New-Companies"
UA = {"User-Agent": "Mozilla/5.0 (compatible; TrendSurfOptimaBot/1.0; +https://github.com/cbguler/trendsurf-optima-de)"}

SEMA_SQL = """
create table if not exists ipo_listings (
    kayit_id        text primary key,
    first_day       date,
    segment         text,
    tur             text,
    company         text not null,
    isin            text,
    symbol          text,
    country         text,
    supersector     text,
    sector          text,
    subsector       text,
    offering_start  date,
    offering_end    date,
    issuing_method  text,
    bb_low          double precision,
    bb_high         double precision,
    sub_price       double precision,
    first_price     double precision,
    placement_excl  double precision,
    placement_incl  double precision,
    placement_shares bigint,
    new_shares      bigint,
    existing_shares bigint,
    shares_first    bigint,
    mcap_first      double precision,
    mcap_ff         double precision,
    free_float_pct  double precision,
    chg_vs_issue    double precision,
    info            text,
    link            text,
    fetched_on      date not null
);
create index if not exists ipo_listings_day_idx on ipo_listings (first_day desc);
"""

TUR = {"new issue": "NI", "listing/introduction": "LI", "private placement": "PP", "dual listing": "DL", "transfer": "TR"}

# Detay sayfasindaki etiketler (sayfadaki sira). Her etiketin degeri, bir sonraki bulunan etikete kadar olan metindir.
ETIKETLER = [
    "Transparency Standard on First Quotation", "Transaction Type", "Supersector", "Sector", "Subsector", "Country", "Symbol",
    "First Trading Day", "ISIN", "Class", "Offering Period", "Issuing Method", "Bookbuilding Range", "Subscription Price", "First Price",
    "Leading Underwriter", "Underwriter", "Placement Volume excl. Greenshoe", "Placement Volume in Shares excl. Greenshoe",
    "Placement Volume incl. Greenshoe", "Placement Volume of Executed Greenshoe", "Placement Volume of New Shares",
    "Placement Volume of Existing Shares", "Greenshoe in Shares", "Greenshoe Executed in Shares", "Priority Allocation",
    "Allocation friends & family", "Capital Stock / Shares on First Quotation", "Total Market Cap on First Quotation",
    "Market Cap (Free Float) on First Quotation", "Free Float on First Quotation", "Change First Price compared to Issuing Price",
    "Further Information",
]
SON = ["Number of Shares in Lockup Period", "Shareholder Structure on First Quotation", "Company Data"]
AYLAR = {m: i + 1 for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}


def duz_metin(h):
    """HTML -> duz metin (script/style atilir, bosluklar sadelesir, varliklar cozulur)."""
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S)
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def tarih(s):
    """'Jul 13, 2026' -> date | None."""
    m = re.match(r"\s*([A-Za-z]{3})[a-z]*\.? (\d{1,2}), (\d{4})", s or "")
    if not m or m.group(1) not in AYLAR:
        return None
    try:
        return dt.date(int(m.group(3)), AYLAR[m.group(1)], int(m.group(2)))
    except ValueError:
        return None


def sayi(s):
    """'€ 1,072,843,174.40' / '2,450,000' / '-23.91 %' -> float | None; bos veya '-' -> None."""
    if s is None:
        return None
    t = re.sub(r"[€%\s]", "", s).replace(",", "")
    if t in ("", "-", "n/a"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def tam(s):
    v = sayi(s)
    return int(round(v)) if v is not None else None


def etiket_degerleri(metin):
    """Etiket -> deger sozlugu. Sira sabit oldugundan her etiket bir oncekinin bittigi yerden aranir (Sector/Supersector gibi ic ice adlar karismaz)."""
    a = metin.find("Transparency Standard on First Quotation")
    if a < 0:
        return {}
    b = len(metin)
    for s in SON:
        j = metin.find(s, a)
        if j >= 0:
            b = min(b, j)
    govde = metin[a:b]
    konum, bulunan, pos = [], [], 0
    for e in ETIKETLER:
        m = re.compile(r"(?<![A-Za-z])" + re.escape(e) + r"(?![A-Za-z])").search(govde, pos)
        if m:
            bulunan.append((e, m.start(), m.end()))
            pos = m.end()
    out = {}
    for i, (e, bas, son) in enumerate(bulunan):
        bit = bulunan[i + 1][1] if i + 1 < len(bulunan) else len(govde)
        v = govde[son:bit].strip()
        out[e] = "" if v in ("-", "") else v
    return out


def detay_ayristir(h):
    """Sirket detay sayfasi HTML'i -> alan sozlugu ({} = ayristirilamadi)."""
    t = duz_metin(h)
    d = etiket_degerleri(t)
    if not d or not d.get("First Trading Day"):
        return {}
    isin = (d.get("ISIN") or "").strip()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        isin = None
    donem = d.get("Offering Period", "")
    bas, bit = (None, None)
    if " - " in donem:
        x, y = donem.split(" - ", 1)
        bas, bit = tarih(x), tarih(y)
    aralik = re.findall(r"[\d.,]+", d.get("Bookbuilding Range", ""))
    bb = [sayi(x) for x in aralik]
    tur = TUR.get((d.get("Transaction Type") or "").strip().lower())
    ek = ""
    j = t.find("Further Information")
    if j >= 0:
        rest = t[j + len("Further Information"):]
        for s in SON + ["Contacts & Hotlines"]:
            k = rest.find(s)
            if k >= 0:
                rest = rest[:k]
        ek = rest.strip()
    return {
        "tur": tur, "isin": isin, "symbol": d.get("Symbol") or None, "country": d.get("Country") or None,
        "supersector": d.get("Supersector") or None, "sector": d.get("Sector") or None, "subsector": d.get("Subsector") or None,
        "first_day": tarih(d.get("First Trading Day")), "offering_start": bas, "offering_end": bit,
        "issuing_method": d.get("Issuing Method") or None,
        "bb_low": bb[0] if len(bb) >= 1 else None, "bb_high": bb[1] if len(bb) >= 2 else None,
        "sub_price": sayi(d.get("Subscription Price")), "first_price": sayi(d.get("First Price")),
        "placement_excl": sayi(d.get("Placement Volume excl. Greenshoe")), "placement_incl": sayi(d.get("Placement Volume incl. Greenshoe")),
        "placement_shares": tam(d.get("Placement Volume in Shares excl. Greenshoe")), "new_shares": tam(d.get("Placement Volume of New Shares")),
        "existing_shares": tam(d.get("Placement Volume of Existing Shares")), "shares_first": tam(d.get("Capital Stock / Shares on First Quotation")),
        "mcap_first": sayi(d.get("Total Market Cap on First Quotation")), "mcap_ff": sayi(d.get("Market Cap (Free Float) on First Quotation")),
        "free_float_pct": sayi(d.get("Free Float on First Quotation")), "chg_vs_issue": sayi(d.get("Change First Price compared to Issuing Price")),
        "info": ek or None,
    }


def liste_ayristir(h):
    """Liste sayfasi HTML'i -> [{'kayit_id','tarih','segment','tur','ad','link'}]."""
    out = []
    for b in re.findall(r'<div class="teasable-search-result-container">.*?</div>\s*</div>\s*</div>', h, flags=re.S):
        ad = re.search(r'search-result-description">([^<]+)<', b)
        tr = re.search(r'search-result-date">([^<]+)<', b)
        ln = re.search(r'href="([^"]+)"\s+class="teasable-search-result-link"', b)
        tg = re.search(r'<div class="search-result-tagline">\s*([^<]+?)\s*</div>', b)
        if not (ad and tr and ln):
            continue
        link = _html.unescape(ln.group(1))
        kid = re.search(r"-(\d+)$", link)
        segment, tur = None, None
        if tg:
            m = re.match(r"\s*(.*?)\s*\(\s*(.*?)\s*\)\s*$", _html.unescape(tg.group(1)))
            if m:
                segment, tur = m.group(1) or None, TUR.get(m.group(2).strip().lower())
        out.append({"kayit_id": kid.group(1) if kid else link, "tarih": tarih(_html.unescape(tr.group(1))), "segment": segment, "tur": tur,
                    "ad": _html.unescape(ad.group(1)).strip(), "link": link if link.startswith("http") else KOK + link})
    return out


def sayfa_50_adresi(h):
    """Liste sayfasindaki 'sayfa basina 50' secenegi (durum parametreli adres) -> tam URL | None."""
    m = re.search(r'value="([^"]*hitsPerPage=50[^"]*)"', h)
    if not m:
        return None
    u = _html.unescape(m.group(1))
    return u if u.startswith("http") else KOK + u


def al(url, requests, deneme=3):
    for i in range(deneme):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                r.encoding = "utf-8"
                return r.text
            print(f"  deneme {i + 1}: HTTP {r.status_code} {url[-60:]}")
        except Exception as e:
            print(f"  deneme {i + 1}: {type(e).__name__} {url[-60:]}")
        time.sleep(4)
    return None


def main():
    import psycopg2
    import requests
    from psycopg2.extras import execute_values
    yaz = os.environ.get("YAZ", "0") == "1"
    gun = int(os.environ.get("GUN", "800"))
    limit = int(os.environ.get("LIMIT", "0"))
    bugun = dt.datetime.now(dt.timezone.utc).date()
    esik = bugun - dt.timedelta(days=gun)
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}; bugun (UTC) {bugun}; son {gun} gun (>= {esik})")
    h = al(LISTE, requests)
    if not h:
        print("Liste sayfasi okunamadi; hicbir sey yazilmadi.")
        return
    u50 = sayfa_50_adresi(h)
    girisler = liste_ayristir(al(u50, requests) or "") if u50 else []
    if not girisler:
        girisler = liste_ayristir(h)
        print("UYARI: 50'lik sayfa alinamadi; yalniz ilk 10 giris var.")
    print(f"Listede {len(girisler)} giris; en yeni {girisler[0]['tarih'] if girisler else None}, en eski {girisler[-1]['tarih'] if girisler else None}")
    if girisler and girisler[-1]["tarih"] and girisler[-1]["tarih"] > esik:
        print(f"UYARI: liste {gun} gunu tam kapsamiyor (en eski giris {girisler[-1]['tarih']}).")
    secili = [g for g in girisler if g["tarih"] and g["tarih"] >= esik]
    if limit:
        secili = secili[:limit]
    kayit, hatali = [], []
    for g in secili:
        dh = al(g["link"], requests)
        d = detay_ayristir(dh) if dh else {}
        if not d:
            hatali.append(g["ad"])
            continue
        if d["first_day"] != g["tarih"]:
            print(f"  UYARI {g['ad']}: liste tarihi {g['tarih']} != detay tarihi {d['first_day']}")
        d.update({"kayit_id": g["kayit_id"], "segment": g["segment"], "company": g["ad"], "link": g["link"]})
        d["tur"] = d.get("tur") or g["tur"]
        kayit.append(d)
        time.sleep(0.7)
    print(f"Ayristirilan: {len(kayit)}; hatali/bos: {len(hatali)} {hatali}")
    for d in kayit:
        print(f"  {d['first_day']} {d['tur'] or '--'} {d['segment'] or '--':16} {d['company'][:34]:34} {d['isin'] or '-':12} arz={d['sub_price']} ilk={d['first_price']} hacim={d['placement_excl']}")
    if not kayit:
        print("Hic kayit ayristirilamadi; hicbir sey yazilmadi.")
        return
    if not yaz:
        print("YALNIZ RAPOR: veritabanina yazilmadi.")
        return
    alan = ["kayit_id", "first_day", "segment", "tur", "company", "isin", "symbol", "country", "supersector", "sector", "subsector", "offering_start",
            "offering_end", "issuing_method", "bb_low", "bb_high", "sub_price", "first_price", "placement_excl", "placement_incl", "placement_shares",
            "new_shares", "existing_shares", "shares_first", "mcap_first", "mcap_ff", "free_float_pct", "chg_vs_issue", "info", "link"]
    satirlar = [tuple(d.get(a) for a in alan) + (bugun,) for d in kayit]
    con = psycopg2.connect(os.environ["NEON_DB_URL"])
    try:
        with con, con.cursor() as cur:
            cur.execute(SEMA_SQL)
            tum = alan + ["fetched_on"]
            guncelle = ", ".join(f"{a} = excluded.{a}" for a in tum if a != "kayit_id")
            execute_values(cur, f"insert into ipo_listings ({', '.join(tum)}) values %s on conflict (kayit_id) do update set {guncelle}", satirlar)
            cur.execute("select count(*), max(first_day) from ipo_listings")
            print("Yazildi. Tabloda (satir, en yeni gun):", cur.fetchone())
    finally:
        con.close()


if __name__ == "__main__":
    main()
    sys.exit(0)

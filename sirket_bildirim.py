"""Portfoylerdeki ABD/Kanada sirketlerinin resmi SEC bildirimleri (KAP sirket bildirimlerinin karsiligi; yalniz BILGI, skora dokunmaz).
Kaynak: data.sec.gov/submissions (resmi, ucretsiz, anahtarsiz). Yalniz kullanicilarin portfoyunde bulunan ve edgar_map'te SEC numarasi (CIK) olan hisseler okunur.
Alman sirketleri icin izin veren otomatik kaynak bulunamadi (22.12.2026): BaFin yonetici islemleri veritabani ve Unternehmensregister aramasi robots.txt ile kapali, EQS News veritabaninda saklamayi yazili izne bagliyor.
SEC kurali: iletisim bilgisi iceren User-Agent (SEC_USER_AGENT gizli degiskeni) ve saniyede en fazla 10 istek."""
import datetime as dt

ADRES = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SAKLAMA_GUN = 30
# 8-K / 8-K/A kalem numarasi -> ekrandaki ad (de_i18n 'sec_...'). 9.01 (ekler) tek basina bilgi tasimaz.
KALEM = {"1.01": "sozlesme", "1.02": "sozlesme_bitis", "1.03": "iflas", "1.04": "maden_guvenlik", "1.05": "siber", "2.01": "satinalma", "2.02": "sonuclar", "2.03": "borclanma", "2.04": "borc_hizlanma",
         "2.05": "yeniden_yapi", "2.06": "deger_kaybi", "3.01": "kotasyon", "3.02": "kayitsiz_satis", "3.03": "hak_degisimi", "4.01": "denetci", "4.02": "tablo_guvenilmez", "5.01": "kontrol", "5.02": "yonetim",
         "5.03": "esas_sozlesme", "5.04": "plan", "5.05": "etik", "5.06": "kabuk", "5.07": "genel_kurul", "5.08": "aday", "7.01": "kamu_aciklama", "8.01": "diger"}
FORM = {"10-K": "yillik", "10-Q": "ceyrek", "20-F": "yillik", "40-F": "yillik", "6-K": "yabanci", "NT 10-K": "gecikme", "NT 10-Q": "gecikme", "NT 20-F": "gecikme", "25": "kottan_cikis", "25-NSE": "kottan_cikis",     # cogu zaman vadesi gelen bir tahvil (canli ornek: Apple 09.11.2026); bu yuzden risk sayilmaz
       
        "SC TO-T": "devralma", "SC TO-I": "geri_alim", "SC 14D9": "devralma", "DEFM14A": "devralma", "SC 13E3": "devralma", "15-12G": "kayit_silme", "15-12B": "kayit_silme"}
RISK = {"iflas", "borc_hizlanma", "deger_kaybi", "kotasyon", "tablo_guvenilmez", "gecikme", "siber", "kayit_silme"}      # ekranda one cikarilir (Claude'un secimi)

SEMA_SQL = """
create table if not exists sirket_bildirim (
    instrument_id integer not null,
    kimlik        text not null,
    form          text not null,
    kalemler      text[] not null default '{}',
    tarih         date not null,
    kabul         timestamptz,
    url           text not null,
    primary key (instrument_id, kimlik)
);
alter table sirket_bildirim enable row level security;
"""


def ayikla(j, cik, en_eski):
    """submissions JSON -> [(kimlik, form, [tur anahtarlari], tarih, kabul, url)]; yalniz en_eski'den yeni ve bilinen formlar. Bicim bozuksa kayit atlanir."""
    r = ((j or {}).get("filings") or {}).get("recent") or {}
    cikti = []
    for i, no in enumerate(r.get("accessionNumber") or []):
        try:
            tarih = dt.date.fromisoformat(r["filingDate"][i])
            form = r["form"][i]
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if tarih < en_eski:
            continue
        taban = form[:-2] if form.endswith("/A") else form                    # duzeltme (/A) ayni ture girer; form metni oldugu gibi saklanir
        if taban == "8-K":
            ham = [x.strip() for x in str((r.get("items") or [""] * (i + 1))[i] or "").split(",")]
            turler = [KALEM[x] for x in ham if x in KALEM]
        elif taban in FORM:
            turler = [FORM[taban]]
        else:
            continue
        if not turler:
            continue
        try:
            kabul = dt.datetime.fromisoformat(str(r["acceptanceDateTime"][i]).replace("Z", "+00:00"))
        except (KeyError, IndexError, ValueError):
            kabul = None
        belge = (r.get("primaryDocument") or [""] * (i + 1))[i]
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{no.replace('-', '')}/" + (belge or "")
        cikti.append((no, form, turler, tarih, kabul, url))
    return cikti


def saatlik(cur, simdi, ua, getir=None):
    """Portfoylerdeki SEC'li hisselerin son bildirimlerini yazar. (hisse, okunan sirket, yeni bildirim) doner."""
    from psycopg2.extras import execute_values
    if getir is None:
        import edgar_yukle
        getir = edgar_yukle.sec_getir
    cur.execute(SEMA_SQL)
    cur.execute("select to_regclass('app_portfolio') is not null and to_regclass('edgar_map') is not null")
    if not cur.fetchone()[0]:
        return 0, 0, 0
    cur.execute("select distinct p.instrument_id, m.cik from app_portfolio p join edgar_map m on m.instrument_id = p.instrument_id order by 1")
    hisse = cur.fetchall()
    en_eski, veri, satir = simdi.date() - dt.timedelta(days=SAKLAMA_GUN), {}, []
    for iid, cik in hisse:
        if cik not in veri:
            kod, j = getir(ua, ADRES.format(cik=int(cik)))
            veri[cik] = ayikla(j, cik, en_eski) if kod == 200 else None
        satir += [(iid, *b) for b in veri[cik] or []]
    yeni = 0
    if satir:
        yeni = len(execute_values(cur, "insert into sirket_bildirim (instrument_id, kimlik, form, kalemler, tarih, kabul, url) values %s on conflict do nothing returning 1", satir, page_size=1000, fetch=True))
    cur.execute("delete from sirket_bildirim where tarih < %s", (en_eski,))
    return len(hisse), sum(v is not None for v in veri.values()), yeni


def guvenli_saatlik(cur, simdi, ua):
    """SEC hatti hata verirse haber akisi durmaz."""
    if not ua:
        print("SEC bildirimleri: SEC_USER_AGENT tanimli degil, atlandi")
        return None
    try:
        s = saatlik(cur, simdi, ua)
        print(f"SEC bildirimleri: portfoylerde {s[0]} ABD/Kanada hissesi, okunan sirket {s[1]}, yeni bildirim {s[2]}")
        return s
    except Exception as e:
        print(f"SEC hatti HATA (haber akisi etkilenmedi): {type(e).__name__}")
        return None

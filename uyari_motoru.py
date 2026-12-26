"""Kullanici tanimli uyarilar (Faz F; TV'deki Kar Realizasyonu Uyari Sistemi + fiyat esigi + haber kalibi secimi).
haber_izle.yml icinde haber taramasindan sonra calisir (veritabani zaten uyanik: Neon islem suresi artmaz). Streamlit'e bagimli degildir.
  1) Zirveden dusus: portfoydeki varligin takip basladigindan beri gordugu en yuksek anlik EUR fiyatindan esik kadar dusmesi (TV peak_tracker ile ayni kurallar).
  2) Fiyat esigi: kullanicinin yazdigi fiyatin ustune cikma / altina inme; bir kez uyarir ve kapanir.
  3) Haber kalibi: kullanicinin sectigi kaliplarda DOGRULANMIS olay.
Uyari once uyari_kayit'a yazilir (uygulamada gorunur, anahtar tekil: ayni olay iki kez uyarmaz), sonra kullanicinin KENDI adresine tek e-postada toplanir. E-posta istenmemisse ya da SMTP gizli degiskenleri
yoksa yalniz uygulamada kalir. Depo herkese acik: gunluge e-posta, kullanici ya da portfoy satiri YAZILMAZ, yalniz sayilar."""
import datetime as dt
import html
import os
import smtplib
import sys
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from zoneinfo import ZoneInfo

import de_canli as DC
import de_i18n as I

VARSAYILAN = {"zirve_acik": True, "esik_pct": 3.0, "kar_only": True, "siklik_dk": 20, "tekrar": "peak_break", "emir_formul": "peak_minus_threshold", "haber_acik": False, "haber_kaliplar": [], "eposta_acik": True}
TEKRARLAR = ("peak_break", "once", "hourly")
FORMULLER = ("peak_minus_threshold", "current_price", "info_only")
SIKLIKLAR = (20, 40, 60)           # tarama 20 dakikada bir; katlari olmayan siklik tutulamaz
ESKI_SIKLIK = {10: 20, 30: 20}     # 26.12.2026 oncesi kayitlar: 10 ve 30 dakika en yakin tutulabilir aralik olan 20'ye
HABER_SAAT = 24                    # yalniz son 24 saatte dogrulanan olay uyarir (kalip yeni secilince eski olaylar yagmasin)
BAYAT_DK = 90                      # anlik fiyat bundan eskiyse (kapali piyasa, islemsiz varlik) zirve/esik karari verilmez
EPOSTA_TEKRAR_SAAT = 6             # gonderilemeyen e-posta bu sure icinde yeniden denenir
SAKLAMA_GUN = 60
UYGULAMA = "https://trendsurfoptima-de.streamlit.app/"
BERLIN = ZoneInfo("Europe/Berlin")

SEMA_SQL = """
create table if not exists uyari_ayar (
    user_id integer primary key references app_users (id) on delete cascade,
    zirve_acik boolean not null, esik_pct numeric(6,2) not null, kar_only boolean not null, siklik_dk integer not null, tekrar text not null, emir_formul text not null,
    haber_acik boolean not null, haber_kaliplar text[] not null default '{}', eposta_acik boolean not null,
    son_kontrol timestamptz, deneme_istek timestamptz, deneme_sonuc text, guncelleme timestamptz not null default now());
create table if not exists uyari_zirve (
    user_id integer not null references app_users (id) on delete cascade, instrument_id integer not null,
    zirve double precision not null, zirve_zaman timestamptz not null, uyarildi boolean not null default false, son_uyari timestamptz, primary key (user_id, instrument_id));
create table if not exists uyari_fiyat (
    id bigserial primary key, user_id integer not null references app_users (id) on delete cascade, instrument_id integer not null,
    yon text not null check (yon in ('ust', 'alt')), esik double precision not null check (esik > 0), aktif boolean not null default true, olusturma timestamptz not null default now(), tetiklendi timestamptz, tetik_fiyat double precision);
create table if not exists uyari_kayit (
    id bigserial primary key, user_id integer not null references app_users (id) on delete cascade, anahtar text not null, tur text not null check (tur in ('zirve', 'fiyat', 'haber')),
    instrument_id integer, veri jsonb not null, zaman timestamptz not null default now(), okundu boolean not null default false, eposta text not null default 'yok', unique (user_id, anahtar));
create index if not exists uyari_kayit_son on uyari_kayit (user_id, zaman desc);
alter table uyari_ayar enable row level security;
alter table uyari_zirve enable row level security;
alter table uyari_fiyat enable row level security;
alter table uyari_kayit enable row level security;
"""


# ---- kurallar (saf) ----
def ayar_duzelt(a):
    """Eksik/gecersiz degerleri varsayilana ceker (TV sinirlari: esik %0,5-20)."""
    s = {**VARSAYILAN, **{k: v for k, v in (a or {}).items() if k in VARSAYILAN and v is not None}}
    s["esik_pct"] = min(20.0, max(0.5, float(s["esik_pct"])))
    d = ESKI_SIKLIK.get(int(s["siklik_dk"]), int(s["siklik_dk"]))
    s["siklik_dk"] = d if d in SIKLIKLAR else VARSAYILAN["siklik_dk"]
    s["tekrar"] = s["tekrar"] if s["tekrar"] in TEKRARLAR else "peak_break"
    s["emir_formul"] = s["emir_formul"] if s["emir_formul"] in FORMULLER else "peak_minus_threshold"
    s["haber_kaliplar"] = [str(x) for x in s["haber_kaliplar"]]
    return s


def zamani_geldi(siklik, son, simdi):
    """20 dakikalik tarama icinde kullanicinin sikligi doldu mu? 4 dakikalik pay: GitHub calismalari birkac dakika kayar."""
    return son is None or (simdi - son).total_seconds() >= siklik * 60 - 240


def birlestir(satirlar):
    """[(instrument_id, adet, birim maliyet)] -> {iid: (toplam adet, agirlikli ortalama maliyet)}: ayni varligin birden cok alimi TEK pozisyondur."""
    s = {}
    for i, q, m in satirlar:
        a, b = s.get(i, (0.0, 0.0))
        s[i] = (a + float(q), b + float(q) * float(m))
    return {i: (q, t / q if q else 0.0) for i, (q, t) in s.items()}


def tavsiye(zirve, fiyat, esik, formul):
    return zirve * (1 - esik / 100) if formul == "peak_minus_threshold" else fiyat if formul == "current_price" else None


def zirve_karari(kayit, fiyat, maliyet, ayar, simdi):
    """kayit: {'zirve','uyarildi','son_uyari'} | None. -> (yeni kayit, uyari mi, dusus %). Yeni zirve uyari hakkini yeniler (TV: 'peak kirildikca')."""
    if kayit is None or fiyat > kayit["zirve"]:
        return {"zirve": fiyat, "zirve_zaman": simdi, "uyarildi": False, "son_uyari": (kayit or {}).get("son_uyari")}, False, 0.0
    dusus = (kayit["zirve"] - fiyat) / kayit["zirve"] * 100
    if dusus + 1e-9 < ayar["esik_pct"] or (ayar["kar_only"] and fiyat <= maliyet):
        return kayit, False, dusus
    son = kayit["son_uyari"]
    izin = {"peak_break": not kayit["uyarildi"], "once": son is None, "hourly": son is None or (simdi - son).total_seconds() >= 3600 - 240}[ayar["tekrar"]]
    return ({**kayit, "uyarildi": True, "son_uyari": simdi}, True, dusus) if izin else (kayit, False, dusus)


def esik_asildi(yon, esik, fiyat):
    return fiyat >= esik if yon == "ust" else fiyat <= esik


# ---- anlik fiyat ----
def borsa_acik(simdi):
    """Xetra saatleri (Berlin, hafta ici 09:00-17:50; kapanis muzayedesi dahil). Tatil gunleri bayat fiyat kuraliyla elenir."""
    b = simdi.astimezone(BERLIN)
    return b.weekday() < 5 and dt.time(9, 0) <= b.time() <= dt.time(17, 50)


def fiyatlar(varliklar, simdi, yahoo=DC.yahoo_getir, bitvavo=DC.bitvavo_getir):
    """varliklar: [(iid, tur, mnemonic, isin, para, sembol, son kapanis (yerel), son kapanis (EUR))] -> {iid: anlik EUR fiyat}. Bayat, birimi uyusmayan ya da kaynagi yanit vermeyen varlik YOKTUR (tahmin edilmez)."""
    from bitvavo_ohlc import pazar_adi
    import doviz_yukle as DV
    s, istek = {}, []
    kripto = [v for v in varliklar if v[1] == "CRYPTO"]
    if kripto:
        hr = bitvavo() or {}
        for v in kripto:
            _isle(s, v, hr.get(pazar_adi(v[3])), simdi, False)
    hafta_ici = simdi.astimezone(BERLIN).weekday() < 5
    for v in varliklar:
        if v[1] == "FX" and hafta_ici:
            istek.append((v, DV.yahoo_sembol(v[2]), True))
        elif v[1] not in ("CRYPTO", "FX") and v[5] and borsa_acik(simdi):
            istek.append((v, v[5], False))
    if istek:
        with ThreadPoolExecutor(6) as ex:
            for (v, _sym, ters), veri in zip(istek, ex.map(lambda x: yahoo(x[1]), istek)):
                _isle(s, v, veri, simdi, ters)
    return s


def _isle(s, v, veri, simdi, ters):
    if not veri or not veri.get("zaman") or simdi.timestamp() - veri["zaman"] > BAYAT_DK * 60:
        return
    r = DC.satir_uygula(float(v[7]) if v[7] else None, float(v[6]) if v[6] else None, None, None, v[4], veri, ters=ters, kontrol_para=v[1] not in ("CRYPTO", "FX"))
    if r and r[0]:
        s[v[0]] = r[0]


# ---- metin ----
def fiyat_yaz(x, dil):
    return I.sayi(x, 6 if x < 0.01 else 4 if x < 1 else 2, dil) + " EUR"


def satir_metni(tur, v, dil):
    """Uyari kaydinin baslik ve aciklama metni (uygulama ve e-posta ortak)."""
    t = lambda k, **kw: I.t(k, dil, **kw)
    if tur == "zirve":
        m = t("ua_txt_peak", p=I.sayi(v["dusus"], 1, dil), z=fiyat_yaz(v["zirve"], dil), f=fiyat_yaz(v["fiyat"], dil), m=fiyat_yaz(v["maliyet"], dil))
        return f"{v['kod']} ({v['ad']})", m + (" " + t("ua_txt_order", f=fiyat_yaz(v["tavsiye"], dil)) if v.get("tavsiye") else "")
    if tur == "fiyat":
        return f"{v['kod']} ({v['ad']})", t("ua_txt_above" if v["yon"] == "ust" else "ua_txt_below", e=fiyat_yaz(v["esik"], dil), f=fiyat_yaz(v["fiyat"], dil))
    a = I.t("ev_cat_" + v["kalip"], dil)
    return (v["kalip_ad"] if a == "ev_cat_" + v["kalip"] else a), v.get("cumle_" + dil) or v.get("cumle_en") or v.get("cumle_tr") or ""


def eposta_html(satirlar, dil, deneme=False):
    """satirlar: [(tur, veri)]. Telefon ekranina uygun kartlar; butun metin kacislidir."""
    t, e = lambda k, **kw: I.t(k, dil, **kw), html.escape
    kart = ""
    for tur, v in satirlar:
        b, m = satir_metni(tur, v, dil)
        kart += (f"<div style='border:1px solid #dbe3ef;border-left:4px solid #1e3a8a;border-radius:8px;padding:12px 14px;margin:0 0 12px'><div style='font-size:12px;color:#6b7280'>{e(t('ua_kind_' + tur))}</div>"
                 f"<div style='font-size:16px;font-weight:700;color:#1b2a4a;margin:2px 0 6px'>{e(b)}</div><div style='font-size:14px;color:#1f2937;line-height:1.5'>{e(m)}</div></div>")
    ust = f"<p style='background:#fef3c7;border-radius:8px;padding:10px 14px;color:#78350f;font-size:14px'>{e(t('ua_mail_test'))}</p>" if deneme else ""
    return (f"<!DOCTYPE html><html lang='{dil}'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'></head>"
            f"<body style='margin:0;background:#f3f4f6;font-family:-apple-system,Segoe UI,Roboto,sans-serif'><div style='max-width:640px;margin:16px auto;background:#fff;border-radius:12px;overflow:hidden'>"
            f"<div style='background:#1e3a8a;color:#fff;padding:18px 22px'><div style='font-size:20px;font-weight:800'>TrendSurf Optima DE</div><div style='font-size:14px;opacity:.9'>{e(t('ua_mail_head'))}</div></div>"
            f"<div style='padding:18px 22px'>{ust}{kart}<p style='font-size:13px;color:#4b5563;line-height:1.5'>{e(t('ua_mail_note'))}</p>"
            f"<p style='font-size:14px'><a href='{UYGULAMA}' style='color:#1e3a8a'>{e(t('ua_mail_open'))}</a></p></div></div></body></html>")


def smtp_gonder(alici, konu, govde, duz):
    kul, sif = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASS")
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = konu, f"TrendSurf Optima DE <{kul}>", alici
    m.set_content(duz)
    m.add_alternative(govde, subtype="html")
    with smtplib.SMTP(os.environ.get("SMTP_HOST") or "smtp.gmail.com", int(os.environ.get("SMTP_PORT") or 587), timeout=30) as s:
        s.starttls()
        s.login(kul, sif)
        s.send_message(m)


# ---- akis ----
def calistir(url, simdi=None, fiyat_al=fiyatlar, gonder=smtp_gonder, smtp_var=None):
    import psycopg2
    from psycopg2.extras import Json, execute_values
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    smtp_var = bool(os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASS")) if smtp_var is None else smtp_var
    say = {"kullanici": 0, "varlik": 0, "fiyat": 0, "zirve": 0, "esik": 0, "haber": 0, "eposta": 0, "eposta_hata": 0}
    conn = psycopg2.connect(url, connect_timeout=30)
    try:
        cur = conn.cursor()
        cur.execute(SEMA_SQL)
        conn.commit()
        alan = list(VARSAYILAN)
        cur.execute(f"select u.id, u.lang, u.email, a.son_kontrol, a.deneme_istek, a.user_id is not null, {', '.join('a.' + x for x in alan)} from app_users u left join uyari_ayar a on a.user_id = u.id "
                    "where u.is_active and (a.user_id is not null or exists (select 1 from uyari_fiyat f where f.user_id = u.id and f.aktif))")
        kul = []
        for r in cur.fetchall():
            a = ayar_duzelt(dict(zip(alan, r[6:])))
            if not r[5]:                                          # yalniz fiyat esigi tanimlamis, ayar kaydetmemis kullanici: digerleri kapali sayilir
                a.update(zirve_acik=False, haber_acik=False)
            kul.append({"id": r[0], "dil": r[1] if r[1] in ("tr", "de", "en") else "tr", "eposta": r[2], "son": r[3], "deneme": r[4], "ayar": a})
        sira = [k for k in kul if zamani_geldi(k["ayar"]["siklik_dk"], k["son"], simdi)]
        say["kullanici"] = len(sira)
        ids = [k["id"] for k in sira]
        zirveci = [k["id"] for k in sira if k["ayar"]["zirve_acik"]]
        cur.execute("select user_id, instrument_id, quantity, unit_cost_eur from app_portfolio where user_id = any(%s)", (zirveci,))
        poz = {}
        for u, i, q, m in cur.fetchall():
            poz.setdefault(u, []).append((i, q, m))
        cur.execute("select id, user_id, instrument_id, yon, esik from uyari_fiyat where aktif and user_id = any(%s)", (ids,))
        esikler = cur.fetchall()
        idler = sorted({i for p in poz.values() for i, _q, _m in p} | {e[2] for e in esikler})
        ad, fiyat = {}, {}
        if idler:
            cur.execute("""select i.instrument_id, i.instrument_type, i.mnemonic, i.isin, i.currency, s.symbol, px.close,
                                  case when i.instrument_type = 'CRYPTO' or i.currency = 'EUR' then px.close else px.close / fp.rate end, i.name
                           from instruments i left join price_status s using (instrument_id)
                           join lateral (select d, close from prices where instrument_id = i.instrument_id and close > 0 order by d desc limit 1) px on true
                           left join lateral (select rate from fx_rates where currency = i.currency and d <= px.d order by d desc limit 1) fp on true
                           where i.instrument_id = any(%s)""", (idler,))
            v = cur.fetchall()
            ad = {r[0]: (r[2], str(r[8]).strip()) for r in v}
            conn.commit()                                        # fiyat beklerken islem acik kalmasin
            fiyat = fiyat_al([r[:8] for r in v], simdi)
        say["varlik"], say["fiyat"] = len(idler), len(fiyat)
        yeni = []                                                # (user_id, anahtar, tur, iid, veri)
        # 1) zirveden dusus
        cur.execute("select user_id, instrument_id, zirve, zirve_zaman, uyarildi, son_uyari from uyari_zirve where user_id = any(%s)", (zirveci,))
        kayitlar = {(r[0], r[1]): {"zirve": r[2], "zirve_zaman": r[3], "uyarildi": r[4], "son_uyari": r[5]} for r in cur.fetchall()}
        yaz = []
        for k in sira:
            for i, (q, m) in birlestir(poz.get(k["id"], [])).items():
                if i not in fiyat:
                    continue
                eski = kayitlar.get((k["id"], i))
                kyt, uyar, dusus = zirve_karari(eski, fiyat[i], m, k["ayar"], simdi)
                if kyt is not eski:
                    yaz.append((k["id"], i, kyt["zirve"], kyt["zirve_zaman"], kyt["uyarildi"], kyt["son_uyari"]))
                if uyar:
                    say["zirve"] += 1
                    yeni.append((k["id"], f"zirve:{i}:{simdi:%Y%m%d%H%M}", "zirve", i, {"kod": ad[i][0], "ad": ad[i][1], "zirve": kyt["zirve"], "fiyat": fiyat[i], "maliyet": m, "adet": q, "dusus": dusus,
                                                                                       "tavsiye": tavsiye(kyt["zirve"], fiyat[i], k["ayar"]["esik_pct"], k["ayar"]["emir_formul"])}))
        if yaz:
            execute_values(cur, "insert into uyari_zirve (user_id, instrument_id, zirve, zirve_zaman, uyarildi, son_uyari) values %s on conflict (user_id, instrument_id) do update set "
                                "zirve = excluded.zirve, zirve_zaman = excluded.zirve_zaman, uyarildi = excluded.uyarildi, son_uyari = excluded.son_uyari", yaz)
        cur.execute("delete from uyari_zirve z where not exists (select 1 from app_portfolio p where p.user_id = z.user_id and p.instrument_id = z.instrument_id)")      # satilan varligin zirvesi yeni alimda kullanilmaz
        # 2) fiyat esigi
        for fid, u, i, yon, esik in esikler:
            if i in fiyat and esik_asildi(yon, esik, fiyat[i]):
                say["esik"] += 1
                cur.execute("update uyari_fiyat set aktif = false, tetiklendi = %s, tetik_fiyat = %s where id = %s", (simdi, fiyat[i], fid))
                yeni.append((u, f"fiyat:{fid}", "fiyat", i, {"kod": ad[i][0], "ad": ad[i][1], "yon": yon, "esik": esik, "fiyat": fiyat[i]}))
        # 3) haber kalibi
        haberci = [k for k in sira if k["ayar"]["haber_acik"] and k["ayar"]["haber_kaliplar"]]
        cur.execute("select to_regclass('haber_olay') is not null")
        if haberci and cur.fetchone()[0]:
            cur.execute("select o.id, o.kalip_key, k.ad, o.cumle_tr, o.cumle_de, o.cumle_en from haber_olay o join haber_kaliplari k using (kalip_key) where o.dogrulandi and o.dogrulama_zamani >= %s order by o.id", (simdi - dt.timedelta(hours=HABER_SAAT),))
            for oid, key, kad, ctr, cde, cen in cur.fetchall():
                for k in haberci:
                    if key in k["ayar"]["haber_kaliplar"]:
                        yeni.append((k["id"], f"haber:{oid}", "haber", None, {"kalip": key, "kalip_ad": kad, "cumle_tr": ctr, "cumle_de": cde, "cumle_en": cen}))
        if yeni:
            r = execute_values(cur, "insert into uyari_kayit (user_id, anahtar, tur, instrument_id, veri, zaman, eposta) values %s on conflict (user_id, anahtar) do nothing returning tur",
                               [(u, a, tur, i, Json(v), simdi, "bekliyor") for u, a, tur, i, v in yeni], fetch=True)
            say["haber"] = sum(x[0] == "haber" for x in r)
        cur.execute("update uyari_ayar set son_kontrol = %s where user_id = any(%s)", (simdi, ids))
        cur.execute("delete from uyari_kayit where zaman < %s", (simdi - dt.timedelta(days=SAKLAMA_GUN),))
        conn.commit()
        # e-posta: kullanici basina tek ileti; hata digerlerini durdurmaz
        for k in kul:
            cur.execute("select id, tur, veri from uyari_kayit where user_id = %s and eposta in ('bekliyor', 'hata') and zaman >= %s order by id", (k["id"], simdi - dt.timedelta(hours=EPOSTA_TEKRAR_SAAT)))
            b = cur.fetchall()
            if b and not k["ayar"]["eposta_acik"]:
                cur.execute("update uyari_kayit set eposta = 'kapali' where id = any(%s)", ([x[0] for x in b],)); conn.commit(); b = []
            for deneme, liste in ((False, [(x[1], x[2]) for x in b]), (True, ORNEK if k["deneme"] else [])):
                if not liste:
                    continue
                sonuc = "smtp_yok"
                if smtp_var:
                    try:
                        konu = I.t("ua_mail_subj_test" if deneme else "ua_mail_subj", k["dil"], n=len(liste))
                        gonder(k["eposta"], konu, eposta_html(liste, k["dil"], deneme), "\n\n".join(" - ".join(satir_metni(tr, v, k["dil"])) for tr, v in liste) + "\n\n" + UYGULAMA)
                        sonuc = "gonderildi"; say["eposta"] += 1
                    except Exception as e:
                        sonuc = "hata"; say["eposta_hata"] += 1
                        print(f"UYARI: e-posta gonderilemedi: {type(e).__name__}")
                if deneme:
                    cur.execute("update uyari_ayar set deneme_istek = null, deneme_sonuc = %s where user_id = %s", (f"{sonuc}|{simdi.isoformat()}", k["id"]))
                else:
                    cur.execute("update uyari_kayit set eposta = %s where id = any(%s)", ("bekliyor" if sonuc == "smtp_yok" else sonuc, [x[0] for x in b]))
                conn.commit()
        print(f"UYARILAR: kontrol edilen kullanici {say['kullanici']}, varlik {say['varlik']}, anlik fiyat {say['fiyat']}; yeni zirve uyarisi {say['zirve']}, fiyat esigi {say['esik']}, haber {say['haber']}; "
              f"e-posta gonderilen {say['eposta']}, hata {say['eposta_hata']}, SMTP {'tanimli' if smtp_var else 'TANIMLI DEGIL'}")
        return say
    finally:
        conn.close()


ORNEK = [("zirve", {"kod": "XYZ", "ad": "Beispiel AG", "zirve": 105.0, "fiyat": 101.2, "maliyet": 92.0, "adet": 5, "dusus": 3.6, "tavsiye": 101.85}),
         ("fiyat", {"kod": "ABC", "ad": "Muster ETF", "yon": "ust", "esik": 50.0, "fiyat": 50.3})]

if __name__ == "__main__":
    if os.environ.get("YAZ", "0") != "1":
        sys.exit(0)
    if not os.environ.get("NEON_DB_URL"):
        sys.exit("NEON_DB_URL tanimli degil")
    try:
        calistir(os.environ["NEON_DB_URL"])
    except Exception as e:                                       # ayrinti yazilmaz: hata metni kullanici verisi tasiyabilir (gunluk herkese acik)
        print(f"HATA: uyari motoru: {type(e).__name__}")
        sys.exit(1)

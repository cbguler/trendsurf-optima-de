"""Haber olaylari onay ve skor etkisi katmani (Faz D). 3 kaynak kuralini gecen olaylar kullanicinin onayina sunulur; onaylanan olay YALNIZ o kullanicinin Optima Skorlarini etkiler.
Kurallar
  - Pencere yalniz 'yuksek' siddetteki, karar verilmemis olay icin acilir; digerleri Haberler sayfasindaki listede durur. Olay, dogrulandiktan sonra GECERLILIK_SAAT boyunca gecerlidir; etki de o anda biter.
  - Etki puani = kullanicinin kalip tablosundaki kategori puani x guc (az 0,5 / orta 1 / cok 1,5; carpanlar Turkiye uygulamasindaki siddet carpanlariyla ayni). Gucu kullanici secer.
  - Yon: literaturde tutarli yon varsa hazir gelir; yoksa (ya da olay kalibin tersiyse) kullanici olumlu/olumsuz secmeden onaylayamaz. Tablodaki puanlar kalibin kendi yonunu, yonu belirsiz kaliplarda 'olumsuz' okumayi
    anlatir; ters yonde isaret degisir.
  - Ayni kaliptan birden cok onay varsa puan bir kez, en gucluden uygulanir (TV ile ayni).
  - Puanlar SECIMDIR, bilimsel olcum degil: VARSAYILAN_PUAN Turkiye uygulamasinin tohum degerlerinden gelir. TV'deki doviz puanlari TL'nin deger kaybina dayandigi icin avro bazli bu uygulamada 0 baslar.
  - TV'den farklar: risk toleransi carpani yok (risk ayari burada yalniz Ana Sayfa'da); reddedilen kalibi 24 saat susturma yok (ayni olayin haberleri zaten tek olayda toplanir).
OLCUM: yalniz makaleden dogrulanmis degerler (22.12.2026'da yeniden kontrol edildi). Olcumu olmayan kalipta deger uydurulmaz, bunu soyleyen metin gosterilir."""
import datetime as dt
import html
import json
import re

import de_i18n as I

GECERLILIK_SAAT = 48
KARARLAR = ("onaylandi", "reddedildi")
KATEGORILER = ("Hisse", "ETF", "Tahvil", "ETC", "Kripto", "Döviz")       # de_kategori ile ayni adlar; 'Nakit' haberden etkilenmez. ETC = degerli maden (diger emtia butce evreninde yok)
GUC = {"az": 0.5, "orta": 1.0, "cok": 1.5}
PUAN_SINIR = 20.0
FIRMA_KALIPLARI = ("yonetici_alim", "yonetici_satim", "ad_hoc_duyuru")   # tek sirketi ilgilendirir: kategori puani UYGULANMAZ
VARSAYILAN_PUAN = {
    "jeopolitik": {"Hisse": -6.0, "ETF": -6.0, "ETC": 8.0},
    "enerji_petrol": {"Hisse": -3.0, "ETF": -3.0, "ETC": 3.0},
    "ezb_faiz": {"Hisse": -5.0, "ETF": -5.0, "ETC": -5.0},
    "kredi_notu_dusurme": {"Hisse": -7.0, "ETF": -7.0},
    "kripto_duzenleme": {"Kripto": -8.0},
}

SEMA_SQL = """
create table if not exists haber_olay_karar (
    user_id      integer not null references app_users (id) on delete cascade,
    olay_id      bigint not null references haber_olay (id) on delete cascade,
    karar        text not null check (karar in ('onaylandi', 'reddedildi')),
    karar_zamani timestamptz not null default now(),
    primary key (user_id, olay_id)
);
alter table haber_olay_karar add column if not exists guc text check (guc in ('az', 'orta', 'cok'));
alter table haber_olay_karar add column if not exists yon text check (yon in ('olumlu', 'olumsuz'));
alter table haber_olay_karar enable row level security;
create table if not exists haber_kalip_ayar (
    user_id    integer not null references app_users (id) on delete cascade,
    kalip_key  text not null references haber_kaliplari (kalip_key) on delete cascade,
    aktif      boolean not null default true,
    puan       jsonb,
    guncelleme timestamptz not null default now(),
    primary key (user_id, kalip_key)
);
alter table haber_kalip_ayar enable row level security;
"""

# kalip_key -> (metin anahtari, kaynak adi, adres). Sayilar de_i18n'deki metinlerin icindedir.
OLCUM = {
    "yonetici_alim": ("ev_sci_buy", "Betzer & Theissen 2009", "https://doi.org/10.1111/j.1468-036X.2007.00422.x"),
    "yonetici_satim": ("ev_sci_sell", "Betzer & Theissen 2009", "https://doi.org/10.1111/j.1468-036X.2007.00422.x"),
    "kredi_notu_dusurme": ("ev_sci_rating", "Afonso, Furceri & Gomes 2012", "https://doi.org/10.1016/j.jimonfin.2012.01.016"),
    "aciga_satis_yasagi": ("ev_sci_short", "Beber & Pagano 2013", "https://doi.org/10.1111/j.1540-6261.2012.01802.x"),
    "kripto_duzenleme": ("ev_sci_crypto", "Auer & Claessens 2018 (BIS)", "https://www.bis.org/publ/qtrpdf/r_qt1809f.htm"),
}
# Olcum yok ama yon hakkinda bulgu var
YALNIZ_YON = {
    "ezb_faiz": ("ev_sci_ecb", "Jarociński & Karadi 2020", "https://doi.org/10.1257/mac.20180090"),
    "jeopolitik": ("ev_sci_geo", "Caldara & Iacoviello 2022", "https://doi.org/10.1257/aer.20191823"),
}


# ---- veri ----
_HAZIR_SQL = """select to_regclass('haber_olay') is not null, to_regclass('haber_kalip_ayar') is not null and exists
                (select 1 from pg_attribute where attrelid = to_regclass('haber_olay_karar') and attname = 'guc' and not attisdropped)"""


def puan_temizle(p):
    """Kayitli/girilen puan sozlugu -> yalniz bilinen kategoriler, sinir icinde, sifirlar atilmis."""
    s = {}
    for k in KATEGORILER:
        try:
            v = float((p or {}).get(k) or 0)
        except (TypeError, ValueError):
            continue
        if v == v and v != 0:
            s[k] = round(max(-PUAN_SINIR, min(PUAN_SINIR, v)), 2)
    return s


def durum(url, uid, saat=GECERLILIK_SAAT):
    """(olaylar, kaliplar). olaylar: son `saat` saatte DOGRULANMIS olaylar (en yeni once) + bu kullanicinin karari + kaynaklari. kaliplar: {kalip_key: {ad, aciklama, yon_ipucu, tarama, aktif, puan, ozel}};
    puan = kullanicinin kaydettigi, yoksa varsayilan. Tablolar yoksa ya da okunamazsa ([], {}) (sayfa cokmez, skor etkilenmez)."""
    import psycopg2
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
    except Exception:
        return [], {}
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute(_HAZIR_SQL)
        var, kisisel = cur.fetchone()
        if not var:
            return [], {}
        ek = "a.aktif, a.puan from haber_kaliplari p left join haber_kalip_ayar a on a.kalip_key = p.kalip_key and a.user_id = %(u)s" if kisisel else "null::boolean, null::jsonb from haber_kaliplari p"
        cur.execute(f"select p.kalip_key, p.ad, p.aciklama, p.yon_ipucu, p.aktif, {ek} order by p.olusturma, p.kalip_key", {"u": uid})
        kaliplar = {r[0]: {"ad": r[1], "aciklama": r[2], "yon_ipucu": r[3], "tarama": r[4], "aktif": r[5] is not False, "ozel": r[6] is not None,
                           "puan": puan_temizle(r[6] if r[6] is not None else VARSAYILAN_PUAN.get(r[0]))} for r in cur.fetchall()}
        kj = ("k.karar, k.guc, k.yon, k.karar_zamani from haber_olay o left join haber_olay_karar k on k.olay_id = o.id and k.user_id = %(u)s" if kisisel
              else "null::text, null::text, null::text, null::timestamptz from haber_olay o")
        cur.execute(f"""select o.id, o.kalip_key, o.cumle_tr, o.cumle_de, o.cumle_en, o.yon, o.siddet, o.son_yayin, o.bagimsiz, o.resmi, o.dogrulama_zamani, {kj}
                        where o.dogrulandi and o.dogrulama_zamani >= now() - make_interval(hours => %(s)s) order by o.son_yayin desc limit 30""", {"u": uid, "s": int(saat)})
        alan = ("id", "kalip_key", "cumle_tr", "cumle_de", "cumle_en", "yon", "siddet", "son_yayin", "bagimsiz", "resmi", "dogrulama", "karar", "guc", "k_yon", "karar_zamani")
        liste = [dict(zip(alan, r)) for r in cur.fetchall()]
        for o in liste:
            o["kalip_ad"] = kaliplar[o["kalip_key"]]["ad"]
            o["bitis"] = o["dogrulama"] + dt.timedelta(hours=saat)
        if liste:
            cur.execute("select olay_id, haber_kaynak, baslik, haber_url from haber_tespit where olay_id = any(%s) and ai_durum = 'uygun' order by yayin desc", ([o["id"] for o in liste],))
            kaynak = {}
            for oid, k, b, u in cur.fetchall():
                kaynak.setdefault(oid, []).append((k, b, u))
            for o in liste:
                o["kaynaklar"] = kaynak.get(o["id"], [])
        return [o for o in liste if kaliplar[o["kalip_key"]]["aktif"]], kaliplar
    except Exception as e:
        print(f"[de_tespit] olaylar okunamadi: {type(e).__name__}", flush=True)
        return [], {}
    finally:
        conn.close()


def yaz(url, islem):
    """islem(cur) tek islemde calisir (gerekirse once tablolar kurulur). Basarili ise True; hatada False doner ki ekran mesaj gosterebilsin."""
    import psycopg2
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
        try:
            cur = conn.cursor()
            cur.execute(_HAZIR_SQL)
            if not cur.fetchone()[1]:
                cur.execute(SEMA_SQL)
            islem(cur)
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception as e:
        print(f"[de_tespit] yazilamadi: {type(e).__name__}", flush=True)
        return False


def karar_yaz(url, uid, olay_id, karar, guc=None, yon=None):
    """Kullanicinin kararini yazar (sonradan degistirebilir). Reddedilende guc/yon saklanmaz."""
    if karar not in KARARLAR or (karar == "onaylandi" and guc is not None and guc not in GUC) or yon not in (None, "olumlu", "olumsuz"):
        raise ValueError((karar, guc, yon))
    if karar == "reddedildi":
        guc = yon = None
    return yaz(url, lambda cur: cur.execute("""insert into haber_olay_karar (user_id, olay_id, karar, guc, yon) values (%s, %s, %s, %s, %s)
        on conflict (user_id, olay_id) do update set karar = excluded.karar, guc = excluded.guc, yon = excluded.yon, karar_zamani = now()""", (int(uid), int(olay_id), karar, guc, yon)))


def ayar_yaz(url, uid, kalip_key, aktif=None, puan=None, varsayilan=False):
    """Kullanicinin kendi kalip ayari: acik/kapali ve kategori puanlari. varsayilan=True puanlari baslangic degerlerine dondurur. Verilmeyen alan degismez."""
    p = None if puan is None else json.dumps(puan_temizle(puan))

    def islem(cur):
        cur.execute("insert into haber_kalip_ayar (user_id, kalip_key) values (%s, %s) on conflict do nothing", (int(uid), kalip_key))
        cur.execute("""update haber_kalip_ayar set aktif = coalesce(%s, aktif), puan = case when %s then null else coalesce(%s::jsonb, puan) end, guncelleme = now()
                       where user_id = %s and kalip_key = %s""", (aktif, bool(varsayilan), p, int(uid), kalip_key))
    return yaz(url, islem)


# ---- skor etkisi (saf) ----
def olay_puani(o, kalip, guc=None, yon=None):
    """Olayin kategori puanlari {kategori: puan}. guc/yon verilmezse kullanicinin kayitli secimi kullanilir. Guc ya da yon belli degilse, tek sirketlik kalipta ya da puan yoksa {}."""
    guc = guc or o.get("guc")
    yon = o["yon"] if o["yon"] in ("olumlu", "olumsuz") else (yon or o.get("k_yon"))
    if guc not in GUC or yon is None or not kalip or o["kalip_key"] in FIRMA_KALIPLARI:
        return {}
    tablo_yonu = "olumsuz" if kalip["yon_ipucu"] == "belirsiz" else kalip["yon_ipucu"]
    c = GUC[guc] * (1 if yon == tablo_yonu else -1)
    return {k: round(v * c, 2) for k, v in kalip["puan"].items()}


def etki(liste, kaliplar, simdi=None):
    """({kategori: toplam puan}, [uygulanan olaylar]). Yalniz onaylanmis, suresi dolmamis olaylar; ayni kaliptan yalniz en guclu (esitse en son karar verilen) sayilir."""
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    secilen = {}
    for o in liste:
        if o["karar"] != "onaylandi" or o["bitis"] <= simdi or not olay_puani(o, kaliplar.get(o["kalip_key"])):
            continue
        m = secilen.get(o["kalip_key"])
        if m is None or (GUC[o["guc"]], o["karar_zamani"]) > (GUC[m["guc"]], m["karar_zamani"]):
            secilen[o["kalip_key"]] = o
    toplam = {}
    for o in secilen.values():
        for k, v in olay_puani(o, kaliplar[o["kalip_key"]]).items():
            toplam[k] = round(toplam.get(k, 0.0) + v, 2)
    return {k: v for k, v in toplam.items() if v}, list(secilen.values())


def skor_uygula(skor, kategori, puanlar):
    """skor ve kategori: ayni indeksli Series. (yeni skor, gercekte uygulanan fark). Bos skor bos kalir; sonuc 0-100 arasinda tutulur."""
    import pandas as pd
    s = pd.to_numeric(skor, errors="coerce")
    y = (s + pd.to_numeric(kategori.map(puanlar), errors="coerce").fillna(0.0)).clip(0, 100)
    return y, (y - s)


def pencere_bekleyen(liste):
    """Pencerede gosterilecekler: karar verilmemis ve yuksek siddetteki olaylar."""
    return [o for o in liste if o["karar"] is None and o["siddet"] == "yuksek"]


# ---- metin (saf) ----
def olay_cumlesi(o, dil):
    """Secili dildeki cumle; yoksa ilk kaynagin orijinal basligi (uydurma yok)."""
    return (o.get(f"cumle_{dil}") or "").strip() or (o["kaynaklar"][0][1] if o.get("kaynaklar") else o["kalip_ad"])


def kalip_adi(o, dil):
    a = I.t("ev_cat_" + o["kalip_key"], dil)
    return o["kalip_ad"] if a == "ev_cat_" + o["kalip_key"] else a


def kaynak_html(o):
    """Numarali kaynak listesi (baslik kaynaga gider). Yalniz http(s) adresleri baglanti olur; tum metin kacislidir."""
    s = []
    for i, (k, b, u) in enumerate(o.get("kaynaklar") or [], 1):
        metin = f"{html.escape(k)}: {html.escape(b)}"
        if str(u).startswith(("https://", "http://")):
            metin = f'<a href="{html.escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">{metin}</a>'
        s.append(f"{i}. {metin}")
    return '<div style="font-size:0.88em;line-height:1.55;margin-bottom:14px">' + "<br>".join(s) + "</div>"


def bilim(o, dil):
    """(metin, kaynak adi, adres, olcum var mi). Olayin yonu 'belirsiz'e cevrildiyse (kalibin tersi) yonlu olcum gosterilmez."""
    k = o["kalip_key"]
    ters = o["yon"] == "belirsiz" and k in ("yonetici_alim", "yonetici_satim", "kredi_notu_dusurme", "aciga_satis_yasagi", "jeopolitik")
    if ters:
        return I.t("ev_sci_none", dil), None, None, False
    if k in OLCUM:
        a, ad, u = OLCUM[k]
        return I.t(a, dil), ad, u, True
    if k in YALNIZ_YON:
        a, ad, u = YALNIZ_YON[k]
        return I.t(a, dil), ad, u, False
    return I.t("ev_sci_none", dil), None, None, False


def puan_metni(puanlar, dil):
    """'Hisse -6,0, ETF -6,0' bicimi; bos ise ''."""
    return ", ".join(f"{I.t('kp_kat_' + k, dil)} {'+' if puanlar[k] > 0 else ''}{I.sayi(puanlar[k], 1, dil)}" for k in KATEGORILER if puanlar.get(k))


# ---- ekran ----
def _govde(st, o, dil):
    st.markdown("**" + re.sub(r"([\\*_`~$#\[\]<>])", r"\\\1", olay_cumlesi(o, dil)) + "**")
    yon = I.t({"olumlu": "ev_dir_pos", "olumsuz": "ev_dir_neg"}.get(o["yon"], "ev_dir_unk"), dil)
    sid = I.t({"yuksek": "ev_sev_high", "orta": "ev_sev_mid", "dusuk": "ev_sev_low"}.get(o["siddet"], "ev_sev_na"), dil)
    st.caption(f"{I.t('ev_cat', dil)}: {kalip_adi(o, dil)}  \n{I.t('ev_sev', dil)}: {sid}  \n{I.t('ev_dir', dil)}: {yon}")
    say = I.t("ev_src_n", dil, n=o["bagimsiz"]) if o["bagimsiz"] else ""
    st.markdown(f"**{I.t('ev_src', dil)}** " + ", ".join(x for x in (say, I.t("ev_src_off", dil) if o["resmi"] else "") if x))
    st.markdown(kaynak_html(o), unsafe_allow_html=True)
    metin, ad, u, _olcum = bilim(o, dil)
    st.markdown(f"**{I.t('ev_sci', dil)}**  \n{metin}" + (f" [{ad}]({u})" if u else ""))


def _dugmeler(st, url, uid, o, kalip, dil, onek, temizle, ertele=None):
    guc = yon = None
    engel = False
    if o["kalip_key"] in FIRMA_KALIPLARI:
        st.caption(I.t("ev_eff_firm", dil))
    elif not kalip or not kalip["puan"]:
        st.caption(I.t("ev_eff_none", dil))
    else:
        st.markdown(f"**{I.t('ev_eff', dil)}**")
        if o["yon"] == "belirsiz":
            yonler = ["olumlu", "olumsuz"]
            yon = st.radio(I.t("ev_eff_dir", dil), yonler, index=yonler.index(o["k_yon"]) if o["k_yon"] in yonler else None, horizontal=True, key=f"{onek}_yon_{o['id']}",
                           format_func=lambda k: I.t("ev_dir_pos" if k == "olumlu" else "ev_dir_neg", dil))
            engel = yon is None
        gucler = list(GUC)
        guc = st.radio(I.t("ev_eff_pow", dil), gucler, index=gucler.index(o["guc"] or "orta"), horizontal=True, key=f"{onek}_guc_{o['id']}", format_func=lambda k: I.t("ev_pow_" + k, dil))
        st.caption(I.t("ev_eff_pick", dil) if engel else I.t("ev_eff_prev", dil, p=puan_metni(olay_puani(o, kalip, guc, yon), dil), d=I.tarih(o["bitis"].date(), dil), h=GECERLILIK_SAAT))
    s = st.columns(3 if ertele else 2)
    ayni = o["karar"] == "onaylandi" and (o["guc"], o["k_yon"]) == (guc, yon)
    for i, (karar, anahtar) in enumerate((("onaylandi", "ev_ok"), ("reddedildi", "ev_no"))):
        kapali = (engel or ayni) if karar == "onaylandi" else o["karar"] == karar
        if s[i].button(I.t(anahtar, dil), key=f"{onek}_{karar}_{o['id']}", width="stretch", type="primary" if karar == "onaylandi" else "secondary", disabled=kapali):
            if karar_yaz(url, uid, o["id"], karar, guc, yon):
                temizle(); st.rerun()
            st.error(I.t("acc_err_db", dil))
    if ertele and s[2].button(I.t("ev_later", dil), key=f"{onek}_sonra_{o['id']}", width="stretch"):
        ertele(); st.rerun()


def pencere(url, uid, dil, liste, kaliplar, temizle):
    """Bekleyen yuksek siddetli olay varsa onay penceresini acar. 'Daha sonra' ya da carpi, bu oturumda pencereyi susturur (olay listede kalir). Acilamazsa sayfa calismaya devam eder."""
    import streamlit as st
    b = pencere_bekleyen(liste)
    if not b or st.session_state.get("ev_ertele"):
        return False

    def ertele():
        st.session_state["ev_ertele"] = True

    def govde():
        if len(b) > 1:
            st.caption(f"1 / {len(b)}")
        _govde(st, b[0], dil)
        st.caption(I.t("ev_note", dil))
        _dugmeler(st, url, uid, b[0], kaliplar.get(b[0]["kalip_key"]), dil, "evp", temizle, ertele)
    try:
        st.dialog(I.t("ev_title", dil), width="medium", on_dismiss=ertele)(govde)()
        return True
    except Exception as e:
        if type(e).__name__ in ("RerunException", "StopException"):
            raise
        print(f"[de_tespit] pencere acilamadi (liste calisir): {type(e).__name__}", flush=True)
        return False


def liste_goster(url, uid, dil, liste, kaliplar, temizle):
    """Haberler sayfasindaki 'Dogrulanan olaylar' bolumu: tum olaylar, verilen karar ve karari degistirme."""
    import streamlit as st
    with st.expander(I.t("ev_list", dil, n=len(liste)), expanded=any(o["karar"] is None for o in liste)):
        st.caption(I.t("ev_note", dil))
        if not liste:
            st.info(I.t("ev_list_none", dil)); return
        for i, o in enumerate(liste):
            if i:
                st.divider()
            _govde(st, o, dil)
            st.caption(I.t({"onaylandi": "ev_st_ok", "reddedildi": "ev_st_no"}.get(o["karar"], "ev_st_wait"), dil))
            _dugmeler(st, url, uid, o, kaliplar.get(o["kalip_key"]), dil, "evl", temizle)

"""Haber olaylari onay katmani (Faz D1): 3 kaynak kuralini gecen olaylari gosterir, kullanicinin kararini (onayla/reddet) KISIYE OZEL saklar. Optima Skoruna ETKISI YOKTUR (Faz D2).
Kurallar (Turkiye uygulamasiyla ayni): pencere yalniz 'yuksek' siddetteki, son 48 saatte dogrulanmis ve karar verilmemis olay icin acilir; digerleri Haberler sayfasindaki listede durur.
TV'den bilincli fark: TV bir kalibi reddedince ayni kalibi 24 saat susturur; burada ayni olayin haberleri zaten tek olayda toplandigi icin (haber_dogrula.py) baska bir olayi gizleyecek bu susturma YOK.
OLCUM: yalniz makaleden dogrulanmis degerler (22.12.2026'da yeniden kontrol edildi). Olcumu olmayan kalipta deger uydurulmaz, bunu soyleyen metin gosterilir."""
import html
import re

import de_i18n as I

GECERLILIK_SAAT = 48
KARARLAR = ("onaylandi", "reddedildi")

SEMA_SQL = """
create table if not exists haber_olay_karar (
    user_id      integer not null references app_users (id) on delete cascade,
    olay_id      bigint not null references haber_olay (id) on delete cascade,
    karar        text not null check (karar in ('onaylandi', 'reddedildi')),
    karar_zamani timestamptz not null default now(),
    primary key (user_id, olay_id)
);
alter table haber_olay_karar enable row level security;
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
def olaylar(url, uid, saat=GECERLILIK_SAAT):
    """Son `saat` saatte haberi cikmis, DOGRULANMIS olaylar (en yeni once) + bu kullanicinin karari + kaynaklari. Tablolar yoksa ya da okunamazsa bos liste (sayfa cokmez)."""
    import psycopg2
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
    except Exception:
        return []
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute("select to_regclass('haber_olay') is not null, to_regclass('haber_olay_karar') is not null")
        var, karar_var = cur.fetchone()
        if not var:
            return []
        karar = "(select k.karar from haber_olay_karar k where k.olay_id = o.id and k.user_id = %(u)s)" if karar_var else "null::text"
        cur.execute(f"""select o.id, o.kalip_key, p.ad, o.cumle_tr, o.cumle_de, o.cumle_en, o.yon, o.siddet, o.son_yayin, o.bagimsiz, o.resmi, {karar}
                        from haber_olay o join haber_kaliplari p on p.kalip_key = o.kalip_key
                        where o.dogrulandi and o.son_yayin >= now() - make_interval(hours => %(s)s) order by o.son_yayin desc limit 30""", {"u": uid, "s": int(saat)})
        alan = ("id", "kalip_key", "kalip_ad", "cumle_tr", "cumle_de", "cumle_en", "yon", "siddet", "son_yayin", "bagimsiz", "resmi", "karar")
        liste = [dict(zip(alan, r)) for r in cur.fetchall()]
        if liste:
            cur.execute("select olay_id, haber_kaynak, baslik, haber_url from haber_tespit where olay_id = any(%s) and ai_durum = 'uygun' order by yayin desc", ([o["id"] for o in liste],))
            kaynak = {}
            for oid, k, b, u in cur.fetchall():
                kaynak.setdefault(oid, []).append((k, b, u))
            for o in liste:
                o["kaynaklar"] = kaynak.get(o["id"], [])
        return liste
    except Exception as e:
        print(f"[de_tespit] olaylar okunamadi: {type(e).__name__}", flush=True)
        return []
    finally:
        conn.close()


def karar_yaz(url, uid, olay_id, karar):
    """Kullanicinin kararini yazar (degistirebilir). Basarili ise True; hatayi yutmaz, False doner ki ekran mesaj gosterebilsin."""
    import psycopg2
    if karar not in KARARLAR:
        raise ValueError(karar)
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
        try:
            cur = conn.cursor()
            cur.execute("select to_regclass('haber_olay_karar') is null")
            if cur.fetchone()[0]:
                cur.execute(SEMA_SQL)
            cur.execute("""insert into haber_olay_karar (user_id, olay_id, karar) values (%s, %s, %s)
                           on conflict (user_id, olay_id) do update set karar = excluded.karar, karar_zamani = now()""", (int(uid), int(olay_id), karar))
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception as e:
        print(f"[de_tespit] karar yazilamadi: {type(e).__name__}", flush=True)
        return False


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


def _dugmeler(st, url, uid, o, dil, onek, temizle, ertele=None):
    s = st.columns(3 if ertele else 2)
    for i, (karar, anahtar) in enumerate((("onaylandi", "ev_ok"), ("reddedildi", "ev_no"))):
        if s[i].button(I.t(anahtar, dil), key=f"{onek}_{karar}_{o['id']}", width="stretch", type="primary" if karar == "onaylandi" else "secondary", disabled=o["karar"] == karar):
            if karar_yaz(url, uid, o["id"], karar):
                temizle(); st.rerun()
            st.error(I.t("acc_err_db", dil))
    if ertele and s[2].button(I.t("ev_later", dil), key=f"{onek}_sonra_{o['id']}", width="stretch"):
        ertele(); st.rerun()


def pencere(url, uid, dil, liste, temizle):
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
        _dugmeler(st, url, uid, b[0], dil, "evp", temizle, ertele)
    try:
        st.dialog(I.t("ev_title", dil), width="medium", on_dismiss=ertele)(govde)()
        return True
    except Exception as e:
        if type(e).__name__ in ("RerunException", "StopException"):
            raise
        print(f"[de_tespit] pencere acilamadi (liste calisir): {type(e).__name__}", flush=True)
        return False


def liste_goster(url, uid, dil, liste, temizle):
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
            _dugmeler(st, url, uid, o, dil, "evl", temizle)

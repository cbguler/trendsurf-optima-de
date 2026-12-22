"""Abonelik Ayarlari > 'Kalip Yonetimi (Beklenti Modu)' bolumu (Turkiye uygulamasinin Admin Paneli'ndeki ekranin karsiligi).
KISIYE OZEL (her kullanici): kalibi acma/kapama ve kategori puanlari (haber_kalip_ayar); baska kullaniciyi etkilemez.
ORTAK (yalniz yonetici): anahtar kelimeler, kalip ekleme/silme, taramayi acma/kapama. Haber taramasi herkes icin tek oldugundan bunlar kisiye ozel olamaz. Yetki, cizimde ve yazmadan once denetlenir.
TV'den fark: 'istatistiksel dayanak (toplu onaya uygun)' anahtari yok, cunku burada toplu onay yok; onun yerine her kalipta olcum bilgisi yazar."""
import re

import de_i18n as I
import de_tespit as T

KELIME_DILLERI = ("de", "en")            # tarama yalniz bu dillerde yapilir (haber_kalip.py)
KAYNAKCA = (
    ("kp_bib_rate", (("Jarociński, M., & Karadi, P. (2020). Deconstructing Monetary Policy Surprises: The Role of Information Shocks. American Economic Journal: Macroeconomics.", "https://doi.org/10.1257/mac.20180090"),
                     ("Altavilla, C., et al. (2019). Measuring Euro Area Monetary Policy. Journal of Monetary Economics.", "https://doi.org/10.1016/j.jmoneco.2019.08.016"))),
    ("kp_bib_geo", (("Caldara, D., & Iacoviello, M. (2022). Measuring Geopolitical Risk. American Economic Review.", "https://doi.org/10.1257/aer.20191823"),)),
    ("kp_bib_oil", (("Kilian, L., & Park, C. (2009). The Impact of Oil Price Shocks on the U.S. Stock Market. International Economic Review.", "https://doi.org/10.1111/j.1468-2354.2009.00568.x"),)),
    ("kp_bib_rating", (("Afonso, A., Furceri, D., & Gomes, P. (2012). Sovereign Credit Ratings and Financial Markets Linkages: Application to European Data. Journal of International Money and Finance.", "https://doi.org/10.1016/j.jimonfin.2012.01.016"),)),
    ("kp_bib_short", (("Beber, A., & Pagano, M. (2013). Short-Selling Bans Around the World: Evidence from the 2007-09 Crisis. Journal of Finance.", "https://doi.org/10.1111/j.1540-6261.2012.01802.x"),)),
    ("kp_bib_insider", (("Betzer, A., & Theissen, E. (2009). Insider Trading and Corporate Governance: The Case of Germany. European Financial Management.", "https://doi.org/10.1111/j.1468-036X.2007.00422.x"),)),
    ("kp_bib_crypto", (("Auer, R., & Claessens, S. (2018). Regulating Cryptocurrencies: Assessing Market Reactions. BIS Quarterly Review.", "https://www.bis.org/publ/qtrpdf/r_qt1809f.htm"),)),
)
_ANAHTAR = re.compile(r"^[a-z][a-z0-9_]{2,39}$")


# ---- ortak ayar yazimlari (yonetici) ----
def kelimeler(url):
    """{kalip_key: {dil: [kelime]}}; okunamazsa {}."""
    import psycopg2
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
        try:
            cur = conn.cursor()
            cur.execute("select kalip_key, dil, kelime from haber_kalip_kelime order by id")
            s = {}
            for k, d, w in cur.fetchall():
                s.setdefault(k, {}).setdefault(d, []).append(w)
            return s
        finally:
            conn.close()
    except Exception as e:
        print(f"[de_kalip_ayar] kelimeler okunamadi: {type(e).__name__}", flush=True)
        return {}


def kelime_duzelt(kelime):
    """Girilen anahtar kelime -> saklanacak bicim (kucuk harf, tek bosluk; bastaki '=' tam sozcuk demektir). Uygun degilse None."""
    k = re.sub(r"\s+", " ", str(kelime or "")).strip().casefold()
    return k if 3 <= len(k.lstrip("=").strip()) <= 60 and re.search(r"[^\W\d_]", k) else None


def kelime_ekle(url, kalip_key, dil, kelime):
    k = kelime_duzelt(kelime)
    if k is None or dil not in KELIME_DILLERI:
        return False
    return T.yaz(url, lambda cur: cur.execute("insert into haber_kalip_kelime (kalip_key, dil, kelime) values (%s, %s, %s) on conflict do nothing", (kalip_key, dil, k)))


def kelime_sil(url, kalip_key, dil, kelime):
    return T.yaz(url, lambda cur: cur.execute("delete from haber_kalip_kelime where kalip_key = %s and dil = %s and kelime = %s", (kalip_key, dil, kelime)))


def tarama_ayarla(url, kalip_key, acik):
    return T.yaz(url, lambda cur: cur.execute("update haber_kaliplari set aktif = %s where kalip_key = %s", (bool(acik), kalip_key)))


def kalip_sil(url, kalip_key):
    """Kalibi, kelimelerini, tespitlerini, olaylarini ve TUM kullanicilarin o kaliba ait kararlarini siler (yabanci anahtar zinciri)."""
    return T.yaz(url, lambda cur: cur.execute("delete from haber_kaliplari where kalip_key = %s", (kalip_key,)))


def kalip_ekle(url, anahtar, ad, aciklama, yon):
    """'ok', 'gecersiz', 'var' ya da 'hata'."""
    anahtar = re.sub(r"[\s-]+", "_", str(anahtar or "").strip().lower())
    ad = str(ad or "").strip()[:120]
    if not _ANAHTAR.match(anahtar) or not ad or yon not in ("olumlu", "olumsuz", "belirsiz"):
        return "gecersiz"
    eklenen = []

    def islem(cur):
        cur.execute("insert into haber_kaliplari (kalip_key, ad, aciklama, yon_ipucu) values (%s, %s, %s, %s) on conflict do nothing returning kalip_key", (anahtar, ad, str(aciklama or "").strip()[:1000] or None, yon))
        eklenen.append(cur.fetchone() is not None)
    if not T.yaz(url, islem):
        return "hata"
    return "ok" if eklenen[0] else "var"


# ---- ekran ----
def _bitir(st, basarili, dil, temizle):
    if basarili:
        temizle(); st.rerun()
    st.error(I.t("acc_err_db", dil))


def bolum(url, uid, dil, yonetici, kaliplar, kelime_haritasi, temizle):
    """Ayarlar sayfasindaki bolum. kaliplar: T.durum()[1]; kelime_haritasi: kelimeler()."""
    import pandas as pd
    import streamlit as st
    tt = lambda k, **kw: I.t(k, dil, **kw)
    ad = lambda k: T.kalip_adi({"kalip_key": k, "kalip_ad": kaliplar[k]["ad"]}, dil)
    st.divider()
    st.subheader(tt("kp_title"))
    st.caption(tt("kp_intro", h=T.GECERLILIK_SAAT))
    if not kaliplar:
        st.info(tt("kp_empty")); return
    kat_ad = {k: tt("kp_kat_" + k) for k in T.KATEGORILER}
    genel = [k for k in kaliplar if k not in T.FIRMA_KALIPLARI]
    st.markdown(f"**{tt('kp_table')}**")
    isaretli = lambda v: "-" if not v else ("+" if v > 0 else "") + I.sayi(v, 1, dil)
    st.dataframe(pd.DataFrame([{tt("ev_cat"): ad(k) + ("" if kaliplar[k]["aktif"] else f" ({tt('kp_off')})"), **{kat_ad[c]: isaretli(kaliplar[k]["puan"].get(c)) for c in T.KATEGORILER}} for k in genel]),
                 width="stretch", hide_index=True)
    st.caption(tt("kp_table_note"))
    with st.expander(tt("kp_bib")):
        st.caption(tt("kp_bib_note"))
        for baslik, eserler in KAYNAKCA:
            st.markdown(f"**{tt(baslik)}**\n" + "\n".join(f"- [{e}]({u})" for e, u in eserler))
    for k, b in kaliplar.items():
        with st.expander(ad(k) + ("" if b["aktif"] else f" ({tt('kp_off')})")):
            _kalip(st, url, uid, dil, yonetici, k, b, kelime_haritasi.get(k, {}), kat_ad, temizle)
    if yonetici:
        with st.expander(tt("kp_new")):
            st.caption(tt("kp_new_note"))
            with st.form("kp_yeni", clear_on_submit=False):
                a = st.text_input(tt("kp_new_key"), key="kp_yeni_key")
                g = st.text_input(tt("kp_new_name"), key="kp_yeni_ad")
                y = st.selectbox(tt("ev_dir"), ["belirsiz", "olumsuz", "olumlu"], format_func=lambda x: tt({"olumlu": "ev_dir_pos", "olumsuz": "ev_dir_neg"}.get(x, "ev_dir_unk")), key="kp_yeni_yon")
                c = st.text_area(tt("kp_new_desc"), key="kp_yeni_aciklama")
                gonder = st.form_submit_button(tt("kp_new_btn"), key="kp_yeni_btn")
            if gonder:
                r = kalip_ekle(url, a, g, c, y)
                if r == "ok":
                    temizle(); st.rerun()
                st.error(tt({"gecersiz": "kp_new_bad", "var": "kp_new_dup"}.get(r, "acc_err_db")))


def _kalip(st, url, uid, dil, yonetici, k, b, kelime, kat_ad, temizle):
    tt = lambda a, **kw: I.t(a, dil, **kw)
    yeni = st.toggle(tt("kp_on"), value=b["aktif"], key=f"kp_aktif_{k}", help=tt("kp_on_help"))
    if yeni != b["aktif"]:
        _bitir(st, T.ayar_yaz(url, uid, k, aktif=yeni), dil, temizle)
    if not b["tarama"]:
        st.warning(tt("kp_scan_off"))
    metin, kad, u, _o = T.bilim({"kalip_key": k, "yon": b["yon_ipucu"]}, dil)
    if k not in T.OLCUM and k not in T.YALNIZ_YON and b["aciklama"]:
        st.caption(b["aciklama"])
    st.markdown(f"**{tt('ev_sci')}**  \n{metin}" + (f" [{kad}]({u})" if u else ""))
    st.markdown(f"**{tt('kp_points')}**")
    if k in T.FIRMA_KALIPLARI:
        st.caption(tt("ev_eff_firm"))
    else:
        st.caption(tt("kp_points_note" if b["yon_ipucu"] != "belirsiz" else "kp_points_note_unk"))
        with st.form(f"kp_puan_{k}"):
            s = st.columns(3)
            g = {c: s[i % 3].number_input(kat_ad[c], min_value=-T.PUAN_SINIR, max_value=T.PUAN_SINIR, value=float(b["puan"].get(c, 0.0)), step=0.5, format="%.1f", key=f"kp_p_{k}_{c}") for i, c in enumerate(T.KATEGORILER)}
            kaydet = st.form_submit_button(tt("kp_save"), key=f"kp_kaydet_{k}")
        if kaydet:
            _bitir(st, T.ayar_yaz(url, uid, k, puan=g), dil, temizle)
        if b["ozel"] and st.button(tt("kp_reset"), key=f"kp_sifirla_{k}"):
            for c in T.KATEGORILER:
                st.session_state.pop(f"kp_p_{k}_{c}", None)
            _bitir(st, T.ayar_yaz(url, uid, k, varsayilan=True), dil, temizle)
    st.markdown(f"**{tt('kp_words')}**")
    st.caption(tt("kp_words_admin" if yonetici else "kp_words_user"))
    for d in KELIME_DILLERI:
        ks = kelime.get(d, [])
        if not yonetici:
            st.markdown(f"{tt('kp_lang_' + d)}: " + (", ".join(f"`{w}`" for w in ks) or "-"))
            continue
        st.caption(tt("kp_lang_" + d))
        s = st.columns(4)
        for i, w in enumerate(ks):
            if s[i % 4].button(tt("kp_word_del", w=w), key=f"kp_ksil_{k}_{d}_{w}", width="stretch"):
                _bitir(st, kelime_sil(url, k, d, w), dil, temizle)
        with st.form(f"kp_kekle_{k}_{d}", clear_on_submit=True):
            s1, s2 = st.columns([3, 1])
            w = s1.text_input(tt("kp_word_new"), key=f"kp_kyeni_{k}_{d}", label_visibility="collapsed", placeholder=tt("kp_word_new"))
            if s2.form_submit_button(tt("kp_word_add"), key=f"kp_kbtn_{k}_{d}", width="stretch"):
                if kelime_duzelt(w) is None:
                    st.error(tt("kp_word_bad"))
                else:
                    _bitir(st, kelime_ekle(url, k, d, w), dil, temizle)
    if yonetici:
        st.caption(tt("kp_admin"))
        s1, s2 = st.columns(2)
        if s1.button(tt("kp_scan_stop" if b["tarama"] else "kp_scan_start"), key=f"kp_tarama_{k}", width="stretch"):
            _bitir(st, tarama_ayarla(url, k, not b["tarama"]), dil, temizle)
        if s2.button(tt("kp_del"), key=f"kp_sil_{k}", width="stretch"):
            st.session_state["kp_sil_onay"] = k
        if st.session_state.get("kp_sil_onay") == k:
            st.warning(tt("kp_del_ask"))
            e, v = st.columns(2)
            if e.button(tt("kp_del_yes"), key=f"kp_sil_evet_{k}", width="stretch"):
                st.session_state.pop("kp_sil_onay", None)
                _bitir(st, kalip_sil(url, k), dil, temizle)
            if v.button(tt("kp_del_no"), key=f"kp_sil_hayir_{k}", width="stretch"):
                st.session_state.pop("kp_sil_onay", None); st.rerun()

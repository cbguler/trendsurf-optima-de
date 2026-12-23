"""Kullanici tanimli uyarilarin ekrani (Portfoyum > Uyari Ayarlari ve her sayfanin basindaki yeni uyari kutusu). Kurallar ve gonderim: uyari_motoru.py (GitHub Actions, 10 dakikada bir).
Butun okuma/yazma user_id ile sinirlidir."""
import datetime as dt
import html

import de_i18n as I
import uyari_motoru as M

BOS = {"ayar": None, "kayitlar": [], "esikler": [], "deneme": None, "son": None}


def _bagla(url):
    import psycopg2
    return psycopg2.connect(url, connect_timeout=20)


def oku(url, uid):
    """Bu kullanicinin uyari ayari (yoksa None), son 14 gunun uyarilari ve fiyat esikleri. Tablo yoksa/okunamazsa bos."""
    try:
        c = _bagla(url)
    except Exception:
        return dict(BOS)
    try:
        c.set_session(readonly=True, autocommit=True)
        k = c.cursor()
        k.execute("select to_regclass('uyari_kayit') is not null")
        if not k.fetchone()[0]:
            return dict(BOS)
        alan = list(M.VARSAYILAN)
        k.execute(f"select {', '.join(alan)}, deneme_istek, deneme_sonuc, son_kontrol from uyari_ayar where user_id = %s", (uid,))
        r = k.fetchone()
        s = dict(BOS)
        if r:
            s.update(ayar=M.ayar_duzelt(dict(zip(alan, r))), deneme=(r[-3], r[-2]), son=r[-1])
        k.execute("select id, tur, instrument_id, veri, zaman, okundu, eposta from uyari_kayit where user_id = %s and zaman >= now() - interval '14 days' order by zaman desc, id desc limit 100", (uid,))
        s["kayitlar"] = [dict(zip(("id", "tur", "iid", "veri", "zaman", "okundu", "eposta"), x)) for x in k.fetchall()]
        k.execute("select f.id, f.instrument_id, i.mnemonic, i.name, f.yon, f.esik, f.aktif, f.tetiklendi, f.tetik_fiyat from uyari_fiyat f join instruments i using (instrument_id) where f.user_id = %s order by f.aktif desc, f.id desc limit 60", (uid,))
        s["esikler"] = [dict(zip(("id", "iid", "kod", "ad", "yon", "esik", "aktif", "tetiklendi", "tetik_fiyat"), x)) for x in k.fetchall()]
        return s
    except Exception as e:
        print(f"[de_alarm] okunamadi: {type(e).__name__}", flush=True)
        return dict(BOS)
    finally:
        c.close()


def _yaz(url, sql, p):
    """Tek yazma; tablo yoksa kurar. True/False."""
    try:
        c = _bagla(url)
        try:
            k = c.cursor()
            k.execute("select to_regclass('uyari_kayit') is not null")
            if not k.fetchone()[0]:
                k.execute(M.SEMA_SQL)
            k.execute(sql, p)
            c.commit()
            return True
        finally:
            c.close()
    except Exception as e:
        print(f"[de_alarm] yazilamadi: {type(e).__name__}", flush=True)
        return False


def ayar_kaydet(url, uid, ayar, deneme=False):
    a = M.ayar_duzelt(ayar)
    alan = list(M.VARSAYILAN)
    return _yaz(url, f"insert into uyari_ayar (user_id, {', '.join(alan)}, deneme_istek) values (%s, {', '.join(['%s'] * len(alan))}, case when %s then now() end) on conflict (user_id) do update set "
                     + ", ".join(f"{x} = excluded.{x}" for x in alan) + ", deneme_istek = coalesce(excluded.deneme_istek, uyari_ayar.deneme_istek), guncelleme = now()", (int(uid), *[a[x] for x in alan], bool(deneme)))


def esik_ekle(url, uid, iid, yon, esik):
    return yon in ("ust", "alt") and esik is not None and esik > 0 and _yaz(url, "insert into uyari_fiyat (user_id, instrument_id, yon, esik) values (%s, %s, %s, %s)", (int(uid), int(iid), yon, float(esik)))


def esik_sil(url, uid, fid):
    return _yaz(url, "delete from uyari_fiyat where id = %s and user_id = %s", (int(fid), int(uid)))


def okundu(url, uid):
    return _yaz(url, "update uyari_kayit set okundu = true where user_id = %s and not okundu", (int(uid),))


def zirve_sifirla(url, uid):
    return _yaz(url, "delete from uyari_zirve where user_id = %s", (int(uid),))


# ---- ekran ----
def _zaman(z, dil):
    y = z.astimezone(M.BERLIN)
    return f"{I.tarih(y.date(), dil)} {y:%H:%M}"


def _liste(st, kayitlar, dil):
    s = []
    for x in kayitlar:
        b, m = M.satir_metni(x["tur"], x["veri"], dil)
        s.append(f"<div style='padding:6px 0;border-bottom:1px solid #e3e9f2'><span style='color:#6b7280;font-size:0.85em'>{_zaman(x['zaman'], dil)} &middot; {html.escape(I.t('ua_kind_' + x['tur'], dil))}</span><br>"
                 f"<b>{html.escape(b)}</b>: {html.escape(m)}</div>")
    st.markdown("".join(s), unsafe_allow_html=True)


def yeni_kutusu(url, uid, dil, veri, temizle):
    """Her sayfanin basinda: okunmamis uyari varsa acik kutu."""
    import streamlit as st
    y = [x for x in veri["kayitlar"] if not x["okundu"]]
    if not y:
        return
    with st.expander(I.t("ua_new", dil, n=len(y)), expanded=True):
        _liste(st, y[:10], dil)
        if len(y) > 10:
            st.caption(I.t("ua_more", dil, n=len(y) - 10))
        if st.button(I.t("ua_read", dil), key="ua_okundu"):
            if okundu(url, uid):
                temizle(); st.rerun()
            st.error(I.t("acc_err_db", dil))


def bolum(url, uid, dil, veri, kaliplar, varliklar, sayi_oku, temizle):
    """Portfoyum sayfasindaki 'Uyari Ayarlari'. varliklar: {iid: etiket}; kaliplar: {kalip_key: goruntulenen ad}."""
    import streamlit as st
    t = lambda k, **kw: I.t(k, dil, **kw)
    a = veri["ayar"] or dict(M.VARSAYILAN)
    ileti = st.session_state.pop("_ua_ileti", None)
    if ileti:
        st.success(ileti)
    with st.expander(t("ua_title"), expanded=False):
        if not veri["ayar"]:
            st.info(t("ua_notyet"))
        st.markdown(f"**{t('ua_h_peak')}**")
        st.caption(t("ua_peak_note"))
        zirve = st.checkbox(t("ua_peak_on"), value=a["zirve_acik"], key="ua_zirve")
        hazir = [2.0, 3.0, 5.0]
        sec = st.radio(t("ua_thr"), hazir + [0.0], index=hazir.index(a["esik_pct"]) if a["esik_pct"] in hazir else 3, horizontal=True, key="ua_esik_sec",
                       format_func=lambda x: t("ua_thr_custom") if x == 0 else ("%" + I.sayi(x, 0, dil) if dil == "tr" else I.sayi(x, 0, dil) + " %"))
        esik = st.slider(t("ua_thr_own"), 0.5, 20.0, float(a["esik_pct"]), 0.5, key="ua_esik_ozel") if sec == 0 else sec
        kar = st.checkbox(t("ua_profit"), value=a["kar_only"], key="ua_kar", help=t("ua_profit_help"))
        s1, s2 = st.columns(2)
        tek = s1.selectbox(t("ua_repeat"), M.TEKRARLAR, index=M.TEKRARLAR.index(a["tekrar"]), format_func=lambda x: t("ua_rep_" + x), key="ua_tekrar")
        fml = s2.selectbox(t("ua_order"), M.FORMULLER, index=M.FORMULLER.index(a["emir_formul"]), format_func=lambda x: t("ua_ord_" + x), key="ua_formul")
        st.markdown(f"**{t('ua_h_news')}**")
        hab = st.checkbox(t("ua_news_on"), value=a["haber_acik"], key="ua_haber")
        secili = st.multiselect(t("ua_news_pick"), list(kaliplar), default=[k for k in a["haber_kaliplar"] if k in kaliplar], format_func=lambda k: kaliplar[k], key="ua_kalip", disabled=not hab, placeholder=t("ua_news_ph"))
        st.markdown(f"**{t('ua_h_send')}**")
        sik = st.radio(t("ua_freq"), M.SIKLIKLAR, index=M.SIKLIKLAR.index(a["siklik_dk"]), horizontal=True, format_func=lambda x: t("ua_freq_v", n=x), key="ua_siklik")
        ep = st.checkbox(t("ua_mail_on"), value=a["eposta_acik"], key="ua_eposta")
        yeni = {"zirve_acik": zirve, "esik_pct": esik, "kar_only": kar, "siklik_dk": sik, "tekrar": tek, "emir_formul": fml, "haber_acik": hab, "haber_kaliplar": secili + [k for k in a["haber_kaliplar"] if k not in kaliplar], "eposta_acik": ep}      # listede gorunmeyen (kapatilmis ya da okunamamis) kalip secimi silinmez
        b1, b2, b3 = st.columns(3)
        for dug, etiket, is_, mesaj in ((b1, "ua_save", lambda: ayar_kaydet(url, uid, yeni), "ua_saved"), (b2, "ua_test", lambda: ayar_kaydet(url, uid, yeni, True), "ua_test_queued"), (b3, "ua_reset", lambda: zirve_sifirla(url, uid), "ua_reset_ok")):
            if dug.button(t(etiket), key=etiket, width="stretch", type="primary" if etiket == "ua_save" else "secondary"):
                if is_():
                    st.session_state["_ua_ileti"] = t(mesaj); temizle(); st.rerun()
                st.error(t("acc_err_db"))
        d = veri["deneme"]
        if d and d[0]:
            st.caption(t("ua_test_wait"))
        elif d and d[1]:
            kod, _, z = d[1].partition("|")
            st.caption(t("ua_test_" + (kod if kod in ("gonderildi", "hata", "smtp_yok") else "hata"), z=_zaman(dt.datetime.fromisoformat(z), dil)))
        if veri["son"]:
            st.caption(t("ua_last", z=_zaman(veri["son"], dil)))
        st.divider()
        st.markdown(f"**{t('ua_h_price')}**")
        st.caption(t("ua_price_note"))
        p1, p2, p3 = st.columns([3, 1.5, 1.2])
        iid = p1.selectbox(t("pf_asset"), list(varliklar), index=None, format_func=lambda i: varliklar[i], placeholder=t("pf_asset_ph"), key="ua_f_varlik")
        yon = p2.selectbox(t("ua_dir"), ["ust", "alt"], format_func=lambda x: t("ua_dir_" + x), key="ua_f_yon")
        ham = p3.text_input(t("ua_price"), key="ua_f_fiyat")
        if st.button(t("ua_add"), key="ua_f_ekle"):
            v = sayi_oku(ham, dil)
            if iid is None or v is None or v <= 0:
                st.error(t("ua_bad"))
            elif esik_ekle(url, uid, iid, yon, v):
                st.session_state.pop("ua_f_fiyat", None); st.session_state["_ua_ileti"] = t("ua_added"); temizle(); st.rerun()
            else:
                st.error(t("acc_err_db"))
        for f in veri["esikler"]:
            c1, c2 = st.columns([5, 1])
            durum = t("ua_active") if f["aktif"] else t("ua_fired", z=_zaman(f["tetiklendi"], dil), f=M.fiyat_yaz(f["tetik_fiyat"], dil))
            c1.markdown(f"<b>{html.escape(str(f['kod']))}</b> ({html.escape(str(f['ad']).strip()[:45])}): {html.escape(t('ua_dir_' + f['yon']))} {M.fiyat_yaz(f['esik'], dil)} &middot; <span style='color:#6b7280'>{html.escape(durum)}</span>", unsafe_allow_html=True)
            if c2.button(t("ua_del"), key=f"ua_f_sil_{f['id']}", width="stretch"):
                if esik_sil(url, uid, f["id"]):
                    temizle(); st.rerun()
                st.error(t("acc_err_db"))
        if veri["kayitlar"]:
            st.divider()
            st.markdown(f"**{t('ua_h_log')}**")
            _liste(st, veri["kayitlar"][:30], dil)

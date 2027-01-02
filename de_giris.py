"""AV giris kapisi (Streamlit arayuzu): giris/kayit ekrani, oturum dogrulama, 'Beni hatirla' cerezi, kenar cubugunda hesap ve cikis.
Veri islemleri de_auth.py'dedir. Oturum: sunucu tarafi st.session_state ('kullanici', 'auth_jeton') + tarayici cerezi (yalniz 'Beni hatirla' ile).
Cerez adi tsode_auth: TV'deki tso_auth ile karismaz."""
import datetime as dt
import time

import streamlit as st

import de_auth as A
import de_i18n as I

COOKIE = "tsode_auth"
CEREZ_IS_SN = 20        # yazma/silme istegi bu sure boyunca her calismada yinelenir: sayfa hemen yeniden calisirsa da tarayiciya ulasir (ayni deger, yinelemesi zararsiz)


@st.cache_resource(show_spinner=False)
def _sema(url):
    A.sema_kur(url)
    return True


@st.cache_data(ttl=60, show_spinner=False)
def _dogrula(url, jeton):
    """Oturum dogrulama 60 sn onbellekli (TV'deki gibi); cikis/pasife alma en gec 60 sn sonra yansir."""
    return A.oturum_kullanicisi(url, jeton)


def kullanici_yenile():
    """Profil/plan degisince oturum onbellegini bosaltir; sonraki calismada kullanici bilgisi DB'den taze okunur."""
    _dogrula.clear()


def _cerez_yoneticisi():
    try:
        import extra_streamlit_components as stx
        return stx.CookieManager(key="tsode_cookie_mgr")
    except Exception:
        return None


def _tarayici_cerezi():
    """Cerez, sayfa acilirken tarayicinin gonderdigi istekten okunur (Streamlit'in kendi ozelligi; ek bilesen gerekmez). Yoksa/okunamazsa None."""
    try:
        c = st.context.cookies.get(COOKIE)
        return c if isinstance(c, str) and c else None
    except Exception:
        return None


def _cerez_isi(tur, jeton=None):
    """Cerez yazma ('yaz') ya da silme ('sil') istegi; kapi() sonraki calismalarda uygular. Yeni istek eskisinin yerine gecer."""
    st.session_state["_cerez_is"] = {"tur": tur, "jeton": jeton, "son": time.time() + CEREZ_IS_SN, "bitis": dt.datetime.now() + dt.timedelta(days=A.HATIRLA_GUN)}
    if tur == "sil":
        st.session_state["_cerez_siliniyor"] = True      # bu oturumda eski cerezle yeniden giris yapilmaz


def _cerez_isini_uygula(cm, is_):
    if cm is None:
        return
    if is_["tur"] == "yaz":
        cm.set(COOKIE, is_["jeton"], expires_at=is_["bitis"], key="set_tsode_auth", same_site="lax")
        return
    try:
        cm.delete(COOKIE, key="del_tsode_auth")
    except KeyError:
        pass                        # cerez hic yoksa kutuphane KeyError atar (TV'de de ayni)


def _oturumu_temizle():
    for k in ("kullanici", "auth_jeton"):
        st.session_state.pop(k, None)


def _giris_ekrani(url, L, admin_eposta):
    def t(k, **kw): return I.t(k, L, **kw)
    _, orta, _ = st.columns([1, 2, 1])
    with orta:
        st.title(t("acc_title"))
        st.caption(t("acc_intro"))
        sekme_g, sekme_k = st.tabs([t("acc_login_tab"), t("acc_register_tab")])
        with sekme_g:
            with st.form("giris_formu"):
                e = st.text_input(t("acc_email"), key="giris_eposta")
                p = st.text_input(t("acc_password"), type="password", key="giris_sifre")
                hatirla = st.checkbox(t("acc_remember"), key="giris_hatirla")
                gonder = st.form_submit_button(t("acc_login_btn"), width="stretch")
            if gonder:
                if not e or not p:
                    st.warning(t("acc_fill_all"))
                else:
                    try:
                        r = A.giris(url, e, p, hatirla, admin_eposta)
                    except Exception:
                        st.error(t("acc_err_db")); return
                    if r["ok"]:
                        st.session_state["auth_jeton"] = r["jeton"]
                        st.session_state["kullanici"] = r["kullanici"]
                        _cerez_isi("yaz" if hatirla else "sil", r["jeton"] if hatirla else None)     # yeniden calismada (kapi icinde) uygulanir; hemen st.rerun() bilesenin calismasini keser
                        st.rerun()
                    else:
                        st.error(t({"hatali": "acc_err_login", "onay_bekliyor": "acc_err_pending", "kilitli": "acc_err_locked"}[r["kod"]]))
        with sekme_k:
            with st.form("kayit_formu"):
                ad = st.text_input(t("acc_name"), key="kayit_ad")
                e2 = st.text_input(t("acc_email"), key="kayit_eposta")
                p1 = st.text_input(t("acc_password"), type="password", key="kayit_sifre")
                p2 = st.text_input(t("acc_password2"), type="password", key="kayit_sifre2")
                gonder2 = st.form_submit_button(t("acc_register_btn"), width="stretch")
            if gonder2:
                if not all([ad, e2, p1, p2]):
                    st.warning(t("acc_fill_all"))
                elif p1 != p2:
                    st.error(t("acc_err_pw_match"))
                else:
                    try:
                        r = A.kayit(url, e2, p1, ad, admin_eposta)
                    except Exception:
                        st.error(t("acc_err_db")); return
                    if r["ok"]:
                        st.success(t("acc_reg_ok_admin" if r["yonetici"] else "acc_reg_ok_pending"))
                    else:
                        st.error(t({"eposta": "acc_err_email", "sifre": "acc_err_pw_short", "ad": "acc_err_name", "var": "acc_err_exists"}[r["kod"]]))


def kapi(url, L, admin_eposta=""):
    """Giris yapilmamissa giris ekranini gosterip betigi durdurur; yapilmissa kullanici sozlugunu dondurur ve kenar cubugunu doldurur."""
    def t(k, **kw): return I.t(k, L, **kw)
    kul = st.session_state.get("kullanici")
    jeton = st.session_state.get("auth_jeton")
    if st.session_state.pop("_cikis_iste", False):          # 'Cikis Yap' dugmesi en altta (cikis_dugmesi)
        try:
            A.cikis(url, st.session_state.get("auth_jeton"))
        except Exception:
            pass
        _oturumu_temizle()
        kul = jeton = None
        _dogrula.clear()
        _cerez_isi("sil")
    is_ = st.session_state.get("_cerez_is")
    if is_ and time.time() > is_["son"]:
        st.session_state.pop("_cerez_is"); is_ = None
    c = None if kul or jeton or st.session_state.get("_cerez_siliniyor") else _tarayici_cerezi()
    # Cerez bileseni (ayri bir iframe) yalniz GEREKINCE yuklenir: yazma/silme istegi varken ya da oturum da cerez de yokken (giris ekrani; yedek okuma).
    # 2.01.2027: her sayfada yukleniyordu; 60 sn'de yuklenemeyince Streamlit sayfanin ustune "trouble loading ... cookie_manager" kutusu koyuyordu.
    cm = _cerez_yoneticisi() if is_ or not (kul or jeton or c) else None
    if is_:
        _cerez_isini_uygula(cm, is_)
    if kul and not jeton:
        pass                                     # sunucu tarafinda kurulmus oturum (testler); istemci buna dokunamaz
    else:
        try:
            _sema(url)
            if jeton:
                kul = _dogrula(url, jeton)
                if not kul:
                    _oturumu_temizle(); _cerez_isi("sil")          # bir sonraki calismada silinir
            else:
                kul = None
                c = c or ((cm.get_all(key="tsode_cerezler") if cm else None) or {}).get(COOKIE)
                if c and not st.session_state.get("_cerez_siliniyor"):
                    kul = _dogrula(url, c)
                    if kul:
                        st.session_state["auth_jeton"] = c
        except Exception:
            st.error(t("acc_err_db")); st.stop()
    if not kul:
        _giris_ekrani(url, L, admin_eposta)
        st.stop()
    st.session_state["kullanici"] = kul
    with st.sidebar:
        st.divider()
        st.markdown(f"**{kul['full_name']}**")
        st.caption(kul["email"])
        st.caption(t("acc_role_admin") if kul["is_admin"] else t("acc_plan", plan=t("plan_" + kul["plan"])))
    return kul


def cikis_dugmesi(L):
    """Kenar cubugunun en altinda 'Cikis Yap'; betigin sonunda cagrilir. Islemi kapi() bir sonraki calismada yapar."""
    with st.sidebar:
        st.divider()
        if st.button(I.t("acc_logout", L), key="cikis_btn", width="stretch"):
            st.session_state["_cikis_iste"] = True
            st.rerun()

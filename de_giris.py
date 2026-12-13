"""AV giris kapisi (Streamlit arayuzu): giris/kayit ekrani, oturum dogrulama, 'Beni hatirla' cerezi, kenar cubugunda hesap ve cikis.
Veri islemleri de_auth.py'dedir. Oturum: sunucu tarafi st.session_state ('kullanici', 'auth_jeton') + tarayici cerezi (yalniz 'Beni hatirla' ile).
Cerez adi tsode_auth: TV'deki tso_auth ile karismaz."""
import datetime as dt

import streamlit as st

import de_auth as A
import de_i18n as I

COOKIE = "tsode_auth"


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


def _cerez_sil(cm, key):
    if cm is None:
        return
    try:
        cm.delete(COOKIE, key=key)
    except KeyError:
        pass                        # cerez hic yoksa kutuphane KeyError atar (TV'de de ayni)


def _oturumu_temizle():
    for k in ("kullanici", "auth_jeton"):
        st.session_state.pop(k, None)


def _giris_ekrani(url, L, cm, admin_eposta):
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
                        if hatirla and cm is not None:
                            st.session_state["_cerez_yaz"] = r["jeton"]     # cerez, yeniden calismada (kapi icinde) yazilir; hemen st.rerun() bilesenin calismasini keser
                        else:
                            _cerez_sil(cm, "del_tsode_auth_login")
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
    cm = _cerez_yoneticisi()
    if st.session_state.pop("_cikis_iste", False):          # 'Cikis Yap' dugmesi en altta (cikis_dugmesi); islem burada, ayni calismada (cerez bileseni kesilmesin)
        try:
            A.cikis(url, st.session_state.get("auth_jeton"))
        except Exception:
            pass
        _oturumu_temizle()
        _dogrula.clear()
        st.session_state["_cerez_sil"] = True
    if st.session_state.pop("_cerez_sil", False):
        _cerez_sil(cm, "del_tsode_auth_cikis")
        st.session_state["_cerez_siliniyor"] = True
    if kul and not jeton:
        pass                                     # sunucu tarafinda kurulmus oturum (testler); istemci buna dokunamaz
    else:
        try:
            _sema(url)
            if jeton:
                kul = _dogrula(url, jeton)
                if not kul:
                    _oturumu_temizle(); _cerez_sil(cm, "del_tsode_auth_gecersiz")
            else:
                kul = None
                c = ((cm.get_all(key="tsode_cerezler") if cm else None) or {}).get(COOKIE)
                if c and not st.session_state.get("_cerez_siliniyor"):
                    kul = _dogrula(url, c)
                    if kul:
                        st.session_state["auth_jeton"] = c
        except Exception:
            st.error(t("acc_err_db")); st.stop()
    if not kul:
        _giris_ekrani(url, L, cm, admin_eposta)
        st.stop()
    st.session_state["kullanici"] = kul
    yaz = st.session_state.pop("_cerez_yaz", None)
    if yaz and cm is not None:
        cm.set(COOKIE, yaz, expires_at=dt.datetime.now() + dt.timedelta(days=A.HATIRLA_GUN), key="set_tsode_auth", same_site="lax")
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

"""TrendSurf Optima - Almanya (Faz 1 ekrani). Turkce / Almanca / Ingilizce. Veriyi yalniz okur (Neon, NEON_DB_URL).
Calistirma: streamlit run app.py  (Streamlit Cloud: Secrets'a NEON_DB_URL ekleyin)."""
import datetime as dt
import inspect
import os
import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import de_i18n as I
import de_kategori as K
import de_opt_veri as OV
import de_optimizasyon as O
import bitvavo_ohlc as BV
import de_grafik as G
import de_mum as MUM
import de_yorum as YRM
import de_grafik_metin as GMT
import de_grafik_cizim as CZM
import de_grafik_yontem as GYN
import de_giris as GIR
import de_logo as LOGO
import de_bayrak as BAYRAK
import de_auth as AUTH
import de_tema as T
import de_veri as V
import de_canli as DC
import teknik_gosterge as TG
import yahoo_ohlc as YO
import doviz_yukle as DV
import de_portfoy as PF
import de_kiyas as KI
import de_sim_veri as SV
import saklama
import xetra_takvim as XT
import de_tespit as TS
import de_kalip_ayar as KA
import de_uyari as UY
import de_alarm as AL

st.set_page_config(page_title="TrendSurf Optima - DE", page_icon="favicon.png", layout="wide", initial_sidebar_state="expanded")
st.markdown(T.CSS, unsafe_allow_html=True)
st.markdown(T.CSS_KENAR, unsafe_allow_html=True)

SAYFALAR_TEMEL = ["home", "portfolio", "stocks", "funds", "metals", "crypto", "fx", "ipo", "news", "dividends", "settings"]
HOVER_TARIH = {"tr": "%d.%m.%Y", "de": "%d.%m.%Y", "en": "%b %d, %Y"}
DONEMLER = {"p_1m": 30, "p_3m": 90, "p_6m": 180, "p_1y": 365, "p_5y": 1825}
MUM_DONEMLER = {"p_1m": 30, "p_3m": 90, "p_6m": 180, "p_1y": 365, "p_5y": 1825}      # TV ile ayni secenekler; varsayilan 3 ay
SINYALLER = ["AL", "TUT_IZLE", "SAT"]
SINYAL_RENK = {"AL": "#0b6b2e", "TUT_IZLE": "#b8860b", "SAT": "#b71c1c", "BAFIN_AGIR": "#7f1d1d", "BAFIN_ORTA": "#b45309"}
SKOR_SUTUNLARI = ["instrument_id", "durum", "skor", "sinyal", "bayat", "fiyat_gunu", "hesaplandi", "gecmis_gun", "rsi", "ret1m", "ret3m", "vol", "trend", "ma20", "ma20_oran", "sma60_alti", "ma50",
                  "macd", "macd_sig", "h52", "l52", "pos52", "max_dd", "hacim_trendi", "hacim_orani", "skor_duz", "dd_duz", "temel_var", "dy", "rsi_s", "mom_s", "vol_s",
                  "fk_s", "pdd_s", "tem_s", "taban_skor", "yas_kademe", "yas_carpan", "veri_sinirli"]


def _url():
    try:
        u = st.secrets.get("NEON_DB_URL", "")
    except Exception:
        u = ""
    return u or os.environ.get("NEON_DB_URL", "")


URL = _url()
BUYUK_TTL = 6 * 3600                            # tum varlik listeleri (~6 MB): Neon ucretsiz plani ayda 5 GB cikis verir; veri degisince veri_surumu_denetle() hemen temizler


@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_ozet(u): return V.ozet(u)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_hisseler(u): return V.hisseler(u)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_fonlar(u): return V.fonlar(u)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_kripto(u): return V.kripto(u)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_temettu_liste(u): return V.temettu_listesi(u)
@st.cache_data(ttl=1800, show_spinner=False)
def c_takvim(u): return V.temettu_takvimi(u)
@st.cache_data(ttl=1800, show_spinner=False)
def c_ipo(u): return V.ipo_listesi(u)
@st.cache_data(ttl=600, show_spinner=False)          # haber taramasi 20 dakikada bir; Yenile dugmesi onbellegi zaten temizler
def c_haber(u, saat): return V.haber_akisi(u, saat)
@st.cache_data(ttl=300, show_spinner=False)
def c_olay(u, uid): return TS.durum(u, uid)
@st.cache_data(ttl=600, show_spinner=False)
def c_uyari(u, uid): return UY.oku(u, uid)
@st.cache_data(ttl=300, show_spinner=False)
def c_alarm(u, uid): return AL.oku(u, uid)
@st.cache_data(ttl=600, show_spinner=False)
def c_kalip_kelime(u): return KA.kelimeler(u)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_skorlar(u): return V.skorlar(u)
@st.cache_data(ttl=86400, show_spinner=False)
def c_sembol(u, i): return V.sembol(u, i)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_semboller(u): return V.semboller(u)


@st.cache_data(ttl=86400, show_spinner=False)
def c_kripto_pazar(u, i): return V.kripto_pazar(u, i)


@st.cache_data(ttl=3600, show_spinner=False)
def c_ohlc_kripto(pazar):
    """Bitvavo'dan OHLC; basarisizlikta istisna firlatir ki bos sonuc 1 saat onbellekte kalmasin."""
    d = BV.getir(pazar, 1000)                                                       # Bitvavo en fazla 1000 gun verir (5 yil secilince eldeki tum veri gorunur)
    if d is None or len(d) < 5:
        raise RuntimeError("ohlc yok")
    return d


@st.cache_data(ttl=3600, show_spinner=False)
def c_ohlc(sembol):
    """Yahoo'dan OHLC; basarisizlikta istisna firlatir ki bos sonuc 1 saat onbellekte kalmasin."""
    d = YO.getir(sembol, "5y")
    if d is None or len(d) < 5:
        raise RuntimeError("ohlc yok")
    return d


@st.cache_data(ttl=3600, show_spinner=False)
def c_kapanis_gunleri(u, iid, gunler): return V.kapanis_gunleri(u, iid, gunler)


@st.cache_data(ttl=1800, show_spinner=False)
def c_denetim(u): return V.denetim(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_surum(u): return V.veri_surumu(u)
@st.cache_resource(show_spinner=False)
def _son_surum(): return {"v": None}


def veri_surumu_denetle():
    """Buyuk listeler 6 saat onbellekte durur; 10 dakikada bir kucuk bir sorguyla (~0,2 KB) veri surumune bakilir, yeni fiyat / skor / kur yazildiysa onbellekler temizlenir."""
    v, son = c_surum(URL), _son_surum()
    if v is None or v == son["v"]:
        return
    if son["v"] is not None:
        for f in (c_ozet, c_hisseler, c_fonlar, c_kripto, c_temettu_liste, c_skorlar, c_semboller, c_evren_ham, c_opt_evren, c_kategoriler, c_yontem_harita):
            f.clear()
    son["v"] = v


UYARI = {k: [] for k in UY.BOS}                 # bu kullanicinin BaFin uyarilari ve portfoyundeki sirketlerin bildirimleri
UYARI_ETKI = {}                                # {instrument_id: AGIR/ORTA}: kullanicinin onayladigi BaFin kararlari
ETKI = {}                                      # {kategori: puan}: bu kullanicinin onayladigi haber olaylarinin etkisi; her calistirmada sayfa cizilmeden once doldurulur (betigin sonu)


def skorla(df):
    """Hisse/fon listesine scores tablosunu (instrument_id ile) ekler; tablo yoksa bos skor kolonlari. Kullanicinin onayladigi haber etkisi (ETKI) burada skora yansir; ortak onbellek DEGISMEZ."""
    sk = c_skorlar(URL)
    if sk.empty:
        return df.assign(**{k: None for k in SKOR_SUTUNLARI + ["haber_etki", "uyari_etki"] if k != "instrument_id"})
    sk = sk[SKOR_SUTUNLARI].assign(haber_etki=0.0)
    if ETKI:
        sk["skor"], sk["haber_etki"] = TS.skor_uygula(sk["skor"], sk["instrument_id"].map(c_kategoriler(URL)), ETKI)
    sk = UY.skor_uygula(sk, UYARI_ETKI)
    donuk = donuk_idler()
    if donuk:                                                                                    # gunluk serisi donmus varlik: anlamsiz RSI 100 / volatilite 0 ve skor gosterilmez
        m = sk["instrument_id"].isin(donuk)
        sk.loc[m, "durum"] = "donuk"
        for k in [k for k in SKOR_SUTUNLARI if k not in ("instrument_id", "durum", "bayat", "fiyat_gunu", "hesaplandi", "gecmis_gun")]:
            sk[k] = sk[k].mask(m)
    return df.merge(sk, on="instrument_id", how="left")


def donuk_idler():
    """Gunluk fiyat serisi donmus varliklar: skor_hesapla 'donuk' isaretler. Bu isaretten onceki kayitlarda (gecis gecesi) volatilite 0 VE 1 aylik getiri 0 ayni durumdur
    (yalniz volatilite yetmez: para piyasasi ETF'lerinde yuvarlanip 0,0 olabilir, ama onlarin getirisi 0 degildir)."""
    sk = c_skorlar(URL)
    if sk.empty:
        return set()
    m = sk["durum"] == "donuk"
    if not m.any():
        m = (sk["durum"] == "ok") & (pd.to_numeric(sk["vol"], errors="coerce") == 0) & (pd.to_numeric(sk["ret1m"], errors="coerce") == 0)
    return set(sk.loc[m, "instrument_id"].astype(int))


def donuk_ayikla(d):
    """Donmus serili satirlarda gunluk kapanisa dayanan degerleri siler (1G, F/K, PD/DD, piyasa degeri...) ve satiri 'eski fiyat' sayar; anlik fiyat kalir."""
    donuk = donuk_idler()
    if d is None or d.empty or not donuk or not d["instrument_id"].isin(donuk).any():
        return d
    d, m = d.copy(), d["instrument_id"].isin(donuk)
    for k in ("d1", "m1", "y1", "pe", "pb", "mcap_eur"):
        if k in d.columns:
            d[k] = pd.to_numeric(d[k], errors="coerce").mask(m)
    if "reliable" in d.columns:
        d.loc[m, "reliable"], d.loc[m, "stale_price"] = False, True
    return d


# ---- tablolarda satir secimi: ayni gruptaki tablolardan yalniz EN SON secilen isaretli kalir (Bahri, 26.12.2026)
def tablo_anahtari(ad):
    s = st.session_state.get("_tablo_surum", {}).get(ad, 0)
    return f"tbl_{ad}" + (f"_s{s}" if s else "")


def secim_temizle(ad):
    """Tablodaki isareti kaldirir: anahtar degisince tablo secimsiz yeniden kurulur."""
    st.session_state.pop(tablo_anahtari(ad), None)
    st.session_state["_tablo_surum"] = {**st.session_state.get("_tablo_surum", {}), ad: st.session_state.get("_tablo_surum", {}).get(ad, 0) + 1}


def secili_satirlar(ad):
    try:
        return list(st.session_state[tablo_anahtari(ad)]["selection"]["rows"])
    except Exception:
        return []


ANA_TABLOLAR = ("butce", "alt_yuk", "alt_dus", "alt_skor")
_SECIM_VARSAYILANI = "selection_default" in inspect.signature(st.dataframe).parameters


def ana_tablo(goster, ad, varlik, **kw):
    """Genel Bakis tablolari: tek satir secimi, dort tablo ortak. Secim satir numarasiyla degil VARLIKLA tutulur; anlik fiyat tablonun sirasini degistirince isaret ve analiz baska varliga kaymaz.
    `varlik`: ekrandaki sirayla (instrument_id, mnemonic, name) listesi. Secili varlik st.session_state['_ana_secim'] icindedir."""
    varlik = [(int(i), str(k), str(a)) for i, k, a in varlik]

    def degisti():
        satir = secili_satirlar(ad)
        if satir and satir[0] < len(varlik):
            i, k, a = varlik[satir[0]]
            st.session_state["_ana_secim"] = {"tablo": ad, "instrument_id": i, "mnemonic": k, "name": a}
            for diger in ANA_TABLOLAR:
                if diger != ad and secili_satirlar(diger):
                    secim_temizle(diger)
        elif (st.session_state.get("_ana_secim") or {}).get("tablo") == ad:
            st.session_state["_ana_secim"] = None

    sec = st.session_state.get("_ana_secim") or {}
    olmasi_gereken = [j for j, v in enumerate(varlik) if v[0] == sec.get("instrument_id")][:1] if sec.get("tablo") == ad else []
    if not _SECIM_VARSAYILANI and not secili_satirlar(ad):      # eski Streamlit: isaret programla konamaz (analiz yine secili varligi gosterir)
        olmasi_gereken = []
    if secili_satirlar(ad) != olmasi_gereken:
        secim_temizle(ad)
        if olmasi_gereken and _SECIM_VARSAYILANI:
            kw["selection_default"] = {"selection": {"rows": olmasi_gereken}}
    st.dataframe(goster, hide_index=True, width="stretch", on_select=degisti, selection_mode="single-row", key=tablo_anahtari(ad), **kw)

@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_evren_ham(u): return OV.evren_oku(u)      # isin dahil (2.01.2027)                                                    # tek okuma: butce evreni ve haber etkisi kategorileri ayni veriden
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_opt_evren(u):
    """Butce optimizasyonu evreni (kategorili) ve evrenin en yeni fiyat gunu."""
    d = O.evren_hazirla(c_evren_ham(u))
    return d, O.en_yeni_gun(d)
@st.cache_data(ttl=BUYUK_TTL, show_spinner=False)
def c_kategoriler(u):
    """{instrument_id: kategori}; haber etkisinin hangi varliga uygulanacagini belirler. Butce evreninden farki: avro disi islem goren hisse/ETF de kategorisini alir (fiyat kullanilmaz, yalniz skor puani)."""
    d = c_evren_ham(u)
    return {} if d.empty else {int(i): K.kategori(a, b, c)[0] for i, a, b, c in zip(d["instrument_id"], d["instrument_type"], d["product_group_desc"], d["name"])}
def evren_kisisel(etki=None, haric=None):
    """c_opt_evren + kullanicinin haber etkisi (kopya uzerinde); onayladigi BaFin kararindaki hisseler (`haric`) TV'deki gibi oneri disinda kalir."""
    d, gun = c_opt_evren(URL)
    etki = ETKI if etki is None else etki
    haric = UYARI_ETKI if haric is None else haric
    if haric and not d.empty:
        d = d[~d["instrument_id"].isin(list(haric))]
    if etki and not d.empty:
        d = d.copy()
        d["Skor"], _fark = TS.skor_uygula(d["Skor"], d["Kategori"], etki)
    return d, gun
@st.cache_data(ttl=1800, show_spinner=False)
def c_opt_gecmis(u, ids):
    """Klasik yontemlerin kovaryansi icin kapanis gecmisi (tarih x instrument_id)."""
    return OV.fiyat_gecmisi_oku(u, list(ids))
@st.cache_data(ttl=900, show_spinner=False)
def c_yontem_harita(u, strateji, butce, risk, max_varlik, etki=(), haric=()):
    """Varlik sayfalarindaki yontem sutunu: {instrument_id: deger} (ana sayfa ayarlarina gore). `etki`: kullanicinin haber etkisi (onbellek anahtarinin parcasi; baska kullaniciya sizmaz)."""
    d, gun = evren_kisisel(dict(etki), haric)
    return O.yontem_haritasi(d, float(butce), int(max_varlik), gun, strateji, O.RISK_AGIRLIK[risk], gecmis_fn=lambda ids: c_opt_gecmis(u, tuple(sorted(ids))))
@st.cache_data(ttl=600, show_spinner=False)
def c_fiyat(u, i, gun): return V.fiyat_gecmisi(u, i, gun)
@st.cache_data(ttl=1800, show_spinner=False)
def c_temel(u, i): return V.temel_gecmisi(u, i)
@st.cache_data(ttl=1800, show_spinner=False)
def c_temettu(u, i): return V.temettuler(u, i)
@st.cache_data(ttl=600, show_spinner=False)
def c_doviz(u): return V.doviz(u)
@st.cache_data(ttl=1800, show_spinner=False)
def c_saglik(u): return V.saglik(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_portfoy_varliklar(u): return PF.varliklar(u)


# ---------------------------------------------------------------- dil ve kenar cubugu
if "_dil_bekle" in st.session_state:        # kayitli dil tercihi: secim kutusu olusmadan once uygulanir
    st.session_state["dil"] = st.session_state.pop("_dil_bekle")
if "dil" not in st.session_state:
    q = st.query_params.get("dil", "tr")
    st.session_state["dil"] = q if q in I.DILLER else "tr"

with st.sidebar:
    LOGO.goster()
    BAYRAK.goster()
    L = st.session_state["dil"]
    st.query_params["dil"] = L

# Giris zorunlu (TV gibi): giris yoksa yalniz giris/kayit ekrani gorunur, betik burada durur. Yonetici e-postasi koda yazilmaz (secret: admin_eposta).
def _admin_eposta():
    """Yonetici e-postasi: secret 'admin_eposta' (ust duzey; buyuk/kucuk harf farksiz) ya da [admin] bolumunde eposta/email; yoksa ortam degiskeni."""
    try:
        for k in st.secrets:
            if str(k).lower() in ("admin_eposta", "admin_email") and isinstance(st.secrets[k], str):
                return st.secrets[k]
        ad = st.secrets.get("admin", {})
        for k in ("eposta", "email"):
            if isinstance(ad, dict) or hasattr(ad, "get"):
                if ad.get(k):
                    return ad.get(k)
    except Exception:
        pass
    return os.environ.get("ADMIN_EPOSTA", "")


KULLANICI = GIR.kapi(_url(), L, _admin_eposta()) if _url() else None

# Kayitli dil tercihi (yalniz kullanici Ayarlar'dan kaydettiyse): oturumda her giriste bir kez uygulanir
if KULLANICI and (KULLANICI.get("ayar") or {}).get("tercih_kayitli") and st.session_state.get("_tercih_uid") != KULLANICI["id"]:
    st.session_state["_tercih_uid"] = KULLANICI["id"]
    if KULLANICI.get("lang") in I.DILLER and KULLANICI["lang"] != L:
        st.session_state["_dil_bekle"] = KULLANICI["lang"]
        st.rerun()

YONETICI = bool(KULLANICI and KULLANICI["is_admin"])
SAYFALAR = SAYFALAR_TEMEL
BEKLEYEN = 0
if YONETICI:
    SAYFALAR = SAYFALAR_TEMEL[:-1] + ["sim"] + SAYFALAR_TEMEL[-1:]          # Simulasyon: simdilik yalniz yonetici (ayarlar'in onunde)
    try:
        BEKLEYEN = AUTH.bekleyen_sayisi(_url())
    except Exception:
        BEKLEYEN = 0


with st.sidebar:
    st.divider()
    if BEKLEYEN:      # sayi, sayfa adinin icine konmaz: etiket degisirse radyo secimi sifirlanir
        st.warning(I.t("admin_pending_notice", L, n=BEKLEYEN))
    _radyo = st.radio(I.t("nav", L), SAYFALAR, format_func=lambda k: I.t("page_" + k, L), label_visibility="collapsed", key="sayfa_sec",
                      on_change=lambda: st.session_state.update(admin_ac=False))
sayfa = "admin" if (YONETICI and st.session_state.get("admin_ac")) else _radyo          # Admin Paneli: radyoda degil, kenar cubugunun en altindaki dugmeyle acilir

# Turkiye uygulamasindaki gibi: ilk acilista kenar cubugu tam genislikte; ilk etkilesimden sonra daralir, fare uzerine gelince acilir.
if st.session_state.get("_kenar_ilk_gecti", False):
    st.markdown(T.CSS_OTO_GIZLE, unsafe_allow_html=True)
st.session_state["_kenar_ilk_gecti"] = True


def t(k, **kw):
    """Cevirmen. Ana sayfada secilen yontem Trend-Risk degilse varlik sayfalarindaki 'Trend-Risk' sutunu ve ilgili metinler yontemin kendi sutunuyla degisir."""
    s = st.session_state.get("_strateji_sec")
    if s and s not in ("trend_risk",) + O.SABIT and k in ("bud_col_trs", "divp_h_trs", "no_al_note"):
        k = {"bud_col_trs": "ycol_" + s, "divp_h_trs": "yhelp_agirlik" if s in O.KLASIK else "yhelp_skor", "no_al_note": "yno_note"}[k]
    return I.t(k, L, **kw)
def n(x, d=2): return I.sayi(x, d, L)
def pc(x, d=2): return I.yuzde(x, d, L)
def dtm(x): return I.tarih(x, L)


if os.environ.get("EKRAN_DEMO") == "1":
    st.markdown(f"<div class='demo-banner'>{t('demo_banner')}</div>", unsafe_allow_html=True)
if not URL:
    st.error(t("db_error")); st.stop()
try:                                    # giris yapildiktan sonra anlik fiyatlari arka planda onceden yukle (sayfalar acildiginda hazir olsun)
    DC.isit(list(c_semboller(URL).values()) + [x for x in c_doviz(URL)["mnemonic"].map(DV.yahoo_sembol) if x])
except Exception:
    pass


# ---------------------------------------------------------------- butce girisleri (kenar cubugu, yalniz Ana Sayfa)
def etkin_strateji():
    """Kullanicinin KAYDETTIGI strateji tercihi (Ayarlar'dan), yoksa urun varsayilani (en verimli yontem: O.VARSAYILAN_STRATEJI)."""
    k = (KULLANICI or {}).get("strategy")
    if k in O.STRATEJILER and bool(((KULLANICI or {}).get("ayar") or {}).get("tercih_kayitli")):
        return k
    return O.VARSAYILAN_STRATEJI


def butce_girisleri():
    """Butce, risk ve varlik sayisi girisleri; (butce, risk, max_varlik) dondurur. Butce bos/gecersizse 0."""
    with st.sidebar:
        st.divider()
        st.markdown(f"**{t('bud_amount')}**")
        metin = st.text_input("butce", value=str(st.session_state.get("butce_val", O.VARSAYILAN_BUTCE)), label_visibility="collapsed",
                              placeholder=t("bud_placeholder"), key="butce_input")
        try:
            butce = max(int(metin.replace(".", "").replace(",", "").replace(" ", "")), 0)
            st.session_state["butce_val"] = butce
        except ValueError:
            butce = int(st.session_state.get("butce_val", O.VARSAYILAN_BUTCE))
        if butce > 0:
            st.caption(t("bud_selected", tutar=n(butce, 0)))
        if "strateji_v" not in st.session_state:
            st.session_state["strateji_v"] = st.session_state.get("_strateji_sec") or etkin_strateji()      # onceki secim, yoksa kayitli tercih ya da urun varsayilani
        tek_fon = st.session_state["strateji_v"] == O.ENDEKS      # tek varlikli yontemde kaydiricilar kapali, nedeni altinda yazar
        risk = st.select_slider(t("bud_risk"), options=list(O.RISK_AGIRLIK), value="Orta", format_func=lambda k: t("risk_" + k), key="bud_risk_v", disabled=tek_fon)
        max_varlik = st.slider(t("bud_max"), min_value=2, max_value=30, value=5, step=1, help=t("bud_max_help"), key="bud_max_v", disabled=tek_fon)
        if tek_fon:
            st.caption(t("bud_idx_kapali"))
        st.markdown(f"**{t('strat_title')}**")
        strateji = st.radio("strateji", list(O.STRATEJILER), format_func=lambda k: t("strat_" + k) + (t("strat_default_tag") if k == O.VARSAYILAN_STRATEJI else ""),
                            captions=[t("strat_cap_" + k) + "  \n" + t("strat_olcek_esit" if k == "esit_agirlik" else "strat_olcek_pay" if k in O.PAYLI else "strat_olcek_puan") for k in O.STRATEJILER], label_visibility="collapsed", key="strateji_v")
        with st.expander(t("strat_help_title")):
            for k in O.STRATEJILER:
                st.markdown(t("bud_note" if k == "trend_risk" else "bud_note_" + k))
            st.markdown(t("strat_olcek_note"))
            st.markdown(t("strat_study"))
    st.session_state["_strateji_sec"] = strateji                       # varlik sayfalari bu yontemi kullanir (sayfa degisince radyo durumu silinir, bu anahtar kalir)
    st.session_state["_ana_ayar"] = (butce, risk, max_varlik)
    return butce, risk, max_varlik, strateji


def adet_metni(miktar, kesirli):
    """Yalniz GOSTERIM: kesirli adette (kripto) buyuk adetlerde virgulden sonrasi kisaltilir (sutuna sigsin); hesaplar tam hassasiyetli miktarla yapilir."""
    if kesirli:
        m = float(miktar)
        if m >= 1000:
            return n(m, 0)
        if m >= 10:
            return n(m, 2)
        if m >= 1:
            return n(m, 4)
        s = f"{m:.8f}".rstrip("0").rstrip(".")
        return s if L == "en" else s.replace(".", ",")
    return n(miktar, 0)


PASTA_RENK = ["#1b2a4a", "#3b9eff", "#00d4aa", "#f4a300", "#e74c3c", "#9b59b6", "#2ecc71", "#e67e22", "#1abc9c", "#e91e63"]
SKOR_RENK = {"comp_rsi": "#2563eb", "comp_mom": "#16a34a", "comp_vol": "#f59e0b", "comp_pe": "#dc2626", "comp_pb": "#8b5cf6", "comp_div": "#0891b2"}


def sepet_bilesimi(rows):
    """Sepetteki varliklarin Optima skor bilesenleri, tutara gore agirlikli ortalama ({bilesen_anahtari: puan})."""
    ids = pd.DataFrame({"instrument_id": [int(r["instrument_id"]) for r in rows], "tutar": [float(r["gercek"]) for r in rows]})
    sk = skorla(ids)
    acc, toplam = {}, 0.0
    for _, x in sk.iterrows():
        if x["tutar"] <= 0 or x.get("durum") != "ok" or pd.isna(x.get("skor")):
            continue
        temel = bool(x["temel_var"])
        olcek = 1.0 if temel else 100.0 / 75.0
        for k, kol in (("comp_rsi", "rsi_s"), ("comp_mom", "mom_s"), ("comp_vol", "vol_s"), ("comp_pe", "fk_s"), ("comp_pb", "pdd_s"), ("comp_div", "tem_s")):
            if k in ("comp_pe", "comp_pb", "comp_div") and not temel:
                continue
            if pd.notna(x[kol]):
                acc[k] = acc.get(k, 0.0) + float(x[kol]) * olcek * float(x["tutar"])
        toplam += float(x["tutar"])
    return {k: v / toplam for k, v in acc.items()} if toplam > 0 else {}


def yontem_degeri(r, strateji):
    """Ana sayfa onerisinde Sinyal'in solundaki sutun (varlik sayfalariyla ayni): Trend-Risk puani, klasik yontemlerde agirlik (%), skor yontemlerinde Optima skoru."""
    if strateji == "trend_risk":
        return n(r["tr_puan"], 1) if r["tr_puan"] is not None else t("bud_cash_fill")
    if strateji in O.PAYLI:
        return n(r["agirlik"] * 100, 1)
    return n(r["skor"], 1)


def butce_blogu(butce, risk, max_varlik, strateji="trend_risk"):
    """Butce tablosu ve pastalar. Donus: (satirlar, secili_satir_indeksi_ya_da_None); ayrinti (skor + grafik) Ana Sayfa'da kalin cizginin altinda gosterilir."""
    if butce <= 0:
        st.info(t("bud_empty"))
        return None
    st.markdown("<style>@media (min-width: 769px){.block-container{padding-left:1rem!important;padding-right:1rem!important;max-width:100%!important;}}</style>", unsafe_allow_html=True)
    st.subheader(t("bud_title_idx", butce=n(butce, 0)) if strateji == O.ENDEKS else t("bud_title_den", butce=n(butce, 0), risk=t("risk_" + risk), max=max_varlik) if strateji == O.DENGELI else t("bud_title", butce=n(butce, 0), risk=t("risk_" + risk), max=max_varlik))
    st.caption(t("bud_note" if strateji == "trend_risk" else "bud_note_" + strateji))
    with st.spinner(t("loading")):
        d, gun = evren_kisisel()
    eski_gun = O.borsa_fiyati_eski(d, gun)
    if eski_gun:
        st.warning(t("bud_stale", d=dtm(eski_gun)))
        return None
    s = O.optimize(d, float(butce), O.RISK_AGIRLIK[risk], max_varlik, gun, strateji, gecmis_fn=lambda ids: c_opt_gecmis(URL, tuple(sorted(ids))))
    rows = s["secilenler"]
    endeks, dengeli = strateji == O.ENDEKS, strateji == O.DENGELI
    if strateji in O.KLASIK or strateji == "optima_skor":
        st.caption(t("strat_no_risk"))
    if endeks:
        st.caption(t("strat_idx_no_risk"))
    if dengeli:
        st.caption(t("strat_den_no_risk"))
    for u_ in s.get("uyarilar", []):
        if strateji in O.KLASIK:
            st.caption(u_)
    if not rows:
        st.warning(t("bud_idx_bekle", s=sinyal_etiket(s["bekleyen_sinyal"])) if s.get("bekleyen_sinyal") else t("bud_den_al_yok") if dengeli and s["bekleyen"] and not s["al_var"]
                   else t("bud_idx_min" if endeks else "bud_den_min", f=n(s["asgari"])) if s.get("asgari") else t("no_data"))
        return None
    if endeks:
        st.caption(t("bud_idx_tek"))
    if dengeli:
        pay = ", ".join(f"{t('bud_den_' + g)} " + (f"%{n(s['grup'][g] * 100, 0)}" if L == "tr" else n(s["grup"][g] * 100, 0) + (" %" if L == "de" else "%")) for g in "has" if s["grup"].get(g, 0) > 0)
        g_ = O.DENGELI_GECMIS[risk].get(min(max_varlik, s["en_cok"]))
        st.info(t("bud_den_pay", risk=t("risk_" + risk), pay=pay) + (" " + t("bud_den_gecmis", adet=min(max_varlik, s["en_cok"]), y=n(g_[0], 1), z=g_[1], dd=g_[2]) if g_ else ""))
        for b_, uye_ in s["bekleyen"].items():
            st.warning(t("bud_den_bekle", grup=t("bud_den_" + b_), pay=n(s["grup"][b_] * 100, 0), fon=", ".join(f"{t('den_' + k_)}: {sinyal_etiket(x_)}" for k_, x_ in uye_), yer=t("bud_den_yer_nakit" if s["nakit_bekleyen"] else "bud_den_yer_fon")))
        if s["sapma"] > .10:
            st.warning(t("bud_den_sapma"))
    yk = "ycol_" + strateji if strateji in O.SABIT else "bud_col_trs"
    tablo = pd.DataFrame({
        t("bud_col_cat"): [t("cat_" + r["cat"]) for r in rows],
        t("col_ticker"): [r["ticker"] for r in rows],
        t("col_name"): [t("den_" + r["fon"]) if dengeli else r["ad"] for r in rows],
        t("bud_col_r3"): [pc(r["ret3m"]) for r in rows],
        t("bud_col_r1"): [pc(r["ret1m"]) for r in rows],
        "RSI": [n(r["rsi"], 1) for r in rows],
        t("bud_col_opt"): [n(r["skor"], 1) for r in rows],
        t(yk): [yontem_degeri(r, strateji) for r in rows],                       # Sinyal'in solundaki sutun: secili yontemin sutunu (Trend-Risk puani / agirlik % / Optima skoru)
        t("col_signal"): [sinyal_etiket(r["sinyal"]) for r in rows],
        t("bud_col_qty"): [adet_metni(r["miktar"], r["kesirli"]) for r in rows],
        t("bud_col_price"): [n(r["fiyat"], 6 if r["fiyat"] < 0.01 else 4 if r["fiyat"] < 1 else 2) for r in rows],
        t("bud_col_amt"): [n(r["gercek"]) for r in rows],
    })
    sag = ("bud_col_r3", "bud_col_r1", "bud_col_opt", yk, "bud_col_qty", "bud_col_price", "bud_col_amt")
    kolon_ayar = {t(k): st.column_config.TextColumn(t(k), width="small", alignment="right") for k in sag}
    if strateji in O.SABIT:
        kolon_ayar[t(yk)] = st.column_config.TextColumn(t(yk), width=145, alignment="right", help=t("bud_idx_pay_help" if endeks else "bud_den_pay_help"))
    kolon_ayar["RSI"] = st.column_config.TextColumn("RSI", width="small", alignment="right")
    kolon_ayar[t("col_signal")] = st.column_config.TextColumn(t("col_signal"), width="small", alignment="center")
    kolon_ayar[t("bud_col_cat")] = st.column_config.TextColumn(t("bud_col_cat"), width="small")
    kolon_ayar[t("col_ticker")] = st.column_config.TextColumn(t("col_ticker"), width="small")
    ana_tablo(tablo_goster(tablo), "butce", [(r["instrument_id"], r["ticker"], r["ad"]) for r in rows], height=35 * (len(rows) + 1) + 3, column_config=kolon_ayar)
    toplam = sum(r["gercek"] for r in rows)
    st.markdown(
        "<div style='border-top:2px solid #2c3e6b;padding:8px 8px 8px 4px;display:flex;justify-content:space-between;align-items:baseline;'>"
        f"<span style='font-size:14px;'><b style='font-size:13px;color:#6c7a9c;'>{t('bud_total')}</b>"
        f"&nbsp;&nbsp;&nbsp;{t('bud_usage')}: <b style='color:#1b2a4a;'>{n(toplam / butce * 100, 1)}%</b>"
        f"&nbsp;&nbsp;|&nbsp;&nbsp;{t('bud_left')}: <b style='color:#1b2a4a;'>{n(s['kalan_butce'])} EUR</b></span>"
        f"<span style='font-size:14px;'>{t('bud_total_amt')}:&nbsp;&nbsp;<b style='color:#1b2a4a;'>{n(toplam)}</b></span></div>",
        unsafe_allow_html=True)
    if endeks:
        st.caption(t("bud_idx_left"))
    elif dengeli:
        st.caption(t("bud_den_left"))
        if len(rows) < max_varlik:
            st.caption(t("bud_den_encok", n=s["en_cok"]) if len(rows) >= s["en_cok"] else t("bud_den_eksik", istenen=min(max_varlik, s["en_cok"]), verilen=len(rows)))
    elif len(rows) < max_varlik:
        neden = s.get("eksik_neden")
        if neden:
            st.caption(" ".join([t("bud_short_k", istenen=max_varlik, verilen=len(rows))] + [t("bud_short_" + k, n=neden[k]) for k in ("paysiz", "yetmedi", "aday") if neden[k]]))
        else:
            st.caption(t("bud_short", istenen=max_varlik, verilen=len(rows)))
    if s.get("tavan_nakit"):
        st.caption(t("bud_cap_cash"))
    if any(r["kesirli"] for r in rows):
        st.caption(t("bud_crypto_note"))
    if any(r["cat"] == "Döviz" for r in rows):
        st.caption(t("bud_fx_note"))

    kat = {}
    for r in rows:
        kat[r["cat"]] = kat.get(r["cat"], 0.0) + float(r["gercek"])
    kat = {k: v for k, v in kat.items() if v > 0}
    p1, p2 = st.columns(2)
    fmt = lambda v, dec: n(v, dec)
    with p1:
        st.markdown(G.pasta_svg([t("cat_" + k) for k in kat], list(kat.values()), PASTA_RENK[:len(kat)], t("bud_pie_cat"), fmt), unsafe_allow_html=True)
    with p2:
        bil = {k: round(v, 1) for k, v in sepet_bilesimi(rows).items() if round(v, 1) > 0}
        if bil:
            st.markdown(G.pasta_svg([t(k) for k in bil], list(bil.values()), [SKOR_RENK.get(k, "#6b7280") for k in bil], t("bud_pie_score"), fmt, baslangic_aci=-180.0), unsafe_allow_html=True)
        else:
            st.caption(t("bud_pie_none"))
    return rows


def kalite_metni(r):
    if r["reliable"]:
        return t("q_ok")
    p = []
    if r["adr_suspect"]: p.append(t("q_adr"))
    if r["stale_price"]: p.append(t("q_stale"))
    if r["multi_class_suspect"]: p.append(t("q_multi"))
    if r["eksik_temel"]: p.append(t("q_nodata"))
    return ", ".join(p) or "-"


def sinyal_etiket(kod):
    return t("sig_" + kod) if isinstance(kod, str) and kod in SINYAL_RENK else ""


def sinyal_stil(v):
    for k in SINYAL_RENK:
        if v == t("sig_" + k):
            return f"color: {SINYAL_RENK[k]}; font-weight: 700;"
    return ""


NA_TARIH = pd.Timestamp("1900-01-01")   # tabloda eksik tarih icin ayni isaretci (Streamlit bos tarihi "None" yazar)
NA_DEGER = -1e12          # tabloda eksik sayisal deger: Streamlit bos hucrede "None" yazdigi icin Styler gorunumunde bos gosterilen, siralamada en sona/basa dusen isaretci


def _bos_ya_da(f):
    def g(v):
        try:
            if isinstance(v, (pd.Timestamp, dt.datetime)):
                if pd.Timestamp(v) <= NA_TARIH + pd.Timedelta(days=1):
                    return ""
            elif v <= NA_DEGER / 10:
                return ""
        except TypeError:
            pass
        return f(v)
    return g


def tablo_goster(goster, bicim=None):
    """Sinyal sutununu renklendirir (yalniz yazi rengi, Turkiye uygulamasi gibi). `bicim`: {sutun: fonksiyon} sayisal sutunlarin gosterim bicimi;
    siralama gercek degerle yapilir (baslika tiklayinca sayisal siralama), eksik degerler bos gorunur."""
    if bicim:
        goster = goster.copy()
        for k in bicim:
            if k in goster.columns and pd.api.types.is_numeric_dtype(goster[k]):
                goster[k] = pd.to_numeric(goster[k], errors="coerce").fillna(NA_DEGER)
            elif k in goster.columns and pd.api.types.is_datetime64_any_dtype(goster[k]):
                goster[k] = pd.to_datetime(goster[k], errors="coerce").fillna(NA_TARIH)
        sty = goster.style.format({k: _bos_ya_da(f) for k, f in bicim.items() if k in goster.columns}, na_rep="")
    else:
        sty = goster.style
    kol = t("col_signal")
    return sty.map(sinyal_stil, subset=[kol]) if kol in goster.columns else sty


def skor_paneli(r, ondalik=None):
    """Turkiye uygulamasindaki detay duzeni: 5 ozet kutusu (son fiyat, Optima skor, RSI, 1A getiri, yillik volatilite), renkli sinyal seridi (trend, skor, MACD, hacim, maks. dusus),
    kapali 'Teknik gostergeleri goster' kutusu; DE'ye ozgu skor bilesenleri/adimlari ayri kapali kutuda. `r`: skorla() ile zenginlestirilmis satir."""
    fm = (lambda v: n(v, 6 if (v is not None and v == v and abs(v) < 0.01) else ondalik)) if ondalik else fiyat_metni        # doviz: 4 ondalik (JPY gibi 0,01 alti 6); diger varliklar fiyat_metni
    if r.get("durum") == "donuk":
        st.warning(t("sc_frozen")); return
    if r.get("durum") != "ok" or pd.isna(r.get("skor")):
        st.info(t("sc_missing")); return
    ba_not = UY.hisse_notu(L, UYARI["uyarilar"], int(r["instrument_id"]))
    if ba_not:
        st.markdown(ba_not, unsafe_allow_html=True)
    if bool(r["bayat"]):
        st.warning(t("sc_stale", d=dtm(r["fiyat_gunu"])))
    kesinti = int(round((1 - float(r["yas_carpan"])) * 100))
    if bool(r["veri_sinirli"]):
        st.warning(t("sc_limited", g=n(r["gecmis_gun"], 0), p=kesinti))
    elif r["yas_kademe"] in (1, 2, 1.0, 2.0):
        st.info(t("sc_age_cut", g=n(r["gecmis_gun"], 0), p=kesinti))
    try:                                                                                          # son fiyat (EUR)
        iid = int(r["instrument_id"])
        var = c_portfoy_varliklar(URL)
        var, _oz = canli_portfoy(var[var["instrument_id"] == iid], {iid})                           # tablodaki fiyatla ayni (anlik varsa anlik)
        fiyat = float(var["price_eur"].iloc[0])
    except Exception:
        fiyat = None
    m = st.columns(5)
    m[0].metric(t("sp_price"), fm(fiyat) if fiyat is not None else "-")
    m[1].metric(t("col_score"), n(r["skor"], 1))
    m[2].metric(t("ind_rsi"), n(r["rsi"], 1))
    m[3].metric(t("ind_ret1m"), pc(r["ret1m"]))
    m[4].metric(t("ind_vol"), n(r["vol"], 1) + "%")
    kod = r["sinyal"]
    renk = SINYAL_RENK.get(kod, "#1b2a4a")
    kd = 6 if max(abs(r["macd"]), abs(r["macd_sig"])) < 0.01 else 3        # kucuk fiyatli (kripto) varliklarda MACD 0,000 gorunmesin
    parca = []
    if isinstance(r["trend"], str):
        parca.append(f"{t('sp_trend')}: <b>{t('trend_' + r['trend'])}</b>")
    parca.append(f"{t('col_score')}: <b>{n(r['skor'], 1)}/100</b>")
    parca.append(f"MACD: <b>{n(r['macd'], kd)}</b>")
    vt = r["hacim_trendi"] if isinstance(r["hacim_trendi"], str) else "YOK"
    def puan(v, c):
        if pd.isna(v) or round(v) == 0:
            return ""
        ps = t("sp_pts", n="%+d" % int(round(v)))
        return f" <b style='color:{c}'>({ps})</b>"
    if vt != "YOK":
        vr = {"ARTIYOR": "#27ae60", "AZALIYOR": "#e74c3c"}.get(vt, "#7f8c8d")
        parca.append(f"{t('sp_volume')}: <b style='color:{vr}'>{t('vt_' + vt)}</b> <small>({t('sp_vol_ratio')} {n(r['hacim_orani'], 2)})</small>"
                     + puan(r["skor_duz"], "#27ae60" if pd.notna(r["skor_duz"]) and r["skor_duz"] > 0 else "#e74c3c"))
    if pd.notna(r["dd_duz"]) and round(r["dd_duz"]) != 0:
        parca.append(f"{t('sp_maxdd')}: <b style='color:#e74c3c'>{n(r['max_dd'], 1)}%</b>" + puan(r["dd_duz"], "#e74c3c"))
    st.markdown(f"<div style='background:#fff;border:1px solid #dfe6f1;border-left:5px solid {renk};border-radius:8px;padding:12px 18px;margin:6px 0 10px 0;'>"
                f"<span style='display:inline-block;border:1.5px solid {renk};color:{renk};background:{renk}14;border-radius:14px;padding:2px 12px;font-weight:800;'>{sinyal_etiket(kod)}</span>"
                f"<span style='color:#6c7a9c;font-size:12px;margin-left:14px'>{' | '.join(parca)}</span></div>", unsafe_allow_html=True)
    with st.expander(t("sp_tech_exp"), expanded=False):
        def mav(v):                                                       # MA: fiyat ustundeyse yesil, altindaysa kirmizi (TV ile ayni)
            if v is None or pd.isna(v):
                return "-"
            c = "#27ae60" if fiyat is not None and fiyat >= v else "#e74c3c" if fiyat is not None else "#1b2a4a"
            return f"<span style='color:{c}'><b>{fm(v)}</b></span>"
        satirlar = [(t("sp_ma20_row"), mav(r["ma20"])), (t("ind_ma50"), mav(r["ma50"])),
                    (t("ind_h52"), fm(r["h52"]) if pd.notna(r["h52"]) else "-"), (t("ind_l52"), fm(r["l52"]) if pd.notna(r["l52"]) else "-"),
                    (t("ind_maxdd"), n(r["max_dd"], 1) if pd.notna(r["max_dd"]) else "-"), (t("ind_macd"), f"{n(r['macd'], kd)} / {n(r['macd_sig'], kd)}"),
                    (t("ind_ret3m"), pc(r["ret3m"]) if pd.notna(r["ret3m"]) else "-"), (t("ind_52w"), n(r["pos52"], 1) if pd.notna(r["pos52"]) else "-"),
                    (t("ind_voltrend"), t("vt_" + vt) + (f" ({n(r['hacim_orani'], 2)}x)" if vt != "YOK" else ""))]
        st.markdown("<table style='width:100%;border-collapse:collapse'>" + "".join(
            f"<tr><td style='width:45%;padding:4px 8px;border-bottom:1px solid #e3e9f2'>{k}</td><td style='padding:4px 8px;border-bottom:1px solid #e3e9f2'>{v}</td></tr>" for k, v in satirlar) + "</table>", unsafe_allow_html=True)
        st.caption(t("sp_tech_note"))
    with st.expander(t("sp_score_exp"), expanded=False):
        st.caption(t("sc_computed", d=dtm(r["hesaplandi"]), g=dtm(r["fiyat_gunu"])))
        olcek = 1.0 if bool(r["temel_var"]) else 100.0 / 75.0
        parcalar = [("comp_rsi", r["rsi_s"]), ("comp_mom", r["mom_s"]), ("comp_vol", r["vol_s"])]
        if bool(r["temel_var"]):
            parcalar += [("comp_pe", r["fk_s"]), ("comp_pb", r["pdd_s"]), ("comp_div", r["tem_s"])]
        parcalar = [(k, float(v) * olcek) for k, v in parcalar if pd.notna(v)]
        sol, sag = st.columns(2)
        with sol:
            st.markdown(f"**{t('score_breakdown')}**")
            pozitif = [(k, v) for k, v in parcalar if v > 0]
            if pozitif:
                fig = go.Figure(go.Pie(labels=[t(k) for k, _ in pozitif], values=[v for _, v in pozitif], hole=0.45, sort=False,
                                       text=[n(v, 1) for _, v in pozitif], textinfo="text", marker=dict(colors=[SKOR_RENK.get(k, "#6b7280") for k, _ in pozitif])))
                fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="#f0f4f8", legend=dict(orientation="h", y=-0.1))
                st.plotly_chart(fig, width="stretch", key="fig_pasta")
            else:
                st.caption("0")
            if not bool(r["temel_var"]):
                st.caption(t("sc_nofund"))
        with sag:
            st.markdown(f"**{t('sc_steps')}**")
            he = r.get("haber_etki")
            haber_ek = "" if he is None or pd.isna(he) or not float(he) else ("+" if he > 0 else "") + n(he, 1)
            ue = r.get("uyari_etki")
            uyari_ek = "" if ue is None or pd.isna(ue) or not float(ue) else n(ue, 1)
            adimlar = pd.DataFrame({"": [t("sc_base"), t("sc_volume_adj"), t("sc_dd_adj"), t("sc_age")] + ([t("sc_news")] if haber_ek else []) + ([t("ba_step")] if uyari_ek else []) + [t("sc_final")],
                                    t("col_value"): [n(r["taban_skor"], 1), I.yuzde(r["skor_duz"], 0, L), I.yuzde(r["dd_duz"], 0, L),
                                                     "x " + n(r["yas_carpan"], 2)] + ([haber_ek] if haber_ek else []) + ([uyari_ek] if uyari_ek else []) + [n(r["skor"], 1)]})
            st.dataframe(adimlar, hide_index=True, width="stretch")


def yorum_hesap(df, aralik, gun):
    """Gorunen aralik icin (tum gecmis, dilim, takvim gunu, grafik yontemleri). Yontem hesabi hata verirse son oge None olur; temel ozet yine calisir."""
    tum = YRM.hazirla(df)
    dilim, g = YRM.dilimle(tum, aralik[0] if aralik else None, aralik[1] if aralik else None, gun)
    try:
        return tum, dilim, g, GYN.hesapla(tum, dilim, dt_bugun(), g)
    except Exception as e:
        print(f"grafik yontemleri hatasi: {type(e).__name__}: {e}")
        return tum, dilim, g, None


def yorum_bicim(anahtar):
    """(fiyat bicimi, sayi bicimi, sabit ondalik): dovizde 4 hane."""
    ond = 4 if anahtar == "fx" else None
    return YRM.bicimci(L, ond), (lambda v, o: YRM._sayi(float(v), L, o)), ond


def yorum_cizimi(df, anahtar, iid, aralik=None, gun=None):
    """Grafigi Yorumla aciksa secili yontemlerin grafik izleri; kapaliysa bos (grafik sade kalir)."""
    if not st.session_state.get(f"yorum_ac_{anahtar}_{iid}"):
        return []
    secim = st.session_state.get("_ciz_sec", list(CZM.VARSAYILAN))
    f, sayi, _o = yorum_bicim(anahtar)
    try:
        tum, _d, _g, s = yorum_hesap(df, aralik, gun)
        iz, bos = CZM.izler(s, tum, secim, L, f, GMT.yuzde_bicim(L, sayi))
        st.session_state["_ciz_bos"] = bos
        return iz
    except Exception as e:
        print(f"grafik cizimi hatasi: {type(e).__name__}: {e}")
        return []


def cizim_secimi(anahtar, iid):
    """Cizilecek yontemler: esit boyutlu, onay kutulu dugmeler (de_tema: ciz_kutular). Secim _ciz_sec'te tutulur (grafik dugmelerden ONCE cizildigi icin on_change / on_click ile guncellenir) ve diger varliklarda da gecerlidir."""
    kutu = lambda k: f"czk_{k}_{anahtar}_{iid}"
    ayarla = lambda liste: st.session_state.update(_ciz_sec=list(liste))
    secim = st.session_state.setdefault("_ciz_sec", list(CZM.VARSAYILAN))
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown(f"**{t('ciz_sec')}**", width="content")
        st.button(t("ciz_hepsi"), key=f"czh_{anahtar}_{iid}", on_click=ayarla, args=(CZM.YONTEMLER,))
        st.button(t("ciz_temizle"), key=f"czt_{anahtar}_{iid}", on_click=ayarla, args=((),))
    with st.container(key=f"ciz_kutular_{anahtar}"):
        for k in CZM.YONTEMLER:
            st.session_state[kutu(k)] = k in secim
            st.checkbox(CZM.ad(k, L), key=kutu(k), on_change=lambda: ayarla(k_ for k_ in CZM.YONTEMLER if st.session_state.get(kutu(k_))))
    return secim


def yorum_blogu(df, ad, para, anahtar, iid, aralik=None, gun=None):
    """'Grafigi Yorumla' dugmesi (ac/kapa) ve cizim secimi. Gorunen araligi (kullanici yakinlastirdiysa) ya da secili donemi analiz eder; kurala dayali, yapay zeka yok."""
    k_ac = f"yorum_ac_{anahtar}_{iid}"
    # on_click: durum, grafik cizilmeden ONCE degisir; boylece cizimler ayni calismada grafige girer
    st.button(t("yorum_btn"), key=f"yorum_btn_{anahtar}_{iid}", on_click=lambda: st.session_state.update({k_ac: not st.session_state.get(k_ac, False)}))
    if st.session_state.get(k_ac):
        secim = cizim_secimi(anahtar, iid)
        bos = [k for k in st.session_state.get("_ciz_bos", []) if k in secim]
        if bos:
            st.caption(t("ciz_yok", l=", ".join(CZM.ad(k, L) for k in bos)))
        with st.spinner(t("yorum_loading")):
            _t, dilim, g, s = yorum_hesap(df, aralik, gun)
            sonuc = YRM.hacim_duzelt(YRM.analiz(dilim), dilim, dt_bugun())
            f, sayi, ond = yorum_bicim(anahtar)
            ek = ""
            if sonuc:
                sonuc["donem_gun_sayisi"] = g
                try:                                # belgedeki grafik yontemleri (Fibonacci, Gann, Elliott, formasyonlar...); hata olursa temel ozet yine gosterilir
                    ek = GMT.bolum(s, L, f, sayi, lambda d: YRM.tarih_uzun(d, L), para)
                except Exception as e:
                    print(f"grafik yontemleri hatasi: {type(e).__name__}: {e}")
            st.markdown(YRM.yorum(sonuc, ad or "", L, para, ond, ek))


def mum_paneli(iid, para, anahtar, ad=None, yahoo=None, ters=False):
    """Mum grafigi (hisse/fon: Yahoo, kripto: Bitvavo; ikisi de anlik) + hacim + istege bagli MA/Bollinger/RSI/MACD. Kaynak yoksa kapanis cizgisine duser."""
    pazar = None if yahoo else BV.pazar_adi(c_kripto_pazar(URL, int(iid)))
    ohlc = None
    if yahoo:                                   # doviz: sembol dogrudan verilir (EURUSD=X); ters=True: mumlar XXX/EUR yonune cevrilir (1/x)
        try:
            ohlc = c_ohlc(yahoo)
            if ters and ohlc is not None:
                ohlc = YO.tersle(ohlc)
        except Exception:
            ohlc = None
    elif pazar:
        try:
            ohlc = c_ohlc_kripto(pazar)
        except Exception:
            ohlc = None
    else:
        sem = c_sembol(URL, int(iid))
        if sem:
            try:
                ohlc = c_ohlc(sem)
            except Exception:
                ohlc = None
            if ohlc is not None and "donuk" not in ohlc and "saatlik" in ohlc and ohlc["saatlik"].any():        # Yahoo'nun gunluk mumu bos gelen gunler: kapanis veritabanindaki resmi degerdir
                ohlc = YO.kapanis_oturt(ohlc, c_kapanis_gunleri(URL, int(iid), tuple(ohlc.loc[ohlc["saatlik"], "d"])))
    if ohlc is None:
        st.info(t("candle_fallback"))
        fiyat_grafigi(iid, para, anahtar, ad)
        return
    st.markdown(f"**{ad}**  \n{t('candle_title')}" if ad else f"**{t('candle_title')}**")
    secim = st.radio(t("period"), list(MUM_DONEMLER), index=1, horizontal=True, format_func=t, key="mper_" + anahtar)
    o = st.columns(4)
    ma_ac = o[0].checkbox(t("show_ma"), value=True, key="ma_" + anahtar)
    bb_ac = o[1].checkbox(t("show_boll"), value=False, key="bb_" + anahtar)
    rsi_ac = o[2].checkbox(t("show_rsi"), value=False, key="rsi_" + anahtar)
    macd_ac = o[3].checkbox(t("show_macd"), value=False, key="macd_" + anahtar)
    x = pd.DatetimeIndex(pd.to_datetime(ohlc["d"]))
    kapanis = pd.Series(ohlc["close"].values, index=x)
    ma20, ma50 = TG.ortalama(kapanis, 20), TG.ortalama(kapanis, 50)
    alt, orta, ust = TG.bollinger(kapanis)
    rsi = TG.rsi_serisi(kapanis)
    macd, sinyal, hist = TG.macd_serisi(kapanis)
    kes = np.ones(len(x), dtype=bool)   # tum veri gonderilir; gorunen aralik tarayicida (tekerlek / surukleme) degisir
    ac = {k: ohlc[k].to_numpy()[kes] for k in ("open", "high", "low", "close", "volume")}
    hacim_var = float(np.nan_to_num(ohlc["volume"].to_numpy(dtype=float)).sum()) > 0       # doviz mumlarinda hacim yok: panel acilmaz
    paneller = ["fiyat"] + (["hacim"] if hacim_var else []) + (["rsi"] if rsi_ac else []) + (["macd"] if macd_ac else [])
    yuk = {"fiyat": 0.56, "hacim": 0.14, "rsi": 0.15, "macd": 0.15}
    toplam = sum(yuk[p] for p in paneller)
    fig = make_subplots(rows=len(paneller), cols=1, shared_xaxes=True, row_heights=[yuk[p] / toplam for p in paneller], vertical_spacing=0.025)
    xs = x[kes]
    ad_kisa = (str(ad)[:48] if ad else t("chart_price"))
    fig.add_trace(go.Candlestick(x=xs, open=ac["open"], high=ac["high"], low=ac["low"], close=ac["close"], name=ad_kisa,
                                 increasing_line_color=T.RENK_ARTI, decreasing_line_color=T.RENK_EKSI, increasing_fillcolor="#e8f9ee", decreasing_fillcolor="#fde8e8"), row=1, col=1)
    def hv(k, ad_):                     # imlec kutusunda: gosterge adi + deger + kisa aciklama (ozel sablon adi dusurdugu icin <extra> ile geri verilir)
        return "%{y}  |  " + t("chart_info_" + k) + "<extra>" + ad_ + "</extra>"
    if ma_ac:
        fig.add_trace(go.Scatter(x=xs, y=ma20.to_numpy()[kes], mode="lines", name=t("chart_ma20"), line=dict(color="#1b2a4a", width=1.5, dash="dot"), hovertemplate=hv("ma20", t("chart_ma20"))), row=1, col=1)
        fig.add_trace(go.Scatter(x=xs, y=ma50.to_numpy()[kes], mode="lines", name=t("chart_ma50"), line=dict(color="#f4a300", width=1.5, dash="dash"), hovertemplate=hv("ma50", t("chart_ma50"))), row=1, col=1)
    if bb_ac:
        for seri, bad, bk in ((ust, t("chart_boll_up"), "boll_up"), (alt, t("chart_boll_lo"), "boll_lo")):     # iki bant ayri adla: imlec kutusunda hangisi oldugu belli olur
            fig.add_trace(go.Scatter(x=xs, y=seri.to_numpy()[kes], mode="lines", name=bad, line=dict(color="#7f9cc9", width=1, dash="dot"), hovertemplate=hv(bk, bad)), row=1, col=1)
    if hacim_var:
        fig.add_trace(go.Bar(x=xs, y=ac["volume"], name=t("chart_volume"), marker=dict(color=T.hacim_renkleri(ac["open"], ac["close"])), opacity=0.75, showlegend=False), row=2, col=1)    # yukselen gun mavi, dusen gun lacivert (TV ile ayni)
    sira = 3 if hacim_var else 2
    if rsi_ac:
        fig.add_trace(go.Scatter(x=xs, y=rsi.to_numpy()[kes], mode="lines", name=t("ind_rsi"), line=dict(color=T.RENK_CIZGI, width=1.3), hovertemplate=hv("rsi", t("ind_rsi"))), row=sira, col=1)
        for lv in (30, 70):
            fig.add_hline(y=lv, line=dict(color="#9aa8bf", width=1, dash="dash"), row=sira, col=1)
        fig.update_yaxes(range=[0, 100], row=sira, col=1)
        sira += 1
    if macd_ac:
        fig.add_trace(go.Bar(x=xs, y=hist.to_numpy()[kes], name=t("chart_macd_hist"), marker_color="#9db4d8", showlegend=False, hovertemplate=hv("macd_hist", t("chart_macd_hist"))), row=sira, col=1)
        fig.add_trace(go.Scatter(x=xs, y=macd.to_numpy()[kes], mode="lines", name=t("chart_macd_line"), line=dict(color=T.RENK_CIZGI, width=1.3), hovertemplate=hv("macd", t("chart_macd_line"))), row=sira, col=1)
        fig.add_trace(go.Scatter(x=xs, y=sinyal.to_numpy()[kes], mode="lines", name=t("chart_macd_sig"), line=dict(color="#e08a00", width=1.3), hovertemplate=hv("macd_sig", t("chart_macd_sig"))), row=sira, col=1)
    if not pazar:                       # hisse/fon hafta sonu islem gormez; kripto 7 gun islem gorur
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(hoverformat=HOVER_TARIH.get(L, "%d.%m.%Y"))
    fig.update_layout(height=380 + 130 * (len(paneller) - 1), margin=dict(l=10, r=10, t=10, b=10), xaxis_rangeslider_visible=False, hovermode="x unified", hoverlabel=dict(namelength=-1),
                      paper_bgcolor="#f0f4f8", plot_bgcolor="#ffffff", legend=dict(orientation="h", yanchor="bottom", y=1.01))      # alttan bagli: satir artinca grafigin ustunu ortmez
    aralik = MUM.goster(fig, MUM_DONEMLER[secim], 380 + 130 * (len(paneller) - 1), "mum_" + anahtar, L, t("zoom_days"), t("zoom_on"), t("zoom_off"),
                        cizim=lambda a: yorum_cizimi(ohlc, anahtar, iid, a, MUM_DONEMLER[secim]))
    st.caption(f"{t('ccy_price', c=para)}  |  {t('candle_src_crypto') if pazar else t('candle_src')}")
    if not pazar and not yahoo:                                      # Xetra urunu: son 45 gundeki tatiller grafikte bosluk birakir
        bugun = dt.datetime.now(ZoneInfo("Europe/Berlin")).date()
        tatil = XT.hafta_ici_tatiller(bugun - dt.timedelta(days=45), bugun)
        if tatil:
            st.caption(t("candle_closed", l=", ".join(dtm(x_) for x_ in tatil)))
    if "donuk" in ohlc:                                              # veritabanindaki kapanis da donmustur: mumlara oturtulmaz
        gercek = ohlc.loc[~ohlc["donuk"], "d"]
        st.caption(t("candle_frozen", d=dtm(gercek.max()) if len(gercek) else "-"))
    elif "saatlik" in ohlc and ohlc["saatlik"].any():
        st.caption(t("candle_hourly", l=", ".join(dtm(d_) for d_ in ohlc.loc[ohlc["saatlik"], "d"])))
    yorum_blogu(ohlc, ad, para, anahtar, iid, aralik, MUM_DONEMLER[secim])


def dt_bugun():
    import datetime as _dt
    return _dt.date.today()


def fiyat_grafigi(iid, para, anahtar, ad=None):
    if ad:
        st.markdown(f"**{ad}**")
    secim = st.radio(t("period"), list(DONEMLER), index=3, horizontal=True, format_func=t, key="per_" + anahtar)
    g = c_fiyat(URL, int(iid), DONEMLER[secim])
    if g.empty:
        st.info(t("no_data")); return
    hacim_var = g["volume"].notna().any() and float(g["volume"].fillna(0).sum()) > 0       # doviz kurlarinda hacim yok: tek panel
    fig = make_subplots(rows=2 if hacim_var else 1, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22] if hacim_var else [1.0], vertical_spacing=0.03)
    fig.add_trace(go.Scatter(x=g["d"], y=g["close"], mode="lines", name=(str(ad)[:48] if ad else t("chart_price")), line=dict(color=T.RENK_CIZGI, width=1.8)), row=1, col=1)
    if hacim_var:
        fig.add_trace(go.Bar(x=g["d"], y=g["volume"], name=t("chart_volume"), marker=dict(color=T.hacim_renkleri(g["close"].shift(1).fillna(g["close"]), g["close"])), opacity=0.75), row=2, col=1)    # onceki kapanisa gore artan mavi, azalan lacivert
    fig.update_xaxes(hoverformat=HOVER_TARIH.get(L, "%d.%m.%Y"))
    fig.update_layout(height=430 if hacim_var else 340, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, paper_bgcolor="#f0f4f8", plot_bgcolor="#ffffff",
                      hovermode="x unified")
    izler = yorum_cizimi(g, anahtar, iid)
    for iz in izler:
        fig.add_trace(go.Scatter(iz), row=1, col=1)
    if izler:                                                       # cizim etiketleri icin sagda bosluk
        d0, d1 = pd.Timestamp(g["d"].min()), pd.Timestamp(g["d"].max())
        fig.update_xaxes(range=[d0, d1 + (d1 - d0) * 0.14])
        k_ = pd.to_numeric(g["close"], errors="coerce")
        pay = (float(k_.max()) - float(k_.min())) * 0.2 or None
        if pay:                                                     # uzaktaki seviyeler fiyat cizgisini ezmesin (mum grafigiyle ayni sinir)
            fig.update_yaxes(range=[float(k_.min()) - pay, float(k_.max()) + pay], row=1, col=1)
        fig.update_layout(showlegend=True, legend=dict(orientation="h", yanchor="bottom", y=1.01))
    st.plotly_chart(fig, width="stretch", key="fig_" + anahtar)
    st.caption(t("ccy_price", c=para))
    yorum_blogu(g, ad, para, anahtar, iid)


def alt_tablo(df, anahtar, kaynak, sag=(), orta=()):
    """Ana Sayfa alt tablolari: kisa basliklar, hizali sutunlar, tek satir secimi (analiz icin; bkz. ana_tablo). `kaynak`: ayni sirada instrument_id, mnemonic, name iceren satirlar."""
    ayar = {}
    for k in sag:
        ayar[t(k)] = st.column_config.TextColumn(t(k), alignment="right")
    for k in orta:
        ayar[t(k)] = st.column_config.TextColumn(t(k), alignment="center")
    ana_tablo(tablo_goster(df), "alt_" + anahtar, list(zip(kaynak["instrument_id"], kaynak["mnemonic"], kaynak["name"])), column_config=ayar, height=35 * (len(df) + 1) + 3)


def _satir_sayisi(df):
    """DataFrame ya da Styler satir sayisi (tablo yuksekligini icerige gore kisaltmak icin)."""
    return len(getattr(df, "data", df))


def tablo_sec_ayarli(df_gosterim, anahtar, ayar, yukseklik=380, diger=None):
    """`diger`: ayni sayfadaki obur varlik tablosu; burada satir secilince oradaki isaret kalkar."""
    def degisti():
        if secili_satirlar(anahtar) and secili_satirlar(diger):
            secim_temizle(diger)
    olay = st.dataframe(df_gosterim, hide_index=True, width="stretch", height=min(yukseklik, 35 * (_satir_sayisi(df_gosterim) + 1) + 3), column_config=ayar, on_select=degisti if diger else "rerun",
                        selection_mode="single-row", key=tablo_anahtari(anahtar))
    satirlar = olay.selection.rows if olay and olay.selection else []
    return satirlar[0] if satirlar else None


def tablo_sec(df_gosterim, anahtar):
    olay = st.dataframe(df_gosterim, hide_index=True, width="stretch", height=min(380, 35 * (_satir_sayisi(df_gosterim) + 1) + 3), on_select="rerun",
                        selection_mode="single-row", key="tbl_" + anahtar)
    satirlar = olay.selection.rows if olay and olay.selection else []
    return satirlar[0] if satirlar else None


# ---------------------------------------------------------------- sayfalar
def canli_ekle(d, tur):
    """Tabloya anlik fiyat katmanini uygular (yalniz gosterim: fiyat, 1G, tarih; skor/sinyal gunluk kapanista kalir). tur: 'yahoo' (hisse/ETF/ETC/ETN), 'doviz', 'kripto'.
    Dondurur (df, ozet); ozet None ise anlik veri yok. Kaynak yanit vermezse tablo gunluk kapanisla gosterilir."""
    if d is None or d.empty:
        return d, None
    d = d.copy()
    try:
        if tur == "kripto":
            d["_k"] = d["isin"].map(BV.pazar_adi)
            with st.spinner(t("live_loading")):
                hr = DC.kripto_toplu()
            y, oz = DC.uygula(d, hr, "_k", eur="price_eur_yok")
            kaynak = t("live_src_bitvavo")
        elif tur == "doviz":
            d["_k"] = d["mnemonic"].map(DV.yahoo_sembol)
            ref = {s: 1.0 / v for s, v in zip(d["_k"], d["price_raw"]) if s and v and v > 0}
            with st.spinner(t("live_loading")):
                hr = DC.yahoo_toplu(list(d["_k"].dropna()), referans=ref)
            y, oz = DC.uygula(d, hr, "_k", ters=True, kontrol_para=False)
            kaynak = t("live_src_fx")
        else:
            sm = c_semboller(URL)
            d["_k"] = d["instrument_id"].map(lambda i: sm.get(int(i)))
            ref = {s: v for s, v in zip(d["_k"], d["price_raw"]) if s and v and v > 0}
            with st.spinner(t("live_loading")):
                hr = DC.yahoo_toplu(list(d["_k"].dropna()), referans=ref)
            y, oz = DC.uygula(d, hr, "_k", para_kolonu="price_currency" if "price_currency" in d.columns else "currency")
            kaynak = t("live_src_yahoo")
    except Exception:
        return d, None
    y = y.drop(columns=["_k"])
    if oz["n"] == 0:
        return d.drop(columns=["_k"], errors="ignore"), {"n": 0, "toplam": oz["toplam"], "metin": t("live_none")}
    oz["kaynak"] = kaynak
    oz["metin"] = t("live_note", kaynak=kaynak, n=n(oz["n"], 0), toplam=n(oz["toplam"], 0), saat=DC.saat_metni(oz["en_yeni"]))
    return y, oz


def canli_portfoy(var, idler):
    """Portfoydeki (idler) varliklar icin anlik fiyat katmani: hisse/ETF/ETC/ETN (Yahoo), kripto (Bitvavo), doviz (Yahoo); tur gruplari ayri uygulanir ve birlestirilir.
    `var` degerleme tablosunun (price_eur, fiyat_tarihi) kopyasini dondurur + ozet ({'n','toplam','en_yeni','metin'} ya da None). Anlik veri gelmeyen varlik gunluk kapanisla kalir."""
    v = var.copy()
    secili = v["instrument_id"].isin(idler)
    gruplar = (("yahoo", ["CS", "ETF", "ETC", "ETN"]), ("kripto", ["CRYPTO"]), ("doviz", ["FX"]))
    n_ok = toplam = 0
    en_yeni, kaynaklar = None, []
    for tur, turler in gruplar:
        m = secili & v["tur"].isin(turler)
        if not m.any():
            continue
        alt = v[m].copy()
        alt, oz = canli_ekle(alt, tur)
        if not oz or not oz.get("n"):
            toplam += int(m.sum()); continue
        if tur == "kripto":
            alt["price_eur"] = alt["price_raw"]                                                    # kripto EUR cinsi: canli_ekle yalniz price_raw'i gunceller
        v.loc[alt.index, "price_eur"] = alt["price_eur"]
        v.loc[alt.index, "price_date"] = alt["price_date"]
        v.loc[alt.index, "fiyat_tarihi"] = alt["price_date"]
        n_ok += oz["n"]; toplam += oz["toplam"]
        kaynaklar.append(oz["kaynak"])
        if oz["en_yeni"] and (en_yeni is None or oz["en_yeni"] > en_yeni):
            en_yeni = oz["en_yeni"]
    if not n_ok:
        return v, ({"n": 0, "toplam": toplam, "metin": t("live_none")} if toplam else None)
    return v, {"n": n_ok, "toplam": toplam, "en_yeni": en_yeni,
               "metin": t("live_note", kaynak=" / ".join(kaynaklar), n=n(n_ok, 0), toplam=n(toplam, 0), saat=DC.saat_metni(en_yeni))}


@st.fragment(run_every=10)
def _canli_otomatik():
    """Sayfayi kendiliginden yeniler (kullanicinin dugmeye basmasi gerekmez): fiyatlar arka planda hala yukleniyorsa 10 sn sonra (tablo dolar),
    aksi halde anlik fiyat onbellegi (DC.SURE) dolunca."""
    gecen = time.time() - st.session_state.get("_canli_t", time.time())
    if gecen >= DC.SURE or (gecen >= 10 and DC.bekleyen() > 0):
        st.rerun()


def canli_notu(oz, anahtar):
    """Anlik fiyat ozeti; sayfa kendiliginden guncellenir (dugme yok)."""
    st.session_state["_canli_t"] = time.time()
    if not oz:
        return
    st.caption(oz["metin"])
    _canli_otomatik()


def sayfa_home():
    st.title(t("home_title"))
    butce_blogu(*BUTCE)
    st.subheader(t("bud_overview"))
    o = c_ozet(URL)
    a = st.columns(6)
    for c, (k, key) in zip(a, [("toplam", "m_total"), ("hisse", "m_stocks"), ("etf", "m_etf"), ("etc", "m_etc"), ("etn", "m_etn"), ("kripto", "m_crypto")]):
        c.metric(t(key), n(o[k], 0))
    h0 = c_hisseler(URL)
    h0 = donuk_ayikla(h0)
    h, canli_oz = canli_ekle(h0, "yahoo") if not h0.empty else (h0, None)
    h = donuk_ayikla(h)                        # yukselen/dusen tablolari anlik fiyata gore; skorlar gunluk kapanista kalir
    b = st.columns(4)
    b[0].metric(t("m_priced"), n(len(h0), 0))
    b[1].metric(t("m_reliable"), n(int(h0["reliable"].sum()) if not h0.empty else 0, 0))
    b[2].metric(t("m_last_price"), dtm(o["son_fiyat"]))
    b[3].metric(t("m_last_fx"), dtm(o["son_kur"]))
    bugun = dt.datetime.now(ZoneInfo("Europe/Berlin")).date()
    if not XT.islem_gunu_mu(bugun):
        st.caption(t("xetra_closed", son=dtm(XT.onceki_islem_gunu(bugun)), sonra=dtm(XT.sonraki_islem_gunu(bugun))))
    if not h.empty:
        son = h["price_date"].max()
        gh = h[h["reliable"] & (h["price_date"] == son) & h["d1"].notna()]
        sol, sag = st.columns(2)
        for kol, baslik, anahtar, df in ((sol, "movers_up", "yuk", gh.nlargest(8, "d1")), (sag, "movers_down", "dus", gh.nsmallest(8, "d1"))):
            with kol:
                st.subheader(t(baslik))
                goster = pd.DataFrame({t("col_ticker"): df["mnemonic"], t("col_name"): df["name"], t("bud_col_price"): df["price_eur"].map(lambda v: n(v)),
                                       t("col_d1"): df["d1"].map(pc)})
                alt_tablo(goster, anahtar, df, sag=("bud_col_price", "col_d1"))
    canli_notu(canli_oz, "home")
    sk = skorla(h0) if not h0.empty else h0
    if not sk.empty and sk["skor"].notna().any():
        st.subheader(t("top_scores"))
        ts = sk[sk["reliable"] & sk["skor"].notna() & ~sk["bayat"].fillna(True).astype(bool)].nlargest(10, "skor")
        goster = pd.DataFrame({t("col_ticker"): ts["mnemonic"], t("col_name"): ts["name"], t("bud_col_opt"): ts["skor"].map(lambda v: n(v, 1)),
                               t("col_signal"): ts["sinyal"].map(sinyal_etiket), t("col_pe"): ts["pe"].map(lambda v: n(v, 1)),
                               t("col_pb"): ts["pb"].map(lambda v: n(v, 2)), t("col_m1"): ts["m1"].map(pc)})
        alt_tablo(goster, "skor", ts, sag=("bud_col_opt", "col_pe", "col_pb", "col_m1"), orta=("col_signal",))
    r0 = st.session_state.get("_ana_secim")      # dort tablodan en son secilen varlik (ana_tablo)
    if r0:
        st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)     # Almanya Piyasasi genel bakisi burada biter; secilen varligin analizi altindadir
        st.subheader(f"{t('bud_detail')}: {r0['mnemonic']}  -  {str(r0['name'])[:60]}")
        if DV.yahoo_sembolu_mu(r0["mnemonic"]):                 # doviz: kur 4 hane, mum Yahoo'dan (EURUSD=X), para birimi parite kodunun sonu
            skor_paneli(skorla(pd.DataFrame({"instrument_id": [int(r0["instrument_id"])]})).iloc[0], ondalik=4)
            mum_paneli(r0["instrument_id"], DV.para_kodu(r0["mnemonic"]), "alt", f"{r0['name']} ({r0['mnemonic']})", yahoo=DV.yahoo_sembol(r0["mnemonic"]), ters=True)
        else:
            skor_paneli(skorla(pd.DataFrame({"instrument_id": [int(r0["instrument_id"])]})).iloc[0])
            mum_paneli(r0["instrument_id"], "EUR", "alt", f"{r0['name']} ({r0['mnemonic']})")
    else:
        st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
        st.caption(t("bud_pick_hint"))
    st.caption(t("home_note"))


# ---------------------------------------------------------------- ortak tablo standardi (Doviz sayfasindaki duzen: Fiyat, 1G, 1A, 3A, RSI, Optima, Trend-Risk, Sinyal)
def tr_ekle(d, grup=None, uygun=None):
    """Sayfa icin Trend-Risk puani (0-100): yalniz sinyali AL olan (ve `uygun` verildiyse onu da saglayan) satirlar arasinda, `grup` sutununa gore grup basina siralanir.
    Satir indeksi benzersiz olmalidir. Puani olmayan satirlar NaN."""
    d = d.copy()
    d["tr_puan"] = float("nan")
    al = (d["sinyal"] == "AL")
    if uygun is not None:
        al = al & pd.Series(uygun, index=d.index).fillna(False).astype(bool)
    parcalar = [d.index] if grup is None else [g.index for _, g in d.groupby(grup)]
    for ix in parcalar:
        d.loc[ix, "tr_puan"] = O.trend_risk_puani(pd.to_numeric(d.loc[ix, "ret3m"], errors="coerce"), pd.to_numeric(d.loc[ix, "vol"], errors="coerce"), uygun=al.loc[ix])
    return yontem_uygula(d)


def yontem_haritasi():
    """Ana sayfada secili yontemin {instrument_id: deger} haritasi; Trend-Risk seciliyse ya da hesaplanamazsa bos (sayfa kendi Trend-Risk puanini kullanir)."""
    s = st.session_state.get("_strateji_sec") or O.VARSAYILAN_STRATEJI
    if s in ("trend_risk",) + O.SABIT:
        return {}
    b, r, m = st.session_state.get("_ana_ayar", (O.VARSAYILAN_BUTCE, "Orta", 5))
    try:
        return c_yontem_harita(URL, s, int(b), r, int(m), tuple(sorted(ETKI.items())), tuple(sorted(UYARI_ETKI)))
    except Exception:
        return {}


def yontem_uygula(d):
    """Trend-Risk, Dunya Endeksi ve Dengeli Sepet (sabit fonlar; varlik puani yok) disinda bir yontem secildiyse 'tr_puan' sutunu yontemin degerleriyle degistirilir (yoksa NaN)."""
    s = st.session_state.get("_strateji_sec") or O.VARSAYILAN_STRATEJI
    if s in ("trend_risk",) + O.SABIT or "instrument_id" not in d.columns:
        return d
    h = yontem_haritasi()
    d = d.copy()
    d["tr_puan"] = pd.to_numeric(d["instrument_id"].map(lambda i: h.get(int(i)) if pd.notna(i) else None), errors="coerce")
    return d


def tr_sirala(d, ek="name"):
    """Trend-Risk puanina gore azalan; puani olmayanlar sonda, kendi aralarinda `ek` sutununa gore (kararli)."""
    return d.assign(_sira=d["tr_puan"].fillna(-1.0)).sort_values(["_sira", ek], ascending=[False, True], kind="mergesort").drop(columns="_sira").reset_index(drop=True)


def ortak_sutunlar(d, fiyat):
    """Tum varlik sayfalarinin ortak orta bolumu (sirasi sabit): Fiyat €, 1G %, 1A %, 3A %, RSI, Optima, Trend-Risk, Sinyal.
    Sutunlar SAYISALDIR (baslika tiklayinca dogru siralanir); gosterim bicimi `ortak_bicim` ile Styler'a verilir."""
    sayi = lambda k: pd.to_numeric(d[k], errors="coerce")
    sec = st.session_state.get("_strateji_sec") or O.VARSAYILAN_STRATEJI
    if sec not in ("trend_risk",) + O.SABIT:
        b, _r, m = st.session_state.get("_ana_ayar", (O.VARSAYILAN_BUTCE, "Orta", 5))
        st.caption(t("ynote_agirlik" if sec in O.KLASIK else "ynote_skor", kol=t("bud_col_trs"), yontem=t("strat_" + sec), butce=n(b, 0), n=m))
    return {t("col_rate"): sayi(fiyat), t("col_d1"): sayi("d1"), t("bud_col_r1"): sayi("ret1m"), t("bud_col_r3"): sayi("ret3m"), "RSI": sayi("rsi"),
            t("bud_col_opt"): sayi("skor"), t("bud_col_trs"): sayi("tr_puan"), t("col_signal"): d["sinyal"].map(sinyal_etiket)}


def ortak_bicim(fiyat_bicim, **ek):
    """`ortak_sutunlar` icin gosterim bicimleri (sutun adi -> fonksiyon); `ek`: {i18n anahtari: fonksiyon} sayfaya ozgu sayisal sutunlar."""
    b = {t("col_rate"): fiyat_bicim, t("col_d1"): pc, t("bud_col_r1"): pc, t("bud_col_r3"): pc, "RSI": lambda v: n(v, 1),
         t("bud_col_opt"): lambda v: n(v, 1), t("bud_col_trs"): lambda v: n(v, 1)}
    b.update({t(k): f for k, f in ek.items()})
    return b


def ortak_ayar(**genislik):
    """Sinyal sutunu ortada; `genislik`: {i18n anahtari: "small"|"medium"|"large"} ek sutun genislikleri (yatay kaydirma olmasin)."""
    a = {t(k): st.column_config.Column(t(k), width=w) for k, w in genislik.items()}
    a[t("col_signal")] = st.column_config.TextColumn(t("col_signal"), alignment="center", width="small")
    return a


def sayfa_stocks():
    st.title(t("stocks_title"))
    h = skorla(c_hisseler(URL))
    if h.empty:
        st.warning(t("no_data")); return
    h = h.reset_index(drop=True)
    h = tr_ekle(h, uygun=h["reliable"])                                                          # puan havuzu: tum guvenilir hisseler (filtrelerden bagimsiz)
    h, canli_oz = canli_ekle(h, "yahoo")
    h = donuk_ayikla(h)
    ara = st.text_input(t("search"))
    sir_secenek = {"tr_puan": t("bud_col_trs"), "skor": t("col_score"), "mcap_eur": t("col_mcap"), "pe": t("col_pe"), "pb": t("col_pb"), "d1": t("col_d1"), "ret1m": t("col_m1"), "ret3m": t("bud_col_r3"), "y1": t("col_y1"), "name": t("col_name")}
    with st.expander(t("filters")):                                                               # tum suzgecler tek, kapanabilir kutuda
        f2, f3 = st.columns(2)
        sadece = f2.checkbox(t("only_reliable"), value=True)
        min_mc = f3.number_input(t("min_mcap"), min_value=0, value=0, step=100)
        g1, g2 = st.columns(2)
        pe_a = g1.slider(t("pe_range"), 0.0, 200.0, (0.0, 200.0), format="%.0f")
        pb_a = g2.slider(t("pb_range"), 0.0, 100.0, (0.0, 100.0), format="%.0f")
        s1, s2 = st.columns(2)
        with s1:
            sig_sec = st.pills(t("filter_signal"), SINYALLER, selection_mode="multi", format_func=lambda k: t("sig_" + k), key="hisse_sinyal") or []
        min_skor = s2.slider(t("min_score"), 0, 100, 0)
        g3, g4 = st.columns([3, 1])
        sir = g3.selectbox(t("sort_by"), list(sir_secenek), format_func=lambda k: sir_secenek[k])
        azalan = g4.checkbox(t("descending"), value=True)
    d = h.copy()
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    gizli = 0
    if sadece:                                                                                    # adiyla aranan hisse sessizce kaybolmaz: guvenilir eslesme yoksa gizlenecek olanlar notla gosterilir
        if ara and len(d) and not d["reliable"].any():
            gizli = len(d)
        else:
            d = d[d["reliable"]]
    if min_mc: d = d[d["mcap_eur"].fillna(0) >= min_mc * 1e6]
    if pe_a != (0.0, 200.0): d = d[d["pe"].between(*pe_a)]
    if pb_a != (0.0, 100.0): d = d[d["pb"].between(*pb_a)]
    if sig_sec: d = d[d["sinyal"].isin(sig_sec)]
    if min_skor: d = d[d["skor"].fillna(-1) >= min_skor]
    d = d.sort_values(sir, ascending=not azalan, na_position="last", kind="stable").reset_index(drop=True)
    st.caption(t("rows_shown", n=n(len(d), 0), total=n(len(h), 0)) + "  |  " + t("pick_hint"))
    if gizli and len(d):
        st.caption(t("search_unreliable"))
    canli_notu(canli_oz, "hisse")
    o = ortak_sutunlar(d, "price_eur")                                                            # sira: Fiyat, 1G, 1A, 3A, 1Y, F/K, PD/DD, RSI, Optima, Trend-Risk, Sinyal
    ilk = [t("col_rate"), t("col_d1"), t("bud_col_r1"), t("bud_col_r3")]
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], **{k: o[k] for k in ilk},
                           t("col_y1"): pd.to_numeric(d["y1"], errors="coerce"), t("col_pe"): pd.to_numeric(d["pe"], errors="coerce"), t("col_pb"): pd.to_numeric(d["pb"], errors="coerce"),
                           **{k: v for k, v in o.items() if k not in ilk}})
    bicim = ortak_bicim(lambda v: n(v), col_pe=lambda v: n(v, 1), col_pb=lambda v: n(v, 2), col_y1=pc)
    sec = tablo_sec_ayarli(tablo_goster(goster, bicim), "stocks", ortak_ayar())
    if sec is None:
        return
    r = d.iloc[sec]
    st.subheader(f"{t('detail')}: {r['name']}")
    st.caption(f"{r['isin']}  |  {r['mnemonic']}  |  {t('col_date')}: {dtm(r['price_date'])}  |  {t('col_quality')}: {kalite_metni(r)}")
    m = st.columns(4)
    m[0].metric(t("col_price"), n(r["price_eur"]))
    m[1].metric(t("col_mcap"), n(r["mcap_eur"] / 1e6 if pd.notna(r["mcap_eur"]) else None, 0))
    m[2].metric(t("col_pe"), n(r["pe"], 1))
    m[3].metric(t("col_pb"), n(r["pb"], 2))
    skor_paneli(r)
    mum_paneli(r["instrument_id"], r["price_currency"], "stocks", f"{r['name']} ({r['mnemonic']})")
    st.subheader(t("fund_title"))
    if pd.isna(r["ni_asof"]) and pd.isna(r["eq_asof"]):
        st.info(t("fund_none"))
    else:
        k = st.columns(3)
        k[0].metric(t("fund_ni"), n(r["ni_eur"] / 1e6 if pd.notna(r["ni_eur"]) else None, 0), help=f"{t('fund_asof', d=dtm(r['ni_asof']))}; {t('fund_src', s=r['ni_src'])}")
        k[1].metric(t("fund_eq"), n(r["eq_eur"] / 1e6 if pd.notna(r["eq_eur"]) else None, 0), help=f"{t('fund_asof', d=dtm(r['eq_asof']))}; {t('fund_src', s=r['eq_src'])}")
        k[2].metric(t("fund_shares"), n(r["shares"] / 1e6 if pd.notna(r["shares"]) else None, 1), help=f"{t('fund_asof', d=dtm(r['sh_asof']))}; {t('fund_src', s=r['sh_src'])}")
        st.caption(t("fund_unit"))
        th = c_temel(URL, int(r["instrument_id"]))
        if not th.empty:
            st.markdown(f"**{t('fund_hist_title')}** - {t('fund_hist_note')}")
            gc = st.columns(2)
            for kol, kalem, baslik in ((gc[0], "ni", "fund_ni"), (gc[1], "eq", "fund_eq")):
                s = th[th["kalem"] == kalem]
                with kol:
                    if s.empty:
                        continue
                    fig = go.Figure()
                    for kaynak, renk in (("Yahoo", T.RENK_HACIM), ("EDGAR", T.RENK_CIZGI)):
                        z = s[s["kaynak"] == kaynak]
                        if z.empty: continue
                        if kaynak == "Yahoo":
                            fig.add_trace(go.Bar(x=z["as_of"], y=z["value"] / 1e6, name="Yahoo (A)", marker_color=renk))
                        else:
                            fig.add_trace(go.Scatter(x=z["as_of"], y=z["value"] / 1e6, mode="lines+markers", name="EDGAR", line=dict(color=renk)))
                    para = ", ".join(sorted(s["para"].dropna().unique()))
                    fig.update_layout(title=f"{t(baslik)} ({para}, mn)", height=300, margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="#f0f4f8", plot_bgcolor="#ffffff", legend=dict(orientation="h"))
                    st.plotly_chart(fig, width="stretch", key=f"th_{kalem}")
            ed = th[th["kaynak"] == "EDGAR"]
            if not ed.empty:
                with st.expander(t("fund_hist_title")):
                    tab = ed.sort_values("as_of", ascending=False)
                    st.dataframe(pd.DataFrame({"": tab["kalem"].map({"ni": t("fund_ni"), "eq": t("fund_eq")}), t("col_period_end"): tab["as_of"].map(dtm),
                                               t("col_published"): tab["yayim"].map(dtm), t("col_value"): (tab["value"] / 1e6).map(lambda v: n(v, 1))}),
                                 hide_index=True, width="stretch")
    dv = c_temettu(URL, int(r["instrument_id"]))
    if not dv.empty:
        st.subheader(t("div_title"))
        st.dataframe(pd.DataFrame({t("col_date"): dv["d"].map(dtm), t("col_kind"): dv["kind"].map({"dividend": t("kind_dividend"), "split": t("kind_split")}),
                                   t("col_amount"): dv.apply(lambda x: n(x["amount"], 2) if x["kind"] == "dividend" else f"{n(x['numerator'], 0)}:{n(x['denominator'], 0)}", axis=1)}),
                     hide_index=True, width="stretch")


def sayfa_funds():
    st.title(t("funds_title"))
    f = skorla(c_fonlar(URL))
    if f.empty:
        st.warning(t("no_data")); return
    f = tr_ekle(f.reset_index(drop=True), grup="tur")                                            # puan havuzu: ayni turdeki (ETF/ETC/ETN) AL adaylari
    f, canli_oz = canli_ekle(f, "yahoo")
    ara = st.text_input(t("search"), key="fon_ara")
    with st.expander(t("filters")):
        turler = st.pills(t("funds_type"), list(V.FON_TURLERI), selection_mode="multi", format_func=lambda k: t("m_" + k.lower()), key="fon_tur") or list(V.FON_TURLERI)      # hicbiri secili degilse hepsi
    d = f[f["tur"].isin(turler)]
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    d = tr_sirala(d)
    st.caption(t("funds_note") + "  |  " + t("rows_shown", n=n(len(d), 0), total=n(len(f), 0)))
    canli_notu(canli_oz, "fon")
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], t("col_type"): d["tur"].map(lambda k: t("m_" + k.lower())),
                           **ortak_sutunlar(d, "price_eur")})
    sec = tablo_sec_ayarli(tablo_goster(goster, ortak_bicim(lambda v: n(v))), "funds", ortak_ayar())
    if not (d["sinyal"] == "AL").any():
        st.caption(t("no_al_note"))
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']}")
        st.caption(f"{t('col_isin')}: {r['isin']}")
        if pd.isna(r["price_date"]):
            st.info(t("no_data"))
        else:
            skor_paneli(r)
            mum_paneli(r["instrument_id"], r["currency"], "funds", f"{r['name']} ({r['mnemonic']})")


def fiyat_metni(v):
    """Kucuk fiyatli (kripto) varliklarda anlamli basamak: 1'den kucukse 4, 0,01'den kucukse 6 ondalik."""
    if v is None or pd.isna(v):
        return ""
    return n(v, 6 if abs(v) < 0.01 else (4 if abs(v) < 1 else 2))


def sayfa_metals():
    st.title(t("metals_title"))
    f = c_fonlar(URL)
    f = f[f["tur"] == "ETC"].copy()
    f["maden"] = f["name"].map(K.maden_turu)
    f = f[f["maden"].notna() & ~f["name"].map(K.kaldiracli_mi)]
    f = skorla(f)
    if f.empty:
        st.warning(t("no_data")); return
    f = tr_ekle(f.reset_index(drop=True))
    f, canli_oz = canli_ekle(f, "yahoo")
    ara = st.text_input(t("search"), key="maden_ara")
    mevcut = [m for m in ("gold", "silver", "platinum", "palladium", "basket") if m in set(f["maden"])]
    with st.expander(t("filters")):
        secili = st.pills(t("metal_filter"), mevcut, selection_mode="multi", format_func=lambda m: t("metal_" + m), key="maden_tur") or mevcut        # hicbiri secili degilse hepsi
    d = f[f["maden"].isin(secili)]
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    d = tr_sirala(d)
    st.caption(t("metals_note") + "  |  " + t("metals_count", n=n(len(d), 0)))
    canli_notu(canli_oz, "maden")
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], t("col_metal"): d["maden"].map(lambda m: t("metal_" + m)),
                           **ortak_sutunlar(d, "price_eur")})
    sec = tablo_sec_ayarli(tablo_goster(goster, ortak_bicim(lambda v: n(v))), "metals", ortak_ayar())
    if not (d["sinyal"] == "AL").any():
        st.caption(t("no_al_note"))
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']}")
        if pd.isna(r["price_date"]):
            st.info(t("no_data"))
        else:
            skor_paneli(r)
            mum_paneli(r["instrument_id"], r["currency"], "metals", f"{r['name']} ({r['mnemonic']})")
    else:
        st.caption(t("bud_pick_hint"))


def sayfa_crypto():
    st.title(t("crypto_title"))
    f = c_kripto(URL)
    if f.empty:
        st.warning(t("no_data")); return
    f = tr_ekle(skorla(f).reset_index(drop=True))
    f, canli_oz = canli_ekle(f, "kripto")
    ara = st.text_input(t("search"), key="kripto_ara")
    d = f
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False)]
    d = tr_sirala(d)
    st.caption(t("crypto_note") + "  |  " + t("crypto_count", n=n(len(d), 0), total=n(len(f), 0)))
    canli_notu(canli_oz, "kripto")
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], **ortak_sutunlar(d, "price_raw")})
    sec = tablo_sec_ayarli(tablo_goster(goster, ortak_bicim(fiyat_metni)), "crypto", ortak_ayar())
    if not (d["sinyal"] == "AL").any():
        st.caption(t("no_al_note"))
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']} ({r['mnemonic']})")
        if pd.isna(r["price_date"]):
            st.info(t("no_data"))
        else:
            skor_paneli(r)
            mum_paneli(r["instrument_id"], "EUR", "crypto", f"{r['name']} ({r['mnemonic']})")
    else:
        st.caption(t("bud_pick_hint"))


def tr_haritasi():
    """{instrument_id: Trend-Risk puani}: Hisseler ve ETF/ETC/ETN sayfalariyla AYNI havuzdan (ayni sayilar); Temettu sayfasi icin."""
    harita = {}
    h = skorla(c_hisseler(URL))
    if not h.empty:
        h = tr_ekle(h.reset_index(drop=True), uygun=h.reset_index(drop=True)["reliable"])
        harita.update({int(i): v for i, v in zip(h["instrument_id"], h["tr_puan"]) if v == v})
    f = skorla(c_fonlar(URL))
    if not f.empty:
        f = tr_ekle(f.reset_index(drop=True), grup="tur")
        harita.update({int(i): v for i, v in zip(f["instrument_id"], f["tr_puan"]) if v == v})
    return harita


def sayfa_dividends():
    st.title(t("divp_title"))
    f = c_temettu_liste(URL)
    if f.empty:
        st.warning(t("divp_none")); return
    f = skorla(f)
    f, canli_oz = canli_ekle(f, "yahoo")                                                          # fiyat anlik; verim anlik fiyata gore hesaplanir
    f["verim"] = f["ttm"] / f["price_raw"] * 100
    tk = c_takvim(URL)
    f = f.merge(tk[["instrument_id", "ex_date", "pay_date"]], on="instrument_id", how="left")      # gelecek hak edis gunu (yoksa bos)
    f["ex_date"] = pd.to_datetime(f["ex_date"])
    f.loc[f["ex_date"] <= pd.to_datetime(f["son_d"]), "ex_date"] = pd.NaT                            # zaten gerceklesmis (gecmise yazilmis) hak edis gunu 'gelecek' sayilmaz
    f["tr_puan"] = f["instrument_id"].map(tr_haritasi())
    c1, c2 = st.columns([4, 2], vertical_alignment="bottom")
    ara = c1.text_input(t("search"), key="tem_ara")
    yakin = c2.checkbox(t("divp_only_next"), key="tem_yakin")
    d = f
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    if yakin:
        d = d[d["ex_date"].notna()]
    d = d.assign(_o=d["ex_date"].isna()).sort_values(["_o", "ex_date", "verim", "name"], ascending=[True, False, False, True]).reset_index(drop=True)    # gelecek hak edis gunu olanlar once, en uzak tarihten en yakina; sonra verim
    bugun = pd.Timestamp(dt.date.today())
    m = st.columns(3)
    m[0].metric(t("divp_m_listed"), n(len(d), 0))
    m[1].metric(t("divp_m_median"), (n(d["verim"].median(), 2) + " %") if len(d) else "-")
    m[2].metric(t("divp_m_soon"), n(int(((d["ex_date"] >= bugun) & (d["ex_date"] <= bugun + pd.Timedelta(days=30))).sum()), 0))
    st.info(t("divp_hint"), icon=":material/info:")
    st.caption(t("divp_note"))
    if tk.empty:
        st.caption(t("divp_no_next"))
    canli_notu(canli_oz, "temettu")
    kur = pd.to_numeric(d["kur"], errors="coerce")
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], t("col_rate"): d["price_raw"] * kur, t("divp_col_yield"): d["verim"],
                           t("divp_col_ttm"): d["ttm"] * kur, t("divp_col_npay"): d["n_pay"], t("divp_col_last"): pd.to_datetime(d["son_d"]), t("divp_col_last_amt"): d["son_tutar"] * kur,
                           t("divp_col_next"): d["ex_date"],
                           t("bud_col_opt"): pd.to_numeric(d["skor"], errors="coerce"), t("bud_col_trs"): pd.to_numeric(d["tr_puan"], errors="coerce"),
                           t("col_signal"): d["sinyal"].map(sinyal_etiket)})
    bicim = {t("bud_col_trs"): lambda v: n(v, 1), t("col_rate"): fiyat_metni, t("divp_col_ttm"): fiyat_metni, t("divp_col_yield"): lambda v: n(v, 2), t("divp_col_npay"): lambda v: n(v, 0),
             t("divp_col_last"): dtm, t("divp_col_next"): dtm, t("divp_col_last_amt"): fiyat_metni, t("bud_col_opt"): lambda v: n(v, 1)}
    yardim = {"divp_col_ttm": "divp_h_ttm", "divp_col_yield": "divp_h_yield", "divp_col_npay": "divp_h_npay", "divp_col_last": "divp_h_last", "divp_col_last_amt": "divp_h_last_amt",
              "divp_col_next": "divp_h_next", "bud_col_opt": "divp_h_opt", "bud_col_trs": "divp_h_trs"}
    gen = {"col_ticker": 65, "col_rate": 75, "divp_col_yield": 70, "divp_col_ttm": 80, "divp_col_npay": 65, "divp_col_last_amt": 125, "bud_col_opt": 75, "bud_col_trs": 90}
    ayar = {t(k): st.column_config.Column(t(k), width=g, help=t(yardim[k]) if k in yardim else None) for k, g in gen.items()}
    for k, g in (("divp_col_last", 105), ("divp_col_next", 110)):
        ayar[t(k)] = st.column_config.Column(t(k), width=g, help=t(yardim[k]))
    ayar[t("col_name")] = st.column_config.Column(t("col_name"), width=170)
    ayar[t("col_signal")] = st.column_config.TextColumn(t("col_signal"), alignment="center", width=65, help=t("divp_h_sig"))

    def _yakin_stil(v):                                                                            # 14 gun icindeki hak edis gunu turuncu (Turkiye uygulamasi gibi)
        return "color:#d97706;font-weight:700" if pd.notna(v) and bugun <= v <= bugun + pd.Timedelta(days=14) else ""
    sec = tablo_sec_ayarli(tablo_goster(goster, bicim).map(_yakin_stil, subset=[t("divp_col_next")]), "dividends", ayar)
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']} ({r['mnemonic']})")
        skor_paneli(r)
        dv = c_temettu(URL, int(r["instrument_id"]))
        dv = dv[dv["kind"] == "dividend"]
        if not dv.empty:
            st.subheader(t("div_title"))
            st.dataframe(pd.DataFrame({t("col_date"): dv["d"].map(dtm), t("col_amount"): dv["amount"].map(fiyat_metni)}), hide_index=True, width="stretch", height=min(300, 35 * (len(dv) + 1) + 3))
        mum_paneli(r["instrument_id"], r["currency"], "dividends", f"{r['name']} ({r['mnemonic']})")
    else:
        st.caption(t("bud_pick_hint"))


_IPO_CSS = """
<style>
.ipo-wrap { width:100%; max-height:640px; overflow-y:auto; overflow-x:hidden; border:1px solid #e3e7ec; border-radius:6px; }
table.ipo-tablo { width:100%; border-collapse:collapse; table-layout:fixed; font-size:13.5px; }
table.ipo-tablo td.ipo-th { position:sticky; top:0; z-index:1; background-color:#0d2b4e !important; color:#ffffff !important; text-align:center !important; padding:8px 4px; font-weight:600; font-size:12.5px; line-height:1.3; white-space:normal !important; border:0 !important; }
table.ipo-tablo td { padding:7px 6px; border:0 !important; border-bottom:1px solid #e3e7ec !important; color:#1a1a1a; line-height:1.35; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
table.ipo-tablo tr:nth-child(even) td { background:#f7f9fb; }
/* Telefon/dar ekran: sutunlar fiziksel olarak sigmaz; yalniz burada yatay kaydirma acilir (masaustunde yok). */
@media (max-width: 820px) {
    .ipo-wrap { overflow-x:auto; }
    table.ipo-tablo { min-width:760px; font-size:12px; }
    table.ipo-tablo td.ipo-th { font-size:11px; padding:6px 3px; }
    table.ipo-tablo td { padding:5px 4px; }
}
</style>"""
# (alan, baslik anahtari, genislik %, hizalama, tur, ipucu anahtari)
_IPO_SUTUNLAR = [
    ("mnemonic", "col_ticker", 7, "left", "kod", None), ("first_day", "ipo_col_day", 9, "left", "tarih", None), ("tur", "ipo_col_type", 8, "left", "tur", "ipo_h_type"),
    ("sub_price", "ipo_col_offer", 8, "right", "arz", "ipo_h_offer"), ("graham", "ipo_col_graham", 9, "right", "fiyat", "ipo_h_graham"),
    ("carpan", "ipo_col_mult", 8, "right", "fiyat", "ipo_h_mult"), ("first_price", "ipo_col_first", 7, "right", "fiyat", "ipo_h_first"),
    ("price_eur", "col_rate", 7, "right", "fiyat", "ipo_h_rate"), ("vs_first", "ipo_col_vs_first", 7, "right", "yuzde", "ipo_h_vs_first"),
    ("vs_offer", "ipo_col_vs_offer", 7, "right", "yuzde", "ipo_h_vs_offer"), ("rsi", "RSI", 5, "right", "num1", None), ("ret1m", "bud_col_r1", 6, "right", "yuzde", None),
    ("skor", "bud_col_opt", 6, "right", "num1", "divp_h_opt"), ("sinyal", "col_signal", 6, "center", "sinyal", "divp_h_sig"),
]


def _iki_satir(metin):
    """Basligi dengeli iki satira boler (en yakin bosluktan); tek kelimeyse bolmez."""
    kel = metin.replace(" €", "\u00a0€").replace(" %", "\u00a0%").split(" ")                # birim isareti kendi kelimesiyle kalsin (ayri satira dusmesin)
    if len(kel) < 2:
        return metin
    toplam, birikim, kes = len(metin), 0, 1
    for i, k in enumerate(kel[:-1]):
        birikim += len(k) + (1 if i else 0)
        if birikim >= toplam / 2 - 1:
            kes = i + 1
            break
    return " ".join(kel[:kes]) + "<br>" + " ".join(kel[kes:])


def _ipo_tablo_html(d):
    """Halka Arz tablosu -> HTML (Turkiye uygulamasindaki XHARZ tablosu gibi: iki satirli basliklar, sirket adi sutunu yok - adi hisse kodunun ustune
    gelince gorunur -, sabit yuzde genislikler, masaustunde yatay kaydirma yok)."""
    import html as _h

    def bos(v):
        return v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT or str(v) == ""
    thead = "".join(f'<td class="ipo-th" style="width:{w}%;background-color:#0d2b4e;color:#ffffff;border:0;text-align:center;white-space:normal;font-weight:600;" title="{_h.escape(t(ip) if ip else "")}">{_iki_satir(t(bk) if bk not in ("RSI",) else bk)}</td>' for _a, bk, w, _h2, _tu, ip in _IPO_SUTUNLAR)
    satirlar = []
    for _, r in d.iterrows():
        hucre = []
        for alan, _bk, _w, hiza, tur, _ip in _IPO_SUTUNLAR:
            v = r.get(alan)
            stil, ipucu = "", ""
            if tur == "kod":
                ic = f'<span title="{_h.escape(str(r["company"]))}"><b>{_h.escape(str(v or ""))}</b></span>'
            elif tur == "tarih":
                ic = "" if bos(v) else _h.escape(dtm(v))
            elif tur == "tur":
                ic = "" if bos(v) else _h.escape(t("ipo_t_" + v))
            elif tur in ("fiyat", "arz"):
                ic = "" if bos(v) else fiyat_metni(float(v))
                if tur == "arz":
                    konum = arz_konumu(v, r.get("graham"), r.get("carpan"))
                    if konum:
                        stil = f"background-color:{ARZ_RENKLER[konum]};font-weight:700;"
                        g_, c_ = r.get("graham"), r.get("carpan")
                        ipucu = t("ipo_arz_tip", g=t("ipo_none_word") if bos(g_) else n(float(g_), 2) + " €", c=t("ipo_none_word") if bos(c_) else n(float(c_), 2) + " €",
                                  pos=t({"alt": "ipo_pos_lo", "icinde": "ipo_pos_mid", "ust": "ipo_pos_hi"}[konum]))
            elif tur == "num1":
                ic = "" if bos(v) else n(float(v), 1)
            elif tur == "yuzde":
                ic = "" if bos(v) else ("+" if float(v) > 0 else "") + n(float(v), 1)
                if not bos(v):
                    stil = "color:#0b6b2e;" if float(v) > 0 else ("color:#b71c1c;" if float(v) < 0 else "")
            elif tur == "sinyal":
                ic = "" if bos(v) or not isinstance(v, str) else _h.escape(sinyal_etiket(v))
                if ic:
                    stil = f"color:{SINYAL_RENK.get(v, '#444')};font-weight:700;"
            else:
                ic = f'<a href="{_h.escape(str(v))}" target="_blank" rel="noopener">{_h.escape(t("ipo_d_link_kisa"))}</a>' if isinstance(v, str) and v.startswith("http") else ""
            tt = f' title="{_h.escape(ipucu)}"' if ipucu else ""
            hucre.append(f'<td{tt} style="text-align:{hiza};border:0;border-bottom:1px solid #e3e7ec;{stil}">{ic}</td>')
        satirlar.append("<tr>" + "".join(hucre) + "</tr>")
    return _IPO_CSS + '<div class="ipo-wrap"><table class="ipo-tablo"><thead><tr>' + thead + "</tr></thead><tbody>" + "".join(satirlar) + "</tbody></table></div>"


ARZ_RENKLER = {"alt": "#e6f4ea", "icinde": "#fff8e1", "ust": "#fdeaea"}


def arz_konumu(arz, graham, carpan):
    """Arz fiyatinin Graham / Carpan degerlerine gore konumu (Turkiye uygulamasindaki kuralin aynisi): 'alt' (ikisinden de dusuk), 'icinde' (ikisinin arasinda,
    esitlik dahil), 'ust' (ikisinden de yuksek) ya da None (arz fiyati yok ya da iki degerden hicbiri yok). Yalniz BIR deger varsa alt = ust = o deger."""
    def gecerli(v):
        try:
            return v is not None and not pd.isna(v)
        except Exception:
            return False
    degerler = [float(v) for v in (graham, carpan) if gecerli(v)]
    if not degerler or not gecerli(arz):
        return None
    alt, ust, arz = min(degerler), max(degerler), float(arz)
    return "alt" if arz < alt else ("ust" if arz > ust else "icinde")


def _ipo_kutu_html():
    """Tablonun altindaki 'Nasil okunur' kutusu (Turkiye uygulamasindaki Halka Arz kutusunun ayni gorunumu): renk anlami, iki degerin hesabi, kaynak, uyari."""
    import html as _h
    e = lambda k: _h.escape(t(k))
    chip = lambda anahtar, etiket: (f'<span style="display:inline-block;background:{ARZ_RENKLER[anahtar]};border:1px solid #9aa5b1;border-radius:4px;padding:1px 10px;'
                                    f'font-weight:700;color:#1a1a1a;">{_h.escape(t(etiket))}</span>')
    ornek = {"tr": ("Örnek: Graham Değeri 20 €, Çarpan Bazlı Değer 30 € olsun. Arz Fiyatı 15 € ise", "20 ile 30 arasında 25 € ise", "35 € ise"),
             "de": ("Beispiel: Graham-Wert 20 €, Multiplikator-Wert 30 €. Bei einem Emissionspreis von 15 € erscheint", "bei 25 € (zwischen 20 und 30)", "bei 35 €"),
             "en": ("Example: Graham Value 20 €, Multiple-Based Value 30 €. An issue price of 15 € shows as", "25 € (between 20 and 30) shows as", "35 € shows as")}[L]
    box = ('<div style="border:2px solid #0d2b4e;border-left:10px solid #0d2b4e;background:#f1f6fb;border-radius:8px;padding:14px 18px;margin:12px 0 8px 0;color:#1a1a1a;'
           'font-size:15px;line-height:1.55;">'
           f'<div style="font-weight:800;font-size:17px;color:#0d2b4e;margin-bottom:6px;">{e("ipo_box_title")}</div>'
           f'<div style="margin-bottom:8px;">{e("ipo_note")}</div>'
           f'<div style="margin-bottom:8px;">{e("ipo_box_cols")}</div>'
           f'<div style="margin-bottom:8px;">{e("ipo_box_intro")}</div>'
           '<ul style="margin:0 0 8px 20px;padding:0;">'
           f'<li>{chip("alt", "ipo_chip_lo")}{e("ipo_box_lo")}</li>'
           f'<li style="margin-top:4px;">{chip("icinde", "ipo_chip_mid")}{e("ipo_box_mid")}</li>'
           f'<li style="margin-top:4px;">{chip("ust", "ipo_chip_hi")}{e("ipo_box_hi")}</li>'
           f'<li style="margin-top:4px;">{e("ipo_box_none")}</li></ul>'
           '<div style="background:#ffffff;border:1px solid #c9d3de;border-radius:6px;padding:8px 12px;margin:0 0 8px 0;">'
           f'{_h.escape(ornek[0])} {chip("alt", "ipo_chip_lo")}, {_h.escape(ornek[1])} {chip("icinde", "ipo_chip_mid")}, {_h.escape(ornek[2])} {chip("ust", "ipo_chip_hi")}.</div>'
           f'<div style="font-weight:700;margin-top:6px;">{e("ipo_box_how")}</div>'
           f'<ul style="margin:2px 0 8px 20px;padding:0;"><li>{e("ipo_box_g")}</li><li style="margin-top:4px;">{e("ipo_box_m")}</li></ul>'
           f'<div style="margin-bottom:8px;">{e("ipo_box_src")}</div>'
           f'<div style="background:#fff3cd;border:1px solid #e0b84a;border-radius:6px;padding:8px 12px;margin:8px 0;">{e("ipo_box_warn")}</div>'
           f'<div style="background:#ffffff;border:1px solid #c9d3de;border-radius:6px;padding:8px 12px;">{e("ipo_no_upcoming")}</div></div>')
    return box


def sayfa_news():
    import html as _h
    st.title(t("news_title"))
    st.caption(t("news_note"))
    secenek = {24: t("news_h24"), 48: t("news_h48"), 168: t("news_h168")}
    saat = st.radio(t("news_hours"), list(secenek), index=1, format_func=lambda k: secenek[k], horizontal=True, key="news_saat")
    if KULLANICI:
        TS.liste_goster(URL, KULLANICI["id"], L, OLAYLAR, KALIPLAR, c_olay.clear)
        UY.liste_goster(URL, KULLANICI["id"], L, UYARI["uyarilar"], c_uyari.clear)
    d, kaynak = c_haber(URL, saat)
    if d.empty:
        c_haber.clear()
        d, kaynak = V.haber_akisi(URL, saat)
    if d.empty:
        st.info(t("news_none")); return
    d = d.copy()
    d["published"] = pd.to_datetime(d["published"], utc=True)
    simdi = pd.Timestamp.now(tz="UTC")
    kaynaklar = sorted(d["source"].unique())
    c1, c2 = st.columns([2, 1])
    ara = c2.text_input(t("news_search"), key="news_ara")
    secili = c1.multiselect(t("news_src_filter"), kaynaklar, default=[], placeholder=t("news_all_src"), key="news_kaynak")
    x = d[d["source"].isin(secili or kaynaklar)]
    if ara:
        a = ara.strip().lower()
        x = x[x["title"].str.lower().str.contains(a, regex=False) | x["title_" + L].fillna("").str.lower().str.contains(a, regex=False)]
    def _once(ts):
        dk = max(int((simdi - ts).total_seconds() // 60), 0)
        return t("news_ago_min", n=dk) if dk < 60 else t("news_ago_h", n=dk // 60) if dk < 1440 else t("news_ago_d", n=dk // 1440)
    m1, m2, m3 = st.columns(3)
    m1.metric(t("news_m_items"), n(len(x), 0))
    if not kaynak.empty:
        sinir = simdi - pd.Timedelta(minutes=45)
        calisan = kaynak[pd.to_datetime(kaynak["last_ok"], utc=True) >= sinir]
        m2.metric(t("news_m_sources"), f"{len(calisan)} / {len(kaynak)}")
    if not x.empty:
        m3.metric(t("news_m_latest"), _once(x["published"].max()))
    if x.empty:
        st.info(t("news_none")); return
    goster = st.session_state.get("news_n", 60)
    st.caption(t("news_shown", n=min(goster, len(x)), total=len(x)))
    if len(d) >= V.HABER_LIMIT:
        st.caption(t("news_limit", n=V.HABER_LIMIT))
    yerel = {"tr": "Europe/Istanbul", "de": "Europe/Berlin", "en": "Europe/London"}[L]
    parcalar = []
    for _, r in x.head(goster).iterrows():
        b, o, cev = V.haber_goster(r, L)
        zaman = r["published"].tz_convert(yerel).strftime("%d.%m.%Y %H:%M")
        not_ = t("news_translated") if cev else t("news_orig_" + r["lang"]) if cev is None else ""
        alt = " &middot; ".join(p for p in (_h.escape(r["source"]), zaman, _once(r["published"]), _h.escape(not_)) if p)
        parcalar.append(f'<div style="margin:0 0 14px 0"><a href="{_h.escape(r["url"], quote=True)}" target="_blank" rel="noopener noreferrer" '
                        f'style="font-weight:600;text-decoration:none">{_h.escape(b)}</a>'
                        + (f'<div style="font-size:0.92em;margin-top:2px">{_h.escape(o)}</div>' if o else "")
                        + f'<div style="font-size:0.8em;opacity:0.65;margin-top:2px">{alt}</div></div>')
    st.markdown("".join(parcalar), unsafe_allow_html=True)
    if len(x) > goster and st.button(t("news_more"), key="news_daha"):
        st.session_state["news_n"] = goster + 60; st.rerun()
    if not kaynak.empty:
        kapali = kaynak[pd.to_datetime(kaynak["last_ok"], utc=True).isna() | (pd.to_datetime(kaynak["last_ok"], utc=True) < simdi - pd.Timedelta(minutes=45))]
        if len(kapali):
            st.warning(t("news_down", liste=", ".join(kapali["source"])))
        st.caption(t("news_footer", liste=", ".join(kaynak["source"])))


def sayfa_ipo():
    st.title(t("ipo_title"))
    f = c_ipo(URL)
    if f.empty:                                                                                   # bos sonuc onbellekte 30 dk takili kalmasin: yukleme yeni calistiysa hemen gorunsun
        c_ipo.clear()
        f = V.ipo_listesi(URL)
    if f.empty:
        st.warning(t("ipo_none")); return
    f = f.copy()
    f["first_day"] = pd.to_datetime(f["first_day"])
    esles = f["instrument_id"].notna()
    e = f[esles].copy()                                                                           # evrenimizde eslesen hisseler: skor/sinyal + anlik fiyat
    e["instrument_id"] = e["instrument_id"].astype(int)
    e = skorla(e)
    e, canli_oz = canli_ekle(e, "yahoo")
    f = pd.concat([e, f[~esles]], ignore_index=True).sort_values(["first_day", "company"], ascending=[False, True]).reset_index(drop=True)
    th = tr_haritasi() if esles.any() else {}
    f["tr_puan"] = f["instrument_id"].map(lambda i: th.get(int(i)) if pd.notna(i) else None)
    ilk = pd.to_numeric(f["first_price"], errors="coerce")
    arz = pd.to_numeric(f["sub_price"], errors="coerce")
    guncel = pd.to_numeric(f["price_eur"], errors="coerce")
    f["vs_first"] = (guncel / ilk.where(ilk > 0) - 1) * 100
    f["vs_offer"] = (guncel / arz.where(arz > 0) - 1) * 100
    ara = st.text_input(t("search"), key="ipo_ara")
    turler_mevcut = [k for k in ("NI", "LI", "PP", "DL", "TR") if k in set(f["tur"].dropna())]
    with st.expander(t("filters")):
        secili = st.pills(t("ipo_type_filter"), turler_mevcut, selection_mode="multi", default=["NI"] if "NI" in turler_mevcut else None,
                          format_func=lambda k: t("ipo_t_" + k), key="ipo_tur") or turler_mevcut                         # hicbiri secili degilse hepsi
    d = f[f["tur"].isin(secili)]
    if ara:
        a = ara.strip().lower()
        d = d[d["company"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].fillna("").str.lower().str.contains(a, regex=False)]
    d = d.reset_index(drop=True)
    m = st.columns(4)
    m[0].metric(t("ipo_m_total"), n(len(f), 0))
    m[1].metric(t("ipo_m_ipo"), n(int((f["tur"] == "NI").sum()), 0))
    _sk = pd.to_numeric(d["skor"], errors="coerce").dropna()
    _r1 = pd.to_numeric(d["ret1m"], errors="coerce").dropna()
    m[2].metric(t("ipo_m_avg_opt"), n(_sk.mean(), 1) if len(_sk) else "-")
    m[3].metric(t("ipo_m_avg_r1"), (n(_r1.mean(), 2) + " %") if len(_r1) else "-")
    st.info(t("divp_hint"), icon=":material/info:")
    st.caption(t("ipo_rows", n=n(len(d), 0), total=n(len(f), 0)))
    canli_notu(canli_oz, "ipo")
    st.markdown(_ipo_tablo_html(d), unsafe_allow_html=True)
    st.markdown(_ipo_kutu_html(), unsafe_allow_html=True)
    csv = pd.DataFrame({t("ipo_col_day"): d["first_day"].dt.strftime("%Y-%m-%d"), t("col_ticker"): d["mnemonic"], t("col_name"): d["company"], "ISIN": d["isin"],
                        t("ipo_col_type"): d["tur"].map(lambda k: t("ipo_t_" + k) if k else ""), t("ipo_col_seg"): d["segment"], t("ipo_col_sector"): d["sector"],
                        t("ipo_col_offer"): d["sub_price"], t("ipo_col_graham"): d["graham"], t("ipo_col_mult"): d["carpan"], t("ipo_col_first"): d["first_price"], t("ipo_col_vol"): pd.to_numeric(d["placement_excl"], errors="coerce") / 1e6,
                        t("col_rate"): d["price_eur"], t("ipo_col_vs_first"): d["vs_first"], t("ipo_col_vs_offer"): d["vs_offer"], "RSI": d["rsi"], t("bud_col_r1"): d["ret1m"],
                        t("bud_col_opt"): d["skor"], t("bud_col_trs"): d["tr_puan"], t("col_signal"): d["sinyal"]}).to_csv(index=False).encode("utf-8-sig")
    st.download_button(t("ipo_csv"), data=csv, file_name=f"halka_arz_{dt.date.today():%Y%m%d}.csv", mime="text/csv", key="ipo_csv")
    adlar = list(d["company"])
    secim = st.selectbox(t("ipo_pick"), adlar, index=None, placeholder=t("ipo_pick_ph"), key="ipo_sec") if adlar else None
    if secim is None:
        return
    r = d[d["company"] == secim].iloc[0]
    st.subheader(f"{t('detail')}: {r['company']}" + (f" ({r['mnemonic']})" if isinstance(r["mnemonic"], str) and r["mnemonic"] else ""))
    st.caption(f"{t('col_isin')}: {r['isin'] if isinstance(r['isin'], str) else '-'}")
    mn = lambda v: (n(v / 1e6, 1) if pd.notna(v) else "")
    pr = lambda v: fiyat_metni(v) if pd.notna(v) else ""
    satirlar = [
        (t("ipo_d_country"), r["country"]),
        (t("ipo_d_offering"), (f"{dtm(r['offering_start'])} - {dtm(r['offering_end'])}" if pd.notna(r["offering_start"]) and pd.notna(r["offering_end"]) else "")),
        (t("ipo_d_range"), (f"{pr(r['bb_low'])} - {pr(r['bb_high'])}" if pd.notna(r["bb_low"]) and pd.notna(r["bb_high"]) else "")),
        (t("ipo_d_method"), r["issuing_method"]),
        (t("ipo_d_shares"), (n(r["placement_shares"], 0) if pd.notna(r["placement_shares"]) else "")),
        (t("ipo_d_new"), (f"{n(r['new_shares'], 0) if pd.notna(r['new_shares']) else '-'} / {n(r['existing_shares'], 0) if pd.notna(r['existing_shares']) else '-'}"
                          if pd.notna(r["new_shares"]) or pd.notna(r["existing_shares"]) else "")),
        (t("ipo_col_vol"), mn(r["placement_excl"])),
        (t("ipo_d_valperiod"), (dtm(r["deger_donemi"]) if pd.notna(r["deger_donemi"]) and (pd.notna(r["graham"]) or pd.notna(r["carpan"])) else "")),
        (t("ipo_d_mcap"), mn(r["mcap_first"])),
        (t("ipo_d_ff"), (n(r["free_float_pct"], 1) if pd.notna(r["free_float_pct"]) else "")),
        (t("ipo_d_chg"), (n(r["chg_vs_issue"], 1) if pd.notna(r["chg_vs_issue"]) else "")),
        (t("ipo_d_info"), r["info"] if isinstance(r["info"], str) else ""),
    ]
    satirlar = [(k, v) for k, v in satirlar if v not in ("", None) and not (isinstance(v, float) and v != v)]
    if satirlar:
        st.dataframe(pd.DataFrame(satirlar, columns=[t("ipo_d_fields"), t("ipo_d_value")]), hide_index=True, width="stretch", height=min(400, 35 * (len(satirlar) + 1) + 3))
    if isinstance(r["link"], str) and r["link"]:
        st.markdown(f"[{t('ipo_d_link')}]({r['link']})")
    if pd.notna(r["instrument_id"]):
        skor_paneli(r)
        mum_paneli(int(r["instrument_id"]), r["currency"], "ipo", f"{r['company']} ({r['mnemonic']})")
    else:
        st.caption(t("ipo_d_nouniverse"))


def kur_metni(v):
    """Doviz fiyati (1 birim yabanci paranin avro karsiligi): 0,01'den kucukse (JPY) 6, digerleri 4 ondalik (0,9234)."""
    if v is None or pd.isna(v):
        return ""
    return n(v, 6 if abs(v) < 0.01 else 4)


def sayfa_fx():
    st.title(t("fx_title"))
    f = c_doviz(URL)
    if f.empty:
        st.warning(t("no_data")); return
    f = skorla(f)
    f = f[f["mnemonic"].map(DV.yahoo_sembolu_mu)].copy()
    f["para"] = f["mnemonic"].map(DV.para_kodu)
    f["para_adi"] = f["para"].map(lambda c: t("cur_" + c))
    ara = st.text_input(t("search"), key="doviz_ara")
    d = f
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["para"].str.lower().str.contains(a, regex=False) | d["para_adi"].str.lower().str.contains(a, regex=False)]
    d = d.reset_index(drop=True)
    d = tr_sirala(tr_ekle(d), "instrument_id")                                                 # puan yalniz AL adaylarinda (sinyaliyle celismez)
    d, canli_oz = canli_ekle(d, "doviz")
    st.caption(t("fx_note") + "  |  " + t("fx_count", n=n(len(d), 0)))
    canli_notu(canli_oz, "doviz")
    goster = pd.DataFrame({t("col_pair"): d["name"], t("col_currency"): d["para_adi"], **ortak_sutunlar(d, "price_raw")})
    sec = tablo_sec_ayarli(tablo_goster(goster, ortak_bicim(kur_metni)), "fx", ortak_ayar())
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']} ({r['para_adi']})")
        if pd.isna(r["price_date"]):
            st.info(t("no_data"))
        else:
            skor_paneli(r, ondalik=4)
            mum_paneli(r["instrument_id"], r["para"], "fx", f"{r['name']} ({r['para_adi']})", yahoo=DV.yahoo_sembol(r["mnemonic"]), ters=True)
    else:
        st.caption(t("bud_pick_hint"))


def denetim_uyarisi(d):
    """Veri denetimi alarmi ya da gecikmesi varsa metin, yoksa bos."""
    if not d:
        return ""
    m = [t("vd_alarm", tur=t("cat_Hisse") if a[0] == "CS" else a[0], a=n(int(a[1]), 0), o=n(int(a[2]), 0), d=dtm(d["son_gun"])) for a in (x.split(":") for x in str(d["alarm"] or "").split(";") if x.count(":") == 2)]
    if d["eski"]:
        m.append(t("vd_old", d=dtm(d["zaman"].date())))
    return "  \n".join(m)


def saglik_icerik():
    s = c_saglik(URL)
    st.subheader(t("vd_title"))
    vd = c_denetim(URL)
    if not vd:
        st.info(t("vd_none"))
    else:
        uy = denetim_uyarisi(vd)
        (st.warning if uy else st.success)(uy or t("vd_ok", d=dtm(vd["son_gun"])))
        k = st.columns(4)
        k[0].metric(t("vd_last"), dtm(vd["zaman"].date()))
        k[1].metric(t("vd_fixed"), n(int(vd["tamamlanan"]), 0))
        k[2].metric(t("vd_empty"), n(int(vd["yahoo_bos"]), 0))
        k[3].metric(t("vd_notrade"), n(int(vd["islem_yok"]), 0))
        st.caption(t("vd_note"))
    if not s["db"].empty:
        st.metric(t("h_db"), n(s["db"].iloc[0, 0], 1) + " MB")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader(t("h_rows_day"))
        if not s["gun"].empty:
            st.dataframe(pd.DataFrame({t("col_date"): s["gun"]["d"].map(dtm), t("col_count"): s["gun"]["adet"].map(lambda v: n(v, 0))}), hide_index=True, width="stretch")
        st.subheader(t("h_status"))
        if not s["durum"].empty:
            st.dataframe(pd.DataFrame({t("col_status"): s["durum"]["status"], t("col_count"): s["durum"]["adet"].map(lambda v: n(v, 0))}), hide_index=True, width="stretch")
    with c2:
        st.subheader(t("h_fund"))
        if not s["temel"].empty:
            st.dataframe(pd.DataFrame({t("col_status"): s["temel"]["status"], t("col_count"): s["temel"]["adet"].map(lambda v: n(v, 0))}), hide_index=True, width="stretch")
        st.subheader(t("h_growth"))
        if not s["olcum"].empty:
            o = s["olcum"]
            st.dataframe(pd.DataFrame({t("col_measured"): o["olculdu"].map(lambda v: f"{dtm(v)} {v.strftime('%H:%M')}"), t("col_db_mb"): o["mb"].map(lambda v: n(v, 1)),
                                       t("col_price_rows"): o["fiyat_satir"].map(lambda v: n(v, 0))}), hide_index=True, width="stretch")


SIM_MAX_GUN = 366                 # uygulama ici simulasyonda en uzun donem (sure sinirini gercek veriyle olcup gevsetmek icin tek yer)


def sim_calistir(bas, bit, sermaye, ayar, yontemler):
    t0 = time.time()
    bar = st.progress(0.0, text=t("sim_p_load"))
    veri = SV.veri_ve_skor(URL, bas, bit, ayar["turler"], lambda a, b: bar.progress(0.5 * a / max(b, 1), text=t("sim_p_score", a=a, b=b)))
    if veri is None:
        bar.empty()
        st.error(t("sim_err_nodata"))
        return None
    v, g, sk = veri["v"], veri["g"], veri["sk"]
    sonuc = {}
    for k, y in enumerate(yontemler):
        bar.progress(0.5 + 0.5 * k / len(yontemler), text=t("sim_p_run", yontem=t("strat_" + y)))
        r = SV.calistir(v, g, sk, y, bas, bit, sermaye, ayar, veri["msci"])
        if r["sim"] is None:
            continue
        sonuc[y] = {"egri": r["sim"]["egri"], "olcut": r["olcut"], "islem": SV.islem_tablosu(r["sim"], v), "referans": r["referans"]}
    bar.empty()
    if not sonuc:
        st.error(t("sim_err_nodata"))
        return None
    ref = next((x["referans"] for x in sonuc.values() if x["referans"] is not None), None)
    return {"sonuc": sonuc, "ref": ref, "ref_olcut": SV.referans_olcut(ref, sermaye) if ref is not None else None, "sermaye": sermaye,
            "sure": time.time() - t0, "bilgi": veri["bilgi"], "msci_var": veri["msci"] is not None}


def sayfa_sim():
    st.title(t("sim_title"))
    st.caption(t("sim_intro"))
    st.caption(t("sim_admin_note"))
    _, en_yeni = c_opt_evren(URL)
    son = en_yeni or dt.date.today()
    c1, c2, c3 = st.columns(3)
    en_erken = saklama.kesim_tarihi(son) + dt.timedelta(days=SV.ISINMA_GUN)                         # saklanan veri + gosterge isinma suresi
    bas = c1.date_input(t("sim_f_start"), value=son - dt.timedelta(days=182), min_value=en_erken, max_value=son, key="sim_bas")
    bit = c2.date_input(t("sim_f_end"), value=son, max_value=son, key="sim_bit")
    sermaye = c3.number_input(t("sim_f_capital"), min_value=100.0, max_value=10_000_000.0, value=1000.0, step=100.0, key="sim_ser")
    c4, c5, c6, c7 = st.columns([1.2, 1.2, 0.8, 1.2], vertical_alignment="bottom")      # dar kaydiricilar; Stopsuz kutusu stop yuzdesinin solunda, dort oge yan yana
    risk = c4.select_slider(t("bud_risk"), options=list(O.RISK_AGIRLIK), value="Orta", format_func=lambda k: t("risk_" + k), key="sim_risk")
    mv = c5.slider(t("bud_max"), min_value=2, max_value=30, value=5, step=1, key="sim_mv")
    stop_yok = c6.checkbox(t("sim_stop_none"), value=False, key="sim_stop_yok")
    stop_yuzde = c7.number_input(t("sim_f_stop"), min_value=0.1, max_value=50.0, value=2.0, step=0.1, format="%.2f", key="sim_stop", disabled=stop_yok)
    st.markdown("**" + t("sim_f_types") + "**")
    kolonlar = st.columns(4)
    turler = [k for i, k in enumerate(O.KATEGORILER) if kolonlar[i % 4].checkbox(t("cat_" + k), value=True, key="sim_t_" + k)]
    st.markdown("**" + t("sim_f_methods") + "**")
    kolonlar = st.columns(4)
    yontemler = [k for i, k in enumerate(O.SIM_YONTEMLER) if kolonlar[i % 4].checkbox(t("strat_" + k), value=k in ("maks_sharpe", "risk_paritesi", "trend_risk"), key="sim_y_" + k)]
    st.caption(t("sim_risk_note"))
    with st.expander(t("sim_adv")):
        liq = st.checkbox(t("sim_f_liq"), key="sim_liq", help=t("sim_liq_help"))
        gec = st.checkbox(t("sim_f_delay"), key="sim_gec", help=t("sim_delay_help"))
        bek = st.number_input(t("sim_f_wait"), min_value=0, max_value=30, value=0, step=1, key="sim_bek", help=t("sim_wait_help"))
        kayma = st.number_input(t("sim_f_slip"), min_value=0.0, max_value=10.0, value=0.0, step=0.1, format="%.1f", key="sim_kayma", help=t("sim_slip_help"))
        ucret = st.number_input(t("sim_f_fee"), min_value=0.0, max_value=50.0, value=0.0, step=0.5, format="%.2f", key="sim_ucret", help=t("sim_fee_help"))
        spread = st.number_input(t("sim_f_spread"), min_value=0.0, max_value=5.0, value=0.0, step=0.05, format="%.2f", key="sim_spread", help=t("sim_spread_help"))
        st.caption(t("sim_liq_help"))
        st.caption(t("sim_delay_help"))
        st.caption(t("sim_wait_help"))
        st.caption(t("sim_slip_help"))
        st.caption(t("sim_fee_help"))
        st.caption(t("sim_spread_help"))
    git = st.button(t("sim_run"), type="primary", key="sim_calistir_btn")
    if git:
        if bas >= bit:
            st.error(t("sim_err_range"))
        elif (bit - bas).days > SIM_MAX_GUN:
            st.error(t("sim_err_long", gun=SIM_MAX_GUN, ay=SIM_MAX_GUN // 30))
        elif not yontemler:
            st.error(t("sim_err_methods"))
        elif not turler:
            st.error(t("sim_err_types"))
        else:
            stop = None if stop_yok else float(stop_yuzde) / 100.0
            ayar = {"stop": stop, "max_varlik": int(mv), "risk": risk, "turler": set(turler), "ciro_esik": 100000.0 if liq else None, "gecikme": 1 if gec else 0, "bekleme": int(bek), "kayma": float(kayma) / 100.0, "ucret": float(ucret), "spread": float(spread) / 100.0}
            st.session_state["sim_sonuc"] = sim_calistir(bas, bit, float(sermaye), ayar, [y for y in O.SIM_YONTEMLER if y in yontemler])
    res = st.session_state.get("sim_sonuc")
    if res:
        sim_goster(res)


def sim_goster(res):
    sonuc, sermaye = res["sonuc"], res["sermaye"]
    st.success(t("sim_done", sn=n(res["sure"], 1), enst=n(res["bilgi"]["enstruman"], 0), satir=n(res["bilgi"]["fiyat_satir"], 0)))
    fig = go.Figure()
    for y, x in sonuc.items():
        e = x["egri"]
        fig.add_trace(go.Scatter(x=e.index, y=e.values, mode="lines", name=t("strat_" + y), line=dict(width=2.5), hovertemplate="<b>" + t("strat_" + y) + "</b>: %{y:,.2f} EUR<br>%{x|%d.%m.%Y}<extra></extra>"))
    if res["ref"] is not None:
        r = res["ref"]
        fig.add_trace(go.Scatter(x=r.index, y=r.values, mode="lines", name=t("sim_ref"), line=dict(width=2.5, color="#6b7280", dash="dash"),
                                 hovertemplate="<b>" + t("sim_ref") + "</b>: %{y:,.2f} EUR<br>%{x|%d.%m.%Y}<extra></extra>"))
    fig.add_hline(y=sermaye, line_width=1, line_color="rgba(120,120,120,0.4)")
    fig.update_layout(template="plotly_white", height=460, margin=dict(l=10, r=10, t=10, b=10), hovermode="closest", hoverdistance=30, hoverlabel=dict(namelength=-1), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                      yaxis=dict(title=t("sim_chart"), gridcolor="rgba(120,120,120,0.15)"), xaxis=dict(gridcolor="rgba(120,120,120,0.08)"), plot_bgcolor="white", paper_bgcolor="white",
                      separators=",." if L != "en" else ".,")
    st.plotly_chart(fig, width="stretch", key="fig_sim")
    st.caption(t("sim_ref_note") if res["msci_var"] else t("sim_ref_missing"))
    st.subheader(t("sim_metrics"))
    satir = []
    ref_getiri = res["ref_olcut"]["getiri"] if res["ref_olcut"] is not None else None
    for y, x in sorted(sonuc.items(), key=lambda kv: -kv[1]["olcut"]["getiri"]):
        o = x["olcut"]
        satir.append({t("sim_c_rank"): len(satir) + 1, t("sim_c_method"): t("strat_" + y), t("sim_c_end"): o["son"], t("sim_c_ret"): o["getiri"],
                      t("sim_c_diff"): (o["getiri"] - ref_getiri) if ref_getiri is not None else np.nan, t("sim_c_mdd"): o["mdd"], t("sim_c_vol"): o["vol"], t("sim_c_sharpe"): o["sharpe"],
                      t("sim_c_buys"): o["alim"], t("sim_c_sells"): o["satis"], t("sim_c_turn"): o["devir"], t("sim_c_win"): o["kazanan_oran"] if o["kazanan_oran"] is not None else np.nan})
    if res["ref_olcut"] is not None:
        o = res["ref_olcut"]
        satir.append({t("sim_c_rank"): np.nan, t("sim_c_method"): t("sim_ref"), t("sim_c_end"): o["son"], t("sim_c_ret"): o["getiri"], t("sim_c_diff"): np.nan, t("sim_c_mdd"): o["mdd"],
                      t("sim_c_vol"): o["vol"], t("sim_c_sharpe"): o["sharpe"], t("sim_c_buys"): np.nan, t("sim_c_sells"): np.nan, t("sim_c_turn"): np.nan, t("sim_c_win"): np.nan})
    tab = pd.DataFrame(satir)
    bic = {t("sim_c_rank"): lambda v: n(v, 0), t("sim_c_end"): lambda v: n(v), t("sim_c_ret"): lambda v: n(v), t("sim_c_diff"): lambda v: ("+" if v > 0 else "") + n(v), t("sim_c_mdd"): lambda v: n(v),
           t("sim_c_vol"): lambda v: n(v, 1), t("sim_c_sharpe"): lambda v: n(v), t("sim_c_buys"): lambda v: n(v, 0), t("sim_c_sells"): lambda v: n(v, 0), t("sim_c_turn"): lambda v: n(v, 0),
           t("sim_c_win"): lambda v: n(v, 1)}
    st.dataframe(tab.style.format({k: f for k, f in bic.items()}, na_rep=""), hide_index=True, width="stretch")
    st.caption(t("sim_rank_note"))
    st.subheader(t("sim_trades"))
    sec = st.selectbox(t("sim_trades_pick"), list(sonuc), format_func=lambda k: t("strat_" + k), key="sim_islem_sec")
    d = sonuc[sec]["islem"]
    goster = pd.DataFrame({t("sim_t_date"): d["gun"], t("sim_t_side"): d["yon"].map(lambda k: t("sim_t_buy") if k == "AL" else t("sim_t_sell")), t("col_ticker"): d["kod"], t("col_name"): d["ad"],
                           t("sim_t_qty"): d["adet"], t("sim_t_price"): d["fiyat"], t("sim_t_amt"): d["tutar"], t("sim_t_pl"): d["kz"]})
    fm = {t("sim_t_date"): dtm, t("sim_t_qty"): lambda v: n(v, 4 if v < 100 else 0), t("sim_t_price"): fiyat_metni, t("sim_t_amt"): lambda v: n(v), t("sim_t_pl"): lambda v: n(v)}
    st.dataframe(goster.style.format(fm, na_rep=""), hide_index=True, width="stretch")
    st.download_button(t("sim_csv"), goster.to_csv(index=False, sep=";" if L != "en" else ",", decimal="," if L != "en" else ".").encode("utf-8-sig"),
                       file_name=f"simulasyon_{sec}.csv", mime="text/csv", key="sim_csv_btn")
    st.caption(t("sim_notes"))


def sayfa_admin():
    if not YONETICI:
        st.error(t("admin_denied")); return
    st.title(t("admin_title"))
    sek_u, sek_s = st.tabs([t("admin_tab_members"), t("admin_tab_health")])
    with sek_u:
        try:
            kul = AUTH.kullanicilar(URL)
        except Exception:
            st.error(t("acc_err_db")); return
        bekleyen = [u for u in kul if not u["is_active"] and u["last_login"] is None]
        uyeler = [u for u in kul if u not in bekleyen]
        st.subheader(t("admin_pending_title", n=n(len(bekleyen), 0)))
        if not bekleyen:
            st.caption(t("admin_pending_none"))
        for u in bekleyen:
            c = st.columns([5, 1.3, 1.6])
            c[0].markdown(f"**{u['full_name']}**  \n{u['email']}  |  {t('admin_registered')}: {dtm(u['created_at'])}")
            if c[1].button(t("admin_approve"), key=f"onay_{u['id']}", width="stretch"):
                AUTH.yonetici_guncelle(URL, u["id"], aktif=True); st.rerun()
            if c[2].button(t("admin_reject"), key=f"red_{u['id']}", width="stretch"):
                AUTH.kullanici_sil(URL, u["id"]); st.rerun()
        st.divider()
        st.subheader(t("admin_members_title", n=n(len(uyeler), 0)))
        for u in uyeler:
            ben = u["id"] == KULLANICI["id"]
            c = st.columns([4.5, 1.6, 1.4, 1.2])
            son = dtm(u["last_login"]) if u["last_login"] is not None else t("admin_never")
            durum = "" if u["is_active"] else f"  |  **{t('admin_status_disabled')}**"
            c[0].markdown(f"**{u['full_name']}**{' (' + t('admin_you') + ')' if ben else ''}{durum}  \n{u['email']}  |  {t('admin_last_login')}: {son}")
            if u["is_admin"]:
                c[1].caption(t("acc_role_admin"))
            else:
                yeni = c[1].selectbox("plan", AUTH.PLANLAR, index=AUTH.PLANLAR.index(u["plan"]) if u["plan"] in AUTH.PLANLAR else 0, key=f"plan_{u['id']}",
                                      format_func=lambda k: t("plan_" + k), label_visibility="collapsed")
                if yeni != u["plan"]:
                    AUTH.yonetici_guncelle(URL, u["id"], plan=yeni); st.rerun()
                if c[2].button(t("admin_disable") if u["is_active"] else t("admin_enable"), key=f"pasif_{u['id']}", width="stretch"):
                    AUTH.yonetici_guncelle(URL, u["id"], aktif=not u["is_active"]); st.rerun()
                with c[3].popover(t("admin_delete"), width="stretch"):
                    st.caption(t("admin_delete_confirm"))
                    if st.button(t("admin_delete_yes"), key=f"sil_{u['id']}"):
                        AUTH.kullanici_sil(URL, u["id"]); st.rerun()
    with sek_s:
        saglik_icerik()


def sayfa_settings():
    st.title(t("set_title"))
    if not KULLANICI:
        return
    ileti = st.session_state.pop("_ayar_ileti", None)
    if ileti:
        st.success(ileti)
    uid = KULLANICI["id"]

    st.subheader(t("set_account"))
    with st.form("ayar_profil"):
        st.text_input(t("set_email_ro"), value=KULLANICI["email"], disabled=True)
        ad = st.text_input(t("acc_name"), value=KULLANICI["full_name"], key="ayar_ad")
        tel = st.text_input(t("set_phone"), value=KULLANICI.get("phone") or "", key="ayar_tel")
        kaydet = st.form_submit_button(t("set_save"), key="ayar_profil_btn")
    st.caption(t("acc_role_admin") if KULLANICI["is_admin"] else t("acc_plan", plan=t("plan_" + KULLANICI["plan"])))
    if KULLANICI.get("created_at"):
        st.caption(t("set_since", tarih=dtm(KULLANICI["created_at"])))
    if kaydet:
        if not ad.strip():
            st.error(t("acc_err_name"))
        else:
            try:
                AUTH.profil_guncelle(URL, uid, ad, tel)
            except Exception:
                st.error(t("acc_err_db")); return
            GIR.kullanici_yenile()
            st.session_state["_ayar_ileti"] = t("set_profile_ok")
            st.rerun()

    st.divider()
    st.subheader(t("set_pw_title"))
    with st.form("ayar_sifre", clear_on_submit=True):
        eski = st.text_input(t("set_pw_old"), type="password", key="ayar_pw_eski")
        yeni = st.text_input(t("set_pw_new"), type="password", key="ayar_pw_yeni")
        yeni2 = st.text_input(t("set_pw_new2"), type="password", key="ayar_pw_yeni2")
        sifre_gonder = st.form_submit_button(t("set_pw_btn"), key="ayar_sifre_btn")
    if sifre_gonder:
        if not (eski and yeni and yeni2):
            st.warning(t("acc_fill_all"))
        elif yeni != yeni2:
            st.error(t("acc_err_pw_match"))
        else:
            try:
                r = AUTH.sifre_degistir(URL, uid, eski, yeni, st.session_state.get("auth_jeton"))
            except Exception:
                st.error(t("acc_err_db")); return
            if r == "ok":
                st.success(t("set_pw_ok"))
            else:
                st.error(t("set_pw_err_old" if r == "eski" else "acc_err_pw_short"))

    st.divider()
    st.subheader(t("set_pref_title"))
    st.caption(t("set_pref_note"))
    kayitli = bool((KULLANICI.get("ayar") or {}).get("tercih_kayitli"))
    with st.form("ayar_tercih"):
        dil_sec = st.selectbox(t("set_pref_lang"), list(I.DILLER), index=list(I.DILLER).index(KULLANICI["lang"] if kayitli and KULLANICI["lang"] in I.DILLER else L),
                               format_func=lambda k: I.DIL_ADI[k], key="ayar_dil")
        st_sec = st.selectbox(t("set_pref_strat"), list(O.STRATEJILER), index=list(O.STRATEJILER).index(etkin_strateji()),
                              format_func=lambda k: t("strat_" + k) + (t("strat_default_tag") if k == O.VARSAYILAN_STRATEJI else ""), key="ayar_strateji")
        tercih_gonder = st.form_submit_button(t("set_save"), key="ayar_tercih_btn")
    if tercih_gonder:
        try:
            AUTH.tercih_kaydet(URL, uid, dil=dil_sec, strateji=st_sec, ayar={"tercih_kayitli": True})
        except Exception:
            st.error(t("acc_err_db")); return
        GIR.kullanici_yenile()
        st.session_state["strateji_v"] = st_sec
        st.session_state["_strateji_sec"] = st_sec
        st.session_state["_dil_bekle"] = dil_sec
        st.session_state["_ayar_ileti"] = I.t("set_pref_ok", dil_sec)
        st.rerun()

    def temizle():
        c_olay.clear(); c_kalip_kelime.clear()
    KA.bolum(URL, uid, L, bool(KULLANICI["is_admin"]), KALIPLAR, c_kalip_kelime(URL), temizle)


def pf_muhasebe(uid):
    """Gerceklesmis K/Z (muhasebe): tarih araligi ozeti, aylik/yillik ozet, tum islem gecmisi (satir secip silme). Pozisyon olmasa da gorunur."""
    st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
    st.subheader(t("re_title"))
    st.caption(t("re_note"))
    try:
        sv = PF.satislar(URL, uid)
    except Exception:
        st.error(t("acc_err_db")); return
    if sv.empty:
        st.info(t("re_empty")); return
    bugun = dt.date.today()
    c1, c2 = st.columns(2)
    bas = c1.date_input(t("re_from"), value=dt.date(bugun.year, 1, 1), format="DD.MM.YYYY", key="re_bas")
    bit = c2.date_input(t("re_to"), value=bugun, format="DD.MM.YYYY", key="re_bit")
    oz = PF.tarih_ozeti(sv, bas, bit)
    if oz["islem"] == 0:
        st.caption(t("re_empty_range"))
    m = st.columns(5)
    m[0].metric(t("re_count"), n(oz["islem"], 0))
    m[1].metric(t("re_gross"), n(oz["brut"]))
    m[2].metric(t("re_fee"), n(oz["komisyon"]))
    m[3].metric(t("re_tax"), n(oz["vergi"]))
    m[4].metric(t("re_net"), n(oz["net"]))

    sag_ay = {t(k): st.column_config.TextColumn(t(k), alignment="right") for k in ("re_col_count", "re_col_fee", "re_col_tax", "re_col_amount", "re_col_net")}
    for baslik, bicim, etiket in (("re_monthly", "%Y-%m", "re_col_month"), ("re_yearly", "%Y", "re_col_year")):
        with st.expander(t(baslik), expanded=(bicim == "%Y-%m")):
            o = PF.donem_ozeti(sv, bicim)
            g = pd.DataFrame({t(etiket): o["donem"], t("re_col_count"): o["islem"].map(lambda v: n(v, 0)), t("re_col_fee"): o["komisyon"].map(n), t("re_col_tax"): o["vergi"].map(n),
                              t("re_col_amount"): o["tutar"].map(n), t("re_col_net"): o["net"].map(n)})
            st.dataframe(tablo_goster(g), hide_index=True, width="stretch", height=min(380, 35 * (len(g) + 1) + 3), column_config=sag_ay)

    st.markdown(f"**{t('re_history')}**")
    adet_g = lambda q: n(q, 0) if q == round(q) else adet_metni(q, True)
    g = pd.DataFrame({t("re_col_selldate"): sv["sell_date"].map(dtm), t("col_ticker"): sv["mnemonic"].fillna("-"), t("col_name"): sv["name"].fillna("-"),
                      t("pf_col_qty"): sv["quantity"].map(adet_g), t("pf_col_date"): sv["buy_date"].map(dtm), t("re_col_buyprice"): sv["buy_price_eur"].map(fiyat_metni),
                      t("re_col_sellprice"): sv["sell_price_eur"].map(fiyat_metni), t("re_col_buyfee"): sv["buy_fee_eur"].map(n), t("re_col_fee"): sv["fee_eur"].map(n), t("re_col_tax"): sv["tax_eur"].map(n),
                      t("re_col_gross"): sv["gross_pl"].map(n), t("re_col_net"): sv["net_pl"].map(n)})
    sag = ("pf_col_qty", "re_col_buyprice", "re_col_sellprice", "re_col_buyfee", "re_col_fee", "re_col_tax", "re_col_gross", "re_col_net")
    ayar = {t(k): st.column_config.TextColumn(t(k), alignment="right") for k in sag}
    i = tablo_sec_ayarli(tablo_goster(g), "satis", ayar, yukseklik=380, diger="portfoy")
    if i is None:
        st.caption(t("re_pick_hint")); return
    r = sv.iloc[i]
    tkr = r["mnemonic"] if isinstance(r["mnemonic"], str) else "-"
    with st.popover(t("re_del", tkr=tkr)):
        st.caption(t("re_del_confirm"))
        b1, b2 = st.columns(2)
        for kol, geri, anahtar, ileti in ((b1, False, "re_del_only", "re_ok_deleted"), (b2, True, "re_del_reopen", "re_ok_reopened")):
            if kol.button(t(anahtar), key=f"{anahtar}_{int(r['id'])}", width="stretch"):
                try:
                    PF.satis_sil(URL, uid, int(r["id"]), geri_ac=geri)
                except Exception:
                    st.error(t("acc_err_db")); return
                secim_temizle("satis")
                st.session_state["_pf_ileti"] = t(ileti); st.rerun()


def pf_sermaye(uid, acik_maliyet, acik_deger):
    """Sermaye ve Nakit Durumu: para yatirma/cekme defteri + turetilmis nakit, toplam servet ve toplam K/Z. Pozisyon olmasa da gorunur."""
    st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
    st.subheader(t("cap_title"))
    bugun = dt.date.today()
    with st.expander(t("cap_add")):
        c1, c2, c3 = st.columns(3)
        tip_ad = {"DEPOSIT": t("cap_deposit"), "WITHDRAWAL": t("cap_withdraw")}
        tip = c1.selectbox(t("cap_type"), list(tip_ad), format_func=lambda k: tip_ad[k], key="cap_tip")
        tutar_m = c2.text_input(t("cap_amount"), key="cap_tutar", placeholder="5.000")
        tarih = c3.date_input(t("cap_date"), value=bugun, max_value=bugun, format="DD.MM.YYYY", key="cap_tarih")
        not_ = st.text_input(t("cap_note"), max_chars=200, key="cap_not")
        if st.button(t("cap_save"), key="cap_kaydet_btn", type="primary"):
            tutar = PF.sayi_oku(tutar_m, L)
            h = PF.sermaye_dogrula(tutar, tarih)
            if h:
                st.error(t("cap_err_amount" if h == "tutar" else "cap_err_date"))
            else:
                try:
                    PF.sermaye_ekle(URL, uid, tip, tutar, tarih, not_)
                except Exception:
                    st.error(t("acc_err_db")); return
                for k in ("cap_tutar", "cap_not"):
                    st.session_state.pop(k, None)
                st.session_state["_pf_ileti"] = t("cap_ok"); st.rerun()
    try:
        sm = PF.sermaye_listele(URL, uid)
        sv = PF.satislar(URL, uid)
    except Exception:
        st.error(t("acc_err_db")); return
    h = PF.nakit_hesapla(sm, acik_maliyet, sv)
    servet = h["nakit"] + acik_deger
    kz = servet - h["net_sermaye"]
    kz_pct = (servet / h["net_sermaye"] - 1) * 100 if h["net_sermaye"] else 0.0
    m = st.columns(5)
    m[0].metric(t("cap_m_net"), n(h["net_sermaye"]))
    m[1].metric(t("cap_m_cash"), n(h["nakit"]), help=t("cap_cash_help"))
    m[2].metric(t("cap_m_value"), n(acik_deger))
    m[3].metric(t("cap_m_wealth"), n(servet))
    m[4].metric(t("cap_m_pl"), n(kz), delta=t("cap_m_pl_delta", pct=pc(kz_pct)), help=t("cap_m_pl_help"))
    if h["nakit"] < -0.005:
        eksik = round(-h["nakit"], 2)
        st.warning(t("cap_neg_warn", tutar=n(eksik)))
        e1, e2 = st.columns([1, 3], vertical_alignment="bottom")
        e_tarih = e1.date_input(t("cap_neg_date"), value=bugun, max_value=bugun, format="DD.MM.YYYY", key="cap_eksik_tarih")
        if e2.button(t("cap_neg_btn", tutar=n(eksik)), key="cap_eksik_btn"):
            try:
                PF.sermaye_ekle(URL, uid, "DEPOSIT", eksik, e_tarih, t("cap_neg_note"))
            except Exception:
                st.error(t("acc_err_db")); return
            st.session_state["_pf_ileti"] = t("cap_ok"); st.rerun()
    if sm.empty:
        st.caption(t("cap_empty")); return
    with st.expander(t("cap_history")):
        tip_ad = {"DEPOSIT": t("cap_deposit"), "WITHDRAWAL": t("cap_withdraw")}
        g = pd.DataFrame({t("cap_date"): sm["tx_date"].map(dtm), t("cap_type"): sm["tip"].map(tip_ad), t("cap_col_amount"): sm["amount_eur"].map(n),
                          t("cap_col_note"): sm["note"].map(lambda v: v if isinstance(v, str) else "")})
        ayar = {t("cap_col_amount"): st.column_config.TextColumn(t("cap_col_amount"), alignment="right")}
        i = tablo_sec_ayarli(tablo_goster(g), "sermaye", ayar, yukseklik=300)
        if i is None:
            st.caption(t("cap_pick")); return
        rid = int(sm.iloc[i]["id"])
        with st.popover(t("cap_del"), width="content"):
            st.caption(t("cap_del_confirm"))
            if st.button(t("cap_del_yes"), key=f"cap_sil_{rid}"):
                try:
                    PF.sermaye_sil(URL, uid, rid)
                except Exception:
                    st.error(t("acc_err_db")); return
                st.session_state["_pf_ileti"] = t("cap_ok_deleted"); st.rerun()


KK_RENK = {"portfoy": "#1d4ed8", "dax": "#111827", "msci": "#0f766e", "altin": "#d4af37", "eurusd": "#15803d", "mevduat": "#a21caf", "estr": "#b91c1c", "bund2y": "#4338ca", "enflasyon": "#dc2626"}
KK_DESEN = {"portfoy": "solid", "dax": "dash", "msci": "dashdot", "altin": "solid", "eurusd": "dot", "mevduat": "dashdot", "estr": "longdashdot", "bund2y": "longdash", "enflasyon": "solid"}


def kiyas_cizgi_grafigi(seriler, ad, renk, desen, ek_metin, kalin, key):
    """'Bir ay oncesine gore degisim %' cizgi grafigi (Getiri Kiyaslamasi ve Pozisyon Bazli): uc etiketleri birbirine binmesin diye ayrilir.
    seriler {anahtar: Series}; ad(anahtar) gorunen ad; renk/desen {anahtar: ...}; ek_metin(anahtar, indeks) -> noktaya eklenen hover metinleri; kalin: kalin cizilen anahtarlar."""
    fig = go.Figure()
    _son = {k: float(s_.dropna().iloc[-1]) for k, s_ in seriler.items() if s_.notna().any()}
    _vals = [v for s_ in seriler.values() for v in s_.dropna().values] or [0.0]
    _aralik = max(max(_vals) - min(_vals), 1.0)
    _etiket, _son_y = {}, None
    for k in sorted(_son, key=_son.get):  # uc etiketleri birbirine binmesin diye en az bosluk birakilir
        y = _son[k] if _son_y is None else max(_son[k], _son_y + 0.045 * _aralik)
        _etiket[k], _son_y = y, y
    for k, s_ in seriler.items():
        s_ = s_.dropna()
        if s_.empty:
            continue
        metin = ek_metin(k, s_.index)
        fig.add_trace(go.Scatter(x=s_.index, y=s_.values, mode="lines", name=ad(k), text=metin,
                                 line=dict(width=4 if k in kalin else 2.5, color=renk[k], dash=desen[k]),
                                 hovertemplate="<b>" + ad(k) + "</b>: %{y:.2f}%<br>%{x|%d.%m.%Y}%{text}<extra></extra>"))
        fig.add_annotation(x=s_.index[-1], y=_etiket[k], text=f" {ad(k)} {_son[k]:+.2f}%".replace(".", "." if L == "en" else ","), showarrow=False, xanchor="left",
                           bgcolor="rgba(255,255,255,0.9)", borderpad=0, font=dict(size=11, color=renk[k]))      # deger etikette: kucuk degerler (aylik enflasyon) genis olcekte 0 gibi gorunur; beyaz zemin sifir cizgisini etiketten ayirir
    fig.add_hline(y=0, line_width=1, line_color="rgba(120,120,120,0.4)")
    fig.update_layout(template="plotly_white", height=440, margin=dict(l=10, r=185, t=10, b=10), hovermode="closest",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                      yaxis=dict(title=t("kk_axis"), ticksuffix="%", gridcolor="rgba(120,120,120,0.15)", zeroline=False), xaxis=dict(gridcolor="rgba(120,120,120,0.08)"),
                      plot_bgcolor="white", paper_bgcolor="white", font=dict(size=13), separators=",." if L != "en" else ".,")
    st.plotly_chart(fig, width="stretch", key=key)


def enflasyon_olcek_notu(seriler, en):
    """Aylik enflasyon, oynak varliklarin olceginde duz ve 0 gibi gorunur: gercek aylik ve yillik degeri yaz. Olcek darsa (cizgi zaten okunuyorsa) not yok."""
    e = seriler.get("enflasyon")
    e = e.dropna() if e is not None else None
    if not en or e is None or e.empty:
        return
    v = [x for s_ in seriler.values() for x in s_.dropna().values]
    if max(v) - min(v) > 10 * max(abs(float(e.iloc[-1])), 0.01):
        st.caption(t("kk_infl_scale", aylik=n(float(e.iloc[-1])), oran=n(en["oran"])))


@st.cache_data(ttl=300, show_spinner=False)
def c_kiyas(u, acik, satis, sermaye, bugun):
    """Getiri kiyaslamasi hesabi (5 dk onbellekli). DAX (Yahoo) alinamazsa o olcut 'eksik' sayilir."""
    dax = None
    try:
        o = c_ohlc("^GDAXI")
        dax = pd.Series(o["close"].astype(float).values, index=pd.to_datetime(o["d"]))
    except Exception:
        dax = None
    bas = dt.date(2024, 11, 15)
    return KI.kiyas_hazirla(u, acik, satis, sermaye, KI.olcut_fiyatlari(u, bas, dax), KI.oran_arsivi(u), pd.Timestamp(bugun))


def pf_kiyas(uid):
    """Getiri Kiyaslamasi: portfoyun zaman agirlikli getirisi ile DAX, MSCI World, altin, EUR/USD, mevduat, EUR-STR, 2y Bund ve enflasyon. Pozisyon olmasa da satis gecmisi varsa gorunur."""
    st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
    st.subheader(t("kk_title"))
    try:
        acik, satis, sermaye = PF.listele(URL, uid), PF.satislar(URL, uid), PF.sermaye_listele(URL, uid)
    except Exception:
        st.error(t("acc_err_db")); return
    if acik.empty and satis.empty:
        st.info(t("kk_empty")); return
    with st.spinner(t("kk_loading")):
        try:
            r = c_kiyas(URL, acik, satis, sermaye, dt.date.today().isoformat())
        except Exception:
            st.error(t("acc_err_db")); return
    if not r:
        st.info(t("kk_nodata")); return
    ad = lambda k: t("kk_n_" + k)
    bilgi = r["bilgi"]
    st.caption(t("kk_intro", bas=dtm(r["baslangic"]), portfoy=ad("portfoy")))
    if r["ilk_alis"] < r["baslangic"]:
        st.caption(t("kk_opening", ilk=dtm(r["ilk_alis"]), bas=dtm(r["baslangic"])))
    if bilgi.get("ortuk_para_yatirma", 0) > 0.5:
        st.caption(t("kk_implied", tutar=n(bilgi["ortuk_para_yatirma"])))
    if bilgi.get("fiyatsiz"):
        vv = c_portfoy_varliklar(URL)
        isim = {int(i): (m if isinstance(m, str) else str(i)) for i, m in zip(vv["instrument_id"], vv["mnemonic"])}
        st.caption(t("kk_noprice", liste=", ".join(sorted(isim.get(i, str(i)) for i in bilgi["fiyatsiz"]))))
    if r["eksik"]:
        st.caption(t("kk_missing", liste=", ".join(ad(k) for k in r["eksik"])))
    def _sev_metin(k, idx):
        sev, birim, ond = r["seviye"].get(k, (None, "", 2))
        return [(" | " + I.sayi(float(sev.get(x)), ond, L) + " " + birim) if sev is not None and sev.get(x) == sev.get(x) else "" for x in idx]
    kiyas_cizgi_grafigi(r["seriler"], ad, KK_RENK, KK_DESEN, _sev_metin, ("portfoy", "enflasyon"), "fig_kiyas")
    enflasyon_olcek_notu(r["seriler"], r["enflasyon"])
    _bugun = pd.Timestamp(dt.date.today())
    _parca = []
    for k, s_ in r["seriler"].items():
        sd = s_.dropna()
        if sd.empty:
            continue
        _son_g = sd.index[-1]
        _parca.append(f"{ad(k)}: {n(float(sd.iloc[-1]))}%" + ("" if (_bugun - _son_g).days <= KI.FAIZ_TOLERANS_GUN else f" ({dtm(_son_g.date())})"))
    ozet = " · ".join(_parca)
    st.caption(t("kk_total", liste=ozet))
    st.markdown("**" + t("ek_title") + "**")
    kk = r.get("kumulatif")
    if not kk:
        st.caption(t("ek_none"))
    else:
        fark = kk["portfoy"] - kk["enflasyon"]
        st.markdown(t("ek_above" if fark >= 0 else "ek_below", puan=n(abs(fark)), bas=dtm(r["baslangic"]), portfoy=pc(kk["portfoy"]), enf=pc(kk["enflasyon"])))
        st.caption(t("ek_real", reel=pc(kk["reel"])))
        en = r["enflasyon"]
        if en and en["varsayim"]:
            if en["varsayim_basi"] <= r["baslangic"]:
                st.caption(t("ek_assump_all", oran=n(en["oran"])))
            else:
                st.caption(t("ek_assump_part", son=en["son_kayit"].strftime("%m.%Y"), oran=n(en["oran"])))
    aylik = KI.aylik_degisim(r["seriler"])
    if not aylik.empty:
        with st.expander(t("kk_monthly")):
            sutun = [k for k in r["seriler"] if k in aylik.columns]
            g = pd.DataFrame({t("kk_month"): aylik.index, **{ad(k): aylik[k].map(lambda v: "-" if v != v else n(v)) for k in sutun}})
            st.dataframe(tablo_goster(g), hide_index=True, width="stretch", height=min(380, 35 * (len(g) + 1) + 3),
                         column_config={ad(k): st.column_config.TextColumn(ad(k), alignment="right") for k in sutun})
    with st.expander(t("kk_src_title")):
        st.caption(t("kk_src"))
        for k, son in r["faiz_son"].items():
            if son < dt.date.today() - dt.timedelta(days=KI.FAIZ_TOLERANS_GUN):
                st.caption(t("kk_src_end", ad=ad(k), tarih=dtm(son)))
        en = r["enflasyon"]
        if en:
            if en["varsayim"]:
                st.caption(t("kk_src_infl", son=en["son_kayit"].strftime("%m.%Y"), basi=dtm(en["varsayim_basi"]), oran=n(en["oran"])))
            else:
                st.caption(t("kk_src_infl_real", son=en["son_kayit"].strftime("%m.%Y")))


POZ_RENK = ["#1d4ed8", "#15803d", "#b45309", "#7e22ce", "#0e7490", "#a21caf", "#4d7c0f", "#be123c", "#111827", "#0369a1"]
POZ_DESEN = ["solid", "dash", "dot", "dashdot", "longdash", "longdashdot"]


@st.cache_data(ttl=300, show_spinner=False)
def c_pozisyon_kiyas(u, acik, bugun):
    """Pozisyon bazli kiyas hesabi (5 dk onbellekli)."""
    return KI.pozisyon_kiyas_hazirla(u, acik, KI.oran_arsivi(u), pd.Timestamp(bugun))


def pf_pozisyon_kiyas(uid):
    """Pozisyon Bazli Getiri Karsilastirmasi: acik pozisyonlardaki her varligin ve enflasyonun 'bir ay oncesine gore degisim' cizgisi (varlik basina tek cizgi)."""
    try:
        acik = PF.listele(URL, uid)
    except Exception:
        return
    if acik.empty:
        return
    st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
    st.subheader(t("pk_title"))
    with st.spinner(t("kk_loading")):
        try:
            r = c_pozisyon_kiyas(URL, acik, dt.date.today().isoformat())
        except Exception:
            st.error(t("acc_err_db")); return
    if not r or not any(k != "enflasyon" for k in r["seriler"]):
        st.info(t("pk_nodata")); return
    vv = c_portfoy_varliklar(URL)
    isim = {int(i): (m if isinstance(m, str) and m else str(i)) for i, m in zip(vv["instrument_id"], vv["mnemonic"])}
    ids = [k for k in r["seriler"] if k != "enflasyon"]
    etiket = {k: isim.get(k, str(k)) for k in ids}
    for k, e in list(etiket.items()):
        if list(etiket.values()).count(e) > 1:
            etiket[k] = f"{e} ({k})"          # ayni kodlu farkli enstruman: kimlikle ayirt edilir
    etiket["enflasyon"] = t("kk_n_enflasyon")
    renk = {k: POZ_RENK[i % len(POZ_RENK)] for i, k in enumerate(ids)}
    desen = {k: POZ_DESEN[i % len(POZ_DESEN)] for i, k in enumerate(ids)}
    renk["enflasyon"], desen["enflasyon"] = KK_RENK["enflasyon"], "solid"
    st.caption(t("pk_intro", bas=dtm(r["baslangic"])))
    if r["fiyatsiz"]:
        st.caption(t("pk_noprice", liste=", ".join(sorted(isim.get(i, str(i)) for i in r["fiyatsiz"]))))

    def _metin(k, idx):
        if k == "enflasyon":
            return [""] * len(idx)
        sev = r["seviye"][k]
        alis = "<br>" + t("pk_buy", liste=", ".join(dtm(x) for x in r["alislar"][k]))
        return [(" | " + I.sayi(float(sev.get(x)), 2, L) + " EUR" if sev.get(x) == sev.get(x) else "") + alis for x in idx]
    kiyas_cizgi_grafigi(r["seriler"], lambda k: etiket[k], renk, desen, _metin, ("enflasyon",), "fig_pozisyon_kiyas")
    enflasyon_olcek_notu(r["seriler"], r["enflasyon"])
    _bugun = pd.Timestamp(dt.date.today())
    _parca = []
    for k, s_ in r["seriler"].items():
        sd = s_.dropna()
        if not sd.empty:
            _parca.append(f"{etiket[k]}: {n(float(sd.iloc[-1]))}%" + ("" if (_bugun - sd.index[-1]).days <= KI.FAIZ_TOLERANS_GUN else f" ({dtm(sd.index[-1].date())})"))
    st.caption(t("kk_total", liste=" · ".join(_parca)))
    en = r["enflasyon"]
    if en and en["varsayim"]:
        if en["varsayim_basi"] <= r["baslangic"]:
            st.caption(t("ek_assump_all", oran=n(en["oran"])))
        else:
            st.caption(t("ek_assump_part", son=en["son_kayit"].strftime("%m.%Y"), oran=n(en["oran"])))
    aylik = KI.aylik_degisim(r["seriler"])
    if not aylik.empty:
        with st.expander(t("kk_monthly")):
            sutun = [k for k in r["seriler"] if k in aylik.columns]
            g = pd.DataFrame({t("kk_month"): aylik.index, **{etiket[k]: aylik[k].map(lambda v: "-" if v != v else n(v)) for k in sutun}})
            st.dataframe(tablo_goster(g), hide_index=True, width="stretch", height=min(380, 35 * (len(g) + 1) + 3),
                         column_config={etiket[k]: st.column_config.TextColumn(etiket[k], alignment="right") for k in sutun})


def pf_alt_bolumler(uid, acik_maliyet, acik_deger):
    pf_kiyas(uid)
    pf_pozisyon_kiyas(uid)
    pf_sermaye(uid, acik_maliyet, acik_deger)
    pf_muhasebe(uid)


def oneri_yaz(anahtar, deger):
    """Form alanini bir ONERI ile doldurur; oneri degisince (ornegin adet/fiyat degisti) alan yeni oneriyle yenilenir, degismedikce kullanicinin elle yazdigina dokunulmaz."""
    if st.session_state.get("_o_" + anahtar) != deger:
        st.session_state["_o_" + anahtar] = deger
        st.session_state[anahtar] = n(deger, 2)


def _araci_uygula():
    """Aracı kurum secenegi degisince hisse ve ETF/ETC/tahvil komisyon alanlarini kurumun emir ucretiyle doldurur (oran 0); kripto ve doviz alanlarina dokunmaz."""
    sec = st.session_state.get("kv_araci", "elle")
    if sec in PF.ARACI_SECENEKLERI:
        ucret = PF.ARACI_SECENEKLERI[sec][1]
        for g in ("CS", "FON"):
            st.session_state[f"kv_oran_{g}"] = "0"
            st.session_state[f"kv_sabit_{g}"] = n(ucret, 2)


def pf_komisyon_vergi_ayari(uid, ayar):
    """Kullanici basina komisyon ve vergi ayari: aracı kurum secenegi ya da hisse / ETF-ETC-tahvil / kripto / doviz icin oran + sabit tutar; vergi: elle tek oran ya da Almanya profili.
    Hepsi 0 / 'elle' baslar (oran varsayilmaz)."""
    with st.expander(t("kv_title")):
        st.caption(t("kv_note"))
        araci_secenek = ["elle"] + list(PF.ARACI_SECENEKLERI)
        st.selectbox(t("kv_broker"), araci_secenek, index=araci_secenek.index(ayar["araci"]) if ayar["araci"] in araci_secenek else 0, key="kv_araci", on_change=_araci_uygula,
                     format_func=lambda k: t("kv_broker_other") if k == "elle" else f"{PF.ARACI_SECENEKLERI[k][0]} ({n(PF.ARACI_SECENEKLERI[k][1], 2)} EUR)")
        st.caption(t("kv_broker_note"))
        mod = st.radio(t("kv_mode"), list(PF.VERGI_MODLARI), index=PF.VERGI_MODLARI.index(ayar["mod"]), key="kv_mod", horizontal=True, format_func=lambda k: t("kv_mode_" + k))
        with st.form("kv_form"):
            sat_ = {}
            for g in PF.KOMISYON_GRUPLARI:
                c0, c1, c2 = st.columns([1.2, 1, 1], vertical_alignment="bottom")
                c0.markdown(f"**{t('kv_group_' + g)}**")
                sat_[g] = (c1.text_input(t("kv_rate"), value=n(ayar["kom"][g]["oran"], 4).rstrip("0").rstrip(",").rstrip(".") or "0", key=f"kv_oran_{g}"),
                           c2.text_input(t("kv_fixed"), value=n(ayar["kom"][g]["sabit"], 2), key=f"kv_sabit_{g}"))
            if mod == "de":
                d1, d2 = st.columns(2)
                kilise = d1.selectbox(t("kv_church"), list(PF.KILISE_ORANLARI), index=PF.KILISE_ORANLARI.index(ayar["kilise"]), key="kv_kilise", format_func=lambda k: t(f"kv_church_{k}"))
                pausch = d2.selectbox(t("kv_pausch"), list(PF.PAUSCH_TUTARLARI), index=PF.PAUSCH_TUTARLARI.index(ayar["pausch"]), key="kv_pausch", format_func=lambda k: t(f"kv_pausch_{k}"))
                st.caption(t("kv_de_note", oran=n(PF.abgeltungsteuer_orani(kilise), 3).rstrip("0").rstrip(",").rstrip("."), kilise=t("kv_de_kilise") if kilise else ""))
                vergi_et = t("kv_tax_personal")
            else:
                kilise, pausch, vergi_et = ayar["kilise"], ayar["pausch"], t("kv_tax")
            vergi_m = st.text_input(vergi_et, value=n(ayar["vergi"], 4).rstrip("0").rstrip(",").rstrip(".") or "0", key="kv_vergi")
            gonder = st.form_submit_button(t("kv_save"), key="kv_kaydet_btn", type="primary")
        if gonder:
            yeni = {"kom": {g: {"oran": PF.sayi_oku(a, L), "sabit": PF.sayi_oku(b, L)} for g, (a, b) in sat_.items()}, "vergi": PF.sayi_oku(vergi_m, L),
                    "mod": mod, "kilise": kilise, "pausch": pausch, "araci": st.session_state.get("kv_araci", "elle")}
            if any(x is None for g in yeni["kom"].values() for x in g.values()) or yeni["vergi"] is None or PF.ayar_temizle(yeni) is None:
                st.error(t("kv_err")); return
            try:
                PF.ayar_kaydet(URL, uid, yeni)
            except Exception:
                st.error(t("acc_err_db")); return
            GIR.kullanici_yenile()
            st.session_state["_kv_ayar"] = PF.ayar_temizle(yeni)
            st.session_state["_pf_ileti"] = t("kv_ok"); st.rerun()


def sayfa_portfolio():
    st.title(t("pf_title"))
    if not KULLANICI:
        return
    uid = KULLANICI["id"]
    st.caption(t("pf_note"))
    ileti = st.session_state.pop("_pf_ileti", None)
    if ileti:
        st.success(ileti)
    try:
        var = c_portfoy_varliklar(URL)
        poz = PF.listele(URL, uid)
    except Exception:
        st.error(t("acc_err_db")); return
    tur_ad = {"CS": "m_stocks", "ETF": "m_etf", "ETC": "m_etc", "ETN": "m_etn", "CRYPTO": "m_crypto", "FX": "page_fx"}
    tur_etiket = lambda k: t(tur_ad.get(k, "")) if k in tur_ad else (k or "")
    bugun = dt.date.today()
    kv = st.session_state.get("_kv_ayar") or PF.ayar_oku(KULLANICI.get("ayar"))             # komisyon ve vergi ayari (varsayilan hepsi 0)

    def hata_goster(kod):
        st.error(t({"adet": "pf_err_qty", "maliyet": "pf_err_cost", "tarih": "pf_err_date", "komisyon": "pf_err_fee"}[kod]))

    pf_komisyon_vergi_ayari(uid, kv)
    AL.bolum(URL, uid, L, c_alarm(URL, uid), {k: TS.kalip_adi({"kalip_key": k, "kalip_ad": b["ad"]}, L) for k, b in KALIPLAR.items() if b["aktif"]},
             {int(i): f"{m} - {str(a)[:50]} ({tur_etiket(tr)})" for i, m, a, tr in zip(var["instrument_id"], var["mnemonic"], var["name"], var["tur"])}, PF.sayi_oku, c_alarm.clear)
    with st.expander(t("pf_add"), expanded=poz.empty):
        if var.empty:
            st.warning(t("no_data"))
        else:
            etiket = {int(i): f"{m} - {str(a)[:50]} ({tur_etiket(tr)})" for i, m, a, tr in zip(var["instrument_id"], var["mnemonic"], var["name"], var["tur"])}
            sec = st.selectbox(t("pf_asset"), list(etiket), index=None, format_func=lambda i: etiket[i], placeholder=t("pf_asset_ph"), key="pf_varlik")
            if sec is None:
                st.caption(t("pf_pick_asset"))
            else:
                v = var[var["instrument_id"] == sec].iloc[0]
                if v["tur"] == "FX":
                    st.caption(t("pf_fx_hint"))
                c1, c2, c3 = st.columns([1, 1, 1])
                tarih = c1.date_input(t("pf_date"), value=bugun, max_value=bugun, format="DD.MM.YYYY", key="pf_tarih")
                adet_m = c2.text_input(t("pf_qty"), value="1", key="pf_adet")
                maliyet_m = c3.text_input(t("pf_cost"), value=n(float(v["price_eur"]), 6 if v["price_eur"] < 0.01 else 4 if v["price_eur"] < 1 else 2), key=f"pf_maliyet_{sec}")
                adet, maliyet = PF.sayi_oku(adet_m, L), PF.sayi_oku(maliyet_m, L)
                oneri = PF.komisyon_hesapla(adet * maliyet, v["tur"], kv) if adet is not None and maliyet is not None else 0.0
                oneri_yaz("pf_kom", oneri)
                k1, k2 = st.columns([1, 2])
                kom_m = k1.text_input(t("pf_fee"), key="pf_kom", help=t("pf_fee_hint"))
                not_ = k2.text_input(t("pf_note_lbl"), max_chars=200, key="pf_not")
                kom = PF.sayi_oku(kom_m, L) if (kom_m or "").strip() else 0.0
                if adet is not None and maliyet is not None:
                    st.caption(t("pf_detected", adet=adet_metni(adet, True) if adet != round(adet) else n(adet, 0), maliyet=fiyat_metni(maliyet), toplam=n(adet * maliyet)))
                    if kom:
                        st.caption(t("pf_fee_total", toplam=n(adet * maliyet + kom), kom=n(kom)))
                if st.button(t("pf_add_btn"), key="pf_ekle_btn"):
                    h = PF.dogrula(adet, maliyet, tarih, komisyon=kom)
                    if h:
                        hata_goster(h)
                    else:
                        try:
                            PF.ekle(URL, uid, sec, adet, maliyet, tarih, not_, komisyon=kom)
                            c_uyari.clear()
                        except Exception:
                            st.error(t("acc_err_db")); return
                        for k in ("pf_varlik", "pf_adet", "pf_not", "pf_kom", "_o_pf_kom", f"pf_maliyet_{sec}"):
                            st.session_state.pop(k, None)
                        st.session_state["_pf_ileti"] = t("pf_ok_added")
                        st.rerun()

    if poz.empty:
        st.info(t("pf_empty")); pf_alt_bolumler(uid, 0.0, 0.0); return
    var, canli_oz = canli_portfoy(var, set(poz["instrument_id"].astype(int)))                    # deger / kar-zarar anlik fiyata gore
    d = PF.degerle(poz, var)
    sk = skorla(d[["instrument_id"]].drop_duplicates())
    d = d.merge(sk[["instrument_id", "skor", "sinyal"]], on="instrument_id", how="left")
    evren, gun = evren_kisisel()
    tr_puan = {}
    kat_idler = evren[evren["instrument_id"].isin(d["instrument_id"])]
    for kat in kat_idler["Kategori"].unique():
        hv = O.havuz(evren, kat, gun)
        tr_puan.update(dict(zip(hv["instrument_id"], hv["_tr"])))
    d["tr_puan"] = d["instrument_id"].map(tr_puan)
    d = yontem_uygula(d)                                                                         # ana sayfada Trend-Risk disinda bir yontem secildiyse sutun onun degerleriyle degisir

    UY.portfoy_goster(L, UYARI, tam=True)
    st.subheader(t("pf_table"))
    canli_notu(canli_oz, "portfoy")
    adet_goster = lambda q: n(q, 0) if q == round(q) else adet_metni(q, True)
    goster = pd.DataFrame({
        t("col_ticker"): d["mnemonic"].fillna("-"), t("col_name"): d["name"].fillna("-"), t("pf_col_type"): d["tur"].map(lambda k: tur_etiket(k) if isinstance(k, str) else "-"),
        t("pf_col_date"): d["purchase_date"].map(dtm), t("pf_col_qty"): d["quantity"].map(adet_goster),
        t("pf_col_cost"): d["unit_cost_eur"].map(fiyat_metni), t("pf_col_now"): d["price_eur"].map(fiyat_metni),
        t("pf_col_value"): d["deger"].map(lambda v: n(v) if v == v else "-"), t("pf_col_pl"): d["kz"].map(lambda v: n(v) if v == v else "-"),
        t("pf_col_plpct"): d["kz_pct"].map(lambda v: pc(v) if v == v else "-"),
        t("bud_col_opt"): d["skor"].map(lambda v: n(v, 1) if v == v else ""), t("bud_col_trs"): d["tr_puan"].map(lambda v: n(v, 1) if v == v else ""),
        t("col_signal"): d["sinyal"].map(sinyal_etiket)})
    sag = ("pf_col_qty", "pf_col_cost", "pf_col_now", "pf_col_value", "pf_col_pl", "pf_col_plpct", "bud_col_opt", "bud_col_trs")
    # Sabit piksel sutun genislikleri: alttaki TOPLAM PORTFOY DEGERI satiri ayni izgarayla sutunlarin hizasina oturur (Turkiye uygulamasindaki yontem)
    pf_gen = (("col_ticker", 70), ("col_name", 150), ("pf_col_type", 60), ("pf_col_date", 85), ("pf_col_qty", 70), ("pf_col_cost", 80), ("pf_col_now", 80), ("pf_col_value", 85),
              ("pf_col_pl", 75), ("pf_col_plpct", 70), ("bud_col_opt", 65), ("bud_col_trs", 70), ("col_signal", 65))
    ayar = {t(k): st.column_config.TextColumn(t(k), alignment="right" if k in sag else "center" if k == "col_signal" else "left", width=w) for k, w in pf_gen}
    sec_i = tablo_sec_ayarli(tablo_goster(goster), "portfoy", ayar, yukseklik=min(380, 35 * (len(goster) + 1) + 3), diger="satis")
    fiyatli = d[d["price_eur"].notna()]
    maliyet_t, deger_t = float(fiyatli["maliyet"].sum()), float(fiyatli["deger"].sum())
    kz_t = deger_t - maliyet_t
    kz_pct_t = (deger_t / maliyet_t - 1) * 100 if maliyet_t > 0 else None
    renk = "#27ae60" if kz_t >= 0 else "#e74c3c"
    hucre = "min-width:0;white-space:nowrap;padding:0 8px;text-align:right;"
    govde = lambda renk_, v, k: f"<b data-k='{k}' style='font-size:14px;color:{renk_};'>{v}</b>"
    ham = [w for _, w in pf_gen]
    ek = lambda f: "33px " + " ".join(f"calc({w}px + {f})" for w in ham)
    esik = 33 + sum(ham) + 2
    izgara = (f"grid-template-columns:{ek(f'max(0px, (100% - {esik}px) / {len(ham)})')};"
              f"grid-template-columns:{ek(f'max(0px, round(down, (100% - {esik}px) / {len(ham)}, 1px))')};")
    # izgara sutunlari: 1 = onay kutusu, sonra veri sutunlari (Kod=2 ... Maliyet=7, Guncel=8, Deger=9, K/Z=10, K/Z %=11)
    st.markdown(
        "<div style='border-top:2px solid #2c3e6b;padding-top:6px;margin-top:-6px;'></div>"
        f"<div style='display:grid;{izgara}padding:2px 0 8px 0;overflow:hidden;'>"
        f"<div style='grid-column:1 / span 5;min-width:0;white-space:nowrap;padding:0 8px;text-align:left;'><b style='font-size:13px;color:#6c7a9c;'>{t('pf_footer_label')}</b></div>"
        f"<div style='grid-column:7;{hucre}'>{govde('#1b2a4a', n(maliyet_t), 'maliyet')}</div>"
        f"<div style='grid-column:9;{hucre}'>{govde('#1b2a4a', n(deger_t), 'deger')}</div>"
        f"<div style='grid-column:10;{hucre}'>{govde(renk, ('+' if kz_t > 0 else '') + n(kz_t), 'kz')}</div>"
        f"<div style='grid-column:11;{hucre}'>{govde(renk, pc(kz_pct_t) + '%' if kz_pct_t is not None else '-', 'kzpct')}</div>"
        "</div>", unsafe_allow_html=True)
    if len(fiyatli) < len(d):
        st.caption(t("pf_no_price"))
    if sec_i is None:
        st.caption(t("pf_pick_hint")); pf_alt_bolumler(uid, float(d["maliyet"].sum()), deger_t); return

    r = d.iloc[sec_i]
    sid = int(r["id"])
    st.markdown("<hr style='border:0;border-top:4px solid #1b2a4a;margin:28px 0 18px 0;'>", unsafe_allow_html=True)
    st.subheader(f"{t('bud_detail')}: {r['mnemonic'] if isinstance(r['mnemonic'], str) else '-'}  -  {str(r['name'])[:60] if isinstance(r['name'], str) else ''}")
    tkr = r["mnemonic"] if isinstance(r["mnemonic"], str) else "-"
    islem = st.session_state.get("pf_islem")
    if islem and islem[1] != sid:                    # baska satir secildi: acik form kapanir
        islem = None; st.session_state.pop("pf_islem", None)
    dugme_satiri = st.container(horizontal=True, gap="small")             # kucuk, sola yasik dugmeler
    with dugme_satiri.popover(t("pf_btn_del", tkr=tkr), width="content"):
        st.caption(t("pf_delete_confirm"))
        if st.button(t("pf_delete_yes"), key=f"pf_sil_{sid}"):
            try:
                PF.sil(URL, uid, sid)
                c_uyari.clear()
            except Exception:
                st.error(t("acc_err_db")); return
            st.session_state.pop("pf_islem", None)
            st.session_state["_pf_ileti"] = t("pf_ok_deleted"); st.rerun()
    if dugme_satiri.button(t("pf_btn_sell", tkr=tkr), key=f"pf_sat_ac_{sid}", type="primary", width="content"):
        st.session_state["pf_islem"] = ("sat", sid); st.rerun()
    if dugme_satiri.button(t("pf_btn_edit", tkr=tkr), key=f"pf_duz_ac_{sid}", width="content"):
        st.session_state["pf_islem"] = ("duzelt", sid); st.rerun()

    if islem and islem[0] == "duzelt":
        with st.form(f"pf_duzelt_{sid}"):
            e1, e2, e3 = st.columns(3)
            e_tarih = e1.date_input(t("pf_date"), value=r["purchase_date"], max_value=bugun, format="DD.MM.YYYY")
            e_adet = e2.text_input(t("pf_qty"), value=adet_goster(r["quantity"]))
            e_mal = e3.text_input(t("pf_cost"), value=fiyat_metni(r["unit_cost_eur"]))
            e4, e5 = st.columns([1, 2])
            e_kom = e4.text_input(t("pf_fee"), value=n(float(r["fee_eur"]) if r["fee_eur"] == r["fee_eur"] else 0.0, 2))
            e_not = e5.text_input(t("pf_note_lbl"), value=r["note"] if isinstance(r["note"], str) else "", max_chars=200)
            fd = st.container(horizontal=True, gap="small")
            kaydet = fd.form_submit_button(t("pf_save"), key="pf_kaydet_btn", type="primary", width="content")
            vazgec = fd.form_submit_button(t("pf_cancel"), key="pf_duz_vazgec", width="content")
        if vazgec:
            st.session_state.pop("pf_islem", None); st.rerun()
        if kaydet:
            a_, m_ = PF.sayi_oku(e_adet, L), PF.sayi_oku(e_mal, L)
            k_ = PF.sayi_oku(e_kom, L) if (e_kom or "").strip() else 0.0
            h = PF.dogrula(a_, m_, e_tarih, komisyon=k_)
            if h:
                hata_goster(h)
            else:
                try:
                    bulundu = PF.guncelle(URL, uid, sid, a_, m_, e_tarih, e_not, komisyon=k_)
                except Exception:
                    st.error(t("acc_err_db")); return
                if bulundu:
                    st.session_state.pop("pf_islem", None)
                    st.session_state["_pf_ileti"] = t("pf_ok_saved"); st.rerun()
                st.error(t("pf_err_notfound"))

    if islem and islem[0] == "sat":
        st.markdown(f"**{t('sell_title', tkr=tkr)}**")
        st.caption(t("sell_hint"))
        eldeki = float(r["quantity"])
        gf = r["price_eur"] if r["price_eur"] == r["price_eur"] else None
        s1, s2, s3 = st.columns(3)
        s_tarih = s1.date_input(t("sell_date"), value=bugun, min_value=r["purchase_date"], max_value=bugun, format="DD.MM.YYYY", key=f"sat_tarih_{sid}")
        s_adet_m = s2.text_input(t("sell_qty", eldeki=adet_goster(eldeki)), value=adet_goster(eldeki), key=f"sat_adet_{sid}")
        s_fiyat_m = s3.text_input(t("sell_price"), value=fiyat_metni(gf) if gf is not None else "", key=f"sat_fiyat_{sid}")
        s_adet, s_fiyat = PF.sayi_oku(s_adet_m, L), PF.sayi_oku(s_fiyat_m, L)
        gecerli_as = s_adet is not None and s_fiyat is not None and s_adet > 0 and s_fiyat >= 0
        alis_pay = PF.alis_komisyon_payi(float(r["fee_eur"]) if r["fee_eur"] == r["fee_eur"] else 0.0, s_adet, eldeki) if gecerli_as else 0.0
        oneri_yaz(f"sat_kom_{sid}", PF.komisyon_hesapla(s_adet * s_fiyat, r["tur"], kv) if gecerli_as else 0.0)
        s4, s5, s6 = st.columns(3)
        s_kom_m = s4.text_input(t("sell_fee"), key=f"sat_kom_{sid}")
        s_kom = PF.sayi_oku(s_kom_m, L)
        brut_on = PF.satis_hesapla(s_adet, float(r["unit_cost_eur"]), s_fiyat, 0.0, 0.0)[0] if gecerli_as else 0.0
        ver_oneri, ver_neden = PF.vergi_profil_oner(kv, r["tur"], brut_on, alis_pay, s_kom or 0.0, r["purchase_date"], s_tarih, PF.satislar(URL, uid)) if gecerli_as else (0.0, None)
        oneri_yaz(f"sat_ver_{sid}", ver_oneri)
        s_ver_m = s5.text_input(t("sell_tax"), key=f"sat_ver_{sid}", help=t("pf_fee_hint"))
        s_not = s6.text_input(t("sell_note"), max_chars=200, key=f"sat_not_{sid}")
        s_ver = PF.sayi_oku(s_ver_m, L)
        if ver_neden:
            st.caption(t({"serbest": "sell_tax_free", "bilinmiyor": "sell_tax_unknown", "kisisel": "sell_tax_personal" if kv["vergi"] > 0 else "sell_tax_personal0"}[ver_neden]))
        hata = PF.satis_dogrula(s_adet, s_fiyat, s_tarih, s_kom, s_ver, eldeki, r["purchase_date"])
        if hata is None:
            brut, net_, _a, _s = PF.satis_hesapla(s_adet, float(r["unit_cost_eur"]), s_fiyat, s_kom, s_ver, alis_pay)
            if alis_pay > 0:
                st.caption(t("sell_preview_bf", brut=n(brut), bf=n(alis_pay), fee=n(s_kom), tax=n(s_ver), net=n(net_)))
            else:
                st.caption(t("sell_preview", brut=n(brut), fee=n(s_kom), tax=n(s_ver), net=n(net_)))
        kd = st.container(horizontal=True, gap="small")
        if kd.button(t("sell_confirm"), key=f"sat_onay_{sid}", type="primary", width="content"):
            if hata:
                st.error(t({"adet": "sell_err_qty", "fiyat": "sell_err_price", "tarih": "sell_err_date", "komisyon": "sell_err_fee", "vergi": "sell_err_tax"}[hata]))
            else:
                try:
                    sonuc = PF.sat(URL, uid, sid, s_adet, s_fiyat, s_tarih, s_kom, s_ver, s_not,
                                   {"mnemonic": r["mnemonic"] if isinstance(r["mnemonic"], str) else None, "name": r["name"] if isinstance(r["name"], str) else None, "tur": r["tur"] if isinstance(r["tur"], str) else None})
                except Exception:
                    st.error(t("acc_err_db")); return
                if sonuc["ok"]:
                    c_uyari.clear()
                    st.session_state.pop("pf_islem", None); secim_temizle("portfoy")
                    for k_ in (f"sat_kom_{sid}", f"sat_ver_{sid}", f"_o_sat_kom_{sid}", f"_o_sat_ver_{sid}"):
                        st.session_state.pop(k_, None)
                    st.session_state["_pf_ileti"] = t("sell_ok", net=n(sonuc["net"])); st.rerun()
                st.error(t("pf_err_notfound") if sonuc["hata"] == "bulunamadi" else t({"adet": "sell_err_qty", "fiyat": "sell_err_price", "tarih": "sell_err_date", "komisyon": "sell_err_fee", "vergi": "sell_err_tax"}[sonuc["hata"]]))
        if kd.button(t("pf_cancel"), key=f"sat_vazgec_{sid}", width="content"):
            st.session_state.pop("pf_islem", None); st.rerun()

    if isinstance(r["mnemonic"], str):
        iid = int(r["instrument_id"])
        fx = r["tur"] == "FX"
        skor_paneli(skorla(pd.DataFrame({"instrument_id": [iid]})).iloc[0], ondalik=4 if fx else None)
        if fx:
            mum_paneli(iid, DV.para_kodu(r["mnemonic"]), "pf", f"{r['name']} ({r['mnemonic']})", yahoo=DV.yahoo_sembol(r["mnemonic"]), ters=True)
        else:
            mum_paneli(iid, "EUR", "pf", f"{r['name']} ({r['mnemonic']})")
    pf_alt_bolumler(uid, float(d["maliyet"].sum()), deger_t)


st.session_state.setdefault("_strateji_sec", etkin_strateji())                               # varlik sayfalari ana sayfada secilen yontemi kullanir
veri_surumu_denetle()                                                                              # yeni fiyat / skor yazildiysa buyuk listeler yenilenir
OLAYLAR, KALIPLAR = c_olay(URL, KULLANICI["id"]) if KULLANICI else ([], {})                       # haber olaylari ve kullanicinin KENDI kalip ayarlari
ETKI, _uygulanan = TS.etki(OLAYLAR, KALIPLAR)
if KULLANICI:
    UYARI = c_uyari(URL, KULLANICI["id"])
    UYARI_ETKI = UY.etki(UYARI["uyarilar"])
if KULLANICI and not UY.pencere(URL, KULLANICI["id"], L, UYARI["uyarilar"], c_uyari.clear):        # sayfadan ONCE: uzun suren sayfa pencereyi geciktirmesin. Bir calismada tek pencere: BaFin karari onceliklidir
    TS.pencere(URL, KULLANICI["id"], L, OLAYLAR, KALIPLAR, c_olay.clear)
if ETKI:
    st.info(t("ev_banner", l="; ".join(f"{TS.kalip_adi(o_, L)} ({t('ev_pow_' + o_['guc'])})" for o_ in _uygulanan), p=TS.puan_metni(ETKI, L)))
if YONETICI and sayfa != "admin" and denetim_uyarisi(c_denetim(URL)):                      # yalniz yoneticiye: fiyat kapsami dustu ya da denetim gecikti
    st.warning(denetim_uyarisi(c_denetim(URL)))
if UYARI_ETKI:
    st.info(t("ba_banner", l=", ".join(sorted({str(m_) for a_ in UYARI["uyarilar"] for i_, m_, _n in a_.get("hisseler", []) if i_ in UYARI_ETKI}))))
if sayfa != "portfolio":
    UY.portfoy_goster(L, UYARI)
if KULLANICI:
    AL.yeni_kutusu(URL, KULLANICI["id"], L, c_alarm(URL, KULLANICI["id"]), c_alarm.clear)
BUTCE = butce_girisleri() if sayfa == "home" else (0, "Orta", 10, "trend_risk")
{"home": sayfa_home, "stocks": sayfa_stocks, "funds": sayfa_funds, "metals": sayfa_metals, "crypto": sayfa_crypto, "dividends": sayfa_dividends, "ipo": sayfa_ipo, "news": sayfa_news, "fx": sayfa_fx, "settings": sayfa_settings, "portfolio": sayfa_portfolio, "sim": sayfa_sim, "admin": sayfa_admin}[sayfa]()

if YONETICI:                                   # Turkiye uygulamasindaki gibi: kenar cubugunun en altinda Admin Paneli dugmesi
    with st.sidebar:
        st.divider()
        if st.button(I.t("page_admin", L), width="stretch", key="admin_ac_btn", type="primary" if sayfa == "admin" else "secondary"):
            st.session_state["admin_ac"] = True
            st.rerun()
GIR.cikis_dugmesi(L)

"""TrendSurf Optima - Almanya (Faz 1 ekrani). Turkce / Almanca / Ingilizce. Veriyi yalniz okur (Neon, NEON_DB_URL).
Calistirma: streamlit run app.py  (Streamlit Cloud: Secrets'a NEON_DB_URL ekleyin)."""
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import de_i18n as I
import de_tema as T
import de_veri as V

st.set_page_config(page_title="TrendSurf Optima - DE", page_icon="favicon.png", layout="wide", initial_sidebar_state="expanded")
st.markdown(T.CSS, unsafe_allow_html=True)

SAYFALAR = ["home", "stocks", "funds", "fx", "health", "help"]
DONEMLER = {"p_1m": 30, "p_3m": 90, "p_6m": 180, "p_1y": 365, "p_5y": 1825, "p_max": 3700}


def _url():
    try:
        u = st.secrets.get("NEON_DB_URL", "")
    except Exception:
        u = ""
    return u or os.environ.get("NEON_DB_URL", "")


URL = _url()


@st.cache_data(ttl=600, show_spinner=False)
def c_ozet(u): return V.ozet(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_hisseler(u): return V.hisseler(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_fonlar(u): return V.fonlar(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_fiyat(u, i, gun): return V.fiyat_gecmisi(u, i, gun)
@st.cache_data(ttl=1800, show_spinner=False)
def c_temel(u, i): return V.temel_gecmisi(u, i)
@st.cache_data(ttl=1800, show_spinner=False)
def c_temettu(u, i): return V.temettuler(u, i)
@st.cache_data(ttl=600, show_spinner=False)
def c_kurlar(u): return V.kurlar(u)
@st.cache_data(ttl=600, show_spinner=False)
def c_kur_gecmis(u, p, gun): return V.kur_gecmisi(u, p, gun)
@st.cache_data(ttl=1800, show_spinner=False)
def c_saglik(u): return V.saglik(u)


# ---------------------------------------------------------------- dil ve kenar cubugu
if "dil" not in st.session_state:
    q = st.query_params.get("dil", "tr")
    st.session_state["dil"] = q if q in I.DILLER else "tr"

with st.sidebar:
    if os.path.exists("logo.png"):
        st.image("logo.png", width=150)
    st.selectbox(I.t("language", st.session_state["dil"]), I.DILLER, key="dil", format_func=lambda k: I.DIL_ADI[k])
    L = st.session_state["dil"]
    st.query_params["dil"] = L
    st.divider()
    sayfa = st.radio(I.t("nav", L), SAYFALAR, format_func=lambda k: I.t("page_" + k, L), label_visibility="collapsed")


def t(k, **kw): return I.t(k, L, **kw)
def n(x, d=2): return I.sayi(x, d, L)
def pc(x, d=2): return I.yuzde(x, d, L)
def dtm(x): return I.tarih(x, L)


if os.environ.get("EKRAN_DEMO") == "1":
    st.markdown(f"<div class='demo-banner'>{t('demo_banner')}</div>", unsafe_allow_html=True)
if not URL:
    st.error(t("db_error")); st.stop()


# ---------------------------------------------------------------- ortak bilesenler
def kalite_metni(r):
    if r["reliable"]:
        return t("q_ok")
    p = []
    if r["adr_suspect"]: p.append(t("q_adr"))
    if r["stale_price"]: p.append(t("q_stale"))
    if r["multi_class_suspect"]: p.append(t("q_multi"))
    if r["eksik_temel"]: p.append(t("q_nodata"))
    return ", ".join(p) or "-"


def fiyat_grafigi(iid, para, anahtar):
    secim = st.radio(t("period"), list(DONEMLER), index=3, horizontal=True, format_func=t, key="per_" + anahtar)
    g = c_fiyat(URL, int(iid), DONEMLER[secim])
    if g.empty:
        st.info(t("no_data")); return
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.03)
    fig.add_trace(go.Scatter(x=g["d"], y=g["close"], mode="lines", name=t("chart_price"), line=dict(color=T.RENK_CIZGI, width=1.8)), row=1, col=1)
    fig.add_trace(go.Bar(x=g["d"], y=g["volume"], name=t("chart_volume"), marker_color=T.RENK_HACIM), row=2, col=1)
    fig.update_layout(height=430, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, paper_bgcolor="#f0f4f8", plot_bgcolor="#ffffff",
                      hovermode="x unified")
    st.plotly_chart(fig, width="stretch", key="fig_" + anahtar)
    st.caption(t("ccy_price", c=para))


def tablo_sec(df_gosterim, anahtar):
    olay = st.dataframe(df_gosterim, hide_index=True, width="stretch", height=380, on_select="rerun",
                        selection_mode="single-row", key="tbl_" + anahtar)
    satirlar = olay.selection.rows if olay and olay.selection else []
    return satirlar[0] if satirlar else None


# ---------------------------------------------------------------- sayfalar
def sayfa_home():
    st.title(t("home_title"))
    o = c_ozet(URL)
    a = st.columns(5)
    for c, (k, key) in zip(a, [("toplam", "m_total"), ("hisse", "m_stocks"), ("etf", "m_etf"), ("etc", "m_etc"), ("etn", "m_etn")]):
        c.metric(t(key), n(o[k], 0))
    h = c_hisseler(URL)
    b = st.columns(4)
    b[0].metric(t("m_priced"), n(len(h), 0))
    b[1].metric(t("m_reliable"), n(int(h["reliable"].sum()) if not h.empty else 0, 0))
    b[2].metric(t("m_last_price"), dtm(o["son_fiyat"]))
    b[3].metric(t("m_last_fx"), dtm(o["son_kur"]))
    if not h.empty:
        son = h["price_date"].max()
        gh = h[h["reliable"] & (h["price_date"] == son) & h["d1"].notna()]
        sol, sag = st.columns(2)
        for kol, baslik, df in ((sol, "movers_up", gh.nlargest(8, "d1")), (sag, "movers_down", gh.nsmallest(8, "d1"))):
            with kol:
                st.subheader(t(baslik))
                st.dataframe(pd.DataFrame({t("col_ticker"): df["mnemonic"], t("col_name"): df["name"], t("col_price"): df["price_eur"].map(lambda v: n(v)),
                                           t("col_d1"): df["d1"].map(pc)}), hide_index=True, width="stretch")
    st.caption(t("home_note"))


def sayfa_stocks():
    st.title(t("stocks_title"))
    h = c_hisseler(URL)
    if h.empty:
        st.warning(t("no_data")); return
    f1, f2, f3 = st.columns([3, 2, 2])
    ara = f1.text_input(t("search"))
    sadece = f2.checkbox(t("only_reliable"), value=True)
    min_mc = f3.number_input(t("min_mcap"), min_value=0, value=0, step=100)
    g1, g2, g3, g4 = st.columns(4)
    pe_a = g1.slider(t("pe_range"), 0.0, 200.0, (0.0, 200.0), format="%.0f")
    pb_a = g2.slider(t("pb_range"), 0.0, 100.0, (0.0, 100.0), format="%.0f")
    sir_secenek = {"mcap_eur": t("col_mcap"), "pe": t("col_pe"), "pb": t("col_pb"), "d1": t("col_d1"), "m1": t("col_m1"), "y1": t("col_y1"), "name": t("col_name")}
    sir = g3.selectbox(t("sort_by"), list(sir_secenek), format_func=lambda k: sir_secenek[k])
    azalan = g4.checkbox(t("descending"), value=True)
    d = h.copy()
    if sadece: d = d[d["reliable"]]
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    if min_mc: d = d[d["mcap_eur"].fillna(0) >= min_mc * 1e6]
    if pe_a != (0.0, 200.0): d = d[d["pe"].between(*pe_a)]
    if pb_a != (0.0, 100.0): d = d[d["pb"].between(*pb_a)]
    d = d.sort_values(sir, ascending=not azalan, na_position="last", kind="stable").reset_index(drop=True)
    st.caption(t("rows_shown", n=n(len(d), 0), total=n(len(h), 0)) + "  |  " + t("pick_hint"))
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], t("col_price"): d["price_eur"].map(lambda v: n(v)),
                           t("col_mcap"): (d["mcap_eur"] / 1e6).map(lambda v: n(v, 0)), t("col_pe"): d["pe"].map(lambda v: n(v, 1)), t("col_pb"): d["pb"].map(lambda v: n(v, 2)),
                           t("col_d1"): d["d1"].map(pc), t("col_m1"): d["m1"].map(pc), t("col_y1"): d["y1"].map(pc),
                           t("col_quality"): d.apply(kalite_metni, axis=1)})
    sec = tablo_sec(goster, "stocks")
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
    fiyat_grafigi(r["instrument_id"], r["price_currency"], "stocks")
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
    f = c_fonlar(URL)
    if f.empty:
        st.warning(t("no_data")); return
    c1, c2 = st.columns([3, 2])
    ara = c1.text_input(t("search"), key="fon_ara")
    turler = c2.multiselect(t("funds_type"), list(V.FON_TURLERI), default=list(V.FON_TURLERI))
    d = f[f["tur"].isin(turler)]
    if ara:
        a = ara.strip().lower()
        d = d[d["name"].str.lower().str.contains(a, regex=False) | d["mnemonic"].fillna("").str.lower().str.contains(a, regex=False) | d["isin"].str.lower().str.contains(a, regex=False)]
    d = d.reset_index(drop=True)
    st.caption(t("funds_note") + "  |  " + t("rows_shown", n=n(len(d), 0), total=n(len(f), 0)))
    goster = pd.DataFrame({t("col_ticker"): d["mnemonic"], t("col_name"): d["name"], t("col_isin"): d["isin"], t("col_type"): d["tur"], t("col_currency"): d["currency"],
                           t("col_price"): d["price_raw"].map(lambda v: n(v)), t("col_d1"): d["d1"].map(pc), t("col_date"): d["price_date"].map(dtm)})
    sec = tablo_sec(goster, "funds")
    if sec is not None:
        r = d.iloc[sec]
        st.subheader(f"{t('detail')}: {r['name']}")
        if pd.isna(r["price_date"]):
            st.info(t("no_data"))
        else:
            fiyat_grafigi(r["instrument_id"], r["currency"], "funds")


def sayfa_fx():
    st.title(t("fx_title"))
    k = c_kurlar(URL)
    if k.empty:
        st.warning(t("no_data")); return
    k = k.assign(degisim=(k["rate"] / k["lag_rate"] - 1) * 100)
    st.dataframe(pd.DataFrame({t("fx_pick"): k["currency"], t("col_rate"): k["rate"].map(lambda v: n(v, 4)), t("col_change"): k["degisim"].map(pc), t("col_date"): k["d"].map(dtm)}),
                 hide_index=True, width="stretch")
    p = st.selectbox(t("fx_pick"), list(k["currency"]), index=list(k["currency"]).index("USD") if "USD" in set(k["currency"]) else 0)
    secim = st.radio(t("period"), list(DONEMLER), index=3, horizontal=True, format_func=t, key="per_fx")
    g = c_kur_gecmis(URL, p, DONEMLER[secim])
    if not g.empty:
        fig = go.Figure(go.Scatter(x=g["d"], y=g["rate"], mode="lines", line=dict(color=T.RENK_CIZGI, width=1.8)))
        fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="#f0f4f8", plot_bgcolor="#ffffff", hovermode="x unified")
        st.plotly_chart(fig, width="stretch", key="fig_fx")
    st.caption(t("fx_note"))


def sayfa_health():
    st.title(t("health_title"))
    s = c_saglik(URL)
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


def sayfa_help():
    st.title(t("help_title"))
    st.markdown(t("help_body"))


{"home": sayfa_home, "stocks": sayfa_stocks, "funds": sayfa_funds, "fx": sayfa_fx, "health": sayfa_health, "help": sayfa_help}[sayfa]()

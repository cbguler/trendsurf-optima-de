"""Faz 1 ekran - gorunum: Turkiye uygulamasiyla ayni renk paleti (acik zemin #f0f4f8, kenar cubugu #d0e4ff, lacivert #1b2a4a)."""

CSS = """<style>
.stApp,[data-testid="stAppViewContainer"],.main,.block-container{background:#f0f4f8!important;}
.block-container{padding-top:4rem!important;}
[data-testid="stSidebar"]{background:#d0e4ff!important;border-right:1px solid #e0eeff!important;}
[data-testid="stSidebar"] small,[data-testid="stSidebar"] label,[data-testid="stSidebar"] p{color:#1b2a4a!important;}
[data-testid="stSidebar"] hr{border-color:#e0eeff!important;}
.block-container span,.block-container label,.block-container p,.block-container li{color:#1b2a4a;}
h1,h2,h3,h4{color:#1b2a4a!important;font-weight:700!important;}
h1{font-size:26px!important;} h2{font-size:20px!important;} h3{font-size:16px!important;}
[data-testid="metric-container"],[data-testid="stMetric"]{background:#fff!important;border:1px solid #c8d6e8!important;border-radius:8px!important;padding:10px 14px!important;}
[data-testid="stMetricLabel"] p{color:#4a5a7a!important;font-size:12px!important;font-weight:600!important;}
[data-testid="stMetricValue"]{color:#1b2a4a!important;font-size:22px!important;font-weight:800!important;}
[data-testid="stDataFrame"]{background:#fff!important;border-radius:8px!important;}
.stButton>button,[data-testid="stFormSubmitButton"]>button{background:#1b2a4a!important;color:#fff!important;border:none!important;border-radius:6px!important;font-weight:700!important;}
.stButton>button *,[data-testid="stFormSubmitButton"]>button *{color:#fff!important;}
.stButton>button:disabled,[data-testid="stFormSubmitButton"]>button:disabled{background:#8c97ac!important;opacity:.55!important;}
.sinyal-kutu{background:#fff;border:1px solid #c8d6e8;border-radius:8px;padding:10px 14px;}
.sinyal-etiket{color:#4a5a7a;font-size:12px;font-weight:600;}
.sinyal-deger{font-size:20px;font-weight:800;line-height:1.5;}
[data-tag],[data-tag] span,[data-tag] button,[data-tag] svg,.block-container [data-tag] span{color:#fff!important;}
[data-tag] path{stroke:#fff!important;}
.demo-banner{background:#8a5e00;color:#fff;padding:6px 12px;border-radius:6px;font-weight:700;margin-bottom:10px;}
.demo-banner *{color:#fff!important;}
[class*="st-key-ciz_kutular_"]{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));grid-auto-rows:1fr;gap:8px!important;}
@media (max-width:640px){[class*="st-key-ciz_kutular_"]{grid-template-columns:1fr 1fr;}}
[class*="st-key-ciz_kutular_"]>div,[class*="st-key-ciz_kutular_"]>div>div,[class*="st-key-ciz_kutular_"] [data-testid="stCheckbox"]{width:100%!important;height:100%;}
[class*="st-key-ciz_kutular_"] [data-testid="stCheckbox"] label{width:100%;height:100%;min-height:46px;box-sizing:border-box;display:flex;align-items:center;margin:0;padding:6px 12px;background:#fff;border:1px solid #c8d6e8;border-radius:6px;cursor:pointer;}
[class*="st-key-ciz_kutular_"] [data-testid="stCheckbox"] label:hover{border-color:#1b2a4a;}
[class*="st-key-ciz_kutular_"] [data-testid="stCheckbox"] label:has(input:checked){background:#e3ecfa;border-color:#1b2a4a;}
</style>"""

RENK_CIZGI = "#2c3e6b"
RENK_HACIM = "#9db4d8"
RENK_HACIM_ARTI = "#3b7dd8"      # hacim cubugu: yukselen gun (kapanis >= acilis), Turkiye uygulamasiyla ayni
RENK_HACIM_EKSI = "#1b2a4a"      # dusen gun (lacivert)
RENK_ARTI = "#1a7a3a"
RENK_EKSI = "#b71c1c"

# Kenar cubugu gizleme/acma dugmeleri (Turkiye uygulamasindaki gibi): kapaliyken acma oku sabit konumda her zaman erisilebilir;
# acikken kapatma dugmesi hep gorunur (Streamlit varsayilanda yalniz fare ustundeyken gosterir). Eski ve yeni Streamlit test kimlikleri birlikte.
CSS_KENAR = """<style>
[data-testid="collapsedControl"],[data-testid="stSidebarCollapsedControl"],[data-testid="stExpandSidebarButton"]{
    position:fixed!important; top:8px!important; left:8px!important; z-index:999999!important;
    background:#ffffffcc!important; border-radius:8px!important; visibility:visible!important; opacity:1!important;}
[data-testid="stSidebarCollapseButton"],[data-testid="stSidebarHeader"] button,[data-testid="stSidebarCollapseButton"] button{
    visibility:visible!important; opacity:1!important;}
[data-stale="true"],[data-testid="stSidebar"][data-stale="true"],[data-testid="stAppViewContainer"][data-stale="true"]{opacity:1!important;filter:none!important;transition:none!important;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:0.35rem!important;}
[data-testid="stSidebar"] hr{margin:0.6rem 0!important;}
</style>"""


CSS_OTO_GIZLE = """<style>
@media (min-width: 769px){
[data-testid="stSidebar"]{min-width:10px!important;max-width:10px!important;overflow:hidden!important;transition:min-width 0.22s ease,max-width 0.22s ease;}
[data-testid="stSidebar"]:hover{min-width:300px!important;max-width:300px!important;overflow:visible!important;}
}
</style>"""


def hacim_renkleri(referans, kapanis):
    """Hacim cubuklari icin renk listesi: kapanis >= referans (mum icin acilis, cizgi grafikte onceki kapanis) ise mavi, dusukse lacivert; veri bos/eksikse mavi."""
    cikti = []
    for r, k in zip(referans, kapanis):
        try:
            dusen = float(k) < float(r)
        except (TypeError, ValueError):
            dusen = False
        cikti.append(RENK_HACIM_EKSI if dusen else RENK_HACIM_ARTI)
    return cikti

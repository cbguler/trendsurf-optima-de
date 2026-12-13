"""Dil secimi: yan yana bayrak dugmeleri (Alman, Ingiliz, Turk). Bayraklar emoji degil, CSS ile dugme arka plani olan satir ici SVG'dir
(Windows'ta bayrak emojileri ulke kodu olarak gorunur; ayrica projede emoji kullanilmaz)."""
from urllib.parse import quote

import streamlit as st

import de_i18n as I

SIRA = ["de", "en", "tr"]            # soldan saga: Alman, Ingiliz, Turk
ETIKET = {"de": "Deutsch", "en": "English", "tr": "Türkçe"}

_SVG = {
    "de": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 5 3"><rect width="5" height="3" fill="#FFCE00"/>'
          '<rect width="5" height="2" fill="#DD0000"/><rect width="5" height="1" fill="#000"/></svg>',
    "en": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 30"><clipPath id="s"><path d="M0,0 v30 h60 v-30 z"/></clipPath>'
          '<clipPath id="t"><path d="M30,15 h30 v15 z v15 h-30 z h-30 v-15 z v-15 h30 z"/></clipPath>'
          '<g clip-path="url(#s)"><path d="M0,0 v30 h60 v-30 z" fill="#012169"/><path d="M0,0 L60,30 M60,0 L0,30" stroke="#fff" stroke-width="6"/>'
          '<path d="M0,0 L60,30 M60,0 L0,30" clip-path="url(#t)" stroke="#C8102E" stroke-width="4"/>'
          '<path d="M30,0 v30 M0,15 h60" stroke="#fff" stroke-width="10"/><path d="M30,0 v30 M0,15 h60" stroke="#C8102E" stroke-width="6"/></g></svg>',
    # Turk bayragi: 3:2; hilal dis daire r=200 (merkez 425), ic daire r=160 (merkez 475); yildiz merkezi 583,334, dis yaricap 100, bir ucu hilale bakar
    "tr": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 800"><rect width="1200" height="800" fill="#E30A17"/>'
          '<circle cx="425" cy="400" r="200" fill="#fff"/><circle cx="475" cy="400" r="160" fill="#E30A17"/>'
          '<polygon fill="#fff" points="@YILDIZ@"/></svg>',
}


def _yildiz(cx=583.334, cy=400.0, R=100.0):
    import math
    r = R * math.sin(math.radians(18)) / math.sin(math.radians(126))      # bbes kollu duzgun yildizin ic yaricapi
    pts = []
    for i in range(10):
        a = math.radians(180 + i * 36)                                      # ilk uc sola (hilale) bakar
        rr = R if i % 2 == 0 else r
        pts.append(f"{cx + rr * math.cos(a):.2f},{cy + rr * math.sin(a):.2f}")
    return " ".join(pts)


_SVG["tr"] = _SVG["tr"].replace("@YILDIZ@", _yildiz())


def _uri(k):
    return "data:image/svg+xml;utf8," + quote(_SVG[k], safe="")


def _css(secili):
    kural = []
    for k in SIRA:
        kural.append(
            f"[data-testid=\"stSidebar\"] .st-key-bayrak_{k} button{{background-color:#fff!important;background-image:url('{_uri(k)}')!important;"
            f"background-size:cover!important;background-position:center!important;background-repeat:no-repeat!important;"
            f"height:19px!important;min-height:19px!important;padding:0!important;width:35px!important;min-width:35px!important;border:1px solid #8aa5cf!important;"
            f"border-radius:5px!important;font-size:0!important;opacity:{1 if k == secili else .55};}}"
            f"[data-testid=\"stSidebar\"] .st-key-bayrak_{k} button:hover{{opacity:1;border-color:#1b2a4a!important;}}"
            f"[data-testid=\"stSidebar\"] .st-key-bayrak_{k} button *{{font-size:0!important;color:transparent!important;}}"
        )
    kural.append("[data-testid=\"stSidebar\"] .st-key-bayrak_satir [data-testid=\"stHorizontalBlock\"]{justify-content:center!important;gap:12px!important;}"
                 "[data-testid=\"stSidebar\"] .st-key-bayrak_satir [data-testid=\"stColumn\"]{flex:0 0 35px!important;width:35px!important;min-width:35px!important;}")
    kural.append("[data-testid=\"stSidebar\"] [class*=\"st-key-bayrak_\"]:not([class*=\"dugme\"]){align-items:center!important;}")
    kural.append(f"[data-testid=\"stSidebar\"] .st-key-bayrak_{secili} button{{outline:2px solid #1b2a4a;outline-offset:1px;border-color:#1b2a4a!important;}}")
    return "<style>" + "".join(kural) + "</style>"


def _sec(k):
    st.session_state["dil"] = k


def goster():
    """Kenar cubugunda yan yana uc bayrak; tiklanan bayragin dili 'dil' oturum anahtarina yazilir."""
    secili = st.session_state.get("dil", "tr")
    st.markdown(_css(secili), unsafe_allow_html=True)
    st.markdown(f"<div style='text-align:center;color:#5b6b8a;font-size:.85rem;margin-bottom:2px'>{I.t('language', secili)}</div>", unsafe_allow_html=True)
    with st.container(key="bayrak_satir"):
        for kolon, k in zip(st.columns(len(SIRA), gap="small"), SIRA):
            with kolon:
                with st.container(key=f"bayrak_{k}"):
                    st.button(ETIKET[k], key=f"bayrak_dugme_{k}", on_click=_sec, args=(k,))

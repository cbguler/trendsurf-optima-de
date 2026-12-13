"""Kenar cubugu logosu: sayfa ilk acilisinda animasyonlu logo (logo_anim.webp, 10 sn'lik klip, dosyada 3 dongu) oynar;
sure dolunca normal logoya (logo.png) gecilir. Gecis sunucu tarafinda zamana baglidir (st.fragment run_every): oturum basladiktan sonra
SURE saniye sonra animasyon yerine duragan logo cizilir. Animasyon dosyasi yoksa dogrudan normal logo."""
import os
import time

import streamlit as st

ANIM = "logo_anim.webp"
LOGO = "logo.png"
SURE = 33          # 3 dongu x 10 sn + tarayicinin dosyayi indirme payi


@st.cache_resource(show_spinner=False)
def _anim_html():
    """st.image animasyonlu WebP'yi PNG'ye cevirir (animasyon kaybolur); bu yuzden dogrudan <img> + base64 kullanilir (yalniz ilk SURE saniyede gonderilir)."""
    import base64
    with open(ANIM, "rb") as f:
        b = base64.b64encode(f.read()).decode("ascii")
    return f'<img src="data:image/webp;base64,{b}" width="230" style="border-radius:8px;display:block;margin-bottom:12px;">'


def _normal():
    if os.path.exists(LOGO):
        st.image(LOGO, width=150)


def goster():
    t0 = st.session_state.setdefault("_logo_t0", time.time())
    gecen = time.time() - t0
    if not os.path.exists(ANIM) or gecen >= SURE:
        _normal(); return

    @st.fragment(run_every=SURE - gecen + 0.5)
    def _kare():
        if time.time() - t0 < SURE:
            st.markdown(_anim_html(), unsafe_allow_html=True)
        else:
            _normal()
    _kare()

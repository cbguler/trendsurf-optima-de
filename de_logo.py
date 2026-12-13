"""Kenar cubugu logosu: sayfa ilk acilisinda animasyonlu logo (logo_anim.webp, 10 sn'lik klip, dosyada 3 dongu) oynar, ardindan normal logoya (logo.png)
YUMUSAK gecis (capraz solma) yapilir. Gecis tarayicida CSS ile yurur (iki gorsel ayni kutuda ust uste: animasyon solar, normal logo belirir); boylece
sunucudan gelecek bir degisimle atlama/cakisma olmaz. SURE saniye sonra sunucu ayni kutu geometrisiyle yalniz normal logoyu cizer (gorunur bir degisiklik yok)
ve animasyon verisi artik gonderilmez. Animasyon dosyasi yoksa dogrudan normal logo."""
import base64
import io
import os
import time

import streamlit as st

ANIM = "logo_anim.webp"
LOGO = "logo.png"
DONGU_SN = 30      # dosyada 3 dongu x 10 sn
# Iki kompozisyon farkli (animasyon 16:9, logo daha dik): ust uste cakisirsa "hayalet" gorunur. Bu yuzden once animasyon solar (son dongunun yerlesmis son saniyesi),
# normal logo animasyon neredeyse kaybolunca belirir; yalniz kisa bir ortak an vardir.
CIK_SN, CIK_BAS = 1.3, DONGU_SN - 1.4       # animasyon: 28.6 - 29.9 sn
GIR_SN, GIR_BAS = 1.6, DONGU_SN - 0.4       # normal logo: 29.6 - 31.2 sn
SURE = DONGU_SN + 6  # bu saniyeden sonra sunucu yalniz normal logoyu cizer (solma bitmis olur)

_CSS = """<style>
.tl-kutu{position:relative;width:230px;height:134px;margin:0 0 12px 0;}
.tl-kutu img{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);display:block;}
.tl-sabit{width:150px;}
.tl-anim{width:230px;}
.tl-gecis .tl-anim{animation:tlCik @CIK_SN@s ease-in-out @CIK_BAS@s forwards;}
.tl-gecis .tl-sabit{opacity:0;animation:tlGir @GIR_SN@s ease-in-out @GIR_BAS@s forwards;}
@keyframes tlGir{from{opacity:0}to{opacity:1}}
@keyframes tlCik{from{opacity:1}to{opacity:0}}
</style>""".replace("@CIK_SN@", str(CIK_SN)).replace("@CIK_BAS@", str(CIK_BAS)).replace("@GIR_SN@", str(GIR_SN)).replace("@GIR_BAS@", str(GIR_BAS))


@st.cache_resource(show_spinner=False)
def _veri_uri(yol, mime):
    with open(yol, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")


@st.cache_resource(show_spinner=False)
def _logo_uri():
    """logo.png (640x573) kenar cubugu icin 2 kat cozunurlukte kucultulur."""
    from PIL import Image
    im = Image.open(LOGO).convert("RGBA")
    im.thumbnail((300, 300))
    b = io.BytesIO(); im.save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode("ascii")


def _normal():
    if os.path.exists(LOGO):
        st.markdown(_CSS + f'<div class="tl-kutu"><img class="tl-sabit" src="{_logo_uri()}"></div>', unsafe_allow_html=True)


def _animasyon():
    st.markdown(_CSS + f'<div class="tl-kutu tl-gecis"><img class="tl-sabit" src="{_logo_uri()}">'
                       f'<img class="tl-anim" src="{_veri_uri(ANIM, "image/webp")}"></div>', unsafe_allow_html=True)


def goster():
    t0 = st.session_state.setdefault("_logo_t0", time.time())
    gecen = time.time() - t0
    if not os.path.exists(ANIM) or not os.path.exists(LOGO) or gecen >= SURE:
        _normal(); return

    @st.fragment(run_every=SURE - gecen + 0.5)
    def _kare():
        if time.time() - t0 < SURE:
            _animasyon()
        else:
            _normal()
    _kare()

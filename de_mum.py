"""Mum grafigi bileseni: Plotly figurunu (tum 2 yillik veri) tarayicida cizer; fare tekerlegiyle yakinlastirma (grafige tiklayinca acilir/kapanir),
surukleyerek kaydirma, gorunen araliga gore Y eksenlerinin yeniden olceklenmesi. Turkiye uygulamasindaki grafigin mantigini izler.
Bilesen klasoru (de_mum_bilesen) repoda durur; Plotly.js yerel dosyadir (CDN yok). Python tarafina deger dondurmez, bu yuzden sayfa yeniden calismaz."""
import os

import streamlit.components.v1 as components

_YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "de_mum_bilesen")
_BILESEN = components.declare_component("de_mum_grafik", path=_YOL)

LOKAL = {"tr": "tr-TR", "de": "de-DE", "en": "en-GB"}


def goster(fig, varsayilan_gun, yukseklik, key, dil, gun_metni, mod_acik, mod_kapali):
    _BILESEN(fig_json=fig.to_json(), ayar={"varsayilan_gun": int(varsayilan_gun), "yukseklik": int(yukseklik), "lokal": LOKAL.get(dil, "en-GB"),
                                           "gun_metni": gun_metni, "mod_acik": mod_acik, "mod_kapali": mod_kapali}, key=key, default=None)

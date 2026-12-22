"""Mum grafigi bileseni: Plotly figurunu (tum 2 yillik veri) tarayicida cizer; fare tekerlegiyle yakinlastirma (grafige tiklayinca acilir/kapanir),
surukleyerek kaydirma, gorunen araliga gore Y eksenlerinin yeniden olceklenmesi. Turkiye uygulamasindaki grafigin mantigini izler.
Bilesen klasoru (de_mum_bilesen) repoda durur; Plotly.js yerel dosyadir (CDN yok). Gorunen aralik (kullanici yakinlastirip kaydirdiktan 0,7 sn sonra) Python'a bildirilir: Grafigi Yorumla o araligi analiz eder. Baslangic penceresi bildirilmez."""
import hashlib
import json
import os

import streamlit as st
import streamlit.components.v1 as components

_YOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "de_mum_bilesen")
_BILESEN = components.declare_component("de_mum_grafik", path=_YOL)

LOKAL = {"tr": "tr-TR", "de": "de-DE", "en": "en-GB"}


def _aralik(v, sid):
    """Bilesenin bildirdigi gorunen aralik: bu figure aitse (bas, bit), degilse None."""
    if isinstance(v, dict) and v.get("sid") == sid and v.get("bas") and v.get("bit"):
        return v["bas"][:10], v["bit"][:10]
    return None


def goster(fig, varsayilan_gun, yukseklik, key, dil, gun_metni, mod_acik, mod_kapali, cizim=None):
    """Grafigi cizer. cizim(aralik) -> Plotly izleri (dict listesi): figurden ayri katman; degisince grafik ve kullanicinin yakinlastirmasi yerinde kalir. Kullanici gorunen araligi degistirdiyse (bas, bit) tarihlerini dondurur; degistirmediyse ya da deger bu figure ait degilse None."""
    fig_json = fig.to_json()
    sid = hashlib.md5(fig_json.encode("utf-8")).hexdigest()[:12]
    katman = cizim(_aralik(st.session_state.get(key), sid)) if cizim else []
    v = _BILESEN(fig_json=fig_json, cizim_json=json.dumps(katman), ayar={"varsayilan_gun": int(varsayilan_gun), "yukseklik": int(yukseklik), "lokal": LOKAL.get(dil, "en-GB"),
                                          "gun_metni": gun_metni, "mod_acik": mod_acik, "mod_kapali": mod_kapali, "sid": sid}, key=key, default=None)
    return _aralik(v, sid)

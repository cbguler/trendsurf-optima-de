"""Duzenleyici uyarilar ve sirket bildirimleri (Faz E; Turkiye'deki SPK onay penceresi + KAP risk ve KAP bildirim bolumlerinin karsiligi).
BaFin kararlari
  - bafin_izleme.py saatte bir yazar (regulatory_alerts). Evrendeki bir hisseyle eslesen AGIR/ORTA karar kullanicinin onayina sunulur; onaylanmadan HICBIR SEY uygulanmaz. Karar KISIYE OZEL.
  - Onaylanan karar (TV'deki KAP kurali): AGIR -> skor 0, ORTA -> skor x 0,5; sinyalin yerini BaFin etiketi alir ve hisse butce onerisine girmez. Etki, duyurudan GECERLILIK_GUN sonra kendiliginden biter
    (TV'deki KAP pencerelerinden secildi: agir 120, orta 90 gun; bilimsel olcum DEGIL). Ayni hissede birden cok onay varsa en agiri gecerlidir (carpanlar carpilmaz).
  - BILGI duzeyindeki eslesmeler (inceleme baslatildi vb.) yalniz hissenin ayrintisinda gorunur, etkisi yoktur.
Portfoydeki sirketler: SEC bildirimleri (sirket_bildirim.py) ve haber akisinda adi gecen haberler. Yalniz BILGI."""
import datetime as dt
import html
import re

import bafin_motoru as B
import de_i18n as I
from sirket_bildirim import RISK

KARARLAR = ("onaylandi", "reddedildi")
CARPAN = {"AGIR": 0.0, "ORTA": 0.5}
ETIKET = {"AGIR": "BAFIN_AGIR", "ORTA": "BAFIN_ORTA"}
GECERLILIK_GUN = {"AGIR": 120, "ORTA": 90, "BILGI": 90}
BILDIRIM_GUN = 7
HABER_SAAT = 72
BAFIN_YONETICI = "https://portal.mvp.bafin.de/database/DealingsInfo/"      # yalniz kullanicinin tiklayacagi baglanti: robots.txt nedeniyle OTOMATIK OKUNMAZ
SICIL = "https://www.unternehmensregister.de/"

SEMA_SQL = """
create table if not exists uyari_karar (
    user_id      integer not null references app_users (id) on delete cascade,
    alert_id     text not null,
    karar        text not null check (karar in ('onaylandi', 'reddedildi')),
    karar_zamani timestamptz not null default now(),
    primary key (user_id, alert_id)
);
alter table uyari_karar enable row level security;
"""
BOS = {"uyarilar": [], "portfoy": [], "bildirimler": [], "haberler": []}


# ---- sirket adi (saf) ----
_EK = {"NA", "O.N", "ON", "INH", "VZ", "VZO", "VORZ", "AKT", "EO", "DL", "SF", "LS", "SK", "NK", "DK", "ST", "STAMM", "RC", "REG", "ADR", "ADS", "UNSP", "SP", "SPONS", "A", "B", "C", "CL", "CLASS", "THE", "NEW", "KONV", "VNA",
       "AG", "SE", "GMBH", "KGAA", "KG", "AKTIENGESELLSCHAFT", "CO", "&", "PLC", "NV", "N.V", "S.A", "SA", "S.P.A", "SPA", "LTD", "INC", "CORP", "CORPORATION", "COMPANY", "COMPANIES", "HOLDING", "HOLDINGS", "GROUP", "GRUPPE", "GRP", "HLDGS", "HLDG", "ASA", "AB", "OYJ", "LTD.CO"}
_GENEL = {"technologies", "technology", "technolog", "platforms", "industries", "systems", "pharmaceuticals", "therapeutics", "international"}
# tek basina siradan sozcuk olan ya da cok seye uyan adlar: haber basliginda ARANMAZ (yanlis eslesme yerine eksik eslesme)
_SIRADAN = {"adler", "allgeier", "american", "ball", "basler", "block", "continental", "deutsche", "dover", "energy", "european", "first", "ford", "gap", "general", "global", "key", "linde", "match", "metro", "national", "news",
            "post", "progressive", "snap", "southern", "square", "target", "union", "united", "unity", "visa", "zoom", "bank", "digital", "capital", "medical", "trade", "all", "best", "coach", "live", "open", "real", "rush", "stem", "team"}
_KISALTMA = {"dt": "deutsche", "techs": "technologies"}
# basinda resmi addan farkli gecen buyuk sirketler: {adin basi: haberde aranacak yazimlar}
_TAKMA = {"bay.motoren": ["BMW"], "bay. motoren": ["BMW"], "bayerische motoren": ["BMW"], "volkswagen": ["VW"], "alphabet": ["Google"], "muench": ["Munich Re", "Münchener Rück"], "deutsche post": ["DHL"],
          "deutsche lufthansa": ["Lufthansa"], "deutsche telekom": ["Telekom"], "k+s": ["K+S"]}


def _duz(x):
    x = str(x or "")
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue")):
        x = x.replace(a, b)
    return x


def ad_kaliplari(ad):
    """Xetra enstruman adi -> haber basliginda aranacak ad(lar). Xetra adlari kisaltir: 'INFINEON TECH.AG NA O.N.' -> ['infineon'], 'MICROSOFT DL-,00000625' -> ['microsoft'], 'DEUTSCHE BANK AG NA O.N.' -> ['deutsche bank'].
    Kisaltilmis sozcuk '*' ile biter (basi tutan sozcuge uyar). Ayirt edici ad cikmiyorsa bos: yanlis eslesme yerine eksik eslesme."""
    ham = re.sub(r"\s+", " ", _duz(ad).lower()).strip()
    takma = [t for k, v in _TAKMA.items() if ham.startswith(k) or ham.replace("dt.", "deutsche ").startswith(k) for t in v]
    ham = re.sub(r"\.com\b", " ", ham)
    ham = re.sub(r"(?<=[a-z]{2})\.(?=\S)", ". ", ham)                                             # 'tech.ag' -> 'tech. ag'; 'e.on' oldugu gibi kalir
    j = []
    for x in ham.split():
        kisa = x.endswith(".") and len(x) > 2
        x = x.strip(".,-")
        if not x:
            continue
        if x in _KISALTMA:
            x, kisa = _KISALTMA[x], False
        if x.upper() in {"INC", "CORP", "CO", "LTD", "AG", "SE", "CL", "SPONS", "SP"}:            # hukuki sekil: sonrasi hisse sinifi bilgisi
            break
        j.append((x, kisa))
    while j and (j[-1][0].upper() in _EK or not re.search(r"[a-z]", j[-1][0]) or re.search(r"\d", j[-1][0]) and len(j) > 1):
        j.pop()
    while len(j) > 1 and (j[-1][1] or j[-1][0] in _GENEL) and j[0][0] not in _SIRADAN and not j[0][1] and len(j[0][0]) >= 4:
        j.pop()                                                                                    # 'infineon tech.' -> 'infineon'
    if j and j[0][0] == "the":
        j = j[1:]
    if not j or all(len(x) <= 2 for x, _k in j) or (len(j) == 1 and (j[0][1] or j[0][0] in _SIRADAN or len(j[0][0]) < 3)):
        return takma
    return [" ".join(x + ("*" if k else "") for x, k in j)] + takma


def _desen(k):
    """'infineon' / 'muench* rueckvers*' -> duzenli ifade (kucuk harf; bosluk, nokta ve tire birbirinin yerine gecer)."""
    return r"[\s.\-]+".join(re.escape(x.rstrip("*")) + (r"\w*" if x.endswith("*") else "") for x in re.split(r"[\s\-]+", _duz(k).lower()) if x)


def adi_geciyor(baslik, ad):
    """Baslikta sirket adi tam sozcuk olarak ve buyuk harfle basliyor mu? 3 harf ve altindaki adlar basligin icinde TAMAMEN buyuk yazilmis olmali (SAP, RWE)."""
    duz = _duz(baslik)
    for k in ad_kaliplari(ad):
        for m in re.finditer(r"(?<![\w\-])" + _desen(k) + r"(?:'?s|’s)?(?![\w])", duz, re.I):
            g = m.group(0)
            if g[0].isupper() and (len(k.replace(" ", "")) > 3 or g.rstrip("s'’").isupper()):
                return True
    return False


# ---- veri ----
def oku(url, uid):
    """Bu kullanicinin BaFin uyarilari (kendi karariyla) ve portfoyundeki hisselerin bildirimleri. Tablo yoksa ya da okunamazsa ilgili bolum bos (sayfa cokmez, skor etkilenmez)."""
    import psycopg2
    s = {k: [] for k in BOS}
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
    except Exception:
        return s
    try:
        conn.set_session(readonly=True, autocommit=True)
        cur = conn.cursor()
        cur.execute("select to_regclass('regulatory_alerts') is not null, to_regclass('uyari_karar') is not null, to_regclass('app_portfolio') is not null, to_regclass('edgar_map') is not null, "
                    "to_regclass('sirket_bildirim') is not null, to_regclass('news_feed') is not null")
        uyari, karar, portfoy, edgar, bildirim, haber = cur.fetchone()
        if uyari:
            k = "k.karar, k.karar_zamani from regulatory_alerts a left join uyari_karar k on k.alert_id = a.alert_id and k.user_id = %(u)s" if karar else "null::text, null::timestamptz from regulatory_alerts a"
            cur.execute(f"""select a.alert_id, a.yayin, a.baslik, a.baglanti, a.siddet, a.tur, a.firma, a.instrument_ids, {k}
                            where a.esles_durum in ('tek', 'coklu') and a.yayin >= now() - interval '{max(GECERLILIK_GUN.values())} days' order by a.yayin desc""", {"u": uid})
            alan = ("alert_id", "yayin", "baslik", "baglanti", "siddet", "tur", "firma", "idler", "karar", "karar_zamani")
            s["uyarilar"] = [dict(zip(alan, r)) for r in cur.fetchall()]
            idler = sorted({i for a in s["uyarilar"] for i in a["idler"]})
            if idler:
                cur.execute("select instrument_id, mnemonic, name from instruments where instrument_id = any(%s)", (idler,))
                ad = {i: (m, n_) for i, m, n_ in cur.fetchall()}
                for a in s["uyarilar"]:
                    a["hisseler"] = [(i, *ad[i]) for i in a["idler"] if i in ad]
                    a["bitis"] = a["yayin"] + dt.timedelta(days=GECERLILIK_GUN[a["siddet"]])
        if portfoy:
            cur.execute(f"""select distinct i.instrument_id, i.mnemonic, i.name, i.isin, {'m.cik' if edgar else 'null::integer'} from app_portfolio p join instruments i on i.instrument_id = p.instrument_id
                            {'left join edgar_map m on m.instrument_id = i.instrument_id' if edgar else ''} where p.user_id = %s and i.instrument_type = 'CS' order by i.name""", (uid,))
            s["portfoy"] = [dict(zip(("instrument_id", "mnemonic", "name", "isin", "cik"), r)) for r in cur.fetchall()]
        if s["portfoy"] and bildirim:
            cur.execute("select instrument_id, form, kalemler, tarih, kabul, url from sirket_bildirim where instrument_id = any(%s) and tarih >= current_date - %s order by tarih desc, kabul desc nulls last limit 60",
                        ([p["instrument_id"] for p in s["portfoy"]], BILDIRIM_GUN))
            s["bildirimler"] = [dict(zip(("instrument_id", "form", "kalemler", "tarih", "kabul", "url"), r)) for r in cur.fetchall()]
        aranan = sorted({_desen(k) for p in s["portfoy"] for k in ad_kaliplari(p["name"])})
        if aranan and haber:                       # suzgec veritabaninda: butun haber listesi degil yalniz adi gecen basliklar tasinir
            esnek = [x.replace("ae", "(ae|ä)").replace("oe", "(oe|ö)").replace("ue", "(ue|ü)") for x in aranan]
            cur.execute("select source, title, url, published from news_feed where published >= now() - make_interval(hours => %s) and title ~* any(%s) order by published desc limit 200", (HABER_SAAT, esnek))
            for k, b, u, y in cur.fetchall():
                idler = [p["instrument_id"] for p in s["portfoy"] if adi_geciyor(b, p["name"])]
                if idler:
                    s["haberler"].append({"kaynak": k, "baslik": b, "url": u, "yayin": y, "idler": idler})
            s["haberler"] = s["haberler"][:40]
        return s
    except Exception as e:
        print(f"[de_uyari] okunamadi: {type(e).__name__}", flush=True)
        return {k: [] for k in BOS}
    finally:
        conn.close()


def karar_yaz(url, uid, alert_id, karar):
    import psycopg2
    if karar not in KARARLAR:
        raise ValueError(karar)
    try:
        conn = psycopg2.connect(url, connect_timeout=20)
        try:
            cur = conn.cursor()
            cur.execute("select to_regclass('uyari_karar') is not null")
            if not cur.fetchone()[0]:
                cur.execute(SEMA_SQL)
            cur.execute("insert into uyari_karar (user_id, alert_id, karar) values (%s, %s, %s) on conflict (user_id, alert_id) do update set karar = excluded.karar, karar_zamani = now()", (int(uid), alert_id, karar))
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception as e:
        print(f"[de_uyari] yazilamadi: {type(e).__name__}", flush=True)
        return False


# ---- etki (saf) ----
def etki(uyarilar, simdi=None):
    """{instrument_id: 'AGIR' | 'ORTA'}: onaylanmis, suresi dolmamis kararlar; ayni hissede en agiri."""
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    s = {}
    for a in uyarilar:
        if a["karar"] == "onaylandi" and a["siddet"] in CARPAN and a["bitis"] > simdi:
            for i in a["idler"]:
                if s.get(i) != "AGIR":
                    s[i] = a["siddet"]
    return s


def skor_uygula(d, etkiler):
    """d: instrument_id, skor, sinyal sutunlu tablo (KOPYASI doner). uyari_etki: gercekte uygulanan puan farki."""
    import pandas as pd
    d = d.assign(uyari_etki=0.0)
    if not etkiler or d.empty:
        return d
    sid = d["instrument_id"].map(etkiler)
    m = sid.notna()
    if m.any():
        eski = pd.to_numeric(d["skor"], errors="coerce")
        d["skor"] = eski.where(~m, (eski * sid.map(CARPAN).astype(float)).round(1))
        d["uyari_etki"] = (d["skor"] - eski).where(m, 0.0)
        d["sinyal"] = d["sinyal"].where(~m | eski.isna(), sid.map(ETIKET))
    return d


def bekleyen(uyarilar, simdi=None):
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    return [a for a in uyarilar if a["karar"] is None and a["siddet"] in CARPAN and a["bitis"] > simdi and a.get("hisseler")]


# ---- ekran ----
def _md(x):
    return re.sub(r"([\\*_`~$#\[\]<>|])", r"\\\1", str(x))


def _bag(metin, u):
    m = html.escape(str(metin))
    return f'<a href="{html.escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">{m}</a>' if str(u).startswith(("https://", "http://")) else m


def tur_adi(a, dil):
    return I.t("ba_tur_" + B.tur_anahtari(a["tur"]), dil)


def _govde(st, a, dil):
    renk = {"AGIR": "#b71c1c", "ORTA": "#b45309"}.get(a["siddet"], "#1b2a4a")
    adlar = ", ".join(f"{m} ({str(n_)[:40]})" for _i, m, n_ in a["hisseler"])
    st.markdown(f"<div style='border-left:5px solid {renk};background:#f8fafc;padding:10px 14px;border-radius:6px;margin-bottom:8px'>"
                f"<div style='font-size:0.88em;color:#374151'>BaFin &middot; {I.tarih(a['yayin'].date(), dil)}</div>"
                f"<div style='font-size:1.1em;font-weight:700;color:{renk}'>{html.escape(tur_adi(a, dil))}</div>"
                f"<div style='margin-top:4px;font-weight:600'>{html.escape(adlar)}</div>"
                f"<div style='margin-top:6px'>{I.t('ba_orig', dil)}: {_bag(a['baslik'], a['baglanti'])}</div></div>", unsafe_allow_html=True)


def _dugmeler(st, url, uid, a, dil, onek, temizle, ertele=None):
    st.markdown(I.t("ba_eff_" + a["siddet"], dil, d=I.tarih(a["bitis"].date(), dil)))
    if len(a["hisseler"]) > 1:
        st.caption(I.t("ba_multi", dil))
    s = st.columns(3 if ertele else 2)
    for i, (karar, anahtar) in enumerate((("onaylandi", "ev_ok"), ("reddedildi", "ev_no"))):
        if s[i].button(I.t(anahtar, dil), key=f"{onek}_{karar}_{a['alert_id']}", width="stretch", type="primary" if karar == "onaylandi" else "secondary", disabled=a["karar"] == karar):
            if karar_yaz(url, uid, a["alert_id"], karar):
                temizle(); st.rerun()
            st.error(I.t("acc_err_db", dil))
    if ertele and s[2].button(I.t("ev_later", dil), key=f"{onek}_sonra_{a['alert_id']}", width="stretch"):
        ertele(); st.rerun()


def pencere(url, uid, dil, uyarilar, temizle):
    """Karar bekleyen BaFin karari varsa onay penceresini acar (bir calismada tek pencere: True donerse haber penceresi o tur acilmaz)."""
    import streamlit as st
    b = bekleyen(uyarilar)
    if not b or st.session_state.get("ba_ertele"):
        return False

    def ertele():
        st.session_state["ba_ertele"] = True

    def govde():
        if len(b) > 1:
            st.caption(f"1 / {len(b)}")
        _govde(st, b[0], dil)
        _dugmeler(st, url, uid, b[0], dil, "bap", temizle, ertele)
        st.caption(I.t("ev_note", dil))
    try:
        st.dialog(I.t("ba_title", dil), width="medium", on_dismiss=ertele)(govde)()
        return True
    except Exception as e:
        if type(e).__name__ in ("RerunException", "StopException"):
            raise
        print(f"[de_uyari] pencere acilamadi (liste calisir): {type(e).__name__}", flush=True)
        return False


def liste_goster(url, uid, dil, uyarilar, temizle):
    """Haberler sayfasindaki 'BaFin kararlari' bolumu: hisselerimizle eslesen butun kararlar ve verilen karari degistirme."""
    import streamlit as st
    simdi = dt.datetime.now(dt.timezone.utc)
    g = [a for a in uyarilar if a.get("hisseler") and a["bitis"] > simdi]
    with st.expander(I.t("ba_list", dil, n=len(g)), expanded=bool(bekleyen(g))):
        st.caption(I.t("ba_list_note", dil))
        if not g:
            st.info(I.t("ba_list_none", dil)); return
        for i, a in enumerate(g):
            if i:
                st.divider()
            _govde(st, a, dil)
            if a["siddet"] not in CARPAN:
                st.caption(I.t("ba_info", dil)); continue
            st.caption(I.t({"onaylandi": "ev_st_ok", "reddedildi": "ev_st_no"}.get(a["karar"], "ev_st_wait"), dil))
            _dugmeler(st, url, uid, a, dil, "bal", temizle)


def hisse_notu(dil, uyarilar, iid):
    """Hisse ayrintisinda gosterilecek BaFin satirlari (HTML) ya da bos. Karari ne olursa olsun duyurunun kendisi bilgi olarak gorunur."""
    simdi = dt.datetime.now(dt.timezone.utc)
    s = []
    for a in uyarilar:
        if iid in a["idler"] and a.get("hisseler") and a["bitis"] > simdi:
            durum = I.t("ba_st_" + (a["karar"] or "bekliyor"), dil) if a["siddet"] in CARPAN else I.t("ba_info", dil)
            s.append(f"<div style='padding:3px 0'><b>BaFin, {I.tarih(a['yayin'].date(), dil)}:</b> {html.escape(tur_adi(a, dil))}. {_bag(a['baslik'], a['baglanti'])} <span style='color:#6b7280'>({html.escape(durum)})</span></div>")
    return "<div style='background:#fff7ed;border:1px solid #fdba74;border-radius:8px;padding:8px 14px;margin:6px 0 10px 0;color:#1f2937'>" + "".join(s) + "</div>" if s else ""


def portfoy_goster(dil, veri, tam=False):
    """Portfoydeki sirketlerin yeni bildirim ve haberleri. tam=False (her sayfanin basi): yalniz yeni bir sey varsa kapali kutu. tam=True (Portfoyum): resmi sayfa baglantilari da gosterilir."""
    import streamlit as st
    bil, hab, hisse = veri["bildirimler"], veri["haberler"], {p["instrument_id"]: p for p in veri["portfoy"]}
    if not hisse or (not tam and not bil and not hab):
        return
    with st.expander(I.t("bi_title", dil, b=len(bil), h=len(hab)), expanded=False):
        if bil:
            st.markdown(f"**{I.t('bi_sec', dil)}**")
            satir = []
            for x in bil:
                adlar = "; ".join(f"<span style='color:#b71c1c;font-weight:700'>{html.escape(I.t('sec_' + k, dil))}</span>" if k in RISK else html.escape(I.t("sec_" + k, dil)) for k in x["kalemler"])
                satir.append(f"<div style='padding:4px 0;border-bottom:1px solid #e3e9f2'><b>{html.escape(str(hisse[x['instrument_id']]['mnemonic']))}</b> &middot; {I.tarih(x['tarih'], dil)} &middot; "
                             f"{adlar} &middot; {_bag('SEC ' + x['form'], x['url'])}</div>")
            st.markdown("".join(satir), unsafe_allow_html=True)
            st.caption(I.t("bi_sec_note", dil, n=BILDIRIM_GUN))
        if hab:
            st.markdown(f"**{I.t('bi_news', dil)}**")
            st.markdown("".join(f"<div style='padding:4px 0;border-bottom:1px solid #e3e9f2'><b>{html.escape(', '.join(str(hisse[i]['mnemonic']) for i in x['idler'][:4]))}</b> &middot; "
                                f"{I.tarih(x['yayin'].date(), dil)} &middot; {html.escape(x['kaynak'])}: {_bag(x['baslik'], x['url'])}</div>" for x in hab), unsafe_allow_html=True)
            st.caption(I.t("bi_news_note", dil, n=HABER_SAAT))
        if tam:
            if not bil and not hab:
                st.caption(I.t("bi_none", dil))
            st.markdown(f"**{I.t('bi_links', dil)}**")
            for p in hisse.values():
                b = (f"[SEC](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={int(p['cik']):010d}&owner=include&count=40)" if p["cik"]
                     else f"[{I.t('bi_dd', dil)}]({BAFIN_YONETICI}), [{I.t('bi_reg', dil)}]({SICIL})")
                st.markdown(f"- {_md(p['mnemonic'])} ({_md(str(p['name'])[:45])}), ISIN {_md(p['isin'])}: {b}")
            st.caption(I.t("bi_links_note", dil))

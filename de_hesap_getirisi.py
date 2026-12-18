# -*- coding: utf-8 -*-
"""hesap_getirisi.py - TrendSurf Optima v2.0.7.462 (5 Aralik 2026)

Hesap duzeyinde ZAMAN AGIRLIKLI GETIRI (TWR) - "Getiri Kiyaslamasi" grafigindeki "Portfoyunuz" cizgisi.

Neden (TSO Turkiye uygulamasindan DE icin uyarlandi): eski cizgi yalniz BUGUN elde olan pozisyonlarin deger/maliyet oranindan cizilyordu:
  - kapanan islemler (CVL +647,88, BAG +95, CATES -4.369 ...) cizgide yoktu; cizgi 29 Ekim'de basliyordu
    (hesap 3 Agustos'tan beri islem goruyor);
  - yeni alim sahte sicrama yapiyordu (24 Kasim'da 15.210 TL USDTRY eklenince BTC zarari daha buyuk maliyete
    bolundu, cizgi fiyat degismeden ~-%24'ten ~-%10'a cikti);
  - kismi satis gecmisi degistiriyordu (satilan miktar gecmis gunlerden de siliniyordu).

Yontem:
  * Lotlar: acik pozisyonlar (miktar, ortalama maliyet, alis tarihi -> bugun) + satis kayitlari (satilan miktar,
    alis fiyati, alis tarihi -> satis tarihi, net hasilat). Kismi satista satilan kisim satis kaydinda, kalan kisim
    acik pozisyonda oldugu icin gecmis dogru kurulur. (Ortalama maliyetle birlestirilmis ya da sonradan duzeltilmis
    pozisyonlarin ara gecmisi kayitlarda olmadigindan kurulamaz.)
  * Gunluk hesap degeri V = nakit + lotlarin o gunku kapanisla degeri. Nakit: para yatirma/cekme, alis maliyeti,
    satis net hasilati (satis gunu; valor degeri etkilemez - bekleyen para da hesabin degeridir).
  * Disaridan giren/cikan para (F) getiri sayilmaz; gun basinda girdigi kabul edilir:
    r_g = V_g / (V_(g-1) + F_g) - 1; kumulatif = prod(1 + r) - 1. (Alis gunundeki fiyat hareketi de sayilir.)
  * Kayitsiz para: nakit olmadan yapilan alimda (kayitli para yatirma yokken) eksik kisim o gun "ortuk para
    yatirma" sayilir (gercekte para hesaba bir yerden girmistir); sonradan kaydedilen para yatirma once bu ortuk
    tutari kapatir (ayni para iki kez sayilmaz, hesapta hayali nakit olusmaz).
Streamlit'e ve veritabanina bagimli DEGILDIR.
"""
import datetime as _dt

import pandas as pd


def _tarih(v):
    if v is None:
        return None
    if isinstance(v, pd.Timestamp):
        return v.normalize()
    if isinstance(v, (_dt.date, _dt.datetime)):
        return pd.Timestamp(v).normalize()
    s = str(v).strip()[:10]
    if len(s) != 10:
        return None
    try:
        return pd.Timestamp(s).normalize()
    except Exception:
        return None


def _f(v, varsayilan=0.0):
    try:
        x = float(v)
        return x if x == x else varsayilan
    except (TypeError, ValueError):
        return varsayilan


def lotlar(acik, satislar) -> list:
    """Acik pozisyonlar + satis kayitlari -> lot listesi (DataFrame ya da dict listesi).
    acik: instrument_id, quantity, unit_cost_eur, purchase_date. satislar: instrument_id, quantity, buy_price_eur, buy_date, sell_price_eur, sell_date, fee_eur, tax_eur.
    Lotun 'ticker' alani enstruman kimligidir (instrument_id, int). Kismi satista satilan kisim satis kaydinda, kalan kisim acik pozisyonda oldugu icin gecmis dogru kurulur."""
    out = []
    for p in _kayitlar(acik):
        q, c, t = _f(p.get("quantity")), _f(p.get("unit_cost_eur")), _tarih(p.get("purchase_date"))
        if q > 0 and c > 0 and t is not None and p.get("instrument_id") is not None:
            out.append({"ticker": int(p["instrument_id"]), "adet": q, "alis_fiyati": c, "alis": t, "satis": None, "satis_net": 0.0})
    for s in _kayitlar(satislar):
        q, c = _f(s.get("quantity")), _f(s.get("buy_price_eur"))
        t_al, t_sat = _tarih(s.get("buy_date")), _tarih(s.get("sell_date"))
        if q <= 0 or c <= 0 or t_sat is None or s.get("instrument_id") is None:
            continue
        if t_al is None or t_al > t_sat:
            t_al = t_sat
        net = q * _f(s.get("sell_price_eur")) - _f(s.get("fee_eur")) - _f(s.get("tax_eur"))
        out.append({"ticker": int(s["instrument_id"]), "adet": q, "alis_fiyati": c, "alis": t_al, "satis": t_sat, "satis_net": net})
    return out


def _kayitlar(x):
    if x is None:
        return []
    if hasattr(x, "to_dict"):
        return x.to_dict("records")
    return list(x)


def baslangic_tarihi(lot_listesi):
    """Hesabin ilk alis gunu (lot yoksa None)."""
    t = [l["alis"] for l in lot_listesi]
    return min(t) if t else None


def kiyas_baslangici(ilk_alis, en_erken):
    """v2.0.7.470 (Bahri'nin ING dekontlari: altin 4,51 gram tek bir 01.04.2026 alisi degil, 2025 Eylul'den beri
    birikmis): karsilastirma, hesabin ilk alisindan ya da kiyas verisinin (ENAG, tahvil, repo) kaynakli basladigi
    en erken tarihten GEC olani ile baslar. Ilk alis daha eskiyse baslangic en_erken olur; o gune kadarki lotlar
    baslangic gununun piyasa degeriyle acilis pozisyonu sayilir (bkz. zaman_agirlikli_getiri)."""
    if ilk_alis is None:
        return None
    ilk, ek = _tarih(ilk_alis), _tarih(en_erken)
    if ek is None:
        return ilk
    return max(ilk, ek)


def baslangicta_elde(lot_listesi, baslangic):
    """Baslangic gunu ONCESINDE alinmis ve o gun hala elde olan pozisyonlar: [(ticker, toplam adet)]."""
    b = _tarih(baslangic)
    out = {}
    for l in lot_listesi:
        if b is not None and l["alis"] < b and (l["satis"] is None or l["satis"] >= b):
            out[l["ticker"]] = out.get(l["ticker"], 0.0) + l["adet"]
    return sorted(out.items())


def zaman_agirlikli_getiri(lot_listesi, sermaye_rows, fiyatlar: dict, gun_araligi) -> tuple:
    """Gunluk kumulatif zaman agirlikli getiri (%) ve bilgi sozlugu.
    sermaye_rows: sermaye_listele satirlari (tip DEPOSIT/WITHDRAWAL, amount_eur, tx_date); DataFrame ya da dict listesi.
    fiyatlar: {ticker: pd.Series} - gun_araligi'na hizali kapanislar (eksik gun: lotun alis fiyati / son bilinen).
    Doner: (pd.Series index=gun_araligi, {"ortuk_para_yatirma": TL, "fiyatsiz": [ticker], "deger": pd.Series})"""
    gunler = pd.DatetimeIndex(gun_araligi).normalize()
    akis_kayit = {}
    for r in _kayitlar(sermaye_rows):
        t = _tarih(r.get("tx_date"))
        if t is None:
            continue
        tutar = _f(r.get("amount_eur"))
        akis_kayit[t] = akis_kayit.get(t, 0.0) + (tutar if r.get("tip") == "DEPOSIT" else -tutar)
    alimlar, satislar = {}, {}
    for l in lot_listesi:
        alimlar.setdefault(l["alis"], []).append(l)
        if l["satis"] is not None:
            satislar.setdefault(l["satis"], []).append(l)

    fiyatsiz = sorted({l["ticker"] for l in lot_listesi if l["ticker"] not in fiyatlar})
    hizali = {}
    for tk, s in fiyatlar.items():
        try:
            # v2.0.7.470: once sert bir birlesik indekste ileri doldurulur, sonra gunlere secilir; baslangic gunu
            # tatil/hafta sonuysa onceki kapanis alinir (eskiden NaN olup alis fiyatina dusuyordu)
            _s = pd.Series(s, dtype=float).sort_index()
            hizali[tk] = _s.reindex(_s.index.union(gunler)).ffill().reindex(gunler)
        except Exception:
            pass

    def _fiyat(l, g):
        s = hizali.get(l["ticker"])
        if s is not None:
            v = s.get(g)
            if v is not None and v == v and v > 0:
                return float(v)
        return l["alis_fiyati"]          # fiyat yoksa maliyette sabit (bilgi: fiyatsiz listesi)

    # Grafik baslangicindan onceki kayitlar (onceki alim/akislar) bastan islenir
    nakit, ortuk_bakiye, ortuk_toplam = 0.0, 0.0, 0.0
    ilk = gunler[0] if len(gunler) else None

    def _akis_isle(tutar):
        nonlocal nakit, ortuk_bakiye
        dis = 0.0
        if tutar > 0:
            mahsup = min(tutar, ortuk_bakiye)
            ortuk_bakiye -= mahsup
            nakit += tutar - mahsup
            dis += tutar - mahsup
        else:
            nakit += tutar
            dis += tutar
        return dis

    def _nakit_ortuk():
        nonlocal nakit, ortuk_bakiye, ortuk_toplam
        if nakit < -1e-9:
            e = -nakit
            ortuk_bakiye += e
            ortuk_toplam += e
            nakit = 0.0
            return e
        return 0.0

    def _gun_islemleri(g):
        nonlocal nakit
        dis = _akis_isle(akis_kayit.get(g, 0.0))
        for l in satislar.get(g, []):
            nakit += l["satis_net"]
        for l in alimlar.get(g, []):
            nakit -= l["adet"] * l["alis_fiyati"]
        dis += _nakit_ortuk()
        return dis

    if ilk is not None:
        onceki = sorted({*akis_kayit, *alimlar, *satislar})
        for g in [x for x in onceki if x < ilk]:
            _gun_islemleri(g)

    def _deger(g):
        return nakit + sum(l["adet"] * _fiyat(l, g) for l in lot_listesi
                           if l["alis"] <= g and (l["satis"] is None or g < l["satis"]))

    kum, carpan, onceki_v = [], 1.0, None
    degerler = []
    for g in gunler:
        dis = _gun_islemleri(g)
        v = _deger(g)
        baz = (onceki_v or 0.0) + dis          # disaridan giren para gun BASINDA hesaba girer
        # Alis gunu: girilen alis fiyati ile o gunun kapanisi arasindaki fark getiri sayilmaz; alim, olcutlerdeki gibi
        # o gunun kapanisindan yapilmis kabul edilir (cizgi ilk gun 0'dan baslar, yeni alim cizgiyi sicratmaz).
        # Gercek maliyete gore kar/zarar tablodadir.
        for l in alimlar.get(g, []):
            sr = hizali.get(l["ticker"])
            kp = sr.get(g) if sr is not None else None
            if kp is not None and kp == kp and kp > 0:
                baz += l["adet"] * (float(kp) - l["alis_fiyati"])
        if baz > 1e-6:
            carpan *= v / baz
        kum.append((carpan - 1.0) * 100.0)
        degerler.append(v)
        onceki_v = v
    bilgi = {"ortuk_para_yatirma": round(ortuk_toplam, 2), "ortuk_eslesmeyen": round(ortuk_bakiye, 2),
             "fiyatsiz": fiyatsiz,
             "deger": pd.Series(degerler, index=gun_araligi)}
    return pd.Series(kum, index=gun_araligi), bilgi

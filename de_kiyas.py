"""Getiri Kiyaslamasi (Portfoyum): portfoyun hesap duzeyinde zaman agirlikli getirisi ile piyasa/faiz/enflasyon olcutlerinin, her gun icin BIR AY ONCESINE GORE yuzde degisimi
(kullanici karari 18 Aralik 2026: hicbir cizgi baslangic tarihinden sifirlanmaz; ornegin EUR/USD icin 29 Eylul -> 29 Ekim degisimi).
Streamlit'e bagimli degildir. Olculer (kullanici karari, 17-18 Aralik 2026): DAX, MSCI World (EUR), altin (EUR), EUR/USD, EUR-STR (repo karsiligi),
vadeli mevduat (Almanya hanehalki), 2 yillik Bund, HICP enflasyonu. Kural: yalniz gercek veri; faiz serilerinde veri bitince cizgi biter (sabitleme yok);
enflasyonda son bilinen yillik oran sabit varsayilir ve notla gosterilir (kullanici karari)."""
import datetime as dt

import numpy as np
import pandas as pd

import de_hesap_getirisi as HG
import de_veri as V

ARSIV_BASLANGIC = dt.date(2025, 1, 1)         # bench_rates arsivinin basladigi gun (kiyas_izle.py)
ISIN_MSCI = "IE00B4L5Y983"                    # iShares Core MSCI World UCITS ETF (EUR, Xetra)
ISIN_ALTIN = "DE000A0S9GB0"                   # Xetra-Gold (fiziksel altin ETC, EUR)
FAIZ_TOLERANS_GUN = 5                         # gunluk faiz serisinde son gozlemden en fazla bu kadar gun ileri tasinir (hafta sonu/tatil)

BENCH_SQL = "select series, d, value::float8 as value from bench_rates where d >= %s order by series, d"
FIYAT_SQL = """
select p.instrument_id, p.d, case when i.currency = 'EUR' or i.instrument_type = 'CRYPTO' then p.close else p.close / f.rate end as eur
from prices p
join instruments i on i.instrument_id = p.instrument_id
left join lateral (select r.rate from fx_rates r where r.currency = i.currency and r.d <= p.d order by r.d desc limit 1) f on true
where p.instrument_id = any(%s) and p.d >= %s and p.close > 0 and (i.currency = 'EUR' or i.instrument_type = 'CRYPTO' or f.rate is not null)
order by p.instrument_id, p.d
"""
ISIN_SQL = "select instrument_id, isin from instruments where isin = any(%s) and listed"


# ------------------------------------------------------------------ veri okuma
def oran_arsivi(url, bas=ARSIV_BASLANGIC):
    """bench_rates -> {seri: [(date, float)]}; tablo yoksa ya da erisilemezse {} (kiyas faiz/enflasyon olmadan sunulur)."""
    try:
        d = V._sorgu(url, BENCH_SQL, (bas,))
    except Exception:
        return {}
    cikti = {}
    for s, g, v in zip(d["series"], d["d"], d["value"]):
        cikti.setdefault(s, []).append((pd.Timestamp(g).date(), float(v)))
    return cikti


def fiyat_gecmisi_eur(url, idler, bas):
    """{instrument_id: pd.Series (Timestamp indeksli EUR kapanis)}; fiyati olmayan enstruman anahtar olarak yer almaz."""
    idler = sorted({int(i) for i in idler})
    if not idler:
        return {}
    d = V._sorgu(url, FIYAT_SQL, (idler, bas))
    cikti = {}
    for iid, g in d.groupby("instrument_id"):
        cikti[int(iid)] = pd.Series(g["eur"].astype(float).values, index=pd.to_datetime(g["d"]))
    return cikti


def olcut_fiyatlari(url, bas, dax=None):
    """Fiyat olculeri: {anahtar: Series}. dax: Yahoo ^GDAXI kapanis serisi (uygulama katmani onbellekle getirir; None ise atlanir).
    MSCI World ve altin veritabanindan ISIN ile; EUR/USD ECB referans kurundan (USD per EUR). Bulunamayan olcut anahtar olarak yer almaz."""
    cikti = {}
    if dax is not None and len(dax) > 5:
        cikti["dax"] = dax
    try:
        e = V._sorgu(url, ISIN_SQL, ([ISIN_MSCI, ISIN_ALTIN],))
        harita = {str(i): int(k) for k, i in zip(e["instrument_id"], e["isin"])}
        gec = fiyat_gecmisi_eur(url, list(harita.values()), bas)
        for isin, anahtar in ((ISIN_MSCI, "msci"), (ISIN_ALTIN, "altin")):
            k = harita.get(isin)
            if k in gec and len(gec[k]) > 5:
                cikti[anahtar] = gec[k]
    except Exception:
        pass
    try:
        k = V._sorgu(url, "select d, rate from fx_rates where currency = 'USD' and d >= %s order by d", (bas,))
        if len(k) > 5:
            cikti["eurusd"] = pd.Series(k["rate"].astype(float).values, index=pd.to_datetime(k["d"]))
    except Exception:
        pass
    return cikti


# ------------------------------------------------------------------ saf hesaplar
def gun_araligi(baslangic, bitis=None):
    return pd.date_range(pd.Timestamp(baslangic).normalize(), pd.Timestamp(bitis or dt.date.today()).normalize(), freq="D")


def fiyat_getirisi(seri, gunler):
    """Kapanis serisi -> (kumulatif % serisi, seviye serisi). Baz: baslangic gunu ya da oncesindeki son kapanis (hafta sonu/tatil icin); veri baslangictan sonra basliyorsa
    cizgi ilk veri gununden baslar (oncesi NaN, geriye doldurma yok). None: seri kullanilamaz."""
    if seri is None or len(seri) < 2:
        return None
    s = pd.Series(seri, dtype=float).sort_index()
    s = s[s > 0]
    if s.empty:
        return None
    g = pd.DatetimeIndex(gunler)
    seviye = s.reindex(s.index.union(g)).ffill().reindex(g)
    ilk = seviye.first_valid_index()
    if ilk is None:
        return None
    return (seviye / float(seviye.loc[ilk]) - 1.0) * 100.0, seviye


def faiz_birikim(kayit, gunler, aylik=False, tol=FAIZ_TOLERANS_GUN):
    """Yillik faiz oranlarindan (%) basit faizle gunluk kumulatif getiri (%): gunluk birikim = oran / 365. Oran verisi olmayan gunlerde cizgi YOKTUR (NaN):
    gunluk seri son gozlemden en fazla `tol` gun ileri tasinir; aylik seri gozlem ayinin tum gunlerine uygulanir. Dondurur (kumulatif % Series, oran Series) ya da None."""
    if not kayit:
        return None
    g = pd.DatetimeIndex(gunler).normalize()
    s = pd.Series({pd.Timestamp(d): float(v) for d, v in kayit}).sort_index()
    oran = pd.Series(np.nan, index=g)
    if aylik:
        for d, v in s.items():
            oran[(g >= d) & (g <= d + pd.offsets.MonthEnd(0))] = v
    else:
        birlesik = s.index.union(g)
        ff = s.reindex(birlesik).ffill()
        son = pd.Series(s.index, index=s.index).reindex(birlesik).ffill()
        yas = (pd.Series(g, index=g) - son.reindex(g)).dt.days
        oran = ff.reindex(g).where(yas <= tol)
    gecerli = oran.notna()
    if not gecerli.any():
        return None
    ilk, son_g = oran.first_valid_index(), oran.last_valid_index()
    gunluk = (oran.fillna(0.0) / 100.0 / 365.0)
    gunluk[g <= ilk] = 0.0                              # baslangic gunu 0; birikim ertesi gunden baslar
    kum = gunluk.cumsum() * 100.0
    kum[(g < ilk) | (g > son_g)] = np.nan
    return kum, oran


def hicp_yillik_oran(kayit):
    """Son bilinen yillik enflasyon orani (%): 12 ay oncesi varsa son/12 ay once; yoksa mevcut aylardan yillandirilmis (bilesik). None: hesaplanamaz."""
    if not kayit or len(kayit) < 3:
        return None
    s = pd.Series({pd.Timestamp(d): float(v) for d, v in kayit}).sort_index()
    son_d, son_v = s.index[-1], s.iloc[-1]
    onceki = son_d - pd.DateOffset(years=1)
    if onceki in s.index:
        return (son_v / s[onceki] - 1.0) * 100.0, "yoy"
    ay = (son_d.year - s.index[0].year) * 12 + (son_d.month - s.index[0].month)
    if ay < 6:
        return None
    return ((son_v / s.iloc[0]) ** (12.0 / ay) - 1.0) * 100.0, "annualized"


def enflasyon_serisi(kayit, gunler):
    """HICP aylik endeksinden gunluk kumulatif enflasyon (%). Gozlem araliginda ay baslari arasi dogrusal ara deger; SON GOZLEMDEN SONRASI icin son bilinen yillik oran sabit varsayilir
    (kullanici karari) ve not dondurulur. Dondurur (kumulatif % Series, not metni dict) ya da None."""
    oran = hicp_yillik_oran(kayit)
    if oran is None:
        return None
    r, tur = oran
    g = pd.DatetimeIndex(gunler).normalize()
    s = pd.Series({pd.Timestamp(d): float(v) for d, v in kayit}).sort_index()
    son_d, son_v = s.index[-1], s.iloc[-1]
    seviye = pd.Series(np.nan, index=g)
    ic = (g >= s.index[0]) & (g <= son_d)
    if ic.any():
        gec = s.reindex(s.index.union(g[ic])).interpolate(method="time").reindex(g[ic])
        seviye[ic] = gec.values
    dis = g > son_d
    if dis.any():
        seviye[dis] = son_v * (1.0 + r / 100.0) ** (((g[dis] - son_d).days) / 365.0)
    if seviye.notna().sum() < 2:
        # tum donem gozlem oncesi (gunler son gozlemden once degilse) -> hesaplanamaz
        return None
    ilk = seviye.first_valid_index()
    baz = float(seviye.loc[ilk])
    kum = (seviye / baz - 1.0) * 100.0
    varsayim_bas = max(g[0], son_d + pd.Timedelta(days=1))
    not_ = {"son_kayit": son_d.date(), "oran": round(r, 2), "tur": tur, "varsayim": bool(dis.any()), "varsayim_basi": varsayim_bas.date() if dis.any() else None}
    return kum, not_


def bir_ay_oncesine_gore(kum, gunler, toplamsal=False):
    """Kumulatif % serisi (genis aralikta, NaN'li) -> `gunler` icin 'bir ay once (takvim ayi) ile bugun arasindaki degisim' (%).
    Carpimsal: (1+k_t)/(1+k_onceki)-1 (fiyat, portfoy, enflasyon); toplamsal: k_t - k_onceki (basit faiz birikimi). Bir ay oncesi ya da bugun verisiz ise NaN."""
    g = pd.DatetimeIndex(gunler).normalize()
    onceki = g - pd.DateOffset(months=1)
    k_t = kum.reindex(g).astype(float).values
    k_o = kum.reindex(onceki).astype(float).values
    if toplamsal:
        d = k_t - k_o
    else:
        d = ((1.0 + k_t / 100.0) / (1.0 + k_o / 100.0) - 1.0) * 100.0
    return pd.Series(d, index=g)


def reel_getiri(nominal, enflasyon):
    """Nominal getiri (%) ve ayni donemin enflasyonu (%) -> reel getiri (%): (1+n)/(1+e)-1."""
    return ((1.0 + nominal / 100.0) / (1.0 + enflasyon / 100.0) - 1.0) * 100.0


def aylik_degisim(seriler):
    """{ad: 'bir ay oncesine gore degisim %' Series} -> DataFrame(index 'YYYY-MM' yeni ustte, kolon ad): her takvim ayinin son gecerli degeri
    (devam eden ay icin bugune kadarki son deger). Seri o ayda hic degere sahip degilse hucre NaN."""
    ayklar = {}
    for ad, s in seriler.items():
        s = s.dropna()
        if s.empty:
            continue
        ayklar[ad] = s.groupby(s.index.to_period("M")).last()
    if not ayklar:
        return pd.DataFrame()
    d = pd.DataFrame(ayklar)
    d.index = [str(p) for p in d.index]
    return d.sort_index(ascending=False)


# ------------------------------------------------------------------ butun kiyas
def kiyas_hazirla(url, acik, satislar, sermaye, olcutler=None, arsiv=None, bugun=None):
    """Portfoy (zaman agirlikli getiri) + olculer. Dondurur dict ya da None (gecerli lot yoksa):
    {'baslangic': date, 'seriler': {anahtar: 'bir ay oncesine gore degisim %' Series (gunler uzerinde)}, 'seviye': {anahtar: (Series, birim, ondalik)},
     'bilgi': hesap_getirisi bilgi, 'enflasyon': not ya da None, 'eksik': [olcut anahtarlari], 'faiz_son': {anahtar: son gozlem date}, 'kumulatif': {portfoy, enflasyon, reel} (ilk alistan bugune, %) ya da None}.
    olcutler: {dax/msci/altin/eurusd: Series}; arsiv: oran_arsivi ciktisi. Ag/DB yoksa verilenlerle calisir."""
    bugun = pd.Timestamp(bugun or dt.date.today()).normalize()
    lotlar = HG.lotlar(acik, satislar)
    ilk_alis = HG.baslangic_tarihi(lotlar)
    if ilk_alis is None:
        return None
    baslangic = HG.kiyas_baslangici(ilk_alis, ARSIV_BASLANGIC)
    gunler = gun_araligi(baslangic, bugun)                                   # gosterilen aralik
    genis = gun_araligi(pd.Timestamp(baslangic) - pd.DateOffset(months=1), bugun)   # bir ay geriye bakis icin
    fiyatlar = fiyat_gecmisi_eur(url, {l["ticker"] for l in lotlar}, (genis[0] - pd.Timedelta(days=10)).date())
    pgetiri, bilgi = HG.zaman_agirlikli_getiri(lotlar, sermaye, fiyatlar, genis)
    bilgi["deger"] = bilgi["deger"].reindex(gunler)
    seriler = {"portfoy": bir_ay_oncesine_gore(pgetiri, gunler)}
    seviye = {"portfoy": (bilgi["deger"], "EUR", 2)}
    eksik, faiz_son = [], {}
    for anahtar in ("dax", "msci", "altin", "eurusd"):
        r = fiyat_getirisi((olcutler or {}).get(anahtar), genis)
        if r is None:
            eksik.append(anahtar); continue
        seriler[anahtar] = bir_ay_oncesine_gore(r[0], gunler)
        seviye[anahtar] = (r[1].reindex(gunler), {"dax": "puan", "msci": "EUR", "altin": "EUR", "eurusd": "USD/EUR"}[anahtar], 2)
    arsiv = arsiv or {}
    for anahtar, seri, aylik in (("mevduat", "MEVDUAT_DE", True), ("estr", "ESTR", False), ("bund2y", "BUND2Y", False)):
        r = faiz_birikim(arsiv.get(seri), genis, aylik=aylik)
        if r is None:
            eksik.append(anahtar); continue
        seri_ay = bir_ay_oncesine_gore(r[0], gunler, toplamsal=True)
        if seri_ay.notna().sum() == 0:
            eksik.append(anahtar); continue
        seriler[anahtar] = seri_ay
        seviye[anahtar] = (r[1].reindex(gunler), "% yillik", 2)
        faiz_son[anahtar] = seri_ay.last_valid_index().date()
    enf = enflasyon_serisi(arsiv.get("HICP_DE"), genis)
    enf_not = None
    if enf is None:
        eksik.append("enflasyon")
    else:
        seriler["enflasyon"] = bir_ay_oncesine_gore(enf[0], gunler); enf_not = enf[1]
    # Enflasyona karsi performans: ilk alistan bugune portfoyun zaman agirlikli getirisi ile ayni donemin enflasyonu (HICP)
    kumulatif = None
    pk = pgetiri.reindex(gunler).dropna()
    if enf is not None and not pk.empty:
        e = enf[0].reindex(gunler)
        if e.iloc[0] == e.iloc[0] and e.iloc[-1] == e.iloc[-1]:
            enf_k = ((1.0 + e.iloc[-1] / 100.0) / (1.0 + e.iloc[0] / 100.0) - 1.0) * 100.0
            kumulatif = {"portfoy": float(pk.iloc[-1]), "enflasyon": float(enf_k), "reel": float(reel_getiri(float(pk.iloc[-1]), float(enf_k)))}
    return {"baslangic": pd.Timestamp(baslangic).date(), "ilk_alis": pd.Timestamp(ilk_alis).date(), "seriler": seriler, "seviye": seviye, "bilgi": bilgi,
            "enflasyon": enf_not, "eksik": eksik, "faiz_son": faiz_son, "kumulatif": kumulatif}


def pozisyon_kiyas_hazirla(url, acik, arsiv=None, bugun=None):
    """Pozisyon Bazli Getiri Karsilastirmasi (kullanici karari 19 Aralik 2026): ACIK pozisyonlardaki her varlik (instrument_id) ve enflasyon icin, her gun
    'bir ay oncesine gore degisim %' (Getiri Kiyaslamasi ile ayni mantik; hicbir cizgi baslangictan sifirlanmaz). Degisim varligin KENDI fiyat degisimidir, alis tarihine
    bagli degildir; ayni varligin birden cok alisi tek cizgidir. Dondurur dict ya da None (gecerli lot yok):
    {'baslangic', 'ilk_alis': date, 'alislar': {instrument_id: [alis date]}, 'seriler': {instrument_id | 'enflasyon': Series}, 'seviye': {instrument_id: EUR kapanis Series},
     'fiyatsiz': [instrument_id], 'enflasyon': not ya da None}."""
    bugun = pd.Timestamp(bugun or dt.date.today()).normalize()
    lotlar = HG.lotlar(acik, None)
    ilk_alis = HG.baslangic_tarihi(lotlar)
    if ilk_alis is None:
        return None
    alislar = {}
    for l in sorted(lotlar, key=lambda x: x["alis"]):
        alislar.setdefault(l["ticker"], []).append(pd.Timestamp(l["alis"]).date())
    baslangic = HG.kiyas_baslangici(ilk_alis, ARSIV_BASLANGIC)
    gunler = gun_araligi(baslangic, bugun)
    genis = gun_araligi(pd.Timestamp(baslangic) - pd.DateOffset(months=1), bugun)
    fiyatlar = fiyat_gecmisi_eur(url, set(alislar), (genis[0] - pd.Timedelta(days=10)).date())
    seriler, seviye, fiyatsiz = {}, {}, []
    for iid in alislar:
        r = fiyat_getirisi(fiyatlar.get(iid), genis)
        s = bir_ay_oncesine_gore(r[0], gunler) if r is not None else None
        if s is None or s.notna().sum() == 0:
            fiyatsiz.append(iid); continue
        seriler[iid] = s
        seviye[iid] = r[1].reindex(gunler)
    enf = enflasyon_serisi((arsiv or {}).get("HICP_DE"), genis)
    enf_not = None
    if enf is not None:
        seriler["enflasyon"] = bir_ay_oncesine_gore(enf[0], gunler); enf_not = enf[1]
    return {"baslangic": pd.Timestamp(baslangic).date(), "ilk_alis": pd.Timestamp(ilk_alis).date(), "alislar": alislar, "seriler": seriler, "seviye": seviye,
            "fiyatsiz": fiyatsiz, "enflasyon": enf_not}

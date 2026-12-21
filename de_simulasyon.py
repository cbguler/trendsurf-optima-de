# -*- coding: utf-8 -*-
"""Optimizasyon yontemi simulasyonu (kullanici karari 19 Aralik 2026): hangi yontem Almanya piyasalarinda daha az riskli ve daha karli?

Kurallar (kullanici): her donem 1.000 EUR ile baslar; her gun degerlendirilir; alinmis bir varlik, alistan sonraki ZIRVE kapanisindan %2 dustugunde SATILIR (o gunun
kapanisindan); satis bedeli takas suresi dolunca (hisse/ETF/ETC/tahvil/nakit ETF: 2 is gunu; kripto ve doviz: ayni gun) kullanilabilir olur; bos yer ve kullanilabilir nakit
olduysa ayni gun yeni varlik alinabilir. TUM alim/satim/sermaye hareketleri Portfoyum'un muhasebe modulu (de_portfoy: ekle / sat / sermaye_ekle) ile kaydedilir.
Secimler (kullanici onayi 19.12.2026): Orta risk profili, en fazla 5 varlik, komisyon ve vergi YOK (sonraki adimda), 8 yontem.
Yorumlar / varsayimlar (raporda da belirtilir):
  * ALIM KURALI (kullanici, 20.12.2026): alinan varlik zirvesinden belirlenen yuzde kadar dusunce otomatik satilir; satistan elde edilen tutar (takas dolunca) ile 'Onerilen Dagilim'
    listesinin en ustundeki (elde olmayan) varlik satin alinir; dongu boyle surer. Ilk gun sermaye yontemin agirliklariyla bolunur. Nakit, satis bedeli kadar degil KULLANILABILIR TUTAR kadar
    harcanir (tam adet yuvarlamasindan artan nakit sonraki alima eklenir).
  * STOP FIYATI (kullanici, 20.12.2026): varlik esigin (zirve x (1 - stop)) altina dustugu anda esik fiyatindan satilir, kapanis fiyatindan degil. Veritabaninda gun ici en
    yuksek/dusuk YOK (yalniz kapanis ve hacim): kapanisi esigin altinda olan ilk gun esik fiyatindan satilir; gun icinde esigi gecip kapanisi ustte kalan dususler gorulmez, bosluk
    (gap) acilislari esik fiyatindan satilmis sayilir (iyimser). Zirve en yuksek KAPANIS'tir. Gecikmeli secenekte (ertesi gun) satis ertesi gunun kapanisindandir.
  * Gostergeler (Ret3M, volatilite, MA20, SMA60) her gun YALNIZ o gune kadarki fiyatlardan hesaplanir. Optima skoru tarihsel olarak yalniz fiyattan (temel veri YOK) ve haftada
    bir hesaplanir; gunler arasi son hesaplanan skor kullanilir.
  * Evren: bugun listelenmis enstrumanlar (sonradan listeden cikanlar yok -> sagkalim yanliligi); hissede 'guvenilir' bayragi bugunku degerleme verisinden.
  * Zirve = alistan sonraki en yuksek kapanis; stop gunu kapanista kontrol edilir ve o kapanistan satilir (tam %2'de degil).
  * Ayni gun satilan varlik o gun yeniden alinmaz."""
import datetime as dt
import math
import os

import numpy as np
import pandas as pd

import de_kategori as K
import de_optimizasyon as O
import de_portfoy as PF
import skor_motoru as S

SERMAYE = 1000.0
MAX_VARLIK = 5
RISK = "Orta"
STOP = 0.02
TAKAS_GUN = 2
ANLIK_TAKAS = {"Kripto", "Döviz"}
MIN_NAKIT = 10.0                 # bundan az kullanilabilir nakitle alim denenmez (toz)
VERI_YASI = O.MAX_VERI_YASI_GUN
HAFTALIK = 5                     # skor kac islem gunude bir hesaplanir
HAVUZ = O.HAVUZ                 # klasik yontemler: Trend-Risk havuzunun buyuklugu
AGIRLIK_TAVAN = O.AGIRLIK_TAVAN
KOV_PENCERE = O.KOV_PENCERE

YONTEMLER = {
    "trend_risk": "Trend-Risk (uygulamadaki strateji)",
    "kuresel": "Küresel / Optimal Dağılım (Optima skoru, risk ağırlıklı)",
    "kategori_guvenceli": "Kategori Güvenceli (Optima skoru, her kategoriden)",
    "optima_skor": "Saf Optima Skoru (en yüksek skorlu 5, kategori kısıtsız)",
    "esit_agirlik": "Eşit ağırlık (Trend-Risk havuzunun en iyi 5'i, kategori kısıtsız)",
    "min_varyans": "Minimum varyans (Trend-Risk havuzu, 60 günlük kovaryans)",
    "risk_paritesi": "Risk paritesi (Trend-Risk havuzu, 60 günlük kovaryans)",
    "maks_sharpe": "Maksimum Sharpe (Trend-Risk havuzu, momentum beklentisi)",
}
KLASIK = ("esit_agirlik", "min_varyans", "risk_paritesi", "maks_sharpe")


# ------------------------------------------------------------------ veri hazirlama
class Veri:
    pass


def bolunme_duzelt(fiyat, bolunmeler, esik=0.25):
    """Kapanislar Yahoo'da bolunmeye gore duzeltilmis olarak yuklenir ama eski satirlar bolunme sonradan olunca duzeltilmemis kalabilir. bolunmeler: (instrument_id, d, pay, payda).
    Bolunme gunundeki fiyat sicramasi bolunme oranina uyuyorsa (seri DUZELTILMEMIS) bolunme oncesi fiyatlar oranla carpilir, hacim bolunur. Sicrama yoksa (seri zaten duzeltilmis) dokunulmaz.
    Dondurur (duzeltilmis DataFrame, [(instrument_id, d, oran)])."""
    f = fiyat.copy()
    f["d"] = pd.to_datetime(f["d"])
    uygulanan = []
    for iid, d, pay, payda in bolunmeler:
        if not (pay and payda) or pay <= 0 or payda <= 0 or abs(math.log(pay / payda)) < 0.1:
            continue
        d = pd.Timestamp(d)
        m = f["instrument_id"] == iid
        once = f[m & (f["d"] < d)]
        sonra = f[m & (f["d"] >= d)]
        if once.empty or sonra.empty:
            continue
        c0 = float(once.sort_values("d")["close"].iloc[-1])
        c1 = float(sonra.sort_values("d")["close"].iloc[0])
        beklenen = payda / pay                  # fiyat bu kadar carpilir (60:1 bolunmede 1/60)
        if c0 > 0 and abs(c1 / c0 - beklenen) / beklenen < esik:
            sel = m & (f["d"] < d)
            f.loc[sel, "close"] = f.loc[sel, "close"] * beklenen
            if "volume" in f.columns:
                f.loc[sel, "volume"] = f.loc[sel, "volume"] / beklenen
            uygulanan.append((int(iid), d.date(), pay / payda))
    return f, uygulanan


def veri_hazirla(fiyat, meta, onceki_gun=None):
    """fiyat: uzun DataFrame (instrument_id, d, close, volume); meta: instrument_id, mnemonic, name, instrument_type, product_group_desc, currency, guvenilir.
    onceki_gun: {instrument_id: fiyat tablosundaki ilk gunden onceki kapanis sayisi}. Kategorisi olmayan (optimizasyona girmeyen) enstrumanlar atilir.
    Takvim: hafta ici gunler, enstrumanlarin cogunun (>= %25) islem gordugu gunler (resmi tatiller elenir). Dondurur Veri."""
    m = meta.copy()
    m["Kategori"] = [K.kategori(t, g, a, p)[0] for t, g, a, p in zip(m["instrument_type"], m["product_group_desc"], m["name"], m["currency"])]
    m = m[m["Kategori"].notna()].reset_index(drop=True)
    f = fiyat[fiyat["instrument_id"].isin(set(m["instrument_id"]))].copy()
    f["d"] = pd.to_datetime(f["d"])
    f = f[f["close"] > 0]
    P = f.pivot_table(index="d", columns="instrument_id", values="close", aggfunc="last")
    R = f.pivot_table(index="d", columns="instrument_id", values="volume", aggfunc="last").reindex(columns=P.columns)   # doviz hacimsiz: tum sutun NaN
    kripto = set(m.loc[m["instrument_type"] == "CRYPTO", "instrument_id"])
    sayi = P.drop(columns=[c for c in P.columns if c in kripto]).notna().sum(axis=1)
    esik = 0.25 * float(sayi.quantile(0.95)) if len(sayi) else 0
    takvim = P.index[(P.index.weekday < 5) & (sayi.reindex(P.index).values >= esik)]
    ids = [i for i in m["instrument_id"] if i in P.columns]
    m = m[m["instrument_id"].isin(ids)].reset_index(drop=True)
    ids = m["instrument_id"].tolist()
    v = Veri()
    v.meta = m
    v.ids = np.array(ids)
    v.dates = pd.DatetimeIndex(takvim)
    v.obs = P.reindex(takvim)[ids].notna().values
    v.C = P.reindex(takvim)[ids].ffill().values
    v.R = R.reindex(takvim)[ids].values
    kum = P[ids].notna().cumsum().reindex(takvim).ffill().fillna(0).values
    ob = pd.Series(onceki_gun or {}).reindex(ids).fillna(0).values
    v.gun = kum + ob[None, :]
    T = len(takvim)
    poz = np.where(v.obs, np.arange(T)[:, None], -1)
    v.son_poz = np.maximum.accumulate(poz, axis=0)
    td = np.array(takvim.values, dtype="datetime64[D]")
    sp = np.where(v.son_poz >= 0, v.son_poz, 0)
    v.yas = np.where(v.son_poz >= 0, (td[:, None] - td[sp]).astype(int), 10 ** 6)
    v.kat = m["Kategori"].values
    v.tur = m["instrument_type"].values
    v.ticker = m["mnemonic"].fillna(m["instrument_id"].astype(str)).astype(str).values
    v.ad = m["name"].fillna("").astype(str).values
    v.guvenilir = m["guvenilir"].fillna(False).astype(bool).values
    v.kolon = {int(i): k for k, i in enumerate(ids)}
    v.A = v.H = v.L = None          # gun ici acilis / yuksek / dusuk (gunici_ekle ile doldurulur; yoksa kapanis mantigina donulur)
    v.td = td
    return v


def gostergeler(v):
    """Her gun icin YALNIZ o gune kadarki fiyatlardan: ret1m, ret3m (90 takvim gunu), vol (63 gun, yillik %), ma20_oran, sma60_alti (1.0/0.0/NaN), ciro (20 gun ort. EUR)."""
    C = pd.DataFrame(v.C, index=v.dates)
    g = type("G", (), {})()
    g.ret1m = ((C / C.shift(22) - 1) * 100).values
    pos = np.searchsorted(v.td, v.td - 90, side="right") - 1
    baz = np.where((pos >= 0)[:, None], v.C[np.where(pos >= 0, pos, 0)], np.nan)
    g.ret3m = np.where(baz > 0, (v.C / baz - 1) * 100, np.nan)
    g.vol = (C.pct_change().rolling(63, min_periods=11).std() * (252 ** 0.5) * 100).values
    ma20 = C.rolling(20).mean()
    g.ma20_oran = (C / ma20).values
    ma60 = C.rolling(60).mean()
    s60 = (C < ma60).astype(float)
    s60[ma60.isna()] = np.nan
    g.sma60_alti = s60.values
    crypto = (v.tur == "CRYPTO")[None, :]
    ciro = np.where(crypto, v.R, v.C * v.R)
    g.ciro = pd.DataFrame(ciro, index=v.dates).rolling(20, min_periods=5).mean().values
    return g


def uygun_mu(v, g, i):
    """i. gun skor hesabina girebilen sutunlar: taze fiyat, yeterli bar, likit (doviz haric)."""
    ok = (v.yas[i] <= VERI_YASI) & ~np.isnan(v.C[i]) & (v.gun[i] >= S.MIN_GUN)
    liq = (np.nan_to_num(g.ciro[i], nan=0.0) >= O.MIN_CIRO_EUR) | (v.kat == "Döviz")
    return ok & liq


_GLOBAL = {}


def _skor_gunu(i):
    v, g = _GLOBAL["v"], _GLOBAL["g"]
    cols = np.nonzero(uygun_mu(v, g, i))[0]
    cikti = np.full(len(v.ids), np.nan)
    if len(cols) == 0:
        return i, cikti
    ogeler = [(v.tur[j], g.vol[i, j]) for j in cols if g.vol[i, j] == g.vol[i, j] and g.vol[i, j] > 0]
    esik = S.vol_esiklerini_hesapla(ogeler)
    bas = max(0, i - 299)
    idx = v.dates[bas:i + 1]
    for j in cols:
        c = pd.Series(v.C[bas:i + 1, j], index=idx)
        vol = pd.Series(v.R[bas:i + 1, j], index=idx)
        r = S.hesapla(c, vol, has_fundamental=False, gecmis_gun=int(v.gun[i, j]), vol_esik=esik.get(v.tur[j]))
        if r.get("durum") == "ok":
            cikti[j] = r["skor"]
    return i, cikti


def skorlari_hesapla(v, g, gun_idx, islem=1, ilerleme=None):
    """Optima skoru (yalniz fiyattan): gun_idx icindeki her `HAFTALIK`. gunde hesaplanir; dondurur (T x N) matris (hesaplanmayan gunler son hesaplanan degerle doldurulur)."""
    hedef = list(gun_idx[::HAFTALIK])
    _GLOBAL["v"], _GLOBAL["g"] = v, g
    if islem > 1 and len(hedef) > 4:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(islem) as p:
            sonuc = p.map(_skor_gunu, hedef, chunksize=2)
    else:
        sonuc = []
        for k, i in enumerate(hedef):
            sonuc.append(_skor_gunu(i))
            if ilerleme is not None:
                ilerleme(k + 1, len(hedef))
    T, N = v.C.shape
    sk = np.full((T, N), np.nan)
    for i, row in sonuc:
        sk[i] = row
    d = pd.DataFrame(sk, index=v.dates).ffill(limit=HAFTALIK - 1)     # yalniz hesaplanan gunlerde dolu; ileri tasima en fazla bir sonraki hesaba kadar
    return d.values


# ------------------------------------------------------------------ gunluk evren ve yontemler
def evren_gunu(v, g, sk, i, ciro_esik=None, turler=None):
    """O.optimize'in bekledigi evren DataFrame'i (i. gun, o gune kadarki bilgiyle). ciro_esik: 20 gunluk ort. ciro (EUR) bunun altindaki varliklar (doviz haric) evrenden cikarilir.
    turler: verilirse yalniz bu kategorilerdeki (Hisse, ETF, ...) varliklar evrende kalir."""
    ok = (v.yas[i] <= VERI_YASI) & ~np.isnan(v.C[i])
    if turler:
        ok = ok & np.isin(v.kat, list(turler))
    if ciro_esik:
        ok = ok & ((np.nan_to_num(g.ciro[i], nan=0.0) >= ciro_esik) | (v.kat == "Döviz"))
    idx = np.nonzero(ok)[0]
    sp = v.son_poz[i, idx]
    d = pd.DataFrame({
        "instrument_id": v.ids[idx], "Ticker": v.ticker[idx], "Ad": v.ad[idx], "Kategori": v.kat[idx], "Son_Fiyat": v.C[i, idx],
        "fiyat_tarihi": v.dates[sp], "ort_ciro": g.ciro[i, idx], "Skor": sk[i, idx], "bayat": False, "RSI": np.nan,
        "Ret1M": g.ret1m[i, idx], "Ret3M": g.ret3m[i, idx], "Vol": g.vol[i, idx], "MA20_Oran": g.ma20_oran[i, idx],
        "SMA60_Alti": g.sma60_alti[i, idx], "Veri_Sinirli": v.gun[i, idx] < S.YAS_ESIKLERI[0], "guvenilir": v.guvenilir[idx],
        "sinyal": None, "_kol": idx})
    return d


def _hedef_optimize(d, equity, yontem, ref, mv=MAX_VARLIK, risk=RISK):
    sonuc = O.optimize(d, equity, O.RISK_AGIRLIK[risk], mv, ref, yontem)
    return [(int(r["instrument_id"]), 1.0 / mv) for r in sonuc["secilenler"] if r.get("instrument_id") is not None]


def _hedef_optima_skor(d, equity, ref, mv=MAX_VARLIK):
    per = equity / mv
    ort = O.kategori_ortancalari(d)
    parcalar = [O.skor_havuzu(d, c, ref, ort) for c in O.KATEGORILER]
    parcalar = [p for p in parcalar if not p.empty]
    if not parcalar:
        return []
    h = pd.concat(parcalar).sort_values(["_skor", "Ticker"], ascending=[False, True], kind="mergesort")
    cikti = []
    for _, r in h.iterrows():
        if r["Kategori"] not in O.KESIRLI and r["Son_Fiyat"] > per:
            continue
        cikti.append((int(r["instrument_id"]), 1.0 / mv))
        if len(cikti) >= mv:
            break
    return cikti


def trend_havuzu(d, equity, ref, mv=MAX_VARLIK):
    """Klasik yontemlerin adaylari: kategori kisitsiz Trend-Risk havuzu (SAT degil, fiyat > SMA60, Ret3M > 0, likit, yeterli veri), risk basina getiri sirali, ilk max(HAVUZ, mv)."""
    per = equity / mv
    parcalar = [O.havuz(d, c, ref) for c in O.KATEGORILER]
    parcalar = [p for p in parcalar if not p.empty]
    if not parcalar:
        return pd.DataFrame()
    h = pd.concat(parcalar)
    h = h[[(k in O.KESIRLI) or (f <= per) for k, f in zip(h["Kategori"], h["Son_Fiyat"])]]
    return h.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort").head(max(HAVUZ, mv))


_sinirla = O._sinirla            # klasik yontemlerin agirlik hesabi canli uygulamayla ortaktir (de_optimizasyon)
agirliklar = O.agirliklar


def _hedef_klasik(v, d, equity, yontem, ref, i, mv=MAX_VARLIK):
    h = trend_havuzu(d, equity, ref, mv)
    if h.empty:
        return []
    kol = h["_kol"].values.astype(int)
    lo = max(0, i - KOV_PENCERE)
    fiyat = pd.DataFrame(v.C[lo:i + 1][:, kol])
    getiri = np.log(fiyat).diff().iloc[1:]
    iyi = [j for j in range(len(kol)) if getiri.iloc[:, j].notna().all() and len(getiri) >= 20]
    if len(iyi) < 2:
        n = min(mv, len(h))
        return [(int(x), 1.0 / n) for x in h["instrument_id"].values[:n]]
    h = h.iloc[iyi]
    getiri = getiri.iloc[:, iyi]
    mu = (h["Ret3M"].astype(float).values / 100.0) * 4.0
    w = agirliklar(yontem, getiri.values, mu)
    sira = np.argsort(-w, kind="mergesort")[:mv]
    w5 = _sinirla(w[sira], max(AGIRLIK_TAVAN, 1.0 / len(sira) + 1e-9))
    return [(int(h["instrument_id"].values[k]), float(x)) for k, x in zip(sira, w5)]


def hedef_sec(v, g, sk, i, equity, yontem, ciro_esik=None, mv=MAX_VARLIK, risk=RISK, turler=None):
    """Yontemin o gun almak istedigi [(instrument_id, agirlik)] listesi (sirali). mv: en cok varlik, risk: risk profili, turler: izinli kategoriler (None = hepsi)."""
    d = evren_gunu(v, g, sk, i, ciro_esik, turler)
    ref = v.dates[i].date()
    if yontem in ("trend_risk", "kuresel", "kategori_guvenceli"):
        return _hedef_optimize(d, equity, yontem, ref, mv, risk)
    if yontem == "optima_skor":
        return _hedef_optima_skor(d, equity, ref, mv)
    return _hedef_klasik(v, d, equity, yontem, ref, i, mv)


# ------------------------------------------------------------------ motor
def gunici_ekle(v, kayitlar):
    """kayitlar: [(instrument_id, tarih, o_bp, h_bp, l_bp)] (de_gunici.oku). v.A / v.H / v.L matrisleri (gun x enstruman; veri yoksa NaN) olusturulur.
    Dondurur doldurulan (gozlenen) hucre sayisi."""
    T, N = v.C.shape
    v.A, v.H, v.L = (np.full((T, N), np.nan) for _ in range(3))
    if not kayitlar:
        return 0
    iid = np.array([k[0] for k in kayitlar])
    kol = np.array([v.kolon.get(int(x), -1) for x in iid])
    gun = v.dates.get_indexer(pd.to_datetime([k[1] for k in kayitlar]))
    o, h, l = (np.array([k[n] for k in kayitlar], dtype=float) for n in (2, 3, 4))
    ok = (kol >= 0) & (gun >= 0)
    kol, gun, o, h, l = kol[ok], gun[ok], o[ok], h[ok], l[ok]
    ok = v.obs[gun, kol]
    kol, gun, o, h, l = kol[ok], gun[ok], o[ok], h[ok], l[ok]
    c = v.C[gun, kol]
    v.A[gun, kol] = c * (1.0 + o / 10000.0)
    v.H[gun, kol] = c * (1.0 + h / 10000.0)
    v.L[gun, kol] = c * (1.0 - l / 10000.0)
    return int(len(kol))


def stop_degerlendir(kapanis, acilis, yuksek, dusuk, tepe, stop):
    """Bir gun icin otomatik stop: dondurur (satis_fiyati ya da None, yeni_tepe). esik = zirve x (1 - stop).
    Gun ici veri yoksa (NaN): kapanisi esigin altindaysa esikten satilir, zirve en yuksek kapanistir.
    Gun ici veri varsa (kullanici karari 20.12.2026: esik asildigi andaki fiyattan satilir):
      * acilis esigin altindaysa (bosluk) acilis fiyatindan satilir;
      * gunun yolu bilinmedigi icin standart varsayim: yukselen gunde (kapanis >= acilis) once dusuk, sonra yuksek; dusen gunde once yuksek, sonra dusuk.
        Yukselen gunde dusuk <= eski esik ise eski esikten; aksi halde zirve gunun yuksegiyle yukselir ve kapanis yeni esigin altindaysa yeni esikten satilir.
        Dusen gunde zirve once yuksegiyle yukselir; dusuk yeni esigin altindaysa yeni esikten satilir."""
    esik0 = (1.0 - stop) * tepe
    if not (np.isfinite(acilis) and np.isfinite(yuksek) and np.isfinite(dusuk)):
        if kapanis <= esik0:
            return esik0, tepe
        return None, max(tepe, kapanis)
    if acilis <= esik0:
        return acilis, tepe
    if kapanis >= acilis:
        if dusuk <= esik0:
            return esik0, tepe
        yeni = max(tepe, yuksek, kapanis)
        esik1 = (1.0 - stop) * yeni
        if kapanis <= esik1:
            return esik1, yeni
        return None, yeni
    yeni = max(tepe, yuksek)
    esik1 = (1.0 - stop) * yeni
    if dusuk <= esik1:
        return esik1, yeni
    return None, yeni


SECENEK = {"ciro_esik": None, "gecikme": 0, "bekleme": 0, "kayma": 0.0, "ucret": 0.0, "spread": 0.0, "stop": STOP, "max_varlik": MAX_VARLIK, "risk": RISK, "turler": None}


def simule_et(v, g, sk, yontem, bas, bit, url, uid, sermaye=SERMAYE, secenek=None, gun_sonu=None):
    """Tek yontem, tek donem. Muhasebe: de_portfoy (url, uid). Dondurur {'egri': Series(gunluk toplam deger), 'islemler': [...], 'son': {...}}.
    gun_sonu: istege bagli geri cagri gun_sonu(i, gun, durum) her gunun sonunda (muhasebe denetimi icin); durum = {'hazir','bekleyen','pozlar','toplam','islemler'}.
    secenek: ciro_esik (EUR, None=yok), gecikme (0: karar gunu kapanisi; 1: karar bir gun, islem ertesi islem gunu kapanisinda), bekleme (stop satisindan sonra ayni varligi yeniden almadan once beklenecek islem gunu),
    kayma (oran, ornegin 0.02: gunici/esik fiyatindan yapilan stop satislari hesaplanan fiyatin bu oran kadar altinda gerceklesmis sayilir; gecikmeli modda uygulanmaz, orada satis ertesi kapanistadir),
    ucret (EUR, her alim ve her satis emri basina sabit komisyon), spread (oran, taraf basina: alis piyasa fiyatinin (1+spread) kati, satis (1-spread) kati fiyattan gerceklesir). Acik pozisyonlar donem sonunda kapanis fiyatiyla
    degerlenir, cikis maliyeti dusulmez. Maliyet secenekleri muhasebe kayitli modda (url verilmis) desteklenmez."""
    sc = dict(SECENEK)
    sc.update(secenek or {})
    gecikme, bekleme, esik = int(sc["gecikme"]), int(sc["bekleme"]), sc["ciro_esik"]
    kayma = float(sc.get("kayma") or 0.0)
    ucret = float(sc.get("ucret") or 0.0)
    spread = float(sc.get("spread") or 0.0)
    if url is not None and (ucret or spread):
        raise ValueError("ucret/spread secenekleri muhasebe kayitli modda desteklenmez")
    stop, mv, risk, turler = sc["stop"], int(sc["max_varlik"]), sc["risk"], sc["turler"]       # stop: kesir (0,02 = %2), None = stopsuz
    kayit = url is not None                                                                       # url yoksa Portfoyum muhasebesine yazilmaz (uygulama ici kullanim)
    gunler = [i for i, d in enumerate(v.dates) if bas <= d.date() <= bit]
    if not gunler:
        return None
    ilk = v.dates[gunler[0]].date()
    if kayit:
        PF.sermaye_ekle(url, uid, "DEPOSIT", sermaye, ilk, not_="simulasyon baslangic sermayesi")
    st = {"hazir": float(sermaye)}
    bekleyen, pozlar, islemler, egri = [], {}, [], {}
    son_satis = {}
    bek_sat, bek_al = [], []

    def sat(iid, i, gun, fiyat=None):
        p = pozlar[iid]
        j = v.kolon[iid]
        fiyat = float(v.C[i, j]) if fiyat is None else float(fiyat)     # fiyat verilirse (stop fiyati) o fiyattan, yoksa gunun kapanisindan
        if kayit:
            r = PF.sat(url, uid, p["satir"], p["adet"], fiyat, gun, 0.0, 0.0, f"stop %{stop * 100:g}", kimlik={"mnemonic": v.ticker[j], "name": v.ad[j], "tur": v.tur[j]})
            if not r.get("ok"):
                raise RuntimeError(f"satis reddedildi: {r}")
        fiyat = fiyat * (1.0 - spread)                                  # spread: satis alis fiyatinin altindan gerceklesir
        tutar = max(p["adet"] * fiyat - ucret, 0.0)                     # sabit emir ucreti satis bedelinden duser
        if v.kat[j] in ANLIK_TAKAS:
            st["hazir"] += tutar
        else:
            bekleyen.append((i + TAKAS_GUN, tutar))
        islemler.append({"gun": gun, "yon": "SAT", "iid": iid, "adet": p["adet"], "fiyat": fiyat, "alis_fiyat": p["maliyet"], "alis_gun": p["alis_gun"]})
        son_satis[iid] = i
        del pozlar[iid]

    def al(iid, tutar, i, gun):
        j = v.kolon[iid]
        piyasa = float(v.C[i, j])
        fiyat = piyasa * (1.0 + spread)                                 # spread: alis piyasa fiyatinin ustunden gerceklesir
        tutar = min(tutar, st["hazir"]) - ucret                          # sabit emir ucreti alim tutarindan once ayrilir
        if tutar <= 0:
            return False
        adet = math.floor(tutar / fiyat * 1e8) / 1e8 if v.kat[j] in O.KESIRLI else float(int(tutar / fiyat))
        if adet <= 0 or adet * fiyat + ucret > st["hazir"] + 1e-9:
            return False
        satir = PF.ekle(url, uid, iid, adet, fiyat, gun, not_=yontem) if kayit else None
        st["hazir"] -= adet * fiyat + ucret
        pozlar[iid] = {"satir": satir, "adet": adet, "maliyet": fiyat, "tepe": piyasa, "alis_gun": gun}
        islemler.append({"gun": gun, "yon": "AL", "iid": iid, "adet": adet, "fiyat": fiyat})
        return True

    def al_toplu(adaylar, i, gun):
        """Kullanilabilir nakit (satis bedelleri, takasi dolanlar ve onceki alimlardan artan tutar) bos yerlere, 'Onerilen Dagilim' listesinin en ustundeki varliklardan baslayarak
        harcanir. Bos yer birse tum nakit listedeki ilk (zaten elde olmayan) varliga gider; birden cok bos yer varsa nakit, yontemin agirliklariyla orantili bolunur
        (ilk gun: sermaye yontemin agirliklariyla bolunur). Tam adetli bir varligin fiyati payina yetmiyorsa o atlanir, listede siradaki denenir."""
        sira = list(adaylar)
        bos = mv - len(pozlar)
        while bos > 0 and sira and st["hazir"] >= MIN_NAKIT:
            grup, sira = sira[:bos], sira[bos:]
            nakit = st["hazir"]
            agirlik = sum(w for _, w in grup)
            for iid, w in grup:
                pay = nakit * (w / agirlik if agirlik > 0 else 1.0 / len(grup))
                if al(iid, pay, i, gun):
                    bos -= 1

    def deger_hesapla(i):
        d = sum(p["adet"] * float(v.C[i, v.kolon[iid]]) for iid, p in pozlar.items())
        return st["hazir"] + sum(x[1] for x in bekleyen) + d

    for i in gunler:
        gun = v.dates[i].date()
        yeni = [x for x in bekleyen if x[0] <= i]
        st["hazir"] += sum(x[1] for x in yeni)
        bekleyen[:] = [x for x in bekleyen if x[0] > i]
        satilan = set()
        if gecikme:      # dunku kararlarin bugunun kapanisindaki icrasi
            for iid in list(bek_sat):
                if iid in pozlar and v.obs[i, v.kolon[iid]]:
                    sat(iid, i, gun)
                    satilan.add(iid)
                    bek_sat.remove(iid)
                elif iid not in pozlar:
                    bek_sat.remove(iid)
            adaylar = [(iid, w) for iid, w in bek_al
                       if iid not in pozlar and iid not in satilan and v.obs[i, v.kolon[iid]] and not (bekleme and i - son_satis.get(iid, -10 ** 9) < bekleme)]
            al_toplu(adaylar, i, gun)
            bek_al = []
        for iid, p in list(pozlar.items()):
            j = v.kolon[iid]
            if not v.obs[i, j] or iid in bek_sat:
                continue
            fiyat = float(v.C[i, j])
            if stop is None:
                p["tepe"] = max(p["tepe"], fiyat)
            elif gecikme:       # karar kapanista verilir (kapanis mantigi), islem ertesi gunun kapanisinda
                if fiyat <= (1.0 - stop) * p["tepe"]:
                    bek_sat.append(iid)
                else:
                    p["tepe"] = max(p["tepe"], fiyat)
            else:
                nan = np.nan
                sf, p["tepe"] = stop_degerlendir(fiyat, v.A[i, j] if v.A is not None else nan, v.H[i, j] if v.H is not None else nan,
                                                 v.L[i, j] if v.L is not None else nan, p["tepe"], stop)
                if sf is not None:
                    sat(iid, i, gun, sf * (1.0 - kayma))        # otomatik stop (kayma: hesaplanan fiyatin altinda gerceklesme payi): esik asildigi andaki fiyattan (gun ici veri varsa), yoksa esik fiyatindan
                    satilan.add(iid)
        toplam = deger_hesapla(i)
        bos = mv - len(pozlar)
        if bos > 0 and st["hazir"] >= MIN_NAKIT:
            hedefler = [(iid, w) for iid, w in hedef_sec(v, g, sk, i, toplam, yontem, esik, mv, risk, turler)
                        if iid not in pozlar and iid not in satilan and not (bekleme and i - son_satis.get(iid, -10 ** 9) < bekleme)]
            if gecikme:
                bek_al = hedefler
            else:
                al_toplu(hedefler, i, gun)
                toplam = deger_hesapla(i)
        egri[v.dates[i]] = toplam
        if gun_sonu is not None:
            gun_sonu(i, gun, {"hazir": st["hazir"], "bekleyen": list(bekleyen), "pozlar": pozlar, "toplam": toplam, "islemler": islemler})
    son_i = gunler[-1]
    acik = {iid: p["adet"] * float(v.C[son_i, v.kolon[iid]]) for iid, p in pozlar.items()}
    return {"egri": pd.Series(egri), "islemler": islemler, "son": {"nakit_hazir": st["hazir"], "bekleyen": sum(x[1] for x in bekleyen), "acik_deger": sum(acik.values()),
            "acik": {iid: (pozlar[iid]["adet"], float(v.C[son_i, v.kolon[iid]])) for iid in pozlar}}, "gunler": len(gunler)}


def referans_al_tut(v, bas, bit, iid, sermaye=SERMAYE):
    """Referans: ilk gun 1.000 EUR ile tam adet al, tut (MSCI World ETF). Dondurur gunluk deger Series ya da None."""
    j = v.kolon.get(int(iid))
    gunler = [i for i, d in enumerate(v.dates) if bas <= d.date() <= bit]
    if j is None or not gunler:
        return None
    f0 = float(v.C[gunler[0], j])
    if not f0 > 0:
        return None
    adet = int(sermaye / f0)
    nakit = sermaye - adet * f0
    return pd.Series({v.dates[i]: nakit + adet * float(v.C[i, j]) for i in gunler})


# ------------------------------------------------------------------ olcutler ve rapor
def olcutler(egri, islemler, sermaye=SERMAYE):
    e = egri.astype(float)
    son = float(e.iloc[-1])
    getiri = e.pct_change().dropna()
    zirve = e.cummax()
    mdd = float(((e / zirve) - 1.0).min() * 100.0)
    vol = float(getiri.std() * math.sqrt(252) * 100.0) if len(getiri) > 2 else 0.0
    ort = float(getiri.mean() * 252 * 100.0) if len(getiri) > 2 else 0.0
    sharpe = (ort / vol) if vol > 1e-9 else 0.0
    kapanan = [x for x in islemler if x["yon"] == "SAT"]
    kazanan = sum(1 for x in kapanan if x["fiyat"] > x["alis_fiyat"])
    return {"son": son, "getiri": (son / sermaye - 1.0) * 100.0, "mdd": mdd, "vol": vol, "sharpe": sharpe,
            "alim": sum(1 for x in islemler if x["yon"] == "AL"), "satis": len(kapanan), "devir": sum(x["adet"] * x["fiyat"] for x in islemler) / sermaye * 100.0, "kazanan_oran": (kazanan / len(kapanan) * 100.0) if kapanan else None}


def tutarlilik(url, uid, sim, v, bit):
    """Muhasebe modulu ile simulasyonu karsilastirir: nakit (PF.nakit_hesapla) + acik pozisyon degeri = simulasyon toplami. Dondurur dict (fark EUR)."""
    acik = PF.listele(url, uid)
    sat = PF.satislar(url, uid)
    ser = PF.sermaye_listele(url, uid)
    maliyet = float((acik["quantity"] * acik["unit_cost_eur"]).sum()) if not acik.empty else 0.0
    n = PF.nakit_hesapla(ser, maliyet, sat)
    son = sim["egri"].index[-1]
    i = int(v.dates.get_loc(son))
    deger = sum(float(r.quantity) * float(v.C[i, v.kolon[int(r.instrument_id)]]) for r in acik.itertuples()) if not acik.empty else 0.0
    muh_toplam = n["nakit"] + deger
    sim_toplam = float(sim["egri"].iloc[-1])
    ozet = PF.tarih_ozeti(sat)
    return {"muhasebe_toplam": round(muh_toplam, 2), "sim_toplam": round(sim_toplam, 2), "fark": round(muh_toplam - sim_toplam, 2), "nakit": n["nakit"], "satis_sayisi": ozet["islem"],
            "gerceklesen_net": ozet["net"], "acik_pozisyon": int(len(acik))}

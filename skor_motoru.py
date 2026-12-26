"""Faz 1 - Optima Skor motoru (Almanya). Saf Python/pandas: veritabani, ag ve Streamlit'e bagimli DEGIL (test edilebilir).

KAYNAK: Turkiye uygulamasi (cbguler/trendsurf-optima) scoring.py, app.py (calc_rsi, calc_macd, enrich), worker.py (_hacim_dd_duzeltmesi),
uyari_katmani.py (yas kademesi). Formuller ve esikler BIREBIR tasindi; test_skor_motoru.py bu tasimayi Turkiye kodunun kendisiyle karsilastirir.
Turkiye'ye ozgu katmanlar (tedbir, KAP riski, MSCI, PD/DD erken uyari carpani) BILEREK tasinmadi.

Optima Skor (0-100) = teknik (RSI bolgesi 25 + 1 aylik momentum 35 + volatilite 15 = 75) + temel (F/K 10 + PD/DD 8 + temettu verimi 7 = 25);
temel veri yoksa teknik 75'ten 100'e normalize edilir. Sonra hacim trendi (+5/-10/-3/+2) ve maks. dusus (-3/-7) duzeltmesi, sonra yas carpani.
GUNCELLEME 11.12.2026 (Turkiye v2.0.7.441-448 ile): volatilite puani artik kategori ici ceyreklik sira (grup = enstruman turu),
sinyal artik SAT/AL/TUT IZLE (SAT: fiyat < 0,98 x MA20; AL: fiyat 60 gunluk ortalamanin ustunde VE 3 aylik getiri > 0; digeri TUT IZLE), 3 aylik getiri
90 takvim gunune dayanir. Fon para akisi puani yalniz TEFAS fonlarina ozgudur, Almanya'da YOK.
Almanya'ya ozgu secimler (Turkiye'de ayni sey ya tutarsiz ya da belirtilmemis):
  * Trend: son kapanis >= 20 gunluk ortalama (Turkiye'de liste 'ret1m>=0', detay 'MA20' kullaniyor; MA20 secildi).
  * Volatilite penceresi: son 63 islem gunu (Turkiye'de toplu liste 3 aylik veriyle hesaplaniyor).
  * Yas kademesi esikleri: 260/520/780 islem gunu (Turkiye BIST kurali).
"""
import math

import pandas as pd

VOL_PENCERE = 63
YAS_ESIKLERI = (260, 520, 780)
YAS_CARPANLARI = (0.70, 0.80, 0.90)
AL_ETIKETLERI = ("AL",)
MIN_GUN = 22   # 1 aylik getiri icin (Turkiye _compute_ret_1m)
# v2.0.7.441/444/448 (Turkiye, 30 Kasim - 1 Aralik 2026) ile guncellendi:
SAT_MA20_ORAN = 0.98          # fiyat < 0,98 x 20 gunluk ortalama -> SAT
TREND_SMA_GUN = 60            # islem gunu
TREND_RET3M_GUN = 90          # takvim gunu
TREND_RET3M_TOLERANS = 5      # seri tam 90 gun geriye uzanmiyorsa en fazla bu kadar kisa pencere
VOL_GRUP_MIN = 5              # kategori ici volatilite siralamasi icin en az uye
VOL_SABIT_ESIKLER = (20.0, 35.0, 55.0)   # eski mutlak bantlar (grup kucukse yedek)


# ----------------------------------------------------------------- gostergeler (Turkiye app.py ile ayni)
def calc_rsi(s, p=14):
    s = s.dropna()
    if len(s) < p + 1:
        return 50.0
    d = s.diff()
    g = d.where(d > 0, 0.0).rolling(p).mean()
    l = (-d.where(d < 0, 0.0)).rolling(p).mean()
    ll = l.iloc[-1]
    if ll == 0:
        return 100.0
    return round(100 - (100 / (1 + g.iloc[-1] / ll)), 1)


def calc_macd(s):
    if len(s) < 26:
        return 0.0, 0.0
    m = s.ewm(span=12).mean() - s.ewm(span=26).mean()
    return round(float(m.iloc[-1]), 4), round(float(m.ewm(span=9).mean().iloc[-1]), 4)


def calc_ret1m(closes):
    """Turkiye live_data._compute_ret_1m: 22 isgunu onceki kapanisa gore yuzde; 22 gunden kisa seride 0."""
    if closes is None or len(closes) < MIN_GUN:
        return 0.0
    son = float(closes.iloc[-1])
    ay_once = float(closes.iloc[max(0, len(closes) - 22)])
    if ay_once == 0 or pd.isna(son) or pd.isna(ay_once):
        return 0.0
    return float(round((son - ay_once) / ay_once * 100.0, 4))


def calc_vol(closes, pencere=VOL_PENCERE):
    """Yillik volatilite % (gunluk getiri std x sqrt(252) x 100); 10 getiriden azsa Turkiye varsayilani 30."""
    rets = closes.tail(pencere + 1).pct_change().dropna()
    return round(float(rets.std() * (252 ** 0.5) * 100), 1) if len(rets) > 10 else 30.0


DONUK_GUN = 20


def donuk_mu(close, volume, gun=DONUK_GUN):
    """Son `gun` kapanisin tamami ayni ve hacimlerin tamami 0: kaynak seriyi yenilemiyor ya da varlik hic islem gormuyor. RSI 100 / volatilite 0 gibi anlamsiz degerlerle skor uretilmez.
    Hacim bilinmiyorsa (doviz) False."""
    if volume is None or len(close) < gun:
        return False
    c, v = close.tail(gun), pd.Series(volume).reindex(close.index).tail(gun)
    return bool(v.notna().all() and (v == 0).all() and c.max() - c.min() <= 1e-6 * abs(c.max()))


def vol_gercek(closes, pencere=VOL_PENCERE):
    """calc_vol ile ayni hesap, ama yetersiz veride varsayilan 30 YERINE None (Turkiye: varsayilan/tahmin edilen vol esik hesabina girmez)."""
    rets = closes.tail(pencere + 1).pct_change().dropna()
    return round(float(rets.std() * (252 ** 0.5) * 100), 1) if len(rets) > 10 else None


def vol_esiklerini_hesapla(ogeler):
    """Turkiye scoring.vol_esiklerini_hesapla: ogeler [(grup, vol)] -> {grup: (q1, medyan, q3)}; uye sayisi VOL_GRUP_MIN'den az grup kaydedilmez.
    Grup Almanya'da enstruman turudur (CS/ETF/ETC/ETN); Turkiye'de TEFAS icin fon turu, digerlerinde kategori."""
    d = pd.DataFrame(ogeler, columns=["grup", "vol"])
    d["vol"] = pd.to_numeric(d["vol"], errors="coerce")
    d = d[d["vol"].notna() & (d["vol"] > 0)]
    sonuc = {}
    for g, grp in d.groupby("grup"):
        if len(grp) >= VOL_GRUP_MIN:
            q = grp["vol"].quantile([0.25, 0.5, 0.75])
            sonuc[g] = (float(q.iloc[0]), float(q.iloc[1]), float(q.iloc[2]))
    return sonuc


def vol_puani(vol, esik=None):
    """Turkiye scoring._vol_puani: esik (q1, medyan, q3) verilirse grup ici ceyreklik sira (<=q1: 15, <=medyan: 10, <=q3: 5, ustu 0);
    yoksa eski sabit bantlar."""
    try:
        v = float(vol)
    except (TypeError, ValueError):
        v = 30.0
    if esik:
        if v <= esik[0]: return 15
        if v <= esik[1]: return 10
        if v <= esik[2]: return 5
        return 0
    a, b, c = VOL_SABIT_ESIKLER
    if v < a: return 15
    if v < b: return 10
    if v < c: return 5
    return 0


# ----------------------------------------------------------------- puan bilesenleri (Turkiye scoring.py)
def teknik_ayristirilmis(rsi, ret1m, vol=30.0, vol_esik=None):
    if 40 <= rsi <= 60: rsi_s = 25
    elif 35 <= rsi <= 65: rsi_s = 18
    elif 30 <= rsi < 35 or 65 < rsi <= 70: rsi_s = 10
    else: rsi_s = 0
    if ret1m >= 30: mom = 35
    elif ret1m >= 20: mom = 30
    elif ret1m >= 10: mom = 24
    elif ret1m >= 5: mom = 18
    elif ret1m >= 0: mom = 10
    elif ret1m >= -5: mom = 4
    else: mom = 0
    vol_s = vol_puani(vol, vol_esik)
    return rsi_s, mom, vol_s


def temel_ayristirilmis(pb=None, pe=None, dy=None):
    fk_s = 0
    if pe and 0 < float(pe) < 12: fk_s = 10
    elif pe and 0 < float(pe) < 25: fk_s = 5
    pdd_s = 0
    if pb and 0 < float(pb) < 1.5: pdd_s = 8
    elif pb and 0 < float(pb) < 3: pdd_s = 4
    tem_s = 0
    if dy and float(dy) > 0.08: tem_s = 7
    elif dy and float(dy) > 0.04: tem_s = 3
    return fk_s, pdd_s, tem_s


def optima_score(rsi, ret1m, vol=30.0, has_fundamental=False, pb=None, pe=None, dy=None, vol_esik=None):
    teknik = sum(teknik_ayristirilmis(rsi, ret1m, vol, vol_esik))
    if has_fundamental:
        temel = min(25, sum(temel_ayristirilmis(pb, pe, dy)))
        return min(100, round(teknik + temel, 1))
    return min(100, round(teknik * (100.0 / 75.0), 1))


def hacim_dd_duzeltmesi(close, volume, trend):
    """(skor_duzeltmesi, dd_duzeltmesi, hacim_trendi, hacim_orani, max_dd) - Turkiye app.py enrich() ve worker._hacim_dd_duzeltmesi esikleri."""
    score_adj, dd_adj, vol_trend, vol_ratio, max_dd = 0, 0, "YOK", 0.0, None
    if volume is not None and len(volume) >= 20:
        vs = volume.fillna(0)
        if float(vs.sum()) > 0:
            son5, son20 = float(vs.tail(5).mean()), float(vs.tail(20).mean())
            if son20 > 0:
                vol_ratio = son5 / son20
                vol_trend = "ARTIYOR" if vol_ratio >= 1.2 else "AZALIYOR" if vol_ratio <= 0.8 else "NORMAL"
                if trend == "YUKSELIS" and vol_trend == "ARTIYOR": score_adj = 5
                elif trend == "YUKSELIS" and vol_trend == "AZALIYOR": score_adj = -10
                elif trend == "DUSUS" and vol_trend == "ARTIYOR": score_adj = -3
                elif trend == "DUSUS" and vol_trend == "AZALIYOR": score_adj = 2
    if close is not None and len(close) >= 20:
        win = close.tail(252) if len(close) >= 252 else close
        max_dd = float(((win - win.cummax()) / win.cummax() * 100).min())
        if max_dd < -70: dd_adj = -7
        elif max_dd < -50: dd_adj = -3
    return score_adj, dd_adj, vol_trend, vol_ratio, max_dd


def sat_mi(ma20_oran):
    """Turkiye scoring.sat_mi: son fiyat / 20 gunluk ortalama < 0,98 mi? Bilinmeyen -> False."""
    try:
        f = float(ma20_oran)
    except (TypeError, ValueError):
        return False
    if f != f or f <= 0:
        return False
    return f < SAT_MA20_ORAN


def trend_risk_uygun_mu(sma60_alti, ret3m):
    """Turkiye scoring.trend_risk_uygun_mu (kripto istisnasi Almanya kripto blogunda eklenecek): fiyat 60 gunluk ortalamanin USTUNDE
    (sma60_alti False) VE 3 aylik getiri pozitif. Gosterge bilinmiyorsa False."""
    if sma60_alti is not False:
        return False
    r = _temiz(ret3m)
    return r is not None and r > 0


def get_signal(ma20_oran, trend_uygun):
    """Turkiye scoring.get_signal (v2.0.7.448): SAT (fiyat < 0,98 x MA20, her seyden once) / AL (Trend-Risk'e uygun) / TUT_IZLE.
    Skor ve RSI artik etiketi belirlemez (Turkiye'de de ayni: Optima Skor bilgi olarak kalir)."""
    if sat_mi(ma20_oran):
        return "SAT"
    return "AL" if trend_uygun else "TUT_IZLE"


def trend_gostergeleri(close):
    """Turkiye scoring.trend_gostergeleri (hacim disindaki kisim): {'ma20_oran', 'sma60_alti', 'ret3m'}.
    close: tarih indeksli (DatetimeIndex) Series. ret3m: 90 takvim gunu onceki (en yakin onceki) kapanisa gore %; seri o kadar geriye uzanmiyorsa
    en fazla 5 gun kisa pencere, daha kisaysa None. Tarih indeksi yoksa ret3m None (bar sayisindan tarih uydurulmaz)."""
    sonuc = {"ma20_oran": None, "sma60_alti": None, "ret3m": None}
    s = pd.to_numeric(pd.Series(close), errors="coerce").dropna()
    s = s[s > 0]
    if s.empty:
        return sonuc
    if isinstance(s.index, pd.DatetimeIndex):
        s = s[~s.index.isna()].sort_index()
    if len(s) >= 20:
        m20 = float(s.tail(20).mean())
        if m20 > 0:
            sonuc["ma20_oran"] = round(float(s.iloc[-1]) / m20, 4)
    if len(s) >= TREND_SMA_GUN:
        sonuc["sma60_alti"] = bool(float(s.iloc[-1]) < float(s.tail(TREND_SMA_GUN).mean()))
    if isinstance(s.index, pd.DatetimeIndex) and len(s) >= 2:
        son_t = s.index[-1]
        hedef = son_t - pd.Timedelta(days=TREND_RET3M_GUN)
        once = s[s.index <= hedef]
        if not once.empty:
            baz = float(once.iloc[-1])
        elif s.index[0] <= son_t - pd.Timedelta(days=TREND_RET3M_GUN - TREND_RET3M_TOLERANS):
            baz = float(s.iloc[0])
        else:
            baz = None
        if baz and baz > 0:
            sonuc["ret3m"] = round((float(s.iloc[-1]) / baz - 1) * 100, 2)
    return sonuc


def yas_kademesi(gecmis_gun):
    try:
        g = float(gecmis_gun)
    except (TypeError, ValueError):
        return None
    if not g > 0:
        return None
    for i, e in enumerate(YAS_ESIKLERI):
        if g < e:
            return i
    return 3


def yas_carpani(kademe):
    try:
        k = int(kademe)
    except (TypeError, ValueError):
        return 1.0
    return YAS_CARPANLARI[k] if 0 <= k < len(YAS_CARPANLARI) else 1.0


def _temiz(x):
    if x is None:
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


# ----------------------------------------------------------------- ana islev
def hesapla(close, volume=None, pe=None, pb=None, dy=None, has_fundamental=False, gecmis_gun=None, vol_esik=None):
    """Tek enstruman icin tum gostergeler, puan bilesenleri, skor ve sinyal. `close`/`volume`: tarihe gore artan pandas Series.
    `gecmis_gun`: enstrumanin veritabanindaki TOPLAM kapanis sayisi (yas kademesi icin); verilmezse `close` uzunlugu kullanilir
    (gostergeler yalniz verilen `close` uzerinden hesaplanir, ekran/betik son ~300 gunu verir).
    Yeterli veri yoksa (22 gunden az kapanis) {'durum': 'yetersiz_veri', 'gecmis_gun': n}."""
    close = pd.Series(close).dropna().astype(float)
    if len(close) and not isinstance(close.index, pd.DatetimeIndex):
        try:
            close.index = pd.to_datetime(close.index)      # ret3m takvim gunune dayanir; tarih cevrilemezse ret3m None kalir
        except Exception:
            pass
    n = len(close)
    toplam = n if gecmis_gun is None else max(int(gecmis_gun), n)
    if n < MIN_GUN:
        return {"durum": "yetersiz_veri", "gecmis_gun": toplam}
    vol_s = None if volume is None else pd.Series(volume).reindex(close.index)
    if donuk_mu(close, vol_s):
        return {"durum": "donuk", "gecmis_gun": toplam}
    pe, pb, dy = _temiz(pe), _temiz(pb), _temiz(dy)
    son = float(close.iloc[-1])
    rsi = calc_rsi(close)
    ret1m = calc_ret1m(close)
    vol = calc_vol(close)
    ma20 = float(close.tail(20).mean()) if n >= 20 else son
    trend = "YUKSELIS" if son >= ma20 else "DUSUS"
    ma50 = float(close.tail(50).mean()) if n >= 50 else None
    tg = trend_gostergeleri(close)
    ret3m = tg["ret3m"]
    macd_v, macd_s = calc_macd(close)
    win = close.tail(252) if n >= 252 else close
    h52, l52 = (float(win.max()), float(win.min())) if len(win) >= 20 else (None, None)
    pos52 = round((son - l52) / (h52 - l52) * 100, 1) if h52 is not None and h52 > l52 else None
    s_adj, dd_adj, vol_trend, vol_ratio, max_dd = hacim_dd_duzeltmesi(close, vol_s, trend)
    base = optima_score(rsi, ret1m, vol, has_fundamental, pb, pe, dy, vol_esik)
    duz = max(0, min(100, round(base + s_adj + dd_adj, 1)))
    kademe = yas_kademesi(toplam)
    carpan = yas_carpani(kademe)
    skor = round(duz * carpan, 1) if kademe in (0, 1, 2) else duz
    sinyal = get_signal(tg["ma20_oran"], trend_risk_uygun_mu(tg["sma60_alti"], ret3m))
    sinirli = kademe == 0
    if sinirli and sinyal in AL_ETIKETLERI:     # Turkiye sinyal_sinirla: sinirli veride AL -> TUT IZLE; SAT aynen kalir
        sinyal = "TUT_IZLE"
    rs, ms, vs_ = teknik_ayristirilmis(rsi, ret1m, vol, vol_esik)
    fk_s, pdd_s, tem_s = temel_ayristirilmis(pb, pe, dy) if has_fundamental else (None, None, None)
    return {
        "durum": "ok", "gecmis_gun": toplam, "close": son, "rsi": rsi, "ret1m": ret1m, "ret3m": ret3m, "vol": vol, "trend": trend,
        "ma20": ma20, "ma20_oran": tg["ma20_oran"], "sma60_alti": tg["sma60_alti"], "ma50": ma50, "macd": macd_v, "macd_sig": macd_s, "h52": h52, "l52": l52, "pos52": pos52,
        "max_dd": None if max_dd is None else round(max_dd, 1), "hacim_trendi": vol_trend, "hacim_orani": round(vol_ratio, 3),
        "skor_duz": s_adj, "dd_duz": dd_adj, "temel_var": bool(has_fundamental), "pe": pe, "pb": pb, "dy": dy,
        "rsi_s": rs, "mom_s": ms, "vol_s": vs_, "fk_s": fk_s, "pdd_s": pdd_s, "tem_s": tem_s,
        "taban_skor": base, "yas_kademe": kademe, "yas_carpan": carpan, "veri_sinirli": sinirli, "skor": skor, "sinyal": sinyal,
    }

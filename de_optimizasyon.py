# -*- coding: utf-8 -*-
"""Almanya butce optimizasyonu - Turkiye'deki portfoy_optimizasyon.py'nin Trend-Risk stratejisinin karsiligi.
Saf pandas (Streamlit/veritabani yok). Girdi: evren_hazirla() ciktisi (Kategori sutunlu DataFrame).

Kurallar (Turkiye ile ayni, Almanya'ya uyarlama Bahri'nin 11.12.2026 onaylariyla):
  * Aday: sinyal SAT degil (MA20_Oran >= 0,98), fiyat 60 gunluk ortalamanin ustunde (SMA60_Alti False) ve Ret3M > 0; gosterge bilinmiyorsa aday degil.
  * Siralama: kategori icinde _m = Ret3M / max(Vol, 1); Trend-Risk puani _tr = _m yuzdelik sirasi * 100 (en iyi 100).
  * Yer sayisi: max_assets x risk agirligi, en buyuk artik yontemiyle tam sayiya (Turkiye yer_sayilari ile ayni).
  * Her varlik butce / max_assets alir. Hisse, ETF, Tahvil, Nakit, ETC TAM ADET (payina dusen tutardan pahali varlik atlanir);
    Kripto KESIRLI miktar (borsanin minimum emir tutari bu surumde kontrol edilmez).
  * Dolmayan yerler Nakit (gecelik/nakit ETF) ile doldurulur - Turkiye'deki para piyasasi fonu yedeginin karsiligi.
  * Artan bakiye tam adetli varliklara birer lot eklenerek dagitilir.
Likidite suzgeci (benim onerim, Bahri onayina tabi): son 20 gunluk ortalama gunluk ciro >= MIN_CIRO_EUR."""
import time

import pandas as pd

import de_kategori as K

KATEGORILER = K.KATEGORILER
KESIRLI = {"Kripto"}
MIN_CIRO_EUR = 10_000.0
MAX_VERI_YASI_GUN = 7
SAT_ESIK = 0.98

# Risk profili -> kategori agirliklari (Bahri onayli, 11.12.2026). Her satir %100.
RISK_AGIRLIK = {
    "Çok Düşük":  {"Nakit": 0.40, "Tahvil": 0.30, "ETF": 0.10, "ETC": 0.10, "Hisse": 0.08, "Kripto": 0.02},
    "Düşük":      {"Nakit": 0.20, "Tahvil": 0.25, "ETF": 0.15, "ETC": 0.15, "Hisse": 0.20, "Kripto": 0.05},
    "Orta":       {"Nakit": 0.10, "Tahvil": 0.15, "ETF": 0.15, "ETC": 0.15, "Hisse": 0.35, "Kripto": 0.10},
    "Yüksek":     {"Nakit": 0.05, "Tahvil": 0.08, "ETF": 0.10, "ETC": 0.12, "Hisse": 0.45, "Kripto": 0.20},
    "Çok Yüksek": {"Nakit": 0.00, "Tahvil": 0.05, "ETF": 0.05, "ETC": 0.10, "Hisse": 0.50, "Kripto": 0.30},
}


def _sayi(x):
    try:
        f = float(x)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def evren_hazirla(ham: pd.DataFrame) -> pd.DataFrame:
    """Ham evren (de_opt_veri.evren_oku) -> Kategori sutunu eklenmis, optimizasyona girmeyenler atilmis DataFrame."""
    if ham.empty:
        return ham.assign(Kategori=pd.Series(dtype=object))
    kat = [K.kategori(t, g, a, p)[0] for t, g, a, p in zip(ham["instrument_type"], ham["product_group_desc"], ham["name"], ham["currency"])]
    d = ham.assign(Kategori=kat)
    d = d[d["Kategori"].notna()].copy()
    return d.rename(columns={"mnemonic": "Ticker", "name": "Ad", "son_fiyat": "Son_Fiyat", "skor": "Skor", "rsi": "RSI", "ret1m": "Ret1M",
                             "ret3m": "Ret3M", "vol": "Vol", "ma20_oran": "MA20_Oran", "sma60_alti": "SMA60_Alti", "veri_sinirli": "Veri_Sinirli"})


def en_yeni_gun(d: pd.DataFrame):
    """Evrendeki en yeni fiyat tarihi (bos/NaN olanlar yok sayilir); veri yasi suzgeci bunu referans alir."""
    if d.empty or "fiyat_tarihi" not in d.columns:
        return None
    t = pd.to_datetime(d["fiyat_tarihi"], errors="coerce").dropna()
    return None if t.empty else t.max().date()


def yer_sayilari(risk_weights: dict, max_assets: int) -> dict:
    """Turkiye portfoy_optimizasyon.yer_sayilari ile ayni (en buyuk artik yontemi; esit artikta agirlik, sonra ad)."""
    w = {c: float(v) for c, v in (risk_weights or {}).items() if v and float(v) > 0}
    toplam = sum(w.values())
    if toplam <= 0 or max_assets <= 0:
        return {c: 0 for c in w}
    ham = {c: max_assets * v / toplam for c, v in w.items()}
    yer = {c: int(h) for c, h in ham.items()}
    kalan = max_assets - sum(yer.values())
    for c in sorted(w, key=lambda c: (-(ham[c] - yer[c]), -w[c], c))[:kalan]:
        yer[c] += 1
    return yer


def _on_suz(d: pd.DataFrame, cat: str, en_yeni_gun) -> pd.DataFrame:
    """Taze fiyat, yeterli veri (veri_sinirli degil), hesaplanmis skor, likidite; hissede guvenilir satir."""
    d = d[(d["Kategori"] == cat) & (d["Son_Fiyat"].map(_sayi).fillna(0) > 0)].copy()
    if d.empty:
        return d
    d = d[d["Skor"].map(_sayi).notna()]
    d = d[~d["Veri_Sinirli"].fillna(False).astype(bool)]
    if "bayat" in d.columns:
        d = d[~d["bayat"].fillna(False).astype(bool)]
    if "fiyat_tarihi" in d.columns and en_yeni_gun is not None:
        d = d[d["fiyat_tarihi"].notna() & ((pd.to_datetime(en_yeni_gun) - pd.to_datetime(d["fiyat_tarihi"])).dt.days <= MAX_VERI_YASI_GUN)]
    if "ort_ciro" in d.columns:
        d = d[d["ort_ciro"].map(_sayi).fillna(0) >= MIN_CIRO_EUR]
    if cat == "Hisse" and "guvenilir" in d.columns:
        d = d[d["guvenilir"].fillna(False).astype(bool)]
    return d


def _sat_mi(oran):
    o = _sayi(oran)
    return o is not None and o < SAT_ESIK


def _uygun_mu(sma60_alti, ret3m):
    """Fiyat 60 gunluk ortalamanin ustunde (SMA60_Alti False) VE Ret3M > 0; gosterge bilinmiyorsa aday degil."""
    r = _sayi(ret3m)
    if sma60_alti is None or sma60_alti != sma60_alti or r is None:
        return False
    return (not bool(sma60_alti)) and r > 0


def _risk_basina_getiri(d: pd.DataFrame, vol_taban: float = 1.0) -> pd.Series:
    vol = d["Vol"].map(_sayi).fillna(30.0).clip(lower=vol_taban)
    return d["Ret3M"].map(_sayi).astype(float) / vol.astype(float)


def havuz(d_evren: pd.DataFrame, cat: str, en_yeni_gun=None) -> pd.DataFrame:
    """Bir kategorinin Trend-Risk aday havuzu: _m (risk basina getiri), _tr (0-100), _m azalan sirali."""
    d = _on_suz(d_evren, cat, en_yeni_gun)
    if d.empty:
        return d
    d = d[[not _sat_mi(o) for o in d["MA20_Oran"]]]
    d = d[[_uygun_mu(a, r) for a, r in zip(d["SMA60_Alti"], d["Ret3M"])]]
    if d.empty:
        return d
    d = d.assign(_m=_risk_basina_getiri(d))
    d["_tr"] = (d["_m"].rank(method="max", pct=True) * 100).round(1)
    return d.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort")


def _nakit_yedek(d_evren: pd.DataFrame, en_yeni_gun=None) -> pd.DataFrame:
    """Dolmayan yerler icin: on suzgec + SAT suzgeci gecen nakit ETF'leri, Ret3M bilinenler, _m sirasiyla (vol tabani 0,5)."""
    d = _on_suz(d_evren, "Nakit", en_yeni_gun)
    if d.empty:
        return d
    d = d[[not _sat_mi(o) for o in d["MA20_Oran"]]]
    d = d[d["Ret3M"].map(_sayi).notna()]
    if d.empty:
        return d
    d = d.assign(_m=_risk_basina_getiri(d, vol_taban=0.5))
    return d.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort")


def _artan_bakiye(rows, kalan):
    """Kalan butce, tam adetli varliklara birer lot eklenerek dagitilir (Turkiye _artan_bakiye ile ayni, ayni guvenlik freni)."""
    adaylar = [r for r in rows if r["fiyat"] > 0 and not r["kesirli"]]
    t0, iterasyon, ilerleme, fren = time.time(), 0, True, False
    while kalan > 0.01 and ilerleme and adaylar:
        ilerleme = False
        for r in adaylar:
            if 0 < r["fiyat"] <= kalan:
                r["miktar"] += 1
                r["gercek"] = round(r["gercek"] + r["fiyat"], 2)
                kalan = round(kalan - r["fiyat"], 2)
                ilerleme = True
            iterasyon += 1
            if iterasyon >= 100_000 or time.time() - t0 > 5.0:
                fren = True
                break
        if fren:
            break
    return kalan


def optimize(d_evren: pd.DataFrame, butce: float, risk_agirlik: dict, max_assets: int, en_yeni_gun=None) -> dict:
    """Trend-Risk butce dagilimi. Dondurur: secilenler (satir listesi), yer_sayilari, havuz_sayilari, elenen (havuzu bos kategoriler),
    karsilanamayan, nakit_yedek (nakitle doldurulan yer), kalan_butce, uyarilar."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": []}
    if max_assets <= 0 or not butce or butce <= 0:
        return sonuc
    yer = yer_sayilari(risk_agirlik, max_assets)
    sonuc["yer_sayilari"] = dict(yer)
    per = float(butce) / max_assets
    havuzlar = {c: havuz(d_evren, c, en_yeni_gun) for c in yer}
    for c, h in havuzlar.items():
        sonuc["havuz_sayilari"][c] = int(len(h))
    secim, bos_yer = [], 0
    for cat, n in yer.items():
        alinan = 0
        for _, row in havuzlar[cat].iterrows():
            if alinan >= n:
                break
            if cat not in KESIRLI and _sayi(row["Son_Fiyat"]) > per:
                continue          # payina dusen tutardan pahali: siradaki aday
            secim.append((cat, row, False))
            alinan += 1
        if alinan < n:
            bos_yer += n - alinan
            if len(havuzlar[cat]) and alinan == 0:
                sonuc["karsilanamayan"].append(cat)
    sonuc["elenen"] = [c for c, n in yer.items() if n > 0 and sonuc["havuz_sayilari"].get(c, 0) == 0]
    if bos_yer:
        secili = {(c, r["Ticker"]) for c, r, _ in secim}
        eklenen = 0
        for _, row in _nakit_yedek(d_evren, en_yeni_gun).iterrows():
            if eklenen >= bos_yer:
                break
            if ("Nakit", row["Ticker"]) in secili or _sayi(row["Son_Fiyat"]) > per:
                continue
            secim.append(("Nakit", row, True))
            secili.add(("Nakit", row["Ticker"]))
            eklenen += 1
        sonuc["nakit_yedek"] = eklenen
        if eklenen < bos_yer:
            sonuc["uyarilar"].append(f"{bos_yer - eklenen} yer doldurulamadi (aday ve nakit yedegi yok); tutar kalan bakiyede.")
    rows = []
    for cat, row, yedek in secim:
        fiyat = float(row["Son_Fiyat"])
        kesirli = cat in KESIRLI
        if kesirli:
            miktar, gercek = round(per / fiyat, 8), round(per, 2)
        else:
            miktar = int(per / fiyat)
            gercek = round(miktar * fiyat, 2)
        rows.append({"cat": cat, "ticker": row["Ticker"], "ad": str(row.get("Ad", row["Ticker"])), "skor": _sayi(row.get("Skor")),
                     "fiyat": fiyat, "miktar": miktar, "gercek": gercek, "kesirli": kesirli, "rsi": _sayi(row.get("RSI")),
                     "ret1m": _sayi(row.get("Ret1M")), "ret3m": _sayi(row.get("Ret3M")), "sinyal": row.get("sinyal"),
                     "tr_puan": None if yedek else _sayi(row.get("_tr")), "yedek_nakit": yedek, "instrument_id": row.get("instrument_id")})
    rows.sort(key=lambda r: (r["tr_puan"] is None, -(r["tr_puan"] or 0), r["ticker"]))
    kalan = round(float(butce) - sum(r["gercek"] for r in rows), 2)
    sonuc["kalan_butce"] = max(_artan_bakiye(rows, kalan), 0.0)
    sonuc["secilenler"] = rows
    return sonuc

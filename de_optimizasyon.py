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
Likidite suzgeci (benim onerim, Bahri onayina tabi): son 20 gunluk ortalama gunluk ciro >= MIN_CIRO_EUR (doviz haric: hacim verisi yoktur).
  * Doviz (13.12.2026): EUR/XXX pariteleri, TAM ADET XXX; 1 birim XXX'in fiyati 1 / kur EUR (evren_hazirla'da cevrilir). Pay: DOVIZ_PAYI."""
import time

import pandas as pd

import de_kategori as K

KATEGORILER = K.KATEGORILER
KESIRLI = {"Kripto"}
MIN_CIRO_EUR = 10_000.0
MAX_VERI_YASI_GUN = 7
SAT_ESIK = 0.98
STRATEJILER = ("trend_risk", "kuresel", "kategori_guvenceli")
VARSAYILAN_STRATEJI = "trend_risk"
MIN_SKOR = 60.0          # kuresel / kategori_guvenceli: Optima skoru alt siniri (Turkiye ile ayni)
TREND_GRUP_MIN = 5       # kategori ortanca Ret3M icin en az uye sayisi (Turkiye ile ayni)

# Risk profili -> kategori agirliklari. Doviz payi Bahri'nin 13.12.2026 karari (Turkiye'nin yarisi: 10 / 7,5 / 5 / 4 / 2,5);
# diger kategoriler, 11.12.2026'da onaylanan eski oranlarini koruyarak (birbirlerine orani degismez) (1 - doviz payi) ile carpilir. Her satir %100.
DOVIZ_PAYI = {"Çok Düşük": 0.10, "Düşük": 0.075, "Orta": 0.05, "Yüksek": 0.04, "Çok Yüksek": 0.025}
_ESKI_AGIRLIK = {
    "Çok Düşük":  {"Nakit": 0.40, "Tahvil": 0.30, "ETF": 0.10, "ETC": 0.10, "Hisse": 0.08, "Kripto": 0.02},
    "Düşük":      {"Nakit": 0.20, "Tahvil": 0.25, "ETF": 0.15, "ETC": 0.15, "Hisse": 0.20, "Kripto": 0.05},
    "Orta":       {"Nakit": 0.10, "Tahvil": 0.15, "ETF": 0.15, "ETC": 0.15, "Hisse": 0.35, "Kripto": 0.10},
    "Yüksek":     {"Nakit": 0.05, "Tahvil": 0.08, "ETF": 0.10, "ETC": 0.12, "Hisse": 0.45, "Kripto": 0.20},
    "Çok Yüksek": {"Nakit": 0.00, "Tahvil": 0.05, "ETF": 0.05, "ETC": 0.10, "Hisse": 0.50, "Kripto": 0.30},
}
RISK_AGIRLIK = {r: {**{c: round(w * (1 - DOVIZ_PAYI[r]), 6) for c, w in a.items()}, "Döviz": DOVIZ_PAYI[r]} for r, a in _ESKI_AGIRLIK.items()}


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
    fx = d["Kategori"] == "Döviz"
    if fx.any():                                        # kur = 1 EUR kac XXX; alinan sey XXX oldugundan 1 birim XXX'in fiyati 1 / kur (EUR)
        d["son_fiyat"] = d["son_fiyat"].astype(float)
        d.loc[fx, "son_fiyat"] = 1.0 / d.loc[fx, "son_fiyat"].where(d.loc[fx, "son_fiyat"] > 0)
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
    if "ort_ciro" in d.columns and cat != "Döviz":      # doviz hacimsizdir (ECB kuru); likidite suzgeci uygulanmaz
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


def trend_risk_puani(ret3m, vol, uygun=None) -> pd.Series:
    """Trend-Risk puani (0-100, en iyi 100): risk basina getiri (Ret3M / max(Vol, 1), vol bilinmiyorsa 30) sirasinin yuzdeligi; havuz() ile ayni formul.
    `uygun` (ayni indeksli bool seri, ornegin sinyali AL olanlar) verilirse yuzdelik YALNIZ uygun olanlar arasinda hesaplanir ve uygun olmayanlar NaN alir
    (butce havuzundaki gibi: puani olan her varlik AL kapisindan gecmistir). Verilmezse tum satirlar siralanir. Ret3M bilinmeyen satir NaN alir."""
    d = pd.DataFrame({"Ret3M": pd.Series(ret3m), "Vol": pd.Series(vol)})
    m = _risk_basina_getiri(d)
    if uygun is not None:
        m = m.where(pd.Series(uygun, index=d.index).fillna(False).astype(bool))
    return (m.rank(method="max", pct=True) * 100).round(1)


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


def _optimize_trend_risk(d_evren: pd.DataFrame, butce: float, risk_agirlik: dict, max_assets: int, en_yeni_gun=None) -> dict:
    """Trend-Risk butce dagilimi. Dondurur: secilenler (satir listesi), yer_sayilari, havuz_sayilari, elenen (havuzu bos kategoriler),
    karsilanamayan, nakit_yedek (nakitle doldurulan yer), kalan_butce, uyarilar."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": [], "strateji": "trend_risk", "trend_elenen": {}, "sat_elenen": {}}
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


# ---------------------------------------------------------------- Optimal Dagilim ("kuresel") ve Kategorik Dagilim ("kategori_guvenceli")
# Turkiye portfoy_optimizasyon.py'deki iki stratejinin karsiligi. Fark yalniz "her kategoriye kac yer dustugu"dur; secim Optima skoruyla yapilir.
# Uyarlama: Turkiye'de goreli dusus trendi grubu TEFAS'ta fon turu, digerlerinde kategoridir; Almanya'da grup her zaman kategoridir.

def kategori_ortancalari(d_evren: pd.DataFrame) -> dict:
    """{kategori: ortanca Ret3M} - fiyati ve Ret3M'i bilinen TUM evren uzerinden; uye sayisi TREND_GRUP_MIN'den azsa kaydedilmez."""
    if d_evren is None or d_evren.empty or "Ret3M" not in d_evren.columns:
        return {}
    d = d_evren[d_evren["Son_Fiyat"].map(_sayi).fillna(0) > 0]
    d = d.assign(_r3=d["Ret3M"].map(_sayi)).dropna(subset=["_r3"])
    return {str(k): float(g["_r3"].median()) for k, g in d.groupby("Kategori") if len(g) >= TREND_GRUP_MIN}


def _dusus_trendinde(sma60_alti, ret3m, ortanca) -> bool:
    """Goreli dusus trendi: fiyat 60 gunluk ortalamanin altinda VE Ret3M kategori ortancasindan kucuk; uc degerden biri bilinmiyorsa False."""
    r, o = _sayi(ret3m), _sayi(ortanca)
    if sma60_alti is None or sma60_alti != sma60_alti or r is None or o is None:
        return False
    return bool(sma60_alti) and r < o


def skor_havuzu(d_evren: pd.DataFrame, cat: str, en_yeni_gun=None, ortancalar=None, sayac=None) -> pd.DataFrame:
    """Bir kategorinin skor tabanli aday havuzu: Skor >= 60, Ret1M > 0, dusus trendinde degil, SAT sinyalinde degil; _skor azalan, Ticker artan.
    `sayac` verilirse {'trend': {kat: n}, 'sat': {kat: n}} elenen adetleri yazilir."""
    d = _on_suz(d_evren, cat, en_yeni_gun)
    if d.empty:
        return d
    d = d.assign(_skor=d["Skor"].map(_sayi).astype(float))
    d = d[(d["Ret1M"].map(_sayi).fillna(0) > 0) & (d["_skor"] >= MIN_SKOR)]
    if d.empty:
        return d
    ort = (ortancalar or {}).get(cat)
    dt_ = pd.Series([_dusus_trendinde(a, r, ort) for a, r in zip(d["SMA60_Alti"], d["Ret3M"])], index=d.index)
    if dt_.any():
        if sayac is not None:
            sayac["trend"][cat] = int(dt_.sum())
        d = d[~dt_]
    sm = pd.Series([_sat_mi(o) for o in d["MA20_Oran"]], index=d.index)
    if sm.any():
        if sayac is not None:
            sayac["sat"][cat] = int(sm.sum())
        d = d[~sm]
    return d.sort_values(["_skor", "Ticker"], ascending=[False, True], kind="mergesort")


def _slotlari_belirle(havuzlar: dict, max_assets: int, strateji: str, risk_agirlik: dict) -> dict:
    """Her kategoriye kac varlik dustugu (Turkiye _slotlari_belirle ile ayni mantik); aday olmayan kategori havuzlarda yoktur."""
    slots = {c: 0 for c in havuzlar}

    def _artanlari_ekle(kalan, kategoriler):
        artan = pd.concat([havuzlar[c].iloc[slots[c]:].assign(_Kategori=c) for c in kategoriler], ignore_index=True)
        if not artan.empty:
            artan = artan.sort_values(["_skor", "Ticker"], ascending=[False, True], kind="mergesort")
            for _, r in artan.head(kalan).iterrows():
                slots[r["_Kategori"]] += 1

    if strateji == "kategori_guvenceli":
        kats = list(havuzlar)
        if len(kats) > max_assets:           # kategori sayisi varlik sayisindan fazla: en iyi adayi en yuksek skorlu max_assets kategori birer yer alir
            kats = sorted(kats, key=lambda c: (-float(havuzlar[c]["_skor"].iloc[0]), c))[:max_assets]
            for c in kats:
                slots[c] = 1
            return slots
        taban = max(1, max_assets // len(kats))
        for c in kats:
            slots[c] = min(taban, len(havuzlar[c]))
        kalan = max_assets - sum(slots.values())
        if kalan > 0:
            _artanlari_ekle(kalan, kats)
        return slots
    # kuresel: once her kategoriye risk agirligi kadar yer (havuzdaki aday sayisiyla sinirli), dolmayan yerler kalan adaylarin en yuksek skorlularina
    hedef = yer_sayilari({c: risk_agirlik.get(c, 0) for c in havuzlar}, max_assets)
    for c in havuzlar:
        slots[c] = min(hedef.get(c, 0), len(havuzlar[c]))
    kalan = max_assets - sum(slots.values())
    if kalan > 0:
        _artanlari_ekle(kalan, list(havuzlar))
    return slots


def _optimize_skor(d_evren: pd.DataFrame, butce: float, risk_agirlik: dict, max_assets: int, en_yeni_gun, strateji: str) -> dict:
    """Skor tabanli iki strateji. Kategori butcesi = risk agirligi x secilen varliklarin ortalama skoru (kalite agirlikli, normallestirilir);
    kategori ici esit pay; payini karsilayamayan tam adetli varlik elenir, kalan pay digerlerine dagilir; kripto kesirli."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": [], "strateji": strateji, "trend_elenen": {}, "sat_elenen": {}}
    if max_assets <= 0 or not butce or butce <= 0:
        return sonuc
    agirlik = {c: float(w) for c, w in risk_agirlik.items() if w and float(w) > 0}
    ort = kategori_ortancalari(d_evren)
    sayac = {"trend": {}, "sat": {}}
    havuzlar = {}
    for c in agirlik:
        h = skor_havuzu(d_evren, c, en_yeni_gun, ort, sayac)
        sonuc["havuz_sayilari"][c] = int(len(h))
        if not h.empty:
            havuzlar[c] = h
    sonuc["trend_elenen"], sonuc["sat_elenen"] = sayac["trend"], sayac["sat"]
    if not havuzlar:
        sonuc["elenen"] = list(agirlik)
        return sonuc
    slots = _slotlari_belirle(havuzlar, max_assets, strateji, agirlik)
    sonuc["yer_sayilari"] = {c: n for c, n in slots.items() if n > 0}
    adj = {}
    for c, w in agirlik.items():
        n = slots.get(c, 0)
        if c in havuzlar and n > 0:
            adj[c] = w * float(havuzlar[c]["_skor"].head(n).mean()) / 100.0
    toplam_adj = sum(adj.values())
    if toplam_adj > 0:
        adj = {c: a / toplam_adj for c, a in adj.items()}
    rows, karsilanamayan = [], []
    for cat, pay_orani in adj.items():
        aktif = [r for _, r in havuzlar[cat].head(slots[cat]).iterrows()]
        kesirli = cat in KESIRLI
        cat_butce, per = float(butce) * pay_orani, 0.0
        while aktif:
            pay = cat_butce / len(aktif)
            kalan_aktif = aktif if kesirli else [r for r in aktif if 0 < _sayi(r["Son_Fiyat"]) <= pay]
            if len(kalan_aktif) == len(aktif):
                per = pay
                break
            aktif = kalan_aktif
        if not aktif:
            karsilanamayan.append(cat)
            continue
        for row in aktif:
            fiyat = float(row["Son_Fiyat"])
            if kesirli:
                miktar, gercek = round(per / fiyat, 8), round(per, 2)
            else:
                miktar = int(per / fiyat)
                gercek = round(miktar * fiyat, 2)
            rows.append({"cat": cat, "ticker": row["Ticker"], "ad": str(row.get("Ad", row["Ticker"])), "skor": float(row["_skor"]),
                         "fiyat": fiyat, "miktar": miktar, "gercek": gercek, "kesirli": kesirli, "rsi": _sayi(row.get("RSI")),
                         "ret1m": _sayi(row.get("Ret1M")), "ret3m": _sayi(row.get("Ret3M")), "sinyal": row.get("sinyal"),
                         "tr_puan": None, "yedek_nakit": False, "instrument_id": row.get("instrument_id")})
    rows.sort(key=lambda r: (-round(r["skor"], 1), r["ticker"]))
    kalan = round(float(butce) - sum(r["gercek"] for r in rows), 2)
    sonuc["kalan_butce"] = max(_artan_bakiye(rows, kalan), 0.0)
    sonuc["secilenler"] = rows
    sonuc["karsilanamayan"] = karsilanamayan
    sonuc["elenen"] = [c for c in agirlik if c not in adj]
    return sonuc


def optimize(d_evren: pd.DataFrame, butce: float, risk_agirlik: dict, max_assets: int, en_yeni_gun=None, strateji: str = VARSAYILAN_STRATEJI) -> dict:
    """Strateji dagitici: 'trend_risk' (varsayilan), 'kuresel' (Optimal Dagilim), 'kategori_guvenceli' (Kategorik Dagilim). Gecersiz ad varsayilana duser."""
    if strateji not in STRATEJILER:
        strateji = VARSAYILAN_STRATEJI
    if strateji == "trend_risk":
        return _optimize_trend_risk(d_evren, butce, risk_agirlik, max_assets, en_yeni_gun)
    return _optimize_skor(d_evren, butce, risk_agirlik, max_assets, en_yeni_gun, strateji)

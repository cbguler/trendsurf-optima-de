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
  * Doviz (13.12.2026): XXX/EUR (1 birim XXX'in avro fiyati, veritabaninda zaten EUR), TAM ADET XXX. Pay: DOVIZ_PAYI."""
import math
import time

import numpy as np
import pandas as pd

import de_kategori as K

KATEGORILER = K.KATEGORILER
KESIRLI = {"Kripto"}
MIN_CIRO_EUR = 10_000.0
MAX_VERI_YASI_GUN = 7
SAT_ESIK = 0.98
# Yontemler. KLASIK: kategori kisitsiz Trend-Risk havuzundan agirlik hesaplayanlar. ENDEKS: tek fon (MSCI World ETF'i) al-tut; 1.01.2027 karar calismasinin galibi (PROJE_NOTLARI.md).
KLASIK = ("maks_sharpe", "risk_paritesi", "min_varyans", "esit_agirlik")
ENDEKS = "dunya_endeksi"
ENDEKS_ISIN = "IE00B4L5Y983"             # iShares Core MSCI World UCITS ETF (EUNL); de_sim_veri.ISIN_MSCI ile ayni
SIM_YONTEMLER = ("trend_risk", "esit_agirlik", "maks_sharpe", "risk_paritesi", "min_varyans", "kuresel", "optima_skor", "kategori_guvenceli")   # varlik secen 8 yontem; sira = 2.01.2027 al-ve-tut calismasinda ortalama 12 aylik getiri (simulasyon_tut.py), yuksekten dusuge
# DENGELI: farkli varlik turlerinden al-tut sepeti. Uc grup: h = hisse, a = altin, s = savunma (para piyasasi ve tahvil). Grup paylarini Risk Toleransi, kac fona bolunecegini Max Varlik Sayisi belirler.
DENGELI = "dengeli_sepet"
# kod -> (ISIN, grup, grup ici agirlik); sira = varlik sayisi arttikca sepete giris sirasi. ISIN'ler 2.01.2027'de Xetra "allTradableInstruments" dosyasindan dogrulandi.
DENGELI_FON = {
    "EUNL": (ENDEKS_ISIN, "h", 6),               # gelismis ulkeler (MSCI World); cekirdek
    "XEON": ("LU0290358497", "s", 1),            # avro para piyasasi (gecelik faiz)
    "4GLD": ("DE000A0S9GB0", "a", 1),            # Xetra-Gold
    "EUNM": ("IE00B4L5YC18", "h", 1),            # gelismekte olan ulkeler (MSCI EM)
    "EUN5": ("IE00B3F81R35", "s", 1),            # avro sirket tahvilleri
    "IQQ6": ("IE00B1FZS350", "h", 1),            # gayrimenkul sirketleri (gelismis ulkeler)
    "EUNH": ("IE00B4WXJJ64", "s", 1),            # avro devlet tahvilleri
    "EXSA": ("DE0002635307", "h", 1),            # Avrupa hisseleri (STOXX Europe 600)
    "IUS3": ("IE00B2QWCY14", "h", 1),            # ABD kucuk sirketleri (S&P SmallCap 600)
}
DENGELI_PAY = {"Çok Düşük": {"h": .20, "a": .20, "s": .60}, "Düşük": {"h": .40, "a": .20, "s": .40}, "Orta": {"h": .60, "a": .20, "s": .20},
               "Yüksek": {"h": .75, "a": .15, "s": .10}, "Çok Yüksek": {"h": .90, "a": .10, "s": .0}}
# risk -> {varlik sayisi: (12 ayda ortalama getiri %, zararla biten deneme %, en kotu 12 ay: kayip %)}; Mart 2010 - Aralik 2025 arasi her ay basi kurulan 190 sepet, "yalniz AL" kuraliyla; sepet_gecmis.py ile hesaplanir
DENGELI_GECMIS = {
    "Çok Düşük": {2: (2.6, 22, 11), 3: (4.4, 18, 6), 4: (4.4, 17, 7), 5: (4.4, 18, 7), 6: (4.4, 18, 7), 7: (4.4, 18, 7), 8: (4.4, 18, 7), 9: (4.4, 18, 7)},
    "Düşük": {2: (4.4, 21, 10), 3: (6.2, 15, 6), 4: (6.2, 15, 6), 5: (6.1, 15, 6), 6: (6.1, 16, 6), 7: (6.1, 15, 6), 8: (6.1, 15, 6), 9: (6.1, 15, 6)},
    "Orta": {2: (6.3, 19, 10), 3: (8.1, 15, 8), 4: (8.0, 15, 7), 5: (7.9, 16, 7), 6: (7.8, 15, 7), 7: (7.8, 16, 7), 8: (7.8, 15, 7), 9: (7.8, 15, 7)},
    "Yüksek": {2: (7.7, 19, 11), 3: (9.0, 16, 9), 4: (8.9, 18, 9), 5: (8.8, 18, 9), 6: (8.7, 17, 9), 7: (8.6, 18, 9), 8: (8.6, 17, 9), 9: (8.6, 17, 9)},
    "Çok Yüksek": {2: (10.1, 18, 10), 3: (9.7, 18, 11), 4: (9.5, 18, 11), 5: (9.5, 20, 11), 6: (9.5, 19, 12)},
}
SABIT = (DENGELI, ENDEKS)                # varlik puanlamayan, fonu sabit yontemler
STRATEJILER = SABIT + SIM_YONTEMLER      # menudeki sira; simulasyon sayfasinda endeks zaten kiyas cizgisidir
PAYLI = KLASIK + SABIT                   # sutununda puan degil butce payi (%) yazan yontemler
VARSAYILAN_STRATEJI = DENGELI            # URUN varsayilani (Bahri 2.01.2027: tek varlik varsayilan olmasin). Degistirmek icin tek satir.
VARSAYILAN_BUTCE = 1000                  # EUR (Bahri 2.01.2027: 500 -> 1000; Dengeli Sepet tam adetle 500 EUR'ya sigmiyor)
MOTOR_VARSAYILANI = "trend_risk"         # optimize() cagrisinda strateji verilmezse ya da gecersizse (eski davranis; kullanici varsayilani degil)
PAY_ALT = 0.01                           # klasik yontemlerde bunun altindaki agirlik 'pay cikmadi' sayilir (en iyileyici sifir yerine cok kucuk sayi dondurebilir)
AGIRLIK_TAVAN = 0.40                     # klasik yontemlerde tek varligin azami agirligi
HAVUZ = 20                               # klasik yontemlerin aday havuzu: Trend-Risk siralamasinin ilk HAVUZ'u (en az max_assets)
KOV_PENCERE = 60                         # kovaryans icin gunluk getiri penceresi (islem gunu)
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


def borsa_fiyati_eski(d: pd.DataFrame, en_yeni_gun):
    """Kripto ve doviz disindaki varliklarin yarisindan fazlasinin fiyati (ya da skoru) suzgecten gecemeyecek kadar eskiyse bu varliklarin en yeni
    fiyat gunu, degilse None. O durumda oneri yalniz kriptoya yigilir ve yaniltir (1.01.2027); ekran oneri yerine uyari gosterir."""
    if d.empty or en_yeni_gun is None or "fiyat_tarihi" not in d.columns:
        return None
    b = d[~d["Kategori"].isin(["Kripto", "Döviz"]) & d["fiyat_tarihi"].notna()]
    if b.empty:
        return None
    g = pd.to_datetime(b["fiyat_tarihi"])
    eski = (pd.to_datetime(en_yeni_gun) - g).dt.days > MAX_VERI_YASI_GUN
    if "bayat" in b.columns:                  # fiyat geldi ama skor henuz eski fiyatla hesapli: suzgec yine eler
        eski |= b["bayat"].fillna(False).astype(bool)
    return g.max().date() if eski.mean() > .5 else None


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
    d = d[[not _sat_mi(o) and _uygun_mu(a, r) for o, a, r in zip(d["MA20_Oran"], d["SMA60_Alti"], d["Ret3M"])]]
    if d.empty:
        return d
    d = d.assign(_m=_risk_basina_getiri(d))
    d["_tr"] = (d["_m"].rank(method="max", pct=True) * 100).round(1)
    return d.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort")


def _nakit_yedek(d_evren: pd.DataFrame, en_yeni_gun=None) -> pd.DataFrame:
    """Dolmayan yerler icin: on suzgeci gecen, sinyali AL olan nakit ETF'leri, _m sirasiyla (vol tabani 0,5)."""
    d = _on_suz(d_evren, "Nakit", en_yeni_gun)
    if d.empty:
        return d
    d = d[[not _sat_mi(o) and _uygun_mu(a, r) for o, a, r in zip(d["MA20_Oran"], d["SMA60_Alti"], d["Ret3M"])]]
    if d.empty:
        return d
    d = d.assign(_m=_risk_basina_getiri(d, vol_taban=0.5))
    return d.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort")


def _artan_bakiye(rows, kalan, tavan_tutar=None):
    """Kalan butce, tam adetli varliklara birer lot eklenerek dagitilir (Turkiye _artan_bakiye ile ayni, ayni guvenlik freni). tavan_tutar: ekleme bir varligin tutarini bunun ustune cikaramaz."""
    adaylar = [r for r in rows if r["fiyat"] > 0 and not r["kesirli"]]
    t0, iterasyon, ilerleme, fren = time.time(), 0, True, False
    while kalan > 0.01 and ilerleme and adaylar:
        ilerleme = False
        for r in adaylar:
            if 0 < r["fiyat"] <= kalan and (tavan_tutar is None or r["gercek"] + r["fiyat"] <= tavan_tutar + 0.005):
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
    """Bir kategorinin skor tabanli aday havuzu: Skor >= 60, Ret1M > 0, sinyali AL (Bahri 2.01.2027: oneri listesine SAT ve TUT girmez; onceden TUT girebiliyordu); _skor azalan, Ticker artan.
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
    if d.empty:                                # bos listeyle d[[]] sutun secimi sayilir, sutunlar kaybolurdu
        return d
    d = d[[_uygun_mu(a, r) for a, r in zip(d["SMA60_Alti"], d["Ret3M"])]]      # SAT degil + bu kosul = AL (skor_motoru.get_signal)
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


# ---------------------------------------------------------------- klasik yontemler: Maksimum Sharpe, Risk paritesi, Minimum varyans, Esit agirlik (+ Saf Optima)
# 19.12.2026 simulasyonundaki yontemlerle AYNI hesap (de_simulasyon bunlari buradan kullanir). Kategori / risk profili payi bu yontemlerde YOKTUR:
# aday havuzu tum kategorilerden (SAT degil, fiyat > SMA60, Ret3M > 0, likit) risk basina getiriye gore siralanir; agirliklar kovaryans ve beklenen getiriden gelir.
def _sinirla(w, tavan=AGIRLIK_TAVAN):
    w = np.clip(np.asarray(w, float), 0, None)
    if w.sum() <= 0:
        return np.full(len(w), 1.0 / len(w))
    w = w / w.sum()
    for _ in range(20):
        fazla = np.clip(w - tavan, 0, None)
        if fazla.sum() < 1e-12:
            break
        w = np.minimum(w, tavan)
        acik = w < tavan - 1e-12
        if not acik.any():
            break
        w[acik] += fazla.sum() * w[acik] / w[acik].sum()
    return w / w.sum()


def agirliklar(yontem, getiri, mu):
    """getiri: (gun x n) gunluk log getiriler, mu: n beklenen getiri (yillik). Dondurur n agirlik (toplam 1, tavan AGIRLIK_TAVAN)."""
    n = getiri.shape[1]
    if yontem == "esit_agirlik" or n < 2:
        return np.full(n, 1.0 / n)
    cov = np.cov(getiri, rowvar=False) * 252
    cov = np.atleast_2d(cov) + np.eye(n) * 1e-10
    tavan = max(AGIRLIK_TAVAN, 1.0 / n + 1e-9)
    if yontem == "risk_paritesi":
        w = 1.0 / np.sqrt(np.clip(np.diag(cov), 1e-12, None))
        w /= w.sum()
        for _ in range(200):
            rc = w * (cov @ w)
            w = w * (rc.mean() / np.clip(rc, 1e-18, None)) ** 0.5
            w /= w.sum()
        return _sinirla(w, tavan)
    from scipy.optimize import minimize
    w0 = np.full(n, 1.0 / n)
    sinirlar = [(0.0, tavan)] * n
    kisit = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}]
    if yontem == "min_varyans":
        olcek = 1.0 / max(float(np.median(np.diag(cov))), 1e-12)      # hedef ~1 olceginde: sakin varliklarda (tahvil, para piyasasi) varyans cok kucuk oldugu icin cozucu ilk adimda (esit agirlikta) duruyordu
        r = minimize(lambda w: (w @ cov @ w) * olcek, w0, method="SLSQP", bounds=sinirlar, constraints=kisit, options={"maxiter": 200})
    else:   # maks_sharpe
        r = minimize(lambda w: -(mu @ w) / math.sqrt(max(w @ cov @ w, 1e-12)), w0, method="SLSQP", bounds=sinirlar, constraints=kisit, options={"maxiter": 200})
    return _sinirla(r.x if r.success else w0, tavan)


def klasik_havuz(d_evren: pd.DataFrame, butce: float, max_assets: int, en_yeni_gun=None) -> pd.DataFrame:
    """Klasik yontemlerin adaylari: tum kategorilerin Trend-Risk havuzlari birlestirilir (payina dusen tutardan pahali tam adetli varlik atlanir), _m azalan, ilk max(HAVUZ, max_assets)."""
    if d_evren is None or d_evren.empty:
        return pd.DataFrame()
    per = float(butce) / max(int(max_assets), 1)
    parcalar = [havuz(d_evren, c, en_yeni_gun) for c in KATEGORILER]
    parcalar = [p for p in parcalar if not p.empty]
    if not parcalar:
        return pd.DataFrame()
    h = pd.concat(parcalar)
    h = h[[(k in KESIRLI) or ((_sayi(f) or 0) <= per) for k, f in zip(h["Kategori"], h["Son_Fiyat"])]]
    return h.sort_values(["_m", "Ticker"], ascending=[False, True], kind="mergesort").head(max(HAVUZ, int(max_assets)))


def _tutardan_satirlar(secim, butce):
    """secim: [(kategori, satir, agirlik)] -> tutar = agirlik x butce; tam adetli varlikta alt tam adet (0 adet cikan satir atilir), kripto kesirli. tr_puan satirdaki _tr."""
    rows = []
    for cat, row, w in secim:
        fiyat = float(row["Son_Fiyat"])
        tutar = float(w) * float(butce)
        kesirli = cat in KESIRLI
        if kesirli:
            miktar, gercek = round(tutar / fiyat, 8), round(tutar, 2)
        else:
            miktar = int(tutar / fiyat)
            gercek = round(miktar * fiyat, 2)
        if miktar <= 0:
            continue
        rows.append({"cat": cat, "ticker": row["Ticker"], "ad": str(row.get("Ad", row["Ticker"])), "skor": _sayi(row.get("Skor")),
                     "fiyat": fiyat, "miktar": miktar, "gercek": gercek, "kesirli": kesirli, "rsi": _sayi(row.get("RSI")),
                     "ret1m": _sayi(row.get("Ret1M")), "ret3m": _sayi(row.get("Ret3M")), "sinyal": row.get("sinyal"),
                     "tr_puan": _sayi(row.get("_tr")), "yedek_nakit": False, "instrument_id": row.get("instrument_id"), "agirlik": float(w)})
    return rows


def _bir_adet_ekle(secim, rows, butce, kalan, tavan_tutar):
    """Payi oldugu halde (>= PAY_ALT) tam adede yetmedigi icin dusen varliklardan artan parayla BIRER adet alinir; payi bir adede en yakin olan once. Dondurur kalan para."""
    alinan = {r["ticker"] for r in rows}
    dusen = [(c, r, w) for c, r, w in secim if r["Ticker"] not in alinan and c not in KESIRLI and w >= PAY_ALT]
    dusen.sort(key=lambda x: (-x[2] * float(butce) / float(x[1]["Son_Fiyat"]), x[1]["Ticker"]))
    for c, r, w in dusen:
        fiyat = float(r["Son_Fiyat"])
        if fiyat <= kalan + 1e-9 and fiyat <= tavan_tutar + 0.005:
            yeni = _tutardan_satirlar([(c, r, 1.0)], fiyat * 1.000001)      # tam 1 adet
            if yeni:
                yeni[0]["agirlik"] = float(w)
                rows += yeni
                kalan = round(kalan - yeni[0]["gercek"], 2)
    return kalan


def _optimize_klasik(d_evren, butce, max_assets, en_yeni_gun, strateji, gecmis_fn=None) -> dict:
    """Klasik yontem dagilimi. gecmis_fn(instrument_id listesi) -> (tarih x instrument_id) kapanis DataFrame'i (son >= 61 islem gunu); yoksa/yetersizse esit agirlik + uyari."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": [], "strateji": strateji, "trend_elenen": {}, "sat_elenen": {}}
    if max_assets <= 0 or not butce or butce <= 0:
        return sonuc
    h = klasik_havuz(d_evren, butce, max_assets, en_yeni_gun)
    if h.empty:
        return sonuc
    sonuc["havuz_sayilari"] = {c: int((h["Kategori"] == c).sum()) for c in KATEGORILER}
    ids = [int(x) for x in h["instrument_id"]]
    w, sira = None, None
    if strateji != "esit_agirlik" and gecmis_fn is not None and len(h) >= 2:
        try:
            fiyat = gecmis_fn(ids)
        except Exception:
            fiyat = None
        if fiyat is not None and not fiyat.empty:
            fiyat = fiyat.reindex(columns=ids).tail(KOV_PENCERE + 1)
            getiri = np.log(fiyat.astype(float)).diff().iloc[1:]
            iyi = [j for j in range(len(ids)) if getiri.iloc[:, j].notna().all() and len(getiri) >= 20]
            if len(iyi) >= 2:
                h = h.iloc[iyi]
                getiri = getiri.iloc[:, iyi]
                mu = (h["Ret3M"].astype(float).values / 100.0) * 4.0
                w = agirliklar(strateji, getiri.values, mu)
    if w is None:
        if strateji != "esit_agirlik":
            sonuc["uyarilar"].append("Fiyat geçmişi yetersiz: eşit ağırlık kullanıldı.")
        w = np.full(len(h), 1.0 / len(h))
    sira = np.argsort(-w, kind="mergesort")[:max_assets]
    tavan = max(AGIRLIK_TAVAN, 1.0 / len(sira) + 1e-9)
    w5 = _sinirla(w[sira], tavan)
    secim = [(h["Kategori"].iloc[k], h.iloc[k], float(x)) for k, x in zip(sira, w5)]
    rows = _tutardan_satirlar(secim, butce)
    kalan = round(float(butce) - sum(r["gercek"] for r in rows), 2)
    kalan = _bir_adet_ekle(secim, rows, butce, kalan, tavan * float(butce))
    rows.sort(key=lambda r: (-r["agirlik"], r["ticker"]))
    sonuc["kalan_butce"] = max(_artan_bakiye(rows, kalan, tavan * float(butce)), 0.0)
    alinan = {r["ticker"] for r in rows}
    disarida = [x for _c, r, x in secim if r["Ticker"] not in alinan]
    # istenen sayiya neden ulasilmadi (toplami = istenen - verilen): aday yok / yontem pay vermedi / payi bir adede yetmedi
    sonuc["eksik_neden"] = {"aday": max_assets - len(secim), "paysiz": sum(x < PAY_ALT for x in disarida), "yetmedi": sum(x >= PAY_ALT for x in disarida)}
    sonuc["tavan_nakit"] = any(0 < r["fiyat"] <= sonuc["kalan_butce"] for r in rows if not r["kesirli"])      # para bir adede yeterdi, tavan engelledi
    sonuc["secilenler"] = rows
    return sonuc


def _optimize_optima_skor(d_evren, butce, max_assets, en_yeni_gun) -> dict:
    """Saf Optima Skoru: kategori kisitsiz, skoru en yuksek max_assets varlik (kategori havuzu suzgecleri uygulanir), esit pay."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": [], "strateji": "optima_skor", "trend_elenen": {}, "sat_elenen": {}}
    if max_assets <= 0 or not butce or butce <= 0:
        return sonuc
    if d_evren is None or d_evren.empty:
        return sonuc
    per = float(butce) / max_assets
    ort = kategori_ortancalari(d_evren)
    parcalar = [skor_havuzu(d_evren, c, en_yeni_gun, ort) for c in KATEGORILER]
    parcalar = [p for p in parcalar if not p.empty]
    if not parcalar:
        return sonuc
    h = pd.concat(parcalar).sort_values(["_skor", "Ticker"], ascending=[False, True], kind="mergesort")
    secim = []
    for _, r in h.iterrows():
        if r["Kategori"] not in KESIRLI and (_sayi(r["Son_Fiyat"]) or 0) > per:
            continue
        secim.append((r["Kategori"], r, 1.0 / max_assets))
        if len(secim) >= max_assets:
            break
    rows = _tutardan_satirlar(secim, butce)
    rows.sort(key=lambda r: (-(r["skor"] or 0), r["ticker"]))
    kalan = round(float(butce) - sum(r["gercek"] for r in rows), 2)
    sonuc["kalan_butce"] = max(_artan_bakiye(rows, kalan), 0.0)
    sonuc["secilenler"] = rows
    return sonuc


def _optimize_endeks(d_evren, butce, en_yeni_gun) -> dict:
    """Dunya Endeksi: butcenin tamami MSCI World ETF'ine, TAM ADET. Skor, risk profili ve varlik sayisi kullanilmaz. Fonun sinyali AL degilse oneri bos, sinyal 'bekleyen_sinyal' alaninda (calismada sinyalsiz al-tut olarak sinandi; satis kurali yok).
    Fon evrende yoksa ya da fiyati MAX_VERI_YASI_GUN'den eskiyse bos doner; butce bir adede yetmiyorsa 'asgari' alaninda bir adedin fiyati yazar."""
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0,
             "kalan_butce": float(butce or 0), "uyarilar": [], "strateji": ENDEKS, "trend_elenen": {}, "sat_elenen": {}, "asgari": None}
    if not butce or butce <= 0 or d_evren is None or d_evren.empty or "isin" not in d_evren.columns:
        return sonuc
    d = d_evren[(d_evren["isin"] == ENDEKS_ISIN) & (d_evren["Son_Fiyat"].map(_sayi).fillna(0) > 0)]
    if "fiyat_tarihi" in d.columns and en_yeni_gun is not None:
        d = d[d["fiyat_tarihi"].notna() & ((pd.to_datetime(en_yeni_gun) - pd.to_datetime(d["fiyat_tarihi"])).dt.days <= MAX_VERI_YASI_GUN)]
    if d.empty:
        return sonuc
    r = d.iloc[0]
    if r.get("sinyal") != "AL":                  # oneri = bugun alinacaklar: AL disindaki varlik onerilmez (Bahri 2.01.2027)
        sonuc["bekleyen_sinyal"] = r.get("sinyal")
        return sonuc
    rows = _tutardan_satirlar([(r["Kategori"], r, 1.0)], butce)
    if not rows:
        sonuc["asgari"] = float(r["Son_Fiyat"])
        return sonuc
    sonuc["kalan_butce"] = round(float(butce) - rows[0]["gercek"], 2)
    sonuc["secilenler"] = rows
    return sonuc


def dengeli_adaylar(risk) -> list:
    """Risk basamaginda payi olan fonlar, sepete giris sirasiyla."""
    return [k for k, (_, g, _) in DENGELI_FON.items() if DENGELI_PAY[risk][g] > 0]


def dengeli_paylar(risk, kodlar) -> dict:
    """{kod: hedef pay}, toplam 1. Grup payi grubun fonlarina agirliklariyla bolunur; sepette fonu olmayan grubun payi savunmaya, savunma da yoksa kalan gruplara oranla gecer."""
    grup = {k: DENGELI_FON[k][1] for k in kodlar}
    var = {g: w for g, w in DENGELI_PAY[risk].items() if g in grup.values()}
    bos = 1 - sum(var.values())
    if var.get("s"):
        var["s"] += bos
    else:
        var = {g: w / (1 - bos) for g, w in var.items()}
    top = {g: sum(DENGELI_FON[k][2] for k in kodlar if grup[k] == g) for g in var}
    return {k: var[grup[k]] * DENGELI_FON[k][2] / top[grup[k]] for k in kodlar}


def _dengeli_hedef(risk, kodlar, gruplar) -> tuple:
    """({kod: hedef pay}, bekleyen pay). gruplar: sepette yer almasi gereken gruplar; icinde AL veren fonu olmayan grubun payi 'bekleyen'dir (para piyasasi fonuna ya da nakde gider).
    Varlik sayisi yuzunden hic yer almayan grubun payi dengeli_paylar'daki gibi savunmaya, savunma yoksa kalanlara gecer."""
    temsil = {g: next(k for k, v in DENGELI_FON.items() if v[1] == g) for g in gruplar}
    tam = {DENGELI_FON[k][1]: w for k, w in dengeli_paylar(risk, list(temsil.values())).items()}
    w, bekleyen = {}, 0.0
    for g, pay in tam.items():
        uye = [k for k in kodlar if DENGELI_FON[k][1] == g]
        if not uye:
            bekleyen += pay
            continue
        top = sum(DENGELI_FON[k][2] for k in uye)
        w.update({k: pay * DENGELI_FON[k][2] / top for k in uye})
    return w, bekleyen


def _optimize_dengeli(d_evren, butce, risk, max_assets, en_yeni_gun) -> dict:
    """Dengeli Sepet: risk basamaginin grup paylariyla (hisse / altin / savunma) en cok max_assets farkli fon, TAM ADET. Oneri "bugun alinacaklar"dir: yalniz sinyali AL olan fonlar girer
    (Bahri 2.01.2027). Grubunda AL veren fon yoksa grubun payi para piyasasi fonunda (XEON), o da AL degilse nakitte bekler ve 'bekleyen' alaninda bildirilir: {grup: [(kod, sinyal), ...]}.
    Fonlar DENGELI_FON sirasiyla eklenir; eklenince bir fonun payi YARIM adedin altina dusuyorsa atlanir ('alinamayan'), siradaki denenir. Adet: payin alti tam adet, sonra kalan parayla
    once hic alinmamis, sonra payinin yarim adetten cok gerisindeki fonlardan birer adet. Satirdaki 'agirlik' HEDEF paydir (bekleyen pay dahil); 'grup' bekleme olmasaydi hedef grup paylari;
    'nakit_bekleyen' nakitte duran bekleyen pay; 'en_cok' bu riskteki fon sayisi; 'sapma' AL veren gruplarin gercek payinin hedeften en buyuk farki. Hicbir fona yetmiyorsa 'asgari'."""
    b, adaylar = float(butce or 0), dengeli_adaylar(risk)
    sonuc = {"secilenler": [], "yer_sayilari": {}, "havuz_sayilari": {}, "elenen": [], "karsilanamayan": [], "nakit_yedek": 0, "kalan_butce": b, "uyarilar": [],
             "strateji": DENGELI, "trend_elenen": {}, "sat_elenen": {}, "asgari": None, "alinamayan": [], "grup": {}, "en_cok": len(adaylar), "sapma": 0.0,
             "bekleyen": {}, "nakit_bekleyen": 0.0, "al_var": False}
    if b <= 0 or d_evren is None or d_evren.empty or "isin" not in d_evren.columns:
        return sonuc
    d = d_evren[d_evren["isin"].isin([v[0] for v in DENGELI_FON.values()]) & (d_evren["Son_Fiyat"].map(_sayi).fillna(0) > 0)]
    if "fiyat_tarihi" in d.columns and en_yeni_gun is not None:
        d = d[d["fiyat_tarihi"].notna() & ((pd.to_datetime(en_yeni_gun) - pd.to_datetime(d["fiyat_tarihi"])).dt.days <= MAX_VERI_YASI_GUN)]
    isinden = {r["isin"]: r for _, r in d.iterrows()}
    satir = {k: isinden[v[0]] for k, v in DENGELI_FON.items() if v[0] in isinden}
    if not satir:
        return sonuc
    fiyat = {k: float(r["Son_Fiyat"]) for k, r in satir.items()}
    al = {k for k, r in satir.items() if r.get("sinyal") == "AL"}
    park = "XEON" if "XEON" in al else None                                    # bekleyen payin duracagi fon; yoksa nakit
    gruplar = list(dict.fromkeys(DENGELI_FON[k][1] for k in [k for k in adaylar if k in satir][:max_assets]))      # sepette yeri olan gruplar (giris sirasiyla)
    for g in gruplar:
        uye = [k for k in adaylar if k in satir and DENGELI_FON[k][1] == g]
        if not any(k in al for k in uye):
            sonuc["bekleyen"][g] = [(k, satir[k].get("sinyal")) for k in uye]
    sonuc["al_var"] = any(k in al and DENGELI_FON[k][1] in gruplar for k in adaylar)

    def hedef(kodlar):
        w, bekleyen = _dengeli_hedef(risk, kodlar, gruplar)
        gercek_bekleyen = sum(pay for g, pay in _grup_paylari.items() if g in sonuc["bekleyen"])
        if park and gercek_bekleyen > 0:
            w[park] = w.get(park, 0) + gercek_bekleyen
            bekleyen -= gercek_bekleyen
        return w, bekleyen
    _grup_paylari = {DENGELI_FON[k][1]: w for k, w in dengeli_paylar(risk, [next(k for k, v in DENGELI_FON.items() if v[1] == g) for g in gruplar]).items()}
    sonuc["grup"] = _grup_paylari
    yer = max_assets - (1 if park and sonuc["bekleyen"] and "XEON" not in adaylar else 0)      # bekleyen pay icin eklenecek para piyasasi fonu da bir yer tutar
    sec = []
    for k in (k for k in adaylar if k in al and DENGELI_FON[k][1] in gruplar):
        if len(sec) >= yer:
            break
        w, _ = hedef(sec + [k])
        if all(w[x] * b >= fiyat[x] / 2 for x in sec + [k]):
            sec.append(k)
        else:
            sonuc["alinamayan"].append(k)
    w, _ = hedef(sec)
    w = {k: w[k] for k in DENGELI_FON if w.get(k, 0) > 0}
    adet = {k: int(w[k] * b / fiyat[k] + 1e-9) for k in w}
    kalan = b - sum(adet[k] * fiyat[k] for k in w)
    while True:
        acik = {k: w[k] * b / fiyat[k] - adet[k] for k in w}
        aday = [k for k in w if fiyat[k] <= kalan + 1e-9 and acik[k] >= .5]
        if not aday:
            break
        k = min(aday, key=lambda x: (adet[x] > 0, -acik[x]))
        adet[k] += 1
        kalan -= fiyat[k]
    gercek = {}
    for k in w:
        if adet[k] <= 0:
            if k not in sonuc["alinamayan"]:
                sonuc["alinamayan"].append(k)
            continue
        x = _tutardan_satirlar([(satir[k]["Kategori"], satir[k], 1.0)], adet[k] * fiyat[k] * 1.000001)[0]
        x.update(agirlik=float(w[k]), fon=k)
        sonuc["secilenler"].append(x)
        gercek[DENGELI_FON[k][1]] = gercek.get(DENGELI_FON[k][1], 0) + x["gercek"] / b
    if not park:
        sonuc["nakit_bekleyen"] = float(sum(_grup_paylari[g] for g in sonuc["bekleyen"]))
    sonuc["sapma"] = max([abs(gercek.get(g, 0) - pay) for g, pay in _grup_paylari.items() if g != "s" and g not in sonuc["bekleyen"]], default=0.0)      # nakit savunma sayilir
    if not sonuc["secilenler"] and sonuc["al_var"]:
        sonuc["asgari"] = min(fiyat[k] for k in adaylar if k in al and DENGELI_FON[k][1] in gruplar)
    sonuc["kalan_butce"] = round(b - sum(r["gercek"] for r in sonuc["secilenler"]), 2)
    return sonuc


def yontem_haritasi(d_evren: pd.DataFrame, butce: float, max_assets: int, en_yeni_gun, strateji: str, risk_agirlik: dict, gecmis_fn=None) -> dict:
    """Varlik sayfalarindaki yontem sutunu icin {instrument_id: deger}. Klasik yontemler (maks_sharpe, risk_paritesi, min_varyans, esit_agirlik): ana sayfadaki oneride secilen varliklarin
    agirligi (%); kuresel / kategori_guvenceli / optima_skor: yontemin aday kurallarini gecen varliklarin Optima skoru; trend_risk, dunya_endeksi, dengeli_sepet (ve gecersiz ad): bos sozluk (sayfalar kendi Trend-Risk puanini kullanir)."""
    if strateji in KLASIK:
        s = optimize(d_evren, butce, risk_agirlik, max_assets, en_yeni_gun, strateji, gecmis_fn=gecmis_fn)
        return {int(r["instrument_id"]): round(float(r["agirlik"]) * 100.0, 1) for r in s["secilenler"] if r.get("instrument_id") is not None}
    if strateji in ("kuresel", "kategori_guvenceli", "optima_skor"):
        if d_evren is None or d_evren.empty:
            return {}
        ort = kategori_ortancalari(d_evren)
        harita = {}
        for c in KATEGORILER:
            h = skor_havuzu(d_evren, c, en_yeni_gun, ort)
            if not h.empty:
                harita.update({int(i): float(v) for i, v in zip(h["instrument_id"], h["_skor"]) if v == v})
        return harita
    return {}


def optimize(d_evren: pd.DataFrame, butce: float, risk_agirlik: dict, max_assets: int, en_yeni_gun=None, strateji: str = MOTOR_VARSAYILANI, gecmis_fn=None) -> dict:
    """Strateji dagitici. 'dunya_endeksi': tek fon (MSCI World ETF'i). 'dengeli_sepet': farkli varlik turlerinden 2-9 fon (risk adi risk_agirlik'ten bulunur; tanimsizsa Orta). Kategori/risk paylı: 'trend_risk' (motor varsayilani), 'kuresel' (Optimal Dagilim), 'kategori_guvenceli' (Kategorik Dagilim).
    Kategori kisitsiz (risk profili payi KULLANILMAZ): 'maks_sharpe', 'risk_paritesi', 'min_varyans', 'esit_agirlik' (fiyat gecmisi icin gecmis_fn) ve 'optima_skor'. Gecersiz ad MOTOR_VARSAYILANI'na duser."""
    if strateji not in STRATEJILER:
        strateji = MOTOR_VARSAYILANI
    if strateji == ENDEKS:
        return _optimize_endeks(d_evren, butce, en_yeni_gun)
    if strateji == DENGELI:
        return _optimize_dengeli(d_evren, butce, next((k for k, v in RISK_AGIRLIK.items() if v == risk_agirlik), "Orta"), max_assets, en_yeni_gun)
    if strateji == "trend_risk":
        return _optimize_trend_risk(d_evren, butce, risk_agirlik, max_assets, en_yeni_gun)
    if strateji in KLASIK:
        return _optimize_klasik(d_evren, butce, max_assets, en_yeni_gun, strateji, gecmis_fn)
    if strateji == "optima_skor":
        return _optimize_optima_skor(d_evren, butce, max_assets, en_yeni_gun)
    return _optimize_skor(d_evren, butce, risk_agirlik, max_assets, en_yeni_gun, strateji)

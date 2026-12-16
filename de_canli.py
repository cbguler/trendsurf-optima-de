"""Anlik (kisa gecikmeli) fiyat katmani. YALNIZ gosterim icindir; veritabanina yazilmaz, skor/RSI/sinyal/Trend-Risk gunluk kapanisla hesaplanmaya devam eder.
Kaynaklar (hepsi ucretsiz, halka acik uclar):
  - hisse / ETF / ETC / ETN / doviz: Yahoo chart ucu (meta.regularMarketPrice). Xetra (.DE) kotasyonlari ~15 dk gecikmelidir.
  - kripto: Bitvavo /ticker/24h (tek istekte tum pazarlar, gecikmesiz).
Ag katmani (`yahoo_getir`, `bitvavo_getir`) ince tutulmustur; ayristirma ve birlestirme saf fonksiyondur ve testlidir.
Surec ici onbellek: ayni fiyat SURE saniye boyunca yeniden istenmez (tum oturumlar paylasir); hata 120 sn tutulur. Cok sayida sembol icin
`getir` en fazla `sure_siniri` saniye bekler, gelenleri uygular, gelmeyenler arka planda yuklenir ve bir sonraki yenilemede hazir olur."""
import datetime as dt
import json
import os
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, wait

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1d"
BITVAVO = "https://api.bitvavo.com/v2/ticker/24h"
UA = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")}
SURE = 300            # basarili fiyat onbellek suresi (sn)
HATA_SURESI = 120     # basarisiz istek yeniden denenmeden once (sn)
ISCI = 10            # Streamlit Cloud kucuk bir sunucu: cok eszamanli istek arayuzu (cerez bileseni dahil) yavaslatir ve Yahoo sinirlayabilir
KABUL = (0.2, 5.0)    # canli/kapanis orani bu araligin disindaysa (birim/kotasyon uyumsuzlugu) canli deger KULLANILMAZ

_ONB = {}             # anahtar -> (zaman, veri | None)
_KILIT = threading.Lock()
_YURUTUCU = ThreadPoolExecutor(ISCI)
_ISTEKTE = set()


# ---------------------------------------------------------------- ayristirma (agdan bagimsiz)
def yahoo_ayristir(j):
    """Yahoo chart yanitindan {'fiyat','para','zaman'(epoch sn),'gmtoffset'} ya da None (fiyat yok/<=0)."""
    res = (((j or {}).get("chart") or {}).get("result") or [None])[0]
    if not res:
        return None
    m = res.get("meta") or {}
    try:
        p = float(m.get("regularMarketPrice"))
    except (TypeError, ValueError):
        return None
    if not p > 0:
        return None
    z = m.get("regularMarketTime")
    return {"fiyat": p, "para": m.get("currency"), "zaman": int(z) if z else None, "gmtoffset": int(m.get("gmtoffset") or 0)}


def bitvavo_ayristir(liste):
    """Bitvavo /ticker/24h listesi -> {pazar: {'fiyat','para':'EUR','zaman','d1_kendi'(24 saatlik %),'ciro'(24 saatlik EUR)}}."""
    cikti = {}
    if not isinstance(liste, list):
        return cikti
    for m in liste:
        try:
            pazar = m["market"]
            son = float(m["last"])
            if not pazar.endswith("-EUR") or not son > 0:
                continue
            ac = float(m["open"]) if m.get("open") not in (None, "") else None
            zaman = int(m["timestamp"]) // 1000 if m.get("timestamp") else None
            ciro = float(m["volumeQuote"]) if m.get("volumeQuote") not in (None, "") else None
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        cikti[pazar] = {"fiyat": son, "para": "EUR", "zaman": zaman, "gmtoffset": 0,
                        "d1_kendi": (son / ac - 1) * 100 if ac and ac > 0 else None, "ciro": ciro}
    return cikti


# ---------------------------------------------------------------- ag
def yahoo_getir(sembol):
    try:
        istek = urllib.request.Request(YAHOO.format(sym=urllib.request.quote(sembol, safe="=^.-")), headers=UA)
        with urllib.request.urlopen(istek, timeout=10) as r:
            return yahoo_ayristir(json.loads(r.read()))
    except Exception:
        return None


def bitvavo_getir():
    try:
        with urllib.request.urlopen(urllib.request.Request(BITVAVO, headers=UA), timeout=15) as r:
            return bitvavo_ayristir(json.loads(r.read()))
    except Exception:
        return {}


def _sahte(sembol, ref):
    """YALNIZ gelistirme (EKRAN_DEMO=1): ag olmadan referans fiyata gore kucuk deterministik sapma."""
    sapma = 1 + ((abs(hash(sembol)) % 200) - 100) / 10000.0
    return {"fiyat": ref * sapma, "para": None, "zaman": int(time.time()), "gmtoffset": 0}


# ---------------------------------------------------------------- onbellek + toplu getirme
def bekleyen():
    """Arka planda yuklenmekte olan sembol sayisi."""
    with _KILIT:
        return len(_ISTEKTE)


def temizle():
    with _KILIT:
        _ONB.clear()


def _yukle(anahtar):
    veri = yahoo_getir(anahtar)
    if veri is None:                  # gecici hata/sinirlama: bir kez daha dene
        time.sleep(0.6)
        veri = yahoo_getir(anahtar)
    with _KILIT:
        _ONB[anahtar] = (time.time(), veri)
        _ISTEKTE.discard(anahtar)


def yahoo_toplu(semboller, sure_siniri=12.0, referans=None):
    """{sembol: veri} dondurur; yalniz eldeki taze veriler (eksikler arka planda yuklenir). EKRAN_DEMO=1 iken referans {sembol: fiyat} kullanilir."""
    semboller = [s for s in dict.fromkeys(semboller) if s]
    if os.environ.get("EKRAN_DEMO") == "1":
        return {s: _sahte(s, (referans or {}).get(s, 100.0)) for s in semboller}
    simdi = time.time()
    gelecek = []
    with _KILIT:
        for s in semboller:
            kayit = _ONB.get(s)
            if kayit and simdi - kayit[0] < (SURE if kayit[1] else HATA_SURESI):
                continue
            if s not in _ISTEKTE:
                _ISTEKTE.add(s)
                gelecek.append(_YURUTUCU.submit(_yukle, s))
    if gelecek:
        wait(gelecek, timeout=sure_siniri)
    with _KILIT:
        return {s: _ONB[s][1] for s in semboller if s in _ONB and _ONB[s][1] and time.time() - _ONB[s][0] < SURE * 3}


_SON_ISITMA = [0.0]


def isit(semboller, aralik=240):
    """Beklemeden, arka planda onbellegi doldurur (uygulama acilisinda cagrilir; sayfalar acildiginda fiyatlar hazir olur). `aralik` sn icinde tekrar baslatmaz."""
    if os.environ.get("EKRAN_DEMO") == "1":
        return 0
    simdi = time.time()
    with _KILIT:
        if simdi - _SON_ISITMA[0] < aralik:
            return 0
        _SON_ISITMA[0] = simdi
        sayac = 0
        for sm in dict.fromkeys(semboller):
            kayit = _ONB.get(sm)
            if not sm or sm in _ISTEKTE or (kayit and simdi - kayit[0] < (SURE if kayit[1] else HATA_SURESI)):
                continue
            _ISTEKTE.add(sm)
            _YURUTUCU.submit(_yukle, sm)
            sayac += 1
    return sayac


def kripto_toplu():
    """{pazar: veri}; tek istek, SURE sn onbellekli."""
    if os.environ.get("EKRAN_DEMO") == "1":
        return {}
    simdi = time.time()
    with _KILIT:
        kayit = _ONB.get("__kripto__")
        if kayit and simdi - kayit[0] < (60 if kayit[1] else HATA_SURESI):
            return kayit[1] or {}
    veri = bitvavo_getir()
    with _KILIT:
        _ONB["__kripto__"] = (time.time(), veri or None)
    return veri


# ---------------------------------------------------------------- birlestirme (saf)
def _gun(veri):
    if not veri.get("zaman"):
        return None
    return dt.datetime.fromtimestamp(veri["zaman"] + veri.get("gmtoffset", 0), dt.timezone.utc).date()


def satir_uygula(fiyat_eur, fiyat_ham, d1, fiyat_gunu, para, veri, ters=False, kontrol_para=True):
    """Tek satir icin canli degerleri hesaplar. (fiyat_eur, fiyat_ham, d1, tarih, zaman) dondurur; uygun degilse None.
    `fiyat_ham`: veritabanindaki yerel para cinsi son kapanis; `d1`: veritabanindaki gunluk degisim % (son kapanis / onceki kapanis).
    ters=True: Yahoo EURXXX parite fiyati 1/x ile XXX/EUR yonune cevrilir. kontrol_para: Yahoo para birimi satirin para birimiyle ayni olmali."""
    if not veri or fiyat_ham is None or not fiyat_ham > 0:
        return None
    canli = veri["fiyat"]
    if ters:
        canli = 1.0 / canli
    elif kontrol_para and veri.get("para") and para and veri["para"] != para:
        return None
    oran = canli / fiyat_ham
    if not KABUL[0] <= oran <= KABUL[1]:
        return None
    gun = _gun(veri)
    if veri.get("d1_kendi") is not None:
        yeni_d1 = veri["d1_kendi"]
    else:
        if gun is not None and fiyat_gunu is not None and gun > fiyat_gunu:
            taban = fiyat_ham
        elif d1 is not None and d1 == d1 and d1 > -100:
            taban = fiyat_ham / (1 + d1 / 100.0)
        else:
            taban = None
        yeni_d1 = (canli / taban - 1) * 100 if taban and taban > 0 else d1
    eur = fiyat_eur * oran if fiyat_eur is not None and fiyat_eur == fiyat_eur else None
    return eur, canli, yeni_d1, gun, veri.get("zaman")


def uygula(df, veri_haritasi, anahtar_kolon, ham="price_raw", eur="price_eur", para_kolonu="currency", tarih="price_date", d1="d1",
           ters=False, kontrol_para=True, ciro_kolonu=None):
    """df'nin kopyasini canli degerlerle gunceller. Eklenen kolonlar: `canli` (bool), `canli_zaman` (epoch sn). Dondurur: (df, {'n','toplam','en_yeni'})."""
    import pandas as pd
    d = df.copy()
    d["canli"] = False
    d["canli_zaman"] = pd.Series([None] * len(d), index=d.index, dtype="object")
    n_ok, en_yeni = 0, None
    for i in d.index:
        v = veri_haritasi.get(d.at[i, anahtar_kolon]) if pd.notna(d.at[i, anahtar_kolon]) else None
        if not v:
            continue
        s = satir_uygula(d.at[i, eur] if eur in d.columns else None, _f(d.at[i, ham]), _f(d.at[i, d1]) if d1 in d.columns else None,
                         d.at[i, tarih] if tarih in d.columns else None, d.at[i, para_kolonu] if para_kolonu in d.columns else None, v, ters, kontrol_para)
        if not s:
            continue
        yeni_eur, yeni_ham, yeni_d1, gun, zaman = s
        if eur in d.columns and yeni_eur is not None:
            d.at[i, eur] = yeni_eur
        d.at[i, ham] = yeni_ham
        if d1 in d.columns and yeni_d1 is not None:
            d.at[i, d1] = yeni_d1
        if gun is not None and tarih in d.columns:
            d.at[i, tarih] = gun
        if ciro_kolonu and v.get("ciro"):
            d.at[i, ciro_kolonu] = v["ciro"]
        d.at[i, "canli"] = True
        d.at[i, "canli_zaman"] = zaman
        n_ok += 1
        if zaman and (en_yeni is None or zaman > en_yeni):
            en_yeni = zaman
    return d, {"n": n_ok, "toplam": len(d), "en_yeni": en_yeni}


def _f(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def saat_metni(epoch, tz="Europe/Berlin"):
    """epoch sn -> 'HH:MM' (Almanya saati)."""
    if not epoch:
        return ""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.fromtimestamp(epoch, ZoneInfo(tz)).strftime("%H:%M")
    except Exception:
        return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime("%H:%M") + " UTC"

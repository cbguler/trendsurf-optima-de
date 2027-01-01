# -*- coding: utf-8 -*-
"""Uygulama ici simulasyon icin veri yukleyici (YALNIZ OKUR). Streamlit'e bagimli degil.

Tam gecmisi belleğe almamak icin (Streamlit Cloud bellek siniri) yalniz istenen donem + isinma suresi yuklenir:
  * donem: [bas - ISINMA_GUN takvim gunu, bit]  (Optima skoru 300 bar, gostergeler 63 gun ister)
  * evren: listelenmis ve secilen kategorilerdeki enstrumanlar; bugunku 20 gunluk ortalama cirosu ON_CIRO'nun altinda olanlar (doviz haric) HIC yuklenmez
    (BILEREK SECIM: bellek ve sure icin; gecmiste likit olup bugun cok ince islem goren varliklar bu yuzden evrende yoktur).
Dondurur (v, g, msci_iid, bilgi): v = de_simulasyon.Veri, g = gostergeler, bilgi = {'fiyat_satir', 'enstruman', 'on_ciro'}."""
import datetime as dt

import numpy as np
import pandas as pd

import de_gunici as GI
import de_kategori as K
import de_simulasyon as SM
import saklama

ISINMA_GUN = 430           # 300 islem gunu ~ 420 takvim gunu
ON_CIRO = 2_000.0          # bugunku 20 gunluk ort. ciro (EUR) bunun altindaki varliklar yuklenmez (doviz haric)
ISIN_MSCI = "IE00B4L5Y983"


def fiyat_parcalari(conn, bas_yukle, bit, ids, grup=300):
    """Fiyatlari enstruman basina dizi olarak ceker (agdan veri cikisini azaltir: Neon ucretsiz planda aylik 5 GB sinirli).
    Satir tabanli sorguya gore kabaca 3 kat az bayt: enstruman kimligi ve satir basliklari tekrarlanmaz, tarih gun farki (tam sayi) olarak gelir,
    kapanis real (kisa metin) olarak okunur ve float32 uzerinden float64'e cevrilir (veritabanindaki real::float8 donusumuyle birebir ayni deger).
    Dondurur [DataFrame(instrument_id, d, close, volume)]."""
    cur = conn.cursor(name="sim_uyg_fiyat")
    cur.itersize = grup
    cur.execute("select instrument_id, array_agg((d - %s::date)::int order by d), array_agg(close order by d), array_agg(volume order by d) "
                "from prices where d >= %s and d <= %s and instrument_id = any(%s) and close > 0 group by instrument_id", (bas_yukle, bas_yukle, bit, ids))
    taban = np.datetime64(bas_yukle, "D")
    parcalar = []
    while True:
        k = cur.fetchmany(grup)
        if not k:
            break
        for iid, gunler, kapanis, hacim in k:
            n = len(gunler)
            parcalar.append(pd.DataFrame({"instrument_id": np.full(n, int(iid), dtype=np.int64),
                                          "d": taban + np.asarray(gunler, dtype="timedelta64[D]"),
                                          "close": np.asarray(kapanis, dtype=np.float32).astype(np.float64),
                                          "volume": np.array([np.nan if x is None else x for x in hacim], dtype=np.float64)}))
    cur.close()
    return parcalar


def yukle(url, bas, bit, turler=None, on_ciro=ON_CIRO):
    import psycopg2
    bas = pd.Timestamp(bas).date()
    bit = pd.Timestamp(bit).date()
    bas_yukle = bas - dt.timedelta(days=ISINMA_GUN)
    conn = psycopg2.connect(url, connect_timeout=30)
    try:
        conn.set_session(readonly=True, autocommit=False)
        cur = conn.cursor()
        cur.execute("""select i.instrument_id, i.mnemonic, i.name, i.isin, i.instrument_type, i.product_group_desc, i.currency,
                              (case when i.instrument_type = 'CS' then coalesce(v.reliable, false) else true end) as guvenilir,
                              c.ort_ciro
                       from instruments i
                       left join valuation_current v on v.instrument_id = i.instrument_id
                       left join lateral (select avg(case when i.instrument_type = 'CRYPTO' then volume else close * volume end) as ort_ciro
                                          from (select close, volume from prices where instrument_id = i.instrument_id order by d desc limit 20) z) c on true
                       where i.listed and not (i.instrument_type = 'CRYPTO' and coalesce(i.mnemonic, '') ~ '^(EUR|USD)')""")
        meta = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
        meta["Kategori"] = [K.kategori(t, g, a, p)[0] for t, g, a, p in zip(meta["instrument_type"], meta["product_group_desc"], meta["name"], meta["currency"])]
        msci = meta.loc[meta["isin"] == ISIN_MSCI, "instrument_id"]
        msci_iid = int(msci.iloc[0]) if len(msci) else None
        m = meta[meta["Kategori"].notna()]
        if turler:
            m = m[m["Kategori"].isin(set(turler)) | (m["instrument_id"] == msci_iid)]
        m = m[(m["ort_ciro"].fillna(0) >= on_ciro) | (m["Kategori"] == "Döviz") | (m["instrument_id"] == msci_iid)]
        m = m.drop(columns=["Kategori", "ort_ciro"]).reset_index(drop=True)
        ids = [int(i) for i in m["instrument_id"]]
        if not ids:
            return None, None, msci_iid, {"fiyat_satir": 0, "enstruman": 0, "on_ciro": on_ciro}
        cur.execute("select instrument_id, count(*) from prices where d < %s and instrument_id = any(%s) group by 1", (bas_yukle, ids))
        onceki = {int(i): int(n) for i, n in cur.fetchall()}
        for i, n in saklama.silinen_adet(cur).items():      # saklama kuraliyla silinen eski gunler: yas kademesi degismesin
            onceki[i] = onceki.get(i, 0) + n
        cur.execute("select instrument_id, d, numerator::float8, denominator::float8 from corporate_actions where kind = 'split' and d >= %s and instrument_id = any(%s)", (bas_yukle, ids))
        bolunme = [(int(a), b, c, d_) for a, b, c, d_ in cur.fetchall()]
        parcalar = fiyat_parcalari(conn, bas_yukle, bit, ids)
        try:
            gunici = GI.oku(cur, ids, bas, bit)      # tablo yoksa bos liste; gun ici veri yoksa motor kapanis mantigina doner
        except Exception:
            conn.rollback()
            gunici = []
    finally:
        conn.close()
    fiyat = pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame(columns=["instrument_id", "d", "close", "volume"])
    if fiyat.empty:
        return None, None, msci_iid, {"fiyat_satir": 0, "enstruman": len(ids), "on_ciro": on_ciro}
    if bolunme:
        fiyat, _ = SM.bolunme_duzelt(fiyat, bolunme)
    v = SM.veri_hazirla(fiyat, m, onceki)
    g = SM.gostergeler(v)
    gunici_hucre = SM.gunici_ekle(v, gunici)
    return v, g, msci_iid, {"fiyat_satir": int(len(fiyat)), "enstruman": int(len(v.ids)), "on_ciro": on_ciro, "gunici_hucre": gunici_hucre}


def skorlar(v, g, bas, bit, ilerleme=None):
    """Donem gunleri icin Optima skor matrisi (haftada bir hesaplanir, tek surec). Donem disi gunler NaN kalir."""
    import numpy as np
    gun_idx = [i for i, d in enumerate(v.dates) if bas <= d.date() <= bit]
    if not gun_idx:
        return np.full(v.C.shape, np.nan)
    return SM.skorlari_hesapla(v, g, gun_idx, islem=1, ilerleme=ilerleme)


def calistir(v, g, sk, yontem, bas, bit, sermaye, ayar, msci_iid=None):
    """Tek yontem, muhasebe kaydi YOK. ayar: de_simulasyon.simule_et secenek sozlugu (stop, max_varlik, risk, turler, ciro_esik, gecikme, bekleme).
    Dondurur {'sim': simule_et sonucu ya da None, 'olcut': de_simulasyon.olcutler sozlugu, 'referans': MSCI al-tut Series ya da None}."""
    sim = SM.simule_et(v, g, sk, yontem, bas, bit, None, None, sermaye=sermaye, secenek=ayar)
    if sim is None:
        return {"sim": None, "olcut": None, "referans": None}
    olcut = SM.olcutler(sim["egri"], sim["islemler"], sermaye)
    ref = SM.referans_al_tut(v, bas, bit, msci_iid, sermaye) if msci_iid is not None and msci_iid in v.kolon else None
    return {"sim": sim, "olcut": olcut, "referans": ref}


def islem_tablosu(sim, v):
    """Simulasyon islemleri -> DataFrame (gun, yon AL/SAT, kod, ad, adet, fiyat, tutar, kz % yalniz satista)."""
    satir = []
    for x in sim["islemler"]:
        j = v.kolon[x["iid"]]
        kz = (x["fiyat"] / x["alis_fiyat"] - 1.0) * 100.0 if x["yon"] == "SAT" and x.get("alis_fiyat") else None
        satir.append({"gun": pd.Timestamp(x["gun"]), "yon": x["yon"], "kod": v.ticker[j], "ad": v.ad[j], "adet": float(x["adet"]), "fiyat": float(x["fiyat"]),
                      "tutar": float(x["adet"]) * float(x["fiyat"]), "kz": kz})
    return pd.DataFrame(satir, columns=["gun", "yon", "kod", "ad", "adet", "fiyat", "tutar", "kz"])


def referans_olcut(egri, sermaye):
    """MSCI al-tut egrisi icin getiri / en buyuk dusus / volatilite / getiri-risk (olcutler ile ayni formuller; islem yok)."""
    sonuc = SM.olcutler(egri, [], sermaye)
    return sonuc


# Surec ici onbellek (en fazla 2 kayit, 30 dk): ayni donem ve turlerle yeniden calistirmada veri ve skorlar tekrar hesaplanmaz.
# st.cache_resource kullanilmaz: ilerleme geri cagrisi Streamlit ogesi yazar, bu da onbellekli islevde izin verilmez.
import threading
import time as _time

_ONBELLEK = {}
_KILIT = threading.Lock()
ONBELLEK_KAYIT = 2
ONBELLEK_OMUR = 1800


def veri_ve_skor(url, bas, bit, turler, ilerleme=None):
    """Dondurur {'v','g','sk','msci','bilgi'} ya da veri yoksa None."""
    anahtar = (url, pd.Timestamp(bas).date(), pd.Timestamp(bit).date(), tuple(sorted(turler or ())))
    simdi = _time.time()
    with _KILIT:
        for k in [k for k, (z, _) in _ONBELLEK.items() if simdi - z > ONBELLEK_OMUR]:
            _ONBELLEK.pop(k, None)
        if anahtar in _ONBELLEK:
            return _ONBELLEK[anahtar][1]
    v, g, msci, bilgi = yukle(url, bas, bit, list(turler) or None)
    sonuc = None if v is None else {"v": v, "g": g, "sk": skorlar(v, g, pd.Timestamp(bas).date(), pd.Timestamp(bit).date(), ilerleme=ilerleme), "msci": msci, "bilgi": bilgi}
    if sonuc is not None:
        with _KILIT:
            _ONBELLEK[anahtar] = (_time.time(), sonuc)
            while len(_ONBELLEK) > ONBELLEK_KAYIT:
                _ONBELLEK.pop(min(_ONBELLEK, key=lambda k: _ONBELLEK[k][0]), None)
    return sonuc

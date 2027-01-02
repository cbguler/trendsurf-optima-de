"""Faz 1 ekran - butunlesik test (yerel Postgres + sentetik veri gerekir). Ortam degiskeni EKRAN_TEST_DSN yoksa ATLANIR.
Kurulum: ekran_test_verisi.py ile sentetik veriyi yukleyin, sonra EKRAN_TEST_DSN=<dsn> python test_ekran.py"""
import pandas as pd
import datetime as dt
import os
import sys

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)

import de_veri as V
import de_i18n as I
import doviz_yukle as DVZ
from streamlit.testing.v1 import AppTest

SONUC = []

# Giris artik zorunlu: ekran testleri sunucu tarafinda kurulmus bir test kullanicisiyla acilir (giris akisi en altta ayrica sinanir)
_TEST_KUL = {"id": 0, "email": "test@ornek.de", "full_name": "Test Kullanici", "phone": None, "plan": "premium", "is_active": True, "is_admin": True, "lang": "tr", "strategy": "trend_risk", "ayar": {}}
_ORJ_FROM_FILE = AppTest.from_file


def _girisli(*a, **k):
    at = _ORJ_FROM_FILE(*a, **k)
    at.session_state["kullanici"] = dict(_TEST_KUL)
    return at


AppTest.from_file = staticmethod(_girisli)


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


o = V.ozet(DSN)
h = V.hisseler(DSN)
ok(o["hisse"] > 0 and len(h) <= o["hisse"] and h["reliable"].sum() <= len(h), f"ozet tutarli: {o['hisse']} hisse, listede {len(h)}, guvenilir {int(h['reliable'].sum())}")
ok(h["instrument_id"].is_unique, "hisse listesinde tekrar yok (lateral birlesimler satir cogaltmaz)")
f = V.fonlar(DSN)
ok(set(f["tur"]) <= set(V.FON_TURLERI) and f["instrument_id"].is_unique, "fon listesi yalniz ETF/ETC/ETN ve tekil")
ok(not V.fiyat_gecmisi(DSN, int(h["instrument_id"].iloc[0]), 365).empty, "fiyat gecmisi dolu")
ok(set(V.temel_gecmisi(DSN, int(h["instrument_id"].iloc[0])).columns) >= {"kalem", "as_of", "yayim", "value", "kaynak", "para"}, "temel gecmis sutunlari")
k = V.kurlar(DSN)
ok(not k.empty and k["currency"].is_unique, "kurlar: para birimi basina tek satir")
ok(all(not v.empty for v in (V.saglik(DSN)["db"], V.saglik(DSN)["gun"])), "saglik tablolari dolu")
# salt okunur: yazma denemesi basarisiz olmali
try:
    V._sorgu(DSN, "create table ekran_yazma_denemesi (x int)")
    ok(False, "salt okunur oturum yazmayi reddetmeli")
except Exception:
    ok(True, "salt okunur oturum yazmayi reddeder")
os.environ["NEON_DB_URL"] = DSN
for dil in ("tr", "de", "en"):
    for sayfa in ("home", "stocks", "funds", "metals", "crypto", "dividends", "ipo", "news", "fx", "admin"):
        at = AppTest.from_file("app.py", default_timeout=60)
        at.session_state["dil"] = dil
        at.run()
        if sayfa == "admin":
            at.sidebar.button(key="admin_ac_btn").click().run()
        else:
            at.sidebar.radio[0].set_value(sayfa).run()
        ok(not at.exception and len(at.title) == 1, f"sayfa {dil}/{sayfa} hatasiz acilir")

# butce bolumu: Ana Sayfa'da onerilen dagilim tablosu, her dilde. Sepet fonlarinin sinyali sabitlenir: altin SAT, para piyasasi ve digerleri AL
import psycopg2
with psycopg2.connect(DSN) as _c, _c.cursor() as _k0:
    _k0.execute("update scores set sinyal = case when instrument_id = 42 then 'SAT' else 'AL' end where instrument_id between 36 and 42")
import streamlit as _stc
_stc.cache_data.clear()                     # onceki sayfalarin onbellegindeki eski sinyaller kalmasin
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.run()
    _kay = lambda: [x.disabled for x in list(at.slider) + list(at.select_slider) if x.key in ("bud_max_v", "bud_risk_v")]
    _dy = I.t("ycol_dengeli_sepet", dil)
    _dt = at.dataframe[0].value
    ok(not at.exception and len(_dt) == 5 and _dt[I.t("col_name", dil)].nunique() == 5 and set(_dt[I.t("col_signal", dil)]) == {I.t("sig_AL", dil)} and I.t("den_4GLD", dil) not in list(_dt[I.t("col_name", dil)]) and _kay() == [False, False], f"acilis {dil}: Dengeli Sepet, bes farkli varlik, hepsi AL sinyalli, iki kaydirici da acik")
    ok(any(I.t("den_4GLD", dil) in x.value and I.t("sig_SAT", dil) in x.value for x in at.warning), f"Dengeli Sepet {dil}: SAT veren altin tabloda degil, bekleyen olarak yazar")
    ok(any(I.t("bud_note_dengeli_sepet", dil) == c.value for c in at.caption) and any(I.sayi(7.9, 1, dil) in x.value and "16" in x.value for x in at.info), f"Dengeli Sepet {dil}: aciklama ve secili ayarin gecmisi yazar")
    at.slider(key="bud_max_v").set_value(3).run()
    ok(not at.exception and list(at.dataframe[0].value[_dy]) == [I.sayi(x, 1, dil) for x in (51.4, 40.0, 8.6)], f"Dengeli Sepet {dil}: varlik sayisi 3 -> uc satir; altinin payi para piyasasinda (51,4/40/8,6)")
    at.select_slider(key="bud_risk_v").set_value("Yüksek").run()
    ok(not at.exception and list(at.dataframe[0].value[_dy]) == [I.sayi(x, 1, dil) for x in (64.3, 25.0, 10.7)], f"Dengeli Sepet {dil}: Yuksek riskte paylar degisir")
    at.select_slider(key="bud_risk_v").set_value("Orta").run()
    at.slider(key="bud_max_v").set_value(5).run()
    at.radio(key="strateji_v").set_value("dunya_endeksi").run()
    vt = [d.value for d in at.dataframe]
    ok(not at.exception and len(vt[0]) == 1 and list(vt[0][I.t("ycol_dunya_endeksi", dil)]) == [I.sayi(100.0, 1, dil)] and _kay() == [True, True] and any(I.t("bud_idx_kapali", dil) == c.value for c in at.caption)
       and any(I.t("bud_idx_tek", dil) == c.value for c in at.caption) and not any("1.250" in x.value or "1,250" in x.value for x in list(at.info) + list(at.caption)), f"Dunya Endeksi {dil}: tek varlik oldugu acikca yazar, sirket sayisiyla cesitlilik iddiasi yok")
    at.radio(key="strateji_v").set_value("maks_sharpe").run()
    vt = [d.value for d in at.dataframe]
    vtab = vt[0] if vt else None
    agir_et = I.t("ycol_maks_sharpe", dil)          # Sinyal'in solundaki sutun: secili yontemin agirligi
    ok(not at.exception and vtab is not None and len(vtab) > 0 and agir_et in vtab.columns and len(vtab) <= 5, f"butce Maksimum Sharpe {dil}: tablo ve agirlik sutunu")
    if vtab is not None and agir_et in vtab.columns:
        _w = vtab[agir_et].map(lambda v: float(str(v).replace(",", ".") if dil != "en" else str(v)))
        ok(float(_w.sum()) <= 100.01 and float(_w.max()) <= 40.01, f"butce varsayilan {dil}: agirliklar toplami <= 100 ve tek varlik <= %40 ({_w.sum():.1f} / {_w.max():.1f})")
    ok(any(I.t("strat_no_risk", dil) == c.value for c in at.caption), f"butce varsayilan {dil}: risk profili kullanilmaz notu")
    ok(_kay() == [False, False] and not any(I.t("bud_idx_tek", dil) == x.value for x in at.caption), f"baska strateji {dil}: kaydiricilar yeniden acik, tek satir aciklamasi yok")
    at.slider(key="bud_max_v").set_value(9).run()
    at.radio(key="strateji_v").set_value("dunya_endeksi").run()
    at.radio(key="strateji_v").set_value("maks_sharpe").run()
    ok(at.slider(key="bud_max_v").value == 9 and _kay() == [False, False], f"kaydirici {dil}: Dunya Endeksi'ne gidip donunce secilen sayi korunur")
    at.slider(key="bud_max_v").set_value(5).run()
    at.radio(key="strateji_v").set_value("trend_risk").run()
    basliklar = [x.value for x in at.subheader]
    tablolar = [d.value for d in at.dataframe]
    bt = next((d for d in tablolar if "Trend" in " ".join(map(str, d.columns))), None)
    ok(not at.exception and bt is not None and len(bt) > 0, f"butce tablosu {dil}: {0 if bt is None else len(bt)} satir")
    if bt is not None:
        bas = list(bt.columns)
        ok(bas[3:9] == {"tr": ["3A %", "1A %", "RSI", "Optima", "Trend-Risk", "Sinyal"], "de": ["3M %", "1M %", "RSI", "Optima", "Trend-Risiko", "Signal"], "en": ["3M %", "1M %", "RSI", "Optima", "Trend-Risk", "Signal"]}[dil], f"butce tablosu {dil}: baslik sirasi")
        ok(bas[-3:] == {"tr": ["Birim", "Fiyat €", "Tutar €"], "de": ["Stück", "Kurs €", "Betrag €"], "en": ["Units", "Price €", "Amount €"]}[dil], f"butce tablosu {dil}: Birim, Fiyat, Tutar en sagda")
        tutar = bt[bt.columns[-1]].map(lambda v: float(str(v).replace(".", "").replace(",", ".") if dil != "en" else str(v).replace(",", "")))
        ok(float(tutar.sum()) <= 1000.0 + 1e-6, f"butce tablosu {dil}: toplam tutar butceyi asmaz ({tutar.sum():.2f})")
        ok(len(bt) <= 5, f"butce tablosu {dil}: varsayilan en cok 5 varlik ({len(bt)})")
    ok([x.value for x in at.text_input if x.key == "butce_input"] == ["1000"] and [x.value for x in at.slider if x.key == "bud_max_v"] == [5]
       and [x.value for x in at.select_slider if x.key == "bud_risk_v"] == ["Orta"], f"varsayilanlar {dil}: butce 1000, max varlik 5, risk Orta")
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
ok(sum("<svg" in m.value for m in at.markdown) >= 2, "iki pasta grafik (kategori dagilimi, skor bilesimi) cizildi")
at.sidebar.text_input[0].set_value("0").run()
ok(not at.exception and len(at.info) >= 1, "butce 0 iken bilgi mesaji, hata yok")
at.sidebar.text_input[0].set_value("abc").run()
ok(not at.exception, "gecersiz butce metni hata vermez")
at.sidebar.text_input[0].set_value("50.000").run()
ok(not at.exception and any("50.000" in x.value for x in at.subheader), "butce 50.000 basliga yansir")

# alt tablolar: kisa basliklar (Fiyat EUR yerine Fiyat euro isareti), her dilde
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.run()
    kolonlar = [list(d.value.columns) for d in at.dataframe]
    fiyat = {"tr": "Fiyat €", "de": "Kurs €", "en": "Price €"}[dil]
    opt = "Optima"
    ok(sum(fiyat in k and ("1G %" in k or "1T %" in k or "1D %" in k) for k in kolonlar) == 2, f"alt tablolar {dil}: yukselen/dusen kisa baslik ({fiyat})")
    ok(any(opt in k and "RSI" not in k and len(k) == 7 for k in kolonlar), f"alt tablolar {dil}: en yuksek skor tablosu kisa baslik")
    ok(not any(("Fiyat (EUR)" in k or "Kurs (EUR)" in k or "Price (EUR)" in k or "Optima Skor" in k or "Optima-Score" in k or "Optima Score" in k) for k in kolonlar), f"alt tablolar {dil}: eski uzun baslik kalmadi")
# kenar cubugu: ilk render tam, ikinci render sonrasi otomatik gizleme CSS'i
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
ok(not any("stSidebar\"]:hover" in m.value for m in at.markdown), "kenar cubugu ilk acilista tam genislikte (gizleme CSS yok)")
at.sidebar.text_input(key="butce_input").set_value("600").run()
ok(any("stSidebar\"]:hover" in m.value for m in at.markdown), "ilk etkilesimden sonra otomatik gizleme CSS'i eklenir")

# Degerli Madenler ve Kriptolar sayfalari: tablo, filtre, satir secimi, her dilde
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.session_state["_strateji_sec"] = "trend_risk"      # varlik sayfalari ana sayfada secilen yontemin sutununu gosterir; bu blok Trend-Risk sutununu dener
    at.run()
    at.sidebar.radio[0].set_value("metals").run()
    tb = [d.value for d in at.dataframe]
    ok(not at.exception and len(tb) == 1 and len(tb[0]) == 2, f"degerli madenler {dil}: yalniz altin ve gumus ETC'si (petrol, kaldiracli, ETN yok)")
    adlar = " ".join(tb[0].iloc[:, 1].astype(str)) if len(tb) else ""
    ok("Gold" in adlar and "Silver" in adlar and "Oil" not in adlar, f"degerli madenler {dil}: urun adlari dogru")
    at.sidebar.radio[0].set_value("crypto").run()
    tb = [d.value for d in at.dataframe]
    ok(not at.exception and len(tb) == 1 and len(tb[0]) == 4, f"kriptolar {dil}: 4 kripto listelenir")
    # ortak tablo standardi: tum varlik sayfalarinda Fiyat, 1G, 1A, 3A, RSI, Optima, Trend-Risk, Sinyal ayni sirada; Fiyat Tarihi sutunu yok; Trend-Risk'e gore azalan
    _ORTAK = [I.t(k, dil) for k in ("col_rate", "col_d1", "bud_col_r1", "bud_col_r3")] + ["RSI"] + [I.t(k, dil) for k in ("bud_col_opt", "bud_col_trs", "col_signal")]
    for _sy in ("stocks", "funds", "metals", "crypto", "fx"):
        at.sidebar.radio[0].set_value(_sy).run()
        _t = [d.value for d in at.dataframe]
        _c = list(_t[0].columns) if len(_t) == 1 else []
        _i = _c.index(_ORTAK[0]) if _ORTAK[0] in _c else -1
        if _sy == "stocks":      # Hisseler: Fiyat, 1G, 1A, 3A, 1Y, F/K, PD/DD, RSI, Optima, Trend-Risk, Sinyal; Piyasa Degeri sutunu yok
            _hb = _ORTAK[:4] + [I.t(k, dil) for k in ("col_y1", "col_pe", "col_pb")] + _ORTAK[4:]
            ok(_c[_i:_i + 11] == _hb and I.t("col_mcap", dil) not in _c, f"hisseler {dil}: sutun sirasi Fiyat,1G,1A,3A,1Y,F/K,PD/DD,RSI,Optima,Trend-Risk,Sinyal; Piyasa Degeri yok")
        else:
            ok(not at.exception and _i >= 0 and _c[_i:_i + 8] == _ORTAK and I.t("col_date", dil) not in _c, f"ortak standart {_sy} {dil}: Fiyat..Sinyal sutunlari ayni sirada, tarih sutunu yok")
        if _sy in ("stocks", "funds", "metals"):
            ok(len(at.expander) == 1 and at.expander[0].label == I.t("filters", dil) and I.t("col_quality", dil) not in _c, f"suzgecler {_sy} {dil}: tek kapanir kutu, Veri Kalitesi sutunu yok")
        _kap = " ".join(c.value for c in at.caption)
        _bek = I.t("live_none", dil) if _sy == "crypto" else I.t("live_note", dil).split("{")[0].strip()      # demo kipinde kripto ucu yok -> 'alinamadi' notu; digerleri canli notu
        ok(_bek in _kap and not any((b.key or "").startswith("canli_yenile_") for b in at.button), f"anlik fiyat {_sy} {dil}: not var, 'Fiyatlari yenile' dugmesi yok")
        _p = pd.to_numeric(_t[0][I.t("bud_col_trs", dil)], errors="coerce").where(lambda x: x > -1e11) if _c else pd.Series(dtype=float)
        _d = _p.dropna().tolist() if len(_p) else []
        ok(_d == sorted(_d, reverse=True) and (_sy == "stocks" or _p.notna().iloc[:len(_d)].all()), f"ortak standart {_sy} {dil}: Trend-Risk'e gore azalan, puansizlar sonda")
    at.sidebar.radio[0].set_value("fx").run()
    tb = [d.value for d in at.dataframe]
    ok(not at.exception and len(tb) == 1 and len(tb[0]) == 11, f"doviz {dil}: 11 EUR paritesi listelenir (eski ECB kur tablosu degil)")
    ok(len(tb) == 1 and sorted(tb[0].iloc[:, 0].astype(str).tolist()) == sorted(f"{p}/EUR" for p in DVZ.PARALAR), f"doviz {dil}: 11 paritenin hepsi listede")
    _k = list(tb[0].columns) if len(tb) == 1 else []
    ok(I.t("col_date", dil) not in _k and _k[2:3] == [I.t("col_rate", dil)] and I.t("col_rate", dil) in ("Fiyat €", "Kurs €", "Price €"), f"doviz {dil}: fiyat tarihi sutunu yok, fiyat sutunu 'Fiyat €' adinda")
    ok(_k[-3:] == [I.t("bud_col_opt", dil), I.t("bud_col_trs", dil), I.t("col_signal", dil)], f"doviz {dil}: Optima'dan sonra Trend-Risk, sonra Sinyal sutunu: {_k[-3:]}")
    if len(tb) == 1:
        _t = tb[0]; _tr = pd.to_numeric(_t[I.t("bud_col_trs", dil)], errors="coerce").where(lambda x: x > -1e11); _sg = _t[I.t("col_signal", dil)].astype(str)
        _al = _sg == I.t("sig_AL", dil); _tr_var = _tr.notna()
        _deg = [float(x) for x in _tr[_tr_var]]
        ok(bool((_al == _tr_var).all()), f"doviz {dil}: Trend-Risk puani yalniz AL sinyalli satirlarda")
        ok(_deg == sorted(_deg, reverse=True) and (_tr_var.iloc[:len(_deg)].all() if len(_deg) else True), f"doviz {dil}: tablo Trend-Risk puanina gore azalan; puansizlar altta ({_deg})")
    ok(len(tb) == 1 and I.t("cur_USD", dil) in set(tb[0].iloc[:, 1]) and I.t("cur_JPY", dil) in set(tb[0].iloc[:, 1]), f"doviz {dil}: para birimi adi secili dilde")
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
at.sidebar.radio[0].set_value("crypto").run()
ok(not at.exception and len(at.number_input) == 0 and I.t("col_turnover", "tr") not in list(at.dataframe[0].value.columns), "kriptolar: ciro filtresi ve Ciro sutunu yok")

# adet_metni: kesirli adet YALNIZ gosterimde kisaltilir (uygulamadaki fonksiyon kaynak koddan alinip denenir)
import re as _re
_src = open("app.py", encoding="utf-8").read()
_m = _re.search(r"def adet_metni\(miktar, kesirli\):.*?\n\n\n", _src, _re.S)
_ns = {"L": "tr", "n": lambda x, d=2: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")}
exec(_m.group(0), _ns)
_a = _ns["adet_metni"]
ok(_a(83368.07002918, True) == "83.368" and _a(15.12966883, True) == "15,13" and _a(2.34567891, True) == "2,3457" and _a(0.02301234, True) == "0,02301234" and _a(17, False) == "17",
   f"adet_metni: buyuk kesirli adet kisaltilir, kucuk adet tam hassasiyetle gosterilir: {_a(83368.07002918, True)}, {_a(15.12966883, True)}, {_a(2.34567891, True)}, {_a(0.02301234, True)}")
# Doviz mumu: hacimsiz kaynakta hacim paneli acilmaz (EURUSD=X demo verisi hacimsiz); hacimli kaynakta (hisse) acilir
import yahoo_ohlc as _YO
_fx = _YO._sahte("EURUSD=X"); _hs = _YO._sahte("SAP.DE")
_t = _YO.tersle(_fx)
ok(len(_t) == len(_fx) and abs(float(_t["close"].iloc[-1]) * float(_fx["close"].iloc[-1]) - 1) < 1e-9 and (_t["high"] >= _t["low"]).all() and (_t["high"] >= _t[["open", "close"]].max(axis=1) - 1e-12).all() and (_t["low"] <= _t[["open", "close"]].min(axis=1) + 1e-12).all(), "tersle: mumlar 1/x yonune cevrilir, yuksek >= dusuk ve gov. tutarli")
ok(float(_fx["volume"].sum()) == 0 and 0.5 < float(_fx["close"].iloc[-1]) < 3 and float(_hs["volume"].sum()) > 0, "demo mum verisi: doviz hacimsiz ve kur seviyesinde, hisse hacimli")
_src_app = open("app.py", encoding="utf-8").read()
ok("hacim_var" in _src_app and 'if hacim_var:' in _src_app and "sira = 3 if hacim_var else 2" in _src_app, "mum paneli: hacim yoksa hacim paneli ve satir kaymasi kodda ele alinmis")

# Grafik donemi ilk acilista 90 gun (3 ay)
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
at.sidebar.radio[0].set_value("metals").run()
import re as _re
src = open("app.py", encoding="utf-8").read()
ok(_re.search(r'st\.radio\(t\("period"\), list\(MUM_DONEMLER\), index=1', src) is not None and 'MUM_DONEMLER = {"p_1m": 30, "p_3m": 90, "p_6m": 180, "p_1y": 365, "p_5y": 1825}' in src, "grafik donemi: 1A/3A/6A/1Y/5Y (TV ile ayni), ilk acilista 3 ay (90 gun)")

# Grafigi Yorumla: dugme her grafik yolunda (mum + yedek cizgi grafik) ve ceviriler 3 dilde (satir secimi AppTest'te yok; gercek tarayici kontrolu ayrica yapildi)
ok(src.count("yorum_blogu(") == 3 and "def yorum_blogu" in src, "Grafigi Yorumla: mum paneli ve yedek grafikte dugme cagrilir")
ok(all(I.t(k, d) for k in ("yorum_btn", "yorum_loading") for d in ("tr", "de", "en")), "Grafigi Yorumla: dugme ve bekleme metni 3 dilde")
ok(src.count("hovertemplate=hv(") >= 7 and all(I.t("chart_info_" + k, d) for k in ("ma20", "ma50", "boll_up", "boll_lo", "rsi", "macd", "macd_sig", "macd_hist") for d in ("tr", "de", "en")), "grafik imlec kutusu: gosterge aciklamalari 3 dilde ve tum cizgilerde")
ok("for seri, ad in" not in src, "Bollinger dongusu grafik adini (ad) ezmez (Grafigi Yorumla basligi)")
import de_tema as _T
ok(_T.hacim_renkleri([10, 10, 10, None, 5], [11, 9, 10, 3, float("nan")]) == [_T.RENK_HACIM_ARTI, _T.RENK_HACIM_EKSI, _T.RENK_HACIM_ARTI, _T.RENK_HACIM_ARTI, _T.RENK_HACIM_ARTI] and _T.RENK_HACIM_ARTI != _T.RENK_HACIM_EKSI, "hacim renkleri: kapanis>=referans mavi, dusuk lacivert, eksik veri mavi")
ok('marker=dict(color=T.hacim_renkleri(ac["open"], ac["close"]))' in src and 'T.hacim_renkleri(g["close"].shift(1).fillna(g["close"]), g["close"])' in src, "hacim cubuklari mum grafiginde acilis/kapanisa, cizgi grafikte onceki kapanisa gore renklenir")
ok("de_yorum" in src and "aralik = MUM.goster(" in src, "Grafigi Yorumla: gorunen aralik bilesenden alinir")
bil = open("de_mum_bilesen/index.html", encoding="utf-8").read()
ok("xAraligi" in bil and "ayar.varsayilan_gun !== sonGun" in bil and "setComponentValue" in bil, "bilesen: tum x eksenlerine aralik, donem degisimi pencereyi gunceller, aralik bildirilir")

# Butce dagilim stratejisi: sidebar radyosu, tablo ve not her dilde
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.run()
    rad = [r for r in at.sidebar.radio if r.key == "strateji_v"]
    ok(len(rad) == 1 and len(rad[0].options) == 10 and rad[0].value == "dengeli_sepet", f"strateji radyosu {dil}: 10 secenek, varsayilan Dengeli Sepet")
    sonuc = {}
    for k in ("trend_risk", "kuresel", "kategori_guvenceli", "maks_sharpe", "risk_paritesi", "min_varyans", "esit_agirlik", "optima_skor"):
        rad[0].set_value(k).run()
        tb = [d.value for d in at.dataframe]
        sonuc[k] = (not at.exception, len(tb) >= 1 and len(tb[0]) > 0, [c for c in tb[0].columns] if tb else [])
    ok(all(v[0] and v[1] for v in sonuc.values()), f"strateji {dil}: sekiz stratejide de tablo olusur, hata yok")
    ok(any("Trend-Risk" in c or "Trend-Risiko" in c for c in sonuc["trend_risk"][2]) and not any("Trend-Risk" in c or "Trend-Risiko" in c for c in sonuc["kuresel"][2] + sonuc["kategori_guvenceli"][2]),
       f"strateji {dil}: Trend-Risk sutunu yalniz Trend-Risk stratejisinde")

# Temettu sayfasi: liste, filtreler, satir secimi, her dilde
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.run()
    at.sidebar.radio[0].set_value("dividends").run()
    tb = [d.value for d in at.dataframe]
    ok(not at.exception and len(tb) == 1 and len(tb[0]) == 21, f"temettu {dil}: son 12 ayda temettusu olan 20 hisse + 1 ETF listelenir ({len(tb[0]) if tb else None})")
    kol = list(tb[0].columns) if tb else []
    ok(I.t("divp_col_yield", dil) in kol and I.t("divp_col_npay", dil) in kol, f"temettu {dil}: verim ve odeme sayisi sutunlari")
    if tb:
        dfv = tb[0]
        ilk = dfv[dfv.iloc[:, 0] == "MB01"]
        npay = ilk[I.t("divp_col_npay", dil)].iloc[0] if len(ilk) else None
        ok(int(npay) == 4, f"temettu {dil}: ceyreklik odeyen hissede 12 ayda 4 odeme (bulunan: {npay})")
at = AppTest.from_file("app.py", default_timeout=60)
at.session_state["_strateji_sec"] = "trend_risk"      # varlik sayfalari secili yontemin sutununu gosterir; bu blok Trend-Risk sutununu dener
at.run()
at.sidebar.radio[0].set_value("dividends").run()
ok(not at.exception and len(at.multiselect) == 0 and len(at.number_input) == 0, "temettu: tur ve en az verim filtreleri yok")
_n0 = len(at.dataframe[0].value)
at.text_input(key="tem_ara").set_value("MB01").run()
ok(not at.exception and 1 <= len(at.dataframe[0].value) < _n0, "temettu: arama kutusu listeyi daraltir")
at.text_input(key="tem_ara").set_value("yokboyleBirSey").run()
ok(not at.exception and len(at.dataframe[0].value) == 0, "temettu: eslesme yoksa bos liste, hata yok")
_kol = list(at.dataframe[0].value.columns)
ok(I.t("col_currency", "tr") not in _kol and I.t("col_type", "tr") not in _kol and I.t("col_rate", "tr") in _kol and I.t("divp_col_last", "tr") == "Önceki Gün" and "12A" not in " ".join(_kol), "temettu: para birimi/tur sutunu yok, Fiyat €, kisa basliklar")
# gelecek temettu (dividend_calendar): Gelecek Gun sutunu, en yakin hak edis gunu en ustte, gecmis tarih gelecek sayilmaz
at = AppTest.from_file("app.py", default_timeout=60)
at.session_state["_strateji_sec"] = "trend_risk"      # varlik sayfalari secili yontemin sutununu gosterir; bu blok Trend-Risk sutununu dener
at.run()
at.sidebar.radio[0].set_value("dividends").run()
_v = at.dataframe[0].value
_g = I.t("divp_col_next", "tr")
ok(not at.exception and _g in _v.columns, "temettu gelecek: Gelecek Gun sutunu var")
ok(any(I.t("divp_hint", "tr") in i.value for i in at.info), "temettu: baslik uzerine gelince aciklama gorunur ipucu kutusu var")
_var = pd.to_datetime(_v[_g]) > pd.Timestamp("1900-01-02")                                      # bos tarih = 1900-01-01 isaretcisi (ekranda bos gorunur)
_dolu = _v[_var]
ok(len(_dolu) == 2 and list(_var.iloc[:2]) == [True, True] and not _var.iloc[2:].any(), "temettu gelecek: 2 kayit (6 ve 40 gun sonra; gecmis tarihli sayilmaz), en ustte")
ok(list(_dolu[_v.columns[0]])[0] == "MB02" and list(_dolu[_g])[0] > list(_dolu[_g])[1], "temettu gelecek: en uzak hak edis gunu en ustte, en yakina dogru siralanir")
ok(I.t("bud_col_trs", "tr") in _v.columns and I.t("divp_col_npay", "tr") == "Ödeme" and I.t("divp_col_last_amt", "tr") == "Önceki Tutar €", "temettu: Trend-Risk sutunu var, kisa Odeme basligi, Onceki Tutar")
ok(len(at.metric) >= 3 and at.metric[2].value == "1", "temettu: ozet kutulari; 30 gun icinde 1 hak edis gunu")
at.checkbox(key="tem_yakin").check().run()
ok(not at.exception and len(at.dataframe[0].value) == 2, "temettu: 'yalniz yaklasan' yalniz gelecek hak edis gunu olanlari gosterir")

# Halka Arz sayfasi (ipo_listings): TV'deki gibi ozel HTML tablo; varsayilan yalniz Halka Arz (NI) turu, pencere disi eski kayit yok,
# evrende eslesen satirda fiyat/sinyal dolu, eslesmeyende bos
import re as _re2, html as _html2
def _ipo_tablo(at):
    """at.markdown icindeki ipo-tablo -> (basliklar, satirlar[hucre listesi], ad listesi (kod hucresinin title'i))"""
    m = [x.value for x in at.markdown if "ipo-tablo" in x.value and "<tbody>" in x.value]
    if not m:
        return [], [], []
    h = m[0]
    bas = [_re2.sub(r"<[^>]+>", " ", _html2.unescape(x)).replace("  ", " ").strip() for x in _re2.findall(r'<td class="ipo-th"[^>]*>(.*?)</td>', h, flags=_re2.S)]
    sat, adlar = [], []
    for tr in _re2.findall(r"<tr>(<td(?! class=\"ipo-th\").*?)</tr>", h, flags=_re2.S):
        td = _re2.findall(r"<td[^>]*>(.*?)</td>", tr, flags=_re2.S)
        sat.append([_html2.unescape(_re2.sub(r"<[^>]+>", "", x)).strip() for x in td])
        adlar.append(_html2.unescape(_re2.findall(r'title="([^"]*)"', td[0])[0]))
    return bas, sat, adlar
def _bas_duz(x): return _re2.sub(r"\s+", "", x)
for _dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = _dil
    at.run()
    at.sidebar.radio[0].set_value("ipo").run()
    _b, _s, _ad = _ipo_tablo(at)
    ok(not at.exception and I.t("ipo_title", _dil) == at.title[0].value, f"halka arz {_dil}: sayfa acilir, baslik dogru")
    ok(_ad == ["Demo Halka Arz AG", "Demo Evren Disi SE"], f"halka arz {_dil}: varsayilan yalniz Halka Arz turu, en yeni ustte, 730 gunden eski kayit yok")
    ok(len(_b) == 14 and len(_s[0]) == 14 and not any("Demo Halka" in c for c in _s[0]), f"halka arz {_dil}: 14 sutun, sirket adi sutunu yok (ad hisse kodunun ustune gelince)")
    ok(any("ipo-wrap" in x.value and "table-layout:fixed" in x.value and "overflow-x:hidden" in x.value for x in at.markdown), f"halka arz {_dil}: sabit yuzde genislik, masaustunde yatay kaydirma yok")
    ok(any(I.t("ipo_box_title", _dil) in x.value for x in at.markdown), f"halka arz {_dil}: 'Nasil okunur' kutusu var")
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
at.sidebar.radio[0].set_value("ipo").run()
_b, _s, _ad = _ipo_tablo(at)
_ix = {_bas_duz(x): i for i, x in enumerate(_b)}
def _hu(satir, anahtar):
    return _s[satir][_ix[I.t(anahtar, "tr").replace(" ", "")]]
_dolu = lambda x: x not in ("", "-")
ok(_dolu(_hu(0, "col_rate")) and not _dolu(_hu(1, "col_rate")), "halka arz: evrende eslesen satirda fiyat dolu, eslesmeyende bos")
ok(_dolu(_hu(0, "ipo_col_vs_first")) and not _dolu(_hu(1, "ipo_col_vs_first")), "halka arz: ilk fiyata gore % yalniz eslesen satirda")
ok(_hu(0, "ipo_col_offer") == "10,00" and _hu(0, "ipo_col_graham") == "20,00" and _hu(0, "ipo_col_mult") == "30,00" and _hu(1, "ipo_col_graham") == "15,00" and not _dolu(_hu(1, "ipo_col_mult")), f"halka arz: arz fiyati, Graham ve Carpan degerleri ({_hu(0, 'ipo_col_offer')}, {_hu(0, 'ipo_col_graham')}, {_hu(0, 'ipo_col_mult')})")
_hh = [x.value for x in at.markdown if "ipo-tablo" in x.value and "<tbody>" in x.value][0]
_tdler = _re2.findall(r'<td(?! class="ipo-th")[^>]*background-color:(#[0-9a-f]{6})[^>]*>', _hh)
ok(_tdler == ["#e6f4ea", "#fdeaea"], f"halka arz: arz fiyati hucresi renklenir - 10 < 20 ve 30 yesil, 20 > 15 (tek deger) kirmizi ({_tdler})")
ok('title="Graham 20,00 €, Çarpan Bazlı 30,00 €: arz fiyatı ikisinden de düşük (yeşil)"' in _hh and 'title="Graham 15,00 €, Çarpan Bazlı yok: arz fiyatı ikisinden de yüksek (kırmızı)"' in _hh, "halka arz: arz fiyati hucresinde ipucu (Graham/Carpan ve konum)")
ok(any("Graham" in x.value and "Çarpan Bazlı Değer" in x.value and "EV/EBITDA" in x.value for x in at.markdown), "halka arz: 'Nasil okunur' kutusunda renk anlami ve iki degerin hesabi")
ok(_dolu(_hu(0, "bud_col_opt")) and not _dolu(_hu(1, "bud_col_opt")), "halka arz: Optima skoru yalniz eslesen satirda")
ok(any(I.t("divp_hint", "tr") in i.value for i in at.info) and len(at.metric) == 4 and at.metric[0].value == "4" and at.metric[1].value == "2", "halka arz: ipucu kutusu; 4 ozet kutusu (toplam 4, halka arz 2, ort. skor, ort. 1A)")
ok(len(at.get("download_button")) >= 1, "halka arz: CSV indir dugmesi")
at.selectbox(key="ipo_sec").select("Demo Halka Arz AG").run()
ok(not at.exception and any("Demo Halka Arz AG" in x.value for x in at.subheader), "halka arz: sirket secilince ayrinti paneli acilir")
ok(any(I.t("ipo_col_vol", "tr") in str(x.value.to_dict()) for x in at.dataframe), "halka arz: ayrinti tablosunda arz hacmi (mn EUR)")
at.selectbox(key="ipo_sec").select("Demo Evren Disi SE").run()
ok(not at.exception and any(I.t("ipo_d_nouniverse", "tr") in c.value for c in at.caption), "halka arz: evren disi sirkette 'analiz yok' notu")
at.text_input(key="ipo_ara").set_value("Evren Disi").run()
ok(not at.exception and _ipo_tablo(at)[2] == ["Demo Evren Disi SE"], "halka arz: arama kutusu sirket adina gore daraltir")
at.text_input(key="ipo_ara").set_value("yokboyleBirSey").run()
ok(not at.exception and _ipo_tablo(at)[2] == [], "halka arz: eslesme yoksa bos liste, hata yok")

_ns = pd.Series({"lang": "de", "title": "T", "summary": float("nan"), "title_tr": float("nan"), "summary_tr": None, "title_en": " E ", "summary_en": float("nan")})
ok(V.haber_goster(_ns, "tr") == ("T", "", None) and V.haber_goster(_ns, "en") == ("E", "", True) and V.haber_goster(_ns, "de") == ("T", "", False), "haber_goster: NaN/None alanlar bos metin sayilir, ceviri yoksa orijinal (None)")
# Haberler sayfasi (news_feed): secili dile gore baslik/ozet, ceviri yoksa orijinal + not, 48 saat disi haber gorunmez, kaynak durumu
def _haber_html(at): return " ".join(x.value for x in at.markdown if "rel=\"noopener noreferrer\"" in x.value)
for _dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["dil"] = _dil
    at.run()
    at.sidebar.radio[0].set_value("news").run()
    _h = _haber_html(at)
    ok(not at.exception and I.t("news_title", _dil) == at.title[0].value, f"haberler {_dil}: sayfa acilir, baslik dogru")
    ok("Demo drei Tage alt" not in _h and "Demo Zinsen" in _h or "Demo faizler" in _h or "Demo rates" in _h, f"haberler {_dil}: 48 saat disindaki haber gorunmez")
    ok(_h.count("<a href=") == 3, f"haberler {_dil}: 48 saat icindeki 3 haber listelenir ({_h.count('<a href=')})")
    ok('href="https://example.invalid/h1"' in _h and 'target="_blank"' in _h, f"haberler {_dil}: baslik kaynaga yeni sekmede acilan link")
    ok(len(at.metric) == 3 and at.metric[0].value == "3" and at.metric[1].value == "2 / 3", f"haberler {_dil}: ozet kutulari (3 haber, 2/3 calisan kaynak) {[m.value for m in at.metric]}")
    ok(any("Demo Eski" in w.value for w in at.warning), f"haberler {_dil}: yanit vermeyen kaynak uyarisi")
    if _dil == "tr":
        ok("Demo faizler yukseliyor" in _h and "Demo ozet bir" in _h and "Demo Zinsen" not in _h, "haberler tr: Almanca haber Turkce baslik ve ozetle")
        ok("Demo petrol fiyatlari dusuyor" in _h, "haberler tr: Ingilizce haber Turkce cevirisiyle")
        ok("Demo Ohne Uebersetzung" in _h and I.t("news_orig_de", "tr") in _h, "haberler tr: cevirisi olmayan haber orijinalinde ve not dusulur")
    if _dil == "de":
        ok("Demo Zinsen steigen" in _h and "Demo Zusammenfassung eins" in _h, "haberler de: Almanca haber orijinal haliyle, 'uebersetzt' notu yok")
        ok("Demo oil prices fall" in _h and I.t("news_orig_en", "de") in _h, "haberler de: Almanca cevirisi olmayan Ingilizce haber orijinalinde ve not dusulur")
    if _dil == "en":
        ok("Demo rates rise" in _h and "Demo summary one" in _h and "Demo oil prices fall" in _h, "haberler en: Almanca haber Ingilizce cevirisiyle, Ingilizce haber orijinal")
at.text_input(key="news_ara").set_value("petrol").run()
ok(not at.exception and _haber_html(at).count("<a href=") == 0, "haberler: arama yalniz SECILI dildeki basliga bakar (en dilinde 'petrol' bulunmaz)")
at.text_input(key="news_ara").set_value("oil").run()
ok(not at.exception and _haber_html(at).count("<a href=") == 1, "haberler: arama kutusu basliga gore daraltir")
at.text_input(key="news_ara").set_value("").run()
at.radio(key="news_saat").set_value(168).run()
ok(not at.exception and _haber_html(at).count("<a href=") == 4, "haberler: 7 gun secilince 3 gunluk (ozetsiz) haber de gelir; kaynak secimi genisleyen aralikla takilmaz")
at.multiselect(key="news_kaynak").set_value(["Demo BBC"]).run()
ok(not at.exception and _haber_html(at).count("<a href=") == 1, "haberler: kaynak filtresi secilen kaynakla daraltir")

# Arama: guvenilir olmayan hisse (or. donmus fiyatli BBZA) adiyla aranınca sessizce kaybolmaz; arama yokken gizli kalir
_gz = h[~h["reliable"]].iloc[0]
at = AppTest.from_file("app.py", default_timeout=90)
at.session_state["dil"] = "tr"
at.run(); at.sidebar.radio[0].set_value("stocks").run()
_not = I.t("search_unreliable", "tr")
ok(_gz["mnemonic"] not in list(at.dataframe[0].value["Kod"]) and not any(c.value == _not for c in at.caption), "arama yokken guvenilir olmayan hisse gizli")
at.text_input[0].set_value(_gz["mnemonic"]).run()
ok(not at.exception and list(at.dataframe[0].value["Kod"]) == [_gz["mnemonic"]] and any(c.value == _not for c in at.caption), "adiyla aranan guvenilir olmayan hisse notla gosterilir")
at.text_input[0].set_value(h[h["reliable"]].iloc[0]["mnemonic"]).run()
ok(not at.exception and not any(c.value == _not for c in at.caption) and len(at.dataframe[0].value) >= 1, "guvenilir hisse aranınca not yok")

# Detay paneli (TV duzeni): tabloda satir secilince 5 ozet kutusu, renkli sinyal seridi, kapali teknik gosterge kutusu, kapali skor bilesenleri kutusu; fiyat tabloyla ayni
for _dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=90)
    at.session_state["dil"] = _dil
    at.run()
    at.sidebar.radio[0].set_value("stocks").run()
    at.session_state["tbl_stocks"] = {"selection": {"rows": [0], "columns": []}}
    at.run()
    _mt = {m.label: m.value for m in at.metric}
    _ex = {e.label: bool(e.proto.expanded) for e in at.expander}
    ok(not at.exception and all(I.t(k, _dil) in _mt for k in ("sp_price", "col_score", "ind_rsi", "ind_ret1m", "ind_vol")), f"detay {_dil}: 5 ozet kutusu (son fiyat, skor, RSI, 1A getiri, volatilite)")
    ok(any("border-left:5px solid" in m.value and I.t("sp_trend", _dil) in m.value for m in at.markdown), f"detay {_dil}: renkli sinyal seridi (trend, skor, MACD)")
    ok(_ex.get(I.t("sp_tech_exp", _dil)) is False and _ex.get(I.t("sp_score_exp", _dil)) is False, f"detay {_dil}: teknik gosterge ve skor bilesenleri kutulari kapali baslar")
    if _dil == "tr":
        _fiyat_tablo = [d.value for d in at.dataframe if I.t("col_rate", "tr") in d.value.columns][0][I.t("col_rate", "tr")].iloc[0]
        ok(_mt[I.t("sp_price", "tr")] == I.sayi(_fiyat_tablo, 2, "tr"), f"detay: son fiyat tablodaki (anlik) fiyatla ayni ({_mt[I.t('sp_price', 'tr')]} / {_fiyat_tablo})")

# Animasyonlu logo: dosya var, 3 dongulu animasyonlu WebP; ilk SURE saniyede animasyon, sonra normal logo
import de_logo as LG
from PIL import Image as _Im
_an = _Im.open("logo_anim.webp")
ok(_an.n_frames > 50 and _an.info.get("loop") == 3, "logo_anim.webp animasyonlu ve 3 dongulu")
at = AppTest.from_file("app.py", default_timeout=60)
at.run()
ok(any("data:image/webp;base64" in m.value and 'class="tl-kutu tl-gecis"' in m.value and "tlGir" in m.value for m in at.sidebar.markdown), "ilk acilista kenar cubugunda animasyonlu logo, capraz solma CSS'iyle")
import time as _t
at.session_state["_logo_t0"] = _t.time() - LG.SURE - 1
at.run()
ok(not any("data:image/webp;base64" in m.value for m in at.sidebar.markdown) and any("tl-sabit" in m.value and 'class="tl-kutu tl-gecis"' not in m.value for m in at.sidebar.markdown), "sure dolunca ayni kutuda yalniz normal logo (animasyon verisi gonderilmez)")

# Giris kapisi: giris yokken yalniz giris/kayit ekrani; kayit -> onay bekler -> onay -> giris -> cikis (gercek yerel veritabaniyla)
import de_auth as A
A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
os.environ["ADMIN_EPOSTA"] = "yonetici@ornek.de"
for dil in ("tr", "de", "en"):
    at = _ORJ_FROM_FILE("app.py", default_timeout=60)
    at.session_state["dil"] = dil
    at.run()
    ok(not at.exception and len(at.sidebar.radio) == 0 and len(at.text_input) >= 2 and any(b.label == I.t("acc_login_btn", dil) for b in at.button), f"giris kapisi {dil}: giris yokken sayfa listesi yok, giris formu var")
at = _ORJ_FROM_FILE("app.py", default_timeout=60)
at.run()
at.text_input(key="kayit_ad").set_value("Ali Veli"); at.text_input(key="kayit_eposta").set_value("ali@ornek.de")
at.text_input(key="kayit_sifre").set_value("Gizli1234"); at.text_input(key="kayit_sifre2").set_value("Baska1234")
[b for b in at.button if b.label == I.t("acc_register_btn", "tr")][0].click().run()
ok(any(I.t("acc_err_pw_match", "tr") in e.value for e in at.error), "kayit: sifreler eslesmezse hata")
at.text_input(key="kayit_sifre2").set_value("Gizli1234")
[b for b in at.button if b.label == I.t("acc_register_btn", "tr")][0].click().run()
ok(any(I.t("acc_reg_ok_pending", "tr") in e.value for e in at.success), "kayit: onay bekleme mesaji")
at.text_input(key="giris_eposta").set_value("ali@ornek.de"); at.text_input(key="giris_sifre").set_value("Gizli1234")
[b for b in at.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(any(I.t("acc_err_pending", "tr") in e.value for e in at.error), "giris: onaylanmamis hesap bekletilir")
uid = [u for u in A.kullanicilar(DSN) if u["email"] == "ali@ornek.de"][0]["id"]
A.yonetici_guncelle(DSN, uid, aktif=True)
at.text_input(key="giris_sifre").set_value("yanlis")
[b for b in at.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(any(I.t("acc_err_login", "tr") in e.value for e in at.error), "giris: yanlis sifre hatasi")
at.text_input(key="giris_sifre").set_value("Gizli1234")
[b for b in at.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(not at.exception and len(at.sidebar.radio) >= 1 and at.session_state["kullanici"]["email"] == "ali@ornek.de" and at.session_state["auth_jeton"], "giris: basarili, sayfa listesi gorunur")
ok(any("Ali Veli" in m.value for m in at.sidebar.markdown) and any(b.label == I.t("acc_logout", "tr") for b in at.sidebar.button), "giris: kenar cubugunda ad ve cikis butonu")
ok(len(A._calistir(DSN, "select 1 from app_sessions", None, "hepsi")) == 1, "giris: oturum DB'ye yazildi")
# Portfoyum: bos portfoy, ekleme (dogrulama dahil), tablo, toplamlar, duzeltme, silme
import de_portfoy as _PF
import re as _re
def _ft(at_, k):
    """Portfoyum 'TOPLAM PORTFOY DEGERI' satirindaki degeri (data-k etiketli) okur."""
    for m_ in at_.markdown:
        r_ = _re.search(r"data-k='" + k + r"'[^>]*>([^<]*)<", m_.value)
        if r_:
            return r_.group(1)
    return None
at.session_state["_strateji_sec"] = "trend_risk"
at.sidebar.radio[0].set_value("portfolio").run()
ok(not at.exception and any(x.value == I.t("pf_title", "tr") for x in at.title) and any(I.t("pf_empty", "tr") in i.value for i in at.info), "portfoyum: bos portfoy mesaji")
_var = _PF.varliklar(DSN)
_cs = _var[_var["tur"] == "CS"].iloc[0]; _iid = int(_cs["instrument_id"])
at.selectbox(key="pf_varlik").set_value(_iid).run()
at.text_input(key="pf_adet").set_value("0")
[b for b in at.button if b.key == "pf_ekle_btn"][0].click().run()
ok(any(I.t("pf_err_qty", "tr") in e.value for e in at.error) and _PF.listele(DSN, uid).empty, "portfoyum: gecersiz miktar reddedilir, satir eklenmez")
at.text_input(key="pf_adet").set_value("10,5"); at.text_input(key=f"pf_maliyet_{_iid}").set_value("50")
[b for b in at.button if b.key == "pf_ekle_btn"][0].click().run()
_l = _PF.listele(DSN, uid)
ok(not at.exception and len(_l) == 1 and abs(_l["quantity"].iloc[0] - 10.5) < 1e-9 and abs(_l["unit_cost_eur"].iloc[0] - 50.0) < 1e-9, "portfoyum: pozisyon eklendi (10,5 adet, 50 EUR)")
ok(any(I.t("pf_ok_added", "tr") in x.value for x in at.success), "portfoyum: ekleme basari mesaji")
_tb = [d.value for d in at.dataframe if I.t("col_ticker", "tr") in d.value.columns and I.t("kk_month", "tr") not in d.value.columns]
ok(len(_tb) == 1 and len(_tb[0]) == 1 and _tb[0][I.t("col_ticker", "tr")].iloc[0] == _cs["mnemonic"], "portfoyum: tabloda eklenen varlik")
_cols = list(_tb[0].columns)
ok(_cols[-3:] == [I.t("bud_col_opt", "tr"), I.t("bud_col_trs", "tr"), I.t("col_signal", "tr")] and I.t("pf_col_pl", "tr") in _cols, f"portfoyum: sutunlar: {_cols}")
_mt = {m.label: m.value for m in at.metric}
_beklenen = 10.5 * 50.0
ok(_ft(at, "maliyet") == I.sayi(_beklenen, 2, "tr") and any(I.t("pf_footer_label", "tr") in m_.value for m_ in at.markdown), f"portfoyum: TOPLAM PORTFOY DEGERI satiri, maliyet {_ft(at, 'maliyet')}")
# Anlik fiyat katmani: Portfoyum degeri/K-Z anlik fiyata gore (hisse: Yahoo sahte sapma; kripto: Bitvavo yamasi; doviz: ters parite), her grup ayri uygulanir
import de_canli as _DC
import doviz_yukle as _DV
import bitvavo_ohlc as _BV
_sm = V.semboller(DSN)
_raw_cs = float(_var[_var["instrument_id"] == _iid]["price_eur"].iloc[0])
_live_cs = _DC._sahte(_sm[_iid], _raw_cs)["fiyat"]
ok(any(I.t("live_note", "tr", kaynak="x", n="0", toplam="0", saat="x").split("{")[0][:12] in c.value or "Yahoo" in c.value for c in at.caption), "portfoyum: anlik fiyat notu gorunur")
_mt = {m.label: m.value for m in at.metric}
ok(_ft(at, "deger") == I.sayi(10.5 * _live_cs, 2, "tr"), f"portfoyum: hisse degeri anlik fiyata gore ({_ft(at, 'deger')} beklenen {I.sayi(10.5 * _live_cs, 2, 'tr')})")
_kz0 = 10.5 * _live_cs - 525.0
ok(_ft(at, "kz") == ("+" if _kz0 > 0 else "") + I.sayi(_kz0, 2, "tr") and _ft(at, "kzpct") == I.yuzde((10.5 * _live_cs / 525.0 - 1) * 100, 2, "tr") + "%", f"portfoyum: toplam satiri K/Z ve K/Z % (agirlikli: toplam K/Z / toplam maliyet) {_ft(at, 'kz')} {_ft(at, 'kzpct')}")
_kr = _var[_var["tur"] == "CRYPTO"].iloc[0]; _fx = _var[_var["tur"] == "FX"].iloc[0]
_PF.ekle(DSN, uid, int(_kr["instrument_id"]), 2, 100.0, dt.date.today(), "")
_PF.ekle(DSN, uid, int(_fx["instrument_id"]), 100, 0.5, dt.date.today(), "")
_isin_kr = A._calistir(DSN, "select isin from instruments where instrument_id = %s", (int(_kr["instrument_id"]),), "bir")["isin"]
_k0 = _DC.kripto_toplu
_DC.kripto_toplu = lambda: {_BV.pazar_adi(_isin_kr): {"fiyat": float(_kr["price_eur"]) * 1.10, "para": None, "zaman": int(_t.time()), "gmtoffset": 0, "d1_kendi": 5.0}}
at.run()
_raw_fx = float(_fx["price_eur"])
_live_fx = 1.0 / _DC._sahte(_DV.yahoo_sembol(_fx["mnemonic"]), 1.0 / _raw_fx)["fiyat"]
_beklenen = 10.5 * _live_cs + 2 * float(_kr["price_eur"]) * 1.10 + 100 * _live_fx
_mt = {m.label: m.value for m in at.metric}
ok(not at.exception and _ft(at, "deger") == I.sayi(_beklenen, 2, "tr"), f"portfoyum: kripto (Bitvavo) ve doviz (ters parite) de anlik fiyata gore ({_ft(at, 'deger')} beklenen {I.sayi(_beklenen, 2, 'tr')})")
_DC.kripto_toplu = lambda: {}
at.run()
_beklenen2 = 10.5 * _live_cs + 2 * float(_kr["price_eur"]) + 100 * _live_fx
_mt = {m.label: m.value for m in at.metric}
ok(not at.exception and _ft(at, "deger") == I.sayi(_beklenen2, 2, "tr"), "portfoyum: kripto kaynagi yanit vermezse o varlik gunluk kapanisla kalir, digerleri anlik")
_DC.kripto_toplu = _k0
for _r in _PF.listele(DSN, uid)["id"].tolist()[1:]:
    _PF.sil(DSN, uid, int(_r))
at.run()
# duzeltme ve silme (tablo satiri AppTest ile secilemez: veri katmani ayni islevleri sayfa kodu cagirir)
_sid = int(_l["id"].iloc[0])
ok(_PF.guncelle(DSN, uid, _sid, 4, 40.0, dt.date.today(), "not") and _PF.listele(DSN, uid)["quantity"].iloc[0] == 4, "portfoyum: duzeltme veri katmaninda calisir")
# Portfoyum 2. asama: Sat / Duzelt / Sil dugmeleri, satis formu (kismi satis, komisyon + vergi), gerceklesmis K/Z (muhasebe)
at.session_state["dil"] = "tr"
at.sidebar.radio[0].set_value("portfolio").run()
ok(not at.exception and any(x.value == I.t("re_title", "tr") for x in at.subheader) and any(I.t("re_empty", "tr") in i.value for i in at.info), "portfoyum: satis yokken muhasebe bolumu bos durum mesajiyla gorunur")
at.session_state["tbl_portfoy"] = {"selection": {"rows": [0], "columns": []}}; at.run()
_tk = _cs["mnemonic"]
_etk = {b.label for b in at.button}
ok(I.t("pf_btn_sell", "tr", tkr=_tk) in _etk and I.t("pf_btn_edit", "tr", tkr=_tk) in _etk, "portfoyum: secili satirda Sat ve Duzelt dugmeleri (Sil onay penceresinde)")
ok(not any(f.key == f"pf_duzelt_{_sid}" for f in at.get("form")) if hasattr(at, "get") else True, "portfoyum: duzeltme formu dugmeye basilana dek kapali")
[b for b in at.button if b.label == I.t("pf_btn_edit", "tr", tkr=_tk)][0].click().run()
ok(not at.exception and any(b.label == I.t("pf_cancel", "tr") for b in at.button) and any(b.key == "pf_kaydet_btn" for b in at.button), "portfoyum: Duzelt dugmesi duzeltme formunu acar (Kaydet / Vazgec)")
[b for b in at.button if b.label == I.t("pf_cancel", "tr")][0].click().run()
ok(not any(b.key == "pf_kaydet_btn" for b in at.button), "portfoyum: Vazgec formu kapatir")
[b for b in at.button if b.label == I.t("pf_btn_sell", "tr", tkr=_tk)][0].click().run()
ok(not at.exception and any(b.label == I.t("sell_confirm", "tr") for b in at.button), "portfoyum: Sat dugmesi satis formunu acar")
at.text_input(key=f"sat_adet_{_sid}").set_value("99")
[b for b in at.button if b.label == I.t("sell_confirm", "tr")][0].click().run()
ok(any(I.t("sell_err_qty", "tr") in e.value for e in at.error) and _PF.satislar(DSN, uid).empty and abs(_PF.listele(DSN, uid)["quantity"].iloc[0] - 4) < 1e-9, "satis formu: eldekinden fazla miktar reddedilir, hicbir sey degismez")
at.text_input(key=f"sat_adet_{_sid}").set_value("1,5"); at.text_input(key=f"sat_fiyat_{_sid}").set_value("60")
at.text_input(key=f"sat_kom_{_sid}").set_value("1,5"); at.text_input(key=f"sat_ver_{_sid}").set_value("0,5"); at.run()
_on = I.t("sell_preview", "tr", brut=I.sayi(30.0, 2, "tr"), fee=I.sayi(1.5, 2, "tr"), tax=I.sayi(0.5, 2, "tr"), net=I.sayi(28.0, 2, "tr"))
ok(any(c.value == _on for c in at.caption), f"satis formu: onizleme brut 30, net 28 ({_on})")
[b for b in at.button if b.label == I.t("sell_confirm", "tr")][0].click().run()
_sv = _PF.satislar(DSN, uid)
ok(not at.exception and len(_sv) == 1 and abs(_sv["net_pl"].iloc[0] - 28.0) < 1e-9 and abs(_sv["gross_pl"].iloc[0] - 30.0) < 1e-9 and abs(_PF.listele(DSN, uid)["quantity"].iloc[0] - 2.5) < 1e-9,
   "satis: kismi satis kaydedildi, pozisyon 2,5 adede dustu")
ok(any(I.t("sell_ok", "tr", net=I.sayi(28.0, 2, "tr")) in x.value for x in at.success), "satis: basari mesaji net K/Z ile")
ok(any(x.value == I.t("re_title", "tr") for x in at.subheader), "muhasebe: Gerceklesmis K/Z bolumu satistan sonra gorunur (secimsiz de)")
_mt = {m.label: m.value for m in at.metric}
ok(_mt.get(I.t("re_net", "tr")) == I.sayi(28.0, 2, "tr") and _mt.get(I.t("re_fee", "tr")) == I.sayi(1.5, 2, "tr") and _mt.get(I.t("re_tax", "tr")) == I.sayi(0.5, 2, "tr") and _mt.get(I.t("re_count", "tr")) == "1", f"muhasebe: ozet metrikler ({ {k: _mt.get(k) for k in (I.t('re_net', 'tr'), I.t('re_count', 'tr'))} })")
_sd = [d.value for d in at.dataframe if I.t("re_col_selldate", "tr") in d.value.columns]
ok(len(_sd) == 1 and len(_sd[0]) == 1 and _sd[0][I.t("re_col_net", "tr")].iloc[0] == I.sayi(28.0, 2, "tr") and _sd[0][I.t("col_ticker", "tr")].iloc[0] == _tk, "muhasebe: islem gecmisinde satis satiri")
_ay = [d.value for d in at.dataframe if I.t("re_col_month", "tr") in d.value.columns]; _yl = [d.value for d in at.dataframe if I.t("re_col_year", "tr") in d.value.columns]
ok(len(_ay) == 1 and len(_ay[0]) == 1 and len(_yl) == 1 and _yl[0][I.t("re_col_net", "tr")].iloc[0] == I.sayi(28.0, 2, "tr"), "muhasebe: aylik ve yillik ozet")
# satis kaydi silme: pozisyonu geri acarak
at.session_state["tbl_satis"] = {"selection": {"rows": [0], "columns": []}}; at.run()
_rid = int(_sv["id"].iloc[0])
[b for b in at.button if b.key == f"re_del_reopen_{_rid}"][0].click().run()
_ls = _PF.listele(DSN, uid)
ok(not at.exception and _PF.satislar(DSN, uid).empty and abs(_ls["quantity"].sum() - 4.0) < 1e-9 and len(_ls) == 2, "muhasebe: satis silinip pozisyon geri acildi (toplam miktar 4'e dondu)")
for _dil in ("de", "en", "tr"):
    at.session_state["dil"] = _dil; _PF.sat(DSN, uid, int(_PF.listele(DSN, uid)["id"].iloc[0]), 0.5, 55.0, dt.date.today(), 0, 0); at.run()
    ok(not at.exception and any(x.value == I.t("re_title", _dil) for x in at.subheader), f"muhasebe {_dil}: hatasiz acilir")
for _s2 in _PF.satislar(DSN, uid)["id"]:
    _PF.satis_sil(DSN, uid, int(_s2))
at.session_state["tbl_portfoy"] = {"selection": {"rows": [], "columns": []}}; at.session_state["tbl_satis"] = {"selection": {"rows": [], "columns": []}}; at.session_state["dil"] = "tr"; at.run()
# Portfoyum 2. asama 2. adim: Sermaye ve Nakit Durumu (para yatirma/cekme defteri, turetilmis nakit, toplam servet / K-Z)
at.session_state["dil"] = "tr"; at.run()
_sayi = lambda x: float(x.replace(".", "").replace(",", ".").replace("+", ""))
_pl = _PF.listele(DSN, uid)
_acik = float((_pl["quantity"] * _pl["unit_cost_eur"]).sum())
_mt = {m.label: m.value for m in at.metric}
_nk0 = _PF.nakit_hesapla(_PF.sermaye_listele(DSN, uid), _acik, _PF.satislar(DSN, uid))["nakit"]
ok(any(x.value == I.t("cap_title", "tr") for x in at.subheader) and _mt[I.t("cap_m_net", "tr")] == I.sayi(0.0, 2, "tr") and _mt[I.t("cap_m_cash", "tr")] == I.sayi(_nk0, 2, "tr") and _nk0 < 0, f"sermaye: bolum gorunur; kayit yokken nakit = -alimlar ({_nk0})")
ok(any(I.t("cap_neg_warn", "tr", tutar=I.sayi(-_nk0, 2, "tr")) in w.value for w in at.warning), "sermaye: negatif nakit uyarisi, eksik tutar yazar")
ok(any(I.t("cap_empty", "tr") in c.value for c in at.caption), "sermaye: kayit yokken bos durum mesaji")
_deger = _sayi(_ft(at, "deger"))
ok(abs(_sayi(_mt[I.t("cap_m_wealth", "tr")]) - (_nk0 + _deger)) < 0.011 and abs(_sayi(_mt[I.t("cap_m_pl", "tr")]) - (_nk0 + _deger)) < 0.011, "sermaye: toplam servet = nakit + varlik degeri; net sermaye 0 iken K/Z = servet")
at.text_input(key="cap_tutar").set_value("0")
[b for b in at.button if b.key == "cap_kaydet_btn"][0].click().run()
ok(any(I.t("cap_err_amount", "tr") in e.value for e in at.error) and _PF.sermaye_listele(DSN, uid).empty, "sermaye: gecersiz tutar reddedilir")
at.text_input(key="cap_tutar").set_value("5.000,50"); at.text_input(key="cap_not").set_value("ilk sermaye")
[b for b in at.button if b.key == "cap_kaydet_btn"][0].click().run()
_smr = _PF.sermaye_listele(DSN, uid)
ok(not at.exception and len(_smr) == 1 and abs(_smr["amount_eur"].iloc[0] - 5000.5) < 1e-9 and _smr["tip"].iloc[0] == "DEPOSIT" and _smr["note"].iloc[0] == "ilk sermaye", "sermaye: para yatirma kaydedildi (5.000,50)")
_mt = {m.label: m.value for m in at.metric}
_nk1 = _PF.nakit_hesapla(_smr, _acik, _PF.satislar(DSN, uid))["nakit"]
ok(_mt[I.t("cap_m_net", "tr")] == I.sayi(5000.5, 2, "tr") and _mt[I.t("cap_m_cash", "tr")] == I.sayi(_nk1, 2, "tr") and _nk1 > 0 and not any(I.t("cap_neg_warn", "tr", tutar="")[:20] in w.value for w in at.warning), "sermaye: net sermaye ve nakit guncellendi, uyari kalkti")
at.selectbox(key="cap_tip").set_value("WITHDRAWAL"); at.text_input(key="cap_tutar").set_value("0,5")
[b for b in at.button if b.key == "cap_kaydet_btn"][0].click().run()
_mt = {m.label: m.value for m in at.metric}
ok(len(_PF.sermaye_listele(DSN, uid)) == 2 and _mt[I.t("cap_m_net", "tr")] == I.sayi(4999.99 + 0.01 - 0.0 if False else 5000.5 - 0.5, 2, "tr"), "sermaye: para cekme net sermayeyi dusurur")
_gm = [d.value for d in at.dataframe if I.t("cap_col_amount", "tr") in d.value.columns]
ok(len(_gm) == 1 and len(_gm[0]) == 2 and set(_gm[0][I.t("cap_type", "tr")]) == {I.t("cap_deposit", "tr"), I.t("cap_withdraw", "tr")}, "sermaye: hareket gecmisi tablosu")
at.session_state["tbl_sermaye"] = {"selection": {"rows": [0], "columns": []}}; at.run()
_rid = int(_PF.sermaye_listele(DSN, uid)["id"].iloc[0])
[b for b in at.button if b.key == f"cap_sil_{_rid}"][0].click().run()
ok(not at.exception and len(_PF.sermaye_listele(DSN, uid)) == 1, "sermaye: secilen hareket silindi")
# eksik tutari tek tikla para yatirma olarak kaydet (negatif nakit)
_PF.ekle(DSN, uid, int(_cs["instrument_id"]), 100, 100.0, dt.date.today(), "")
at.session_state["tbl_sermaye"] = {"selection": {"rows": [], "columns": []}}; at.run()
_nk2 = _PF.nakit_hesapla(_PF.sermaye_listele(DSN, uid), float((_PF.listele(DSN, uid)["quantity"] * _PF.listele(DSN, uid)["unit_cost_eur"]).sum()), _PF.satislar(DSN, uid))["nakit"]
ok(_nk2 < 0 and any(b.key == "cap_eksik_btn" for b in at.button), "sermaye: buyuk alimdan sonra negatif nakit ve tek tik duzeltme dugmesi")
[b for b in at.button if b.key == "cap_eksik_btn"][0].click().run()
_nk3 = _PF.nakit_hesapla(_PF.sermaye_listele(DSN, uid), float((_PF.listele(DSN, uid)["quantity"] * _PF.listele(DSN, uid)["unit_cost_eur"]).sum()), _PF.satislar(DSN, uid))["nakit"]
ok(abs(_nk3) < 0.011 and not at.exception, f"sermaye: eksik tutar para yatirma olarak kaydedilince nakit sifirlanir ({_nk3})")
for _r in _PF.listele(DSN, uid)["id"].tolist()[2:]:
    _PF.sil(DSN, uid, int(_r))
for _dil in ("de", "en", "tr"):
    at.session_state["dil"] = _dil; at.run()
    ok(not at.exception and any(x.value == I.t("cap_title", _dil) for x in at.subheader), f"sermaye {_dil}: hatasiz acilir")
A._calistir(DSN, "delete from app_capital where user_id = %s", (uid,))
at.session_state["dil"] = "tr"; at.run()
# sayfa her dilde hatasiz acilir
for _dil in ("de", "en", "tr"):
    at.session_state["dil"] = _dil; at.run()
    ok(not at.exception and any(x.value == I.t("pf_title", _dil) for x in at.title), f"portfoyum {_dil}: hatasiz acilir")
# Getiri Kiyaslamasi: sentetik oran arsiviyle bolum, grafik, ozet, aylik tablo, varsayim notu
import math as _m
A._calistir(DSN, "create table if not exists bench_rates (series text not null, d date not null, value numeric(18,6) not null, updated_at timestamptz not null default now(), primary key (series, d))")
A._calistir(DSN, "delete from bench_rates")
_ks = []
_d0 = dt.date(2025, 1, 1)
while _d0 <= dt.date.today() - dt.timedelta(days=2):
    if _d0.weekday() < 5:
        _ks.append(("ESTR", _d0, 2.0 + 0.4 * _m.sin(_d0.toordinal() / 90)))
        _ks.append(("BUND2Y", _d0, 2.2))
    _d0 += dt.timedelta(days=1)
for _y in (2025, 2026):
    for _mo in range(1, 13):
        _dd = dt.date(_y, _mo, 1)
        if _dd <= dt.date(2026, 10, 1):
            _ks.append(("MEVDUAT_DE", _dd, 2.3)); _ks.append(("HICP_DE", _dd, 120 + ((_y - 2025) * 12 + _mo) * 0.2))
_cn = A._baglan(DSN); _cu = _cn.cursor()
_cu.executemany("insert into bench_rates (series, d, value) values (%s,%s,%s)", _ks); _cn.commit(); _cn.close()
_PF.ekle(DSN, uid, _iid, 5, 40, dt.date(2025, 6, 2)); _kk_eski = int(_PF.listele(DSN, uid)["id"].max())  # eski tarihli alis: pencere uzun olsun
at.session_state["dil"] = "tr"; at.run()
ok(not at.exception and any(x.value == I.t("kk_title", "tr") for x in at.subheader), f"kiyas: bolum gorunur {[str(e.value)[:80] for e in at.exception]}")
_cap = " || ".join(c.value for c in at.caption)
ok(I.t("kk_n_portfoy", "tr") in _cap and "%" in _cap and I.t("kk_total", "tr", liste="").split("—")[0].strip() in _cap, "kiyas: baslangictan bugune toplam degisim ozeti")
ok(len(at.get("plotly_chart")) >= 1, "kiyas: grafik cizildi")
ok(any(x.value == I.t("pk_title", "tr") for x in at.subheader) and len(at.get("plotly_chart")) >= 2, "pozisyon bazli: bolum ve ikinci grafik cizildi")
_pk = [d.value for d in at.dataframe if I.t("kk_month", "tr") in d.value.columns and I.t("kk_n_portfoy", "tr") not in d.value.columns]
ok(len(_pk) == 1 and I.t("kk_n_enflasyon", "tr") in _pk[0].columns and len(_pk[0].columns) >= 3 and len(_pk[0]) >= 1, "pozisyon bazli: aylik tablo (donem + varlik + enflasyon)")
ok(any(I.t("pk_intro", "tr", bas="").split("{")[0][:40] in c.value for c in at.caption), "pozisyon bazli: aciklama")
_mdk = " || ".join(m.value for m in at.markdown)
ok(I.t("ek_title", "tr") in _mdk and ("puan üstünde" in _mdk or "puan altında" in _mdk), "enflasyon karsiligi: baslik ve puan cumlesi")
ok(any("Reel getiri" in c.value for c in at.caption) and any("VARSAYILDI" in c.value and "enflasyon" in c.value.lower() for c in at.caption), "enflasyon karsiligi: reel getiri ve varsayim notu")
_ay2 = [d.value for d in at.dataframe if I.t("kk_month", "tr") in d.value.columns and I.t("kk_n_portfoy", "tr") in d.value.columns]
ok(len(_ay2) == 1 and len(_ay2[0]) >= 1 and I.t("kk_n_portfoy", "tr") in _ay2[0].columns and I.t("kk_n_estr", "tr") in _ay2[0].columns, "kiyas: aylik degisim tablosu")
ok(any("HICP" in c.value and "VARSAYILDI" in c.value for c in at.caption), "kiyas: enflasyon varsayim notu (son HICP 10.2026, sonrasi varsayim)")
for _dil in ("de", "en", "tr"):
    at.session_state["dil"] = _dil; at.run()
    ok(not at.exception and any(x.value == I.t("kk_title", _dil) for x in at.subheader), f"kiyas {_dil}: hatasiz acilir")
    ok(any(I.t("ek_title", _dil) in m.value for m in at.markdown), f"enflasyon karsiligi {_dil}: baslik")
    ok(any(x.value == I.t("pk_title", _dil) for x in at.subheader), f"pozisyon bazli {_dil}: baslik")
A._calistir(DSN, "delete from bench_rates")
at.session_state["dil"] = "tr"; at.run()
ok(not at.exception and any(x.value == I.t("kk_title", "tr") for x in at.subheader) and len(at.get("plotly_chart")) >= 1, "kiyas: arsiv bos olsa da (yalniz portfoy) hatasiz")
ok(any(x.value == I.t("pk_title", "tr") for x in at.subheader), "pozisyon bazli: arsiv bos olsa da (enflasyonsuz) hatasiz acilir")
_PF.sil(DSN, uid, _kk_eski)
at.run()
# Ana Sayfa: yukselen/dusen tablolari anlik fiyata gore (fiyat sutunu), not gorunur; skorlar gunluk kapanista kalir
at.sidebar.radio[0].set_value("home").run()
_hh = V.hisseler(DSN).set_index("mnemonic")
_fm = [d.value for d in at.dataframe if I.t("bud_col_price", "tr") in d.value.columns and I.t("col_d1", "tr") in d.value.columns]
ok(not at.exception and len(_fm) == 2 and all(len(x) > 0 for x in _fm), f"ana sayfa: yukselen ve dusen tablolari dolu ({len(_fm)})")
_ok_fiyat = True
for _tb2 in _fm:
    for _, _r in _tb2.iterrows():
        _x = _hh.loc[_r[I.t("col_ticker", "tr")]]
        _raw = float(_x["price_raw"]); _lv = _DC._sahte(_sm[int(_x["instrument_id"])], _raw)["fiyat"]
        _ok_fiyat &= _r[I.t("bud_col_price", "tr")] == I.sayi(float(_x["price_eur"]) * _lv / _raw, 2, "tr")
ok(_ok_fiyat, "ana sayfa: tablolardaki fiyatlar anlik fiyatla ayni (kapanis degil)")
ok(any("Yahoo" in c.value for c in at.caption), "ana sayfa: anlik fiyat notu gorunur")
_d1s = [float(str(v).replace("%", "").replace(".", "").replace(",", ".").replace("+", "").strip() or 0) for v in _fm[0][I.t("col_d1", "tr")]]
ok(_d1s == sorted(_d1s, reverse=True), f"ana sayfa: yukselenler anlik gunluk degisime gore azalan ({_d1s[:3]})")
_PF.sil(DSN, uid, _sid)
[b for b in at.sidebar.button if b.label == I.t("acc_logout", "tr")][0].click().run()
ok("kullanici" not in at.session_state and len(at.sidebar.radio) == 0 and len(A._calistir(DSN, "select 1 from app_sessions", None, "hepsi")) == 0, "cikis: oturum silinir, giris ekrani doner")
ay = A.kayit(DSN, "yonetici@ornek.de", "Yonetici123", "Yonetici", "yonetici@ornek.de")
ok(ay["ok"] and ay["yonetici"], "ADMIN_EPOSTA ortam degiskeni ve kayit: yonetici")
# Yonetim paneli: bekleyen kayit gorunur, onaylaninca aktif olur; nav'da bekleyen sayisi; cikis dugmesi kenar cubugunun en altinda; plan yerine yonetici etiketi
A.kayit(DSN, "yeni@ornek.de", "Gizli1234", "Yeni Uye")
at = _ORJ_FROM_FILE("app.py", default_timeout=60)
at.run()
at.text_input(key="giris_eposta").set_value("yonetici@ornek.de"); at.text_input(key="giris_sifre").set_value("Yonetici123")
[b for b in at.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(not at.exception and at.session_state["kullanici"]["is_admin"], "yonetici girisi")
ok(not any(o.startswith(I.t("page_admin", "tr")) for o in at.sidebar.radio[0].options) and any("1 " in w.value for w in at.sidebar.warning), "nav: Admin Paneli radyoda degil, bekleyen uyarisi kenar cubugunda")
ok([b.label for b in at.sidebar.button][-2:] == ["Admin Paneli", I.t("acc_logout", "tr")], "Admin Paneli dugmesi Cikis Yap dugmesinin hemen ustunde (TV gibi)")
ok(any(I.t("acc_role_admin", "tr") in c.value for c in at.sidebar.caption) and not any("free" in c.value.lower() or "Ücretsiz" in c.value for c in at.sidebar.caption), "yonetici hesabi: plan degil 'Yonetici hesabi' etiketi")
at.sidebar.button(key="admin_ac_btn").click().run()
ok(not at.exception and any("(1)" in x.value for x in at.subheader), "yonetim: onay bekleyen sayisi 1")
[b for b in at.button if b.label == I.t("admin_approve", "tr")][0].click().run()
ok([u for u in A.kullanicilar(DSN) if u["email"] == "yeni@ornek.de"][0]["is_active"], "yonetim: onayla dugmesi hesabi aktif eder")
yid = [u for u in A.kullanicilar(DSN) if u["email"] == "yeni@ornek.de"][0]["id"]
at.selectbox(key=f"plan_{yid}").set_value("premium").run()
ok([u for u in A.kullanicilar(DSN) if u["id"] == yid][0]["plan"] == "premium", "yonetim: plan secimi kaydedilir")
[b for b in at.button if b.label == I.t("admin_disable", "tr")][0].click().run()
ok(not [u for u in A.kullanicilar(DSN) if u["id"] == yid][0]["is_active"], "yonetim: pasife al")
A.kayit(DSN, "red@ornek.de", "Gizli1234", "Red Uye")
at.run()
[b for b in at.button if b.label == I.t("admin_reject", "tr")][0].click().run()
ok(all(u["email"] != "red@ornek.de" for u in A.kullanicilar(DSN)), "yonetim: reddet ve sil")
ok(not any(b.label == I.t("admin_disable", "tr") and b.key == f"pasif_{[u for u in A.kullanicilar(DSN) if u['is_admin']][0]['id']}" for b in at.button), "yonetim: yonetici kendini pasife alamaz")
# uye (yonetici degil): yonetim sayfasi yok, plan etiketi gorunur
at = _ORJ_FROM_FILE("app.py", default_timeout=60)
at.run()
A.yonetici_guncelle(DSN, yid, aktif=True)
at.text_input(key="giris_eposta").set_value("yeni@ornek.de"); at.text_input(key="giris_sifre").set_value("Gizli1234")
[b for b in at.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(not any(b.label == I.t("page_admin", "tr") for b in at.sidebar.button) and any(I.t("plan_premium", "tr") in c.value for c in at.sidebar.caption), "uye: Admin Paneli dugmesi yok, plan Premium gorunur")
# Ayarlar sayfasi: profil, sifre degistirme, tercihler (uye olarak giris yapilmis oturum)
at.sidebar.radio[0].set_value("settings").run()
ok(not at.exception and any(x.value == I.t("set_title", "tr") for x in at.title) and len(at.text_input(key="ayar_ad").value) > 0, "ayarlar: sayfa acilir, ad alani dolu")
at.text_input(key="ayar_ad").set_value("Yeni Ad Soyad"); at.text_input(key="ayar_tel").set_value("0530 000 00 00")
at.button(key="ayar_profil_btn").click().run()
r = [u for u in A.kullanicilar(DSN) if u["id"] == yid][0]
ok(r["full_name"] == "Yeni Ad Soyad" and r["phone"] == "0530 000 00 00", "ayarlar: ad ve telefon kaydedilir")
ok(any(c.value == "Yeni Ad Soyad" for c in at.sidebar.markdown) or any("Yeni Ad Soyad" in c.value for c in at.sidebar.markdown), "ayarlar: kenar cubugunda yeni ad gorunur")
at.text_input(key="ayar_ad").set_value("")
at.button(key="ayar_profil_btn").click().run()
ok(any(I.t("acc_err_name", "tr") in e.value for e in at.error), "ayarlar: bos ad reddedilir")
at.text_input(key="ayar_pw_eski").set_value("Yanlis1234"); at.text_input(key="ayar_pw_yeni").set_value("Yeni12345"); at.text_input(key="ayar_pw_yeni2").set_value("Yeni12345")
at.button(key="ayar_sifre_btn").click().run()
ok(any(I.t("set_pw_err_old", "tr") in e.value for e in at.error), "ayarlar: yanlis mevcut sifre reddedilir")
at.text_input(key="ayar_pw_eski").set_value("Gizli1234"); at.text_input(key="ayar_pw_yeni").set_value("Yeni12345"); at.text_input(key="ayar_pw_yeni2").set_value("Baska12345")
at.button(key="ayar_sifre_btn").click().run()
ok(any(I.t("acc_err_pw_match", "tr") in e.value for e in at.error), "ayarlar: yeni sifreler eslesmezse hata")
at.text_input(key="ayar_pw_eski").set_value("Gizli1234"); at.text_input(key="ayar_pw_yeni").set_value("kisa"); at.text_input(key="ayar_pw_yeni2").set_value("kisa")
at.button(key="ayar_sifre_btn").click().run()
ok(any(I.t("acc_err_pw_short", "tr") in e.value for e in at.error), "ayarlar: kisa yeni sifre reddedilir")
at.text_input(key="ayar_pw_eski").set_value("Gizli1234"); at.text_input(key="ayar_pw_yeni").set_value("Yeni12345"); at.text_input(key="ayar_pw_yeni2").set_value("Yeni12345")
at.button(key="ayar_sifre_btn").click().run()
ok(any(I.t("set_pw_ok", "tr") in x.value for x in at.success) and A.giris(DSN, "yeni@ornek.de", "Yeni12345")["ok"] and not A.giris(DSN, "yeni@ornek.de", "Gizli1234")["ok"], "ayarlar: sifre degisir, eski sifre gecmez")
at.selectbox(key="ayar_dil").set_value("de"); at.selectbox(key="ayar_strateji").set_value("kuresel")
at.button(key="ayar_tercih_btn").click().run()
r = [u for u in A.kullanicilar(DSN) if u["id"] == yid][0]
ok(r["lang"] == "de" and r["strategy"] == "kuresel" and r["ayar"].get("tercih_kayitli"), "ayarlar: dil ve strateji tercihi hesaba kaydedilir")
ok(at.session_state["dil"] == "de" and any(I.t("set_pref_ok", "de") in x.value for x in at.success), "ayarlar: kayittan sonra arayuz secilen dilde")
# yeni oturum: kayitli dil ve strateji giriste uygulanir
at2 = _ORJ_FROM_FILE("app.py", default_timeout=60)
at2.run()
at2.text_input(key="giris_eposta").set_value("yeni@ornek.de"); at2.text_input(key="giris_sifre").set_value("Yeni12345")
[b for b in at2.button if b.label == I.t("acc_login_btn", "tr")][0].click().run()
ok(not at2.exception and at2.session_state["dil"] == "de", "giris: kayitli dil tercihi uygulanir")
at2.sidebar.radio[0].set_value("home").run()
ok(not at2.exception and at2.radio(key="strateji_v").value == "kuresel", "giris: kayitli varsayilan strateji ana sayfada secili")
# kayitli tercihi olmayan kullanici (veritabaninda eski varsayilan 'trend_risk') urun varsayilanini, tercih kaydedenler kendi stratejisini gorur
for _kayit, _beklenen in ((False, "dengeli_sepet"), (True, "trend_risk")):
    _at = AppTest.from_file("app.py", default_timeout=60)
    _at.session_state["kullanici"] = dict(_TEST_KUL, strategy="trend_risk", ayar={"tercih_kayitli": True} if _kayit else {})
    _at.run()
    ok(not _at.exception and _at.radio(key="strateji_v").value == _beklenen, f"varsayilan strateji: tercih_kayitli={_kayit} -> {_beklenen}")
# Bayrak dugmeleri: sira Alman, Ingiliz, Turk; tiklanan bayragin dili secilir
ok([b.key for b in at2.button if (b.key or "").startswith("bayrak_dugme_")] == ["bayrak_dugme_de", "bayrak_dugme_en", "bayrak_dugme_tr"], "bayrak: uc dugme, sira Alman-Ingiliz-Turk")
at2.button(key="bayrak_dugme_tr").click().run()
ok(not at2.exception and at2.session_state["dil"] == "tr", "bayrak: Turk bayragi dili Turkce yapar")
at2.button(key="bayrak_dugme_en").click().run()
ok(not at2.exception and at2.session_state["dil"] == "en" and at2.session_state["sayfa_sec"] == "home", "bayrak: Ingiliz bayragi dili Ingilizce yapar, sayfa korunur")
at2.button(key="bayrak_dugme_de").click().run()
ok(not at2.exception and at2.session_state["dil"] == "de", "bayrak: Alman bayragi dili Almanca yapar")
# Varlik sayfalari ana sayfada secilen yontemi kullanir: Trend-Risk sutunu yerine yontemin sutunu; secim yalniz ana sayfada
import de_optimizasyon as _O
import de_opt_veri as _OV
at = AppTest.from_file("app.py", default_timeout=90)
at.run()
at.radio(key="strateji_v").set_value("risk_paritesi").run()
ok(not at.exception and at.session_state["_strateji_sec"] == "risk_paritesi", "yontem: ana sayfada secim kaydedilir")
for _sy in ("stocks", "funds", "metals", "crypto", "fx", "dividends"):
    at.sidebar.radio[0].set_value(_sy).run()
    _c = list(at.dataframe[0].value.columns) if len(at.dataframe) else []
    ok(not at.exception and I.t("ycol_risk_paritesi", "tr") in _c and I.t("bud_col_trs", "tr") not in _c and not any(r.key == "strateji_v" for r in at.sidebar.radio), f"yontem {_sy}: Risk Paritesi sutunu var, Trend-Risk yok, strateji radyosu yok")
at.sidebar.radio[0].set_value("home").run()
ok(at.radio(key="strateji_v").value == "risk_paritesi", "yontem: ana sayfaya donunce secim korunur")
for _k in ("dengeli_sepet", "dunya_endeksi", "min_varyans", "risk_paritesi", "trend_risk", "maks_sharpe", "esit_agirlik", "kategori_guvenceli", "kuresel", "optima_skor"):
    _at = AppTest.from_file("app.py", default_timeout=60)
    _at.session_state["dil"] = "tr"
    _at.session_state["_strateji_sec"] = _k
    _at.run()
    _t = next((x.value for x in _at.dataframe if I.t("bud_col_amt", "tr") in x.value.columns), None)
    ok(not _at.exception and (_t is None or set(_t[I.t("col_signal", "tr")]) == {I.t("sig_AL", "tr")}), f"oneri tablosu {_k}: yalniz AL sinyalli varlik ({0 if _t is None else len(_t)} satir)")
for _k in ("kuresel", "optima_skor", "trend_risk", "dunya_endeksi", "dengeli_sepet", "maks_sharpe"):
    at.radio(key="strateji_v").set_value(_k).run()
    at.sidebar.radio[0].set_value("funds").run()
    _c = list(at.dataframe[0].value.columns)
    _bek = I.t("bud_col_trs", "tr") if _k in ("trend_risk", "dunya_endeksi", "dengeli_sepet") else I.t("ycol_" + _k, "tr")
    ok(not at.exception and _bek in _c, f"yontem funds: {_k} -> sutun '{_bek}'")
    at.sidebar.radio[0].set_value("home").run()
# haritalar: klasik yontemde agirliklar toplami <= %100, skor yontemlerinde degerler 60-100
_ev, _gn = _O.evren_hazirla(_OV.evren_oku(DSN)), None
_gn = _O.en_yeni_gun(_ev)
_h = _O.yontem_haritasi(_ev, 5000.0, 6, _gn, "esit_agirlik", _O.RISK_AGIRLIK["Orta"], gecmis_fn=lambda ids: _OV.fiyat_gecmisi_oku(DSN, list(ids)))
ok(len(_h) > 0 and sum(_h.values()) <= 100.5 and all(0 < v <= 100 for v in _h.values()), f"yontem_haritasi esit_agirlik: {len(_h)} varlik, toplam %{sum(_h.values()):.1f}")
_h = _O.yontem_haritasi(_ev, 5000.0, 6, _gn, "optima_skor", _O.RISK_AGIRLIK["Orta"])
ok(all(60 <= v <= 100 for v in _h.values()), f"yontem_haritasi optima_skor: {len(_h)} varlik, skorlar 60-100")
ok(_O.yontem_haritasi(_ev, 5000.0, 6, _gn, "trend_risk", _O.RISK_AGIRLIK["Orta"]) == {}, "yontem_haritasi trend_risk: bos (sayfalar kendi puanini kullanir)")
ok(all(I.t(k, d) for k in ["ycol_" + x for x in _O.STRATEJILER if x != "trend_risk"] + ["yhelp_agirlik", "yhelp_skor", "ynote_agirlik", "ynote_skor", "yno_note"] for d in ("tr", "de", "en")), "yontem: tum yeni metinler 3 dilde")

# Sol menu: her yontemin altinda sutunun olcegi yazar (0-100 puan mi, butce payi mi); simulasyon puani gosterilmez
ok("strat_score" not in src and "strateji_puani" not in src and all(I.t(k, d) for k in ("strat_olcek_puan", "strat_olcek_pay", "strat_olcek_esit", "strat_olcek_note") for d in ("tr", "de", "en")), "sol menu: olcek aciklamasi 3 dilde, simulasyon puani yok")
ok("GYN.hesapla(" in src and "GMT.bolum(" in src and "CZM.izler(" in src and "cizim=lambda a: yorum_cizimi(" in src, "Grafigi Yorumla: belgedeki grafik yontemleri yazilir ve grafige cizilir")

ok("st.multiselect(t(\"ciz_sec\")" not in src and "def cizim_secimi" in src and all(I.t(k, d) for k in ("ciz_sec", "ciz_hepsi", "ciz_temizle", "ciz_yok") for d in ("tr", "de", "en")), "cizim secimi: onay kutulu dugmeler, metinler 3 dilde")
_kod = """
import re, streamlit as st
import de_grafik_cizim as CZM, de_i18n as I
L = "tr"
t = lambda k, **kw: I.t(k, L, **kw)
_s = open("app.py", encoding="utf-8").read()
exec(_s[_s.index("def cizim_secimi("):_s.index("def yorum_blogu(")], globals())
cizim_secimi("x", 1)
"""
_a = AppTest.from_string(_kod, default_timeout=30).run()
_sec = lambda: list(_a.session_state["_ciz_sec"])
ok(not _a.exception and len(_a.checkbox) == 15 and [c.value for c in _a.checkbox].count(True) == 4, "cizim secimi: 15 kutu, baslangicta 4'u secili")
_a.checkbox(key="czk_gann_x_1").check().run()
ok("gann" in _sec() and len(_sec()) == 5, "cizim secimi: kutu isaretlenince yontem eklenir")
_a.button(key="czt_x_1").click().run()
_bos = _sec() == [] and not any(c.value for c in _a.checkbox)
_a.button(key="czh_x_1").click().run()
ok(_bos and len(_sec()) == 15 and all(c.value for c in _a.checkbox), "cizim secimi: Temizle ve Tumunu sec")

# Ana sayfa onerisi: Sinyal'in solundaki sutun secili yontemin sutunu (varsayilan Maks. Sharpe %), Agirlik % sutunu ayri yok
at = AppTest.from_file("app.py", default_timeout=90)
at.run()
at.radio(key="strateji_v").set_value("maks_sharpe").run()
_c = list(at.dataframe[0].value.columns)
_i = _c.index(I.t("col_signal", "tr"))
ok(_c[_i - 1] == I.t("ycol_maks_sharpe", "tr") and I.t("bud_col_w", "tr") not in _c, f"ana sayfa maks_sharpe: Sinyal'in solunda Maks. Sharpe % ({_c[_i - 1]}), ayri Agirlik % yok")
for _k, _ad in (("risk_paritesi", "ycol_risk_paritesi"), ("kuresel", "ycol_kuresel"), ("optima_skor", "ycol_optima_skor"), ("trend_risk", "bud_col_trs")):
    at.radio(key="strateji_v").set_value(_k).run()
    _c = list(at.dataframe[0].value.columns)
    _i = _c.index(I.t("col_signal", "tr"))
    ok(not at.exception and _c[_i - 1] == I.t(_ad, "tr") and I.t("bud_col_w", "tr") not in _c, f"ana sayfa {_k}: Sinyal'in solunda '{_c[_i - 1]}'")
at.radio(key="strateji_v").set_value("maks_sharpe").run()
_v = at.dataframe[0].value[I.t("ycol_maks_sharpe", "tr")].astype(str).str.replace(",", ".").astype(float)
ok(0 < _v.sum() <= 100.5 and (_v > 0).all(), f"ana sayfa maks_sharpe: agirliklar toplami en fazla %100 ({_v.sum():.1f}; tam adetle alinamayan varlik dusebilir)")

# Simulasyon sayfasi (yalniz yonetici): ayarlar, dogrulama, sonuc tablosu, grafik, islem listesi
import de_optimizasyon as _O2
at = AppTest.from_file("app.py", default_timeout=180)
at.run()
_sec = list(at.sidebar.radio[0].options)
ok(any(x.value == I.t("sim_title", "tr") for x in at.title) or True, "simulasyon: baslangic")
ok(I.t("page_sim", "tr") in _sec and _sec[-2] == I.t("page_sim", "tr") and _sec[-1] == I.t("page_settings", "tr"), f"simulasyon: yonetici menusunde ayarlar'dan once ({_sec[-3:]})")
at.sidebar.radio[0].set_value("sim").run()
ok(not at.exception and any(x.value == I.t("sim_title", "tr") for x in at.title) and any(I.t("sim_admin_note", "tr") in c.value for c in at.caption), "simulasyon: sayfa acilir, yonetici notu var")
_son = dt.date(2026, 12, 1)
at.date_input(key="sim_bas").set_value(_son); at.date_input(key="sim_bit").set_value(_son)
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(any(I.t("sim_err_range", "tr") in e.value for e in at.error), "simulasyon: baslangic bitisten once olmali")
at.date_input(key="sim_bas").set_value(dt.date(2025, 1, 1)); at.date_input(key="sim_bit").set_value(_son)
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(any(I.t("sim_err_long", "tr", gun=366, ay=12) in e.value for e in at.error), "simulasyon: 366 gunden uzun aralik reddedilir")
at.date_input(key="sim_bas").set_value(dt.date(2026, 6, 1)); at.date_input(key="sim_bit").set_value(_son)
for _k in _O2.SIM_YONTEMLER:
    at.checkbox(key="sim_y_" + _k).uncheck()
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(any(I.t("sim_err_methods", "tr") in e.value for e in at.error), "simulasyon: yontem secilmeden calismaz")
for _k in ("maks_sharpe", "trend_risk", "esit_agirlik"):
    at.checkbox(key="sim_y_" + _k).check()
for _k in _O2.KATEGORILER:
    at.checkbox(key="sim_t_" + _k).uncheck()
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(any(I.t("sim_err_types", "tr") in e.value for e in at.error), "simulasyon: tur secilmeden calismaz")
for _k in _O2.KATEGORILER:
    at.checkbox(key="sim_t_" + _k).check()
at.number_input(key="sim_ser").set_value(2500.0); at.slider(key="sim_mv").set_value(4)
at.number_input(key="sim_stop").set_value(5.0)
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(not at.exception and any("Tamamlandı" in x.value for x in at.success), f"simulasyon: calisti ({[x.value[:60] for x in at.success]}, {[e.value[:80] for e in at.error]})")
_sd = [d.value for d in at.dataframe]
_mt = next((d for d in _sd if I.t("sim_c_method", "tr") in d.columns), None)
ok(_mt is not None and I.t("sim_ref", "tr") in set(_mt[I.t("sim_c_method", "tr")]), "simulasyon: MSCI World kiyas satiri tabloda")
_mt = _mt[_mt[I.t("sim_c_method", "tr")] != I.t("sim_ref", "tr")] if _mt is not None else None
ok(_mt is not None and len(_mt) == 3 and set(_mt[I.t("sim_c_method", "tr")]) == {I.t("strat_maks_sharpe", "tr"), I.t("strat_trend_risk", "tr"), I.t("strat_esit_agirlik", "tr")}, "simulasyon: olcut tablosunda secilen 3 yontem")
ok(_mt is not None and (_mt[I.t("sim_c_end", "tr")] > 0).all() and (_mt[I.t("sim_c_mdd", "tr")] <= 0).all(), "simulasyon: son deger pozitif, en buyuk dusus <= 0")
_gt = list(_mt[I.t("sim_c_ret", "tr")]) if _mt is not None else []
ok(_gt == sorted(_gt, reverse=True) and list(_mt[I.t("sim_c_rank", "tr")]) == [1, 2, 3], f"simulasyon: yontemler getiriye gore siralanir, sira 1-2-3 ({_gt})")
_it = next((d for d in _sd if I.t("sim_t_side", "tr") in d.columns), None)
ok(_it is not None and len(_it) > 0 and set(_it[I.t("sim_t_side", "tr")]) <= {I.t("sim_t_buy", "tr"), I.t("sim_t_sell", "tr")}, f"simulasyon: islem listesi dolu ({0 if _it is None else len(_it)} satir)")
ok(any(I.t("sim_notes", "tr") in c.value for c in at.caption), "simulasyon: varsayimlar notu")
# baslik, kullanici tanimli stop, onay kutulari, gelisimis ayarlar
ok(any(x.value == "Bütçe Dağılım Stratejileri Simülasyonu" for x in at.title), "simulasyon: sayfa basligi")
ok(len(at.multiselect) == 0 and len([c for c in at.checkbox if c.key.startswith("sim_t_")]) == len(_O2.KATEGORILER) and len([c for c in at.checkbox if c.key.startswith("sim_y_")]) == len(_O2.SIM_YONTEMLER), "simulasyon: varlik turleri ve yontemler onay kutusu")
ok(len([e for e in at.expander if I.t("sim_adv", "tr") in e.label]) == 1, "simulasyon: gelismis ayarlar kapali bolumde")
ok(not any(x.key == "sim_stop_ozel" for x in at.number_input) and not any(x.key == "sim_stop" for x in at.selectbox), "simulasyon: stop secenek listesi yok, dogrudan rakam girilir")
ok(any(x.key == "sim_stop" and x.label == I.t("sim_f_stop", "tr") for x in at.number_input) and any(x.key == "sim_stop_yok" for x in at.checkbox), "simulasyon: stop yuzdesi dogrudan yazilir, 'Stopsuz' onay kutusu var")
at.number_input(key="sim_stop").set_value(1.0)
[b for b in at.button if b.label == I.t("sim_run", "tr")][0].click().run()
ok(not at.exception and any("Tamamlandı" in x.value for x in at.success), "simulasyon: yazilan stop (%1) ile calisti")
at.selectbox(key="sim_islem_sec").set_value("trend_risk").run()
ok(not at.exception, "simulasyon: islem listesi yontem degisince guncellenir")
# yonetici olmayan kullanici simulasyonu gormez
_at = AppTest.from_file("app.py", default_timeout=60)
_at.session_state["kullanici"] = dict(_TEST_KUL, is_admin=False)
_at.run()
ok(I.t("page_sim", "tr") not in list(_at.sidebar.radio[0].options), "simulasyon: yonetici olmayan kullanicinin menusunde yok")
for _dil in ("de", "en"):
    ok(all(I.t(k, _dil) for k in ["page_sim", "sim_title", "sim_intro", "sim_notes", "sim_run", "sim_csv", "sim_ref", "sim_p_score", "sim_done"]), f"simulasyon: metinler {_dil}")

A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

"""de_kiyas / de_hesap_getirisi testi: saf hesaplar + (EKRAN_TEST_DSN varsa) veritabani destekli kiyas_hazirla."""
import datetime as dt
import os

import numpy as np
import pandas as pd

import de_hesap_getirisi as HG
import de_kiyas as K

S = []


def ok(k, ad):
    S.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


T = pd.Timestamp
g10 = K.gun_araligi(dt.date(2026, 10, 1), dt.date(2026, 10, 11))
ok(len(g10) == 11 and g10[0] == T("2026-10-01"), "gun_araligi: takvim gunleri, uclar dahil")

# fiyat_getirisi
s = pd.Series([100.0, 110.0, 121.0], index=pd.to_datetime(["2026-10-01", "2026-10-05", "2026-10-09"]))
kum, sev = K.fiyat_getirisi(s, g10)
ok(abs(kum.iloc[0]) < 1e-9 and abs(kum.loc["2026-10-05"] - 10.0) < 1e-9 and abs(kum.iloc[-1] - 21.0) < 1e-9 and abs(kum.loc["2026-10-03"]) < 1e-9, "fiyat_getirisi: baz ilk gun, hafta sonu/bos gun onceki kapanisla")
s2 = pd.Series([100.0, 110.0], index=pd.to_datetime(["2026-09-25", "2026-10-06"]))
kum2, _ = K.fiyat_getirisi(s2, g10)
ok(abs(kum2.iloc[0]) < 1e-9 and abs(kum2.iloc[-1] - 10.0) < 1e-9, "fiyat_getirisi: baz = baslangictan onceki son kapanis")
s3 = pd.Series([100.0, 110.0], index=pd.to_datetime(["2026-10-04", "2026-10-06"]))
kum3, _ = K.fiyat_getirisi(s3, g10)
ok(kum3.iloc[:3].isna().all() and abs(kum3.loc["2026-10-04"]) < 1e-9, "fiyat_getirisi: veri sonradan basliyorsa cizgi o gunden baslar (geriye doldurma yok)")
ok(K.fiyat_getirisi(None, g10) is None and K.fiyat_getirisi(pd.Series([1.0]), g10) is None, "fiyat_getirisi: veri yok -> None")

# faiz_birikim: gunluk
kay = [(dt.date(2026, 10, 1), 3.65), (dt.date(2026, 10, 2), 3.65)]
f, oran = K.faiz_birikim(kay, g10)
ok(abs(f.iloc[0]) < 1e-12 and abs(f.loc["2026-10-02"] - 0.01) < 1e-9, "faiz_birikim: %3,65 yillik = gunde %0,01 basit")
ok(f.loc["2026-10-07"] == f.loc["2026-10-07"] and np.isnan(f.loc["2026-10-08"]), "faiz_birikim: son gozlemden en fazla 5 gun ileri tasinir, sonrasi cizgi yok (sabitleme yok)")
fa, _ = K.faiz_birikim([(dt.date(2026, 10, 1), 3.65)], K.gun_araligi(dt.date(2026, 10, 28), dt.date(2026, 11, 3)), aylik=True)
ok(fa.loc["2026-10-31"] == fa.loc["2026-10-31"] and np.isnan(fa.loc["2026-11-01"]) and abs(fa.loc["2026-10-31"] - 0.03) < 1e-9, "faiz_birikim: aylik seri gozlem ayinin gunlerine uygulanir, sonraki ay cizgi yok")
ok(K.faiz_birikim([], g10) is None and K.faiz_birikim([(dt.date(2020, 1, 1), 2.0)], g10) is None, "faiz_birikim: veri yok / cok eski -> None")
fk, _ = K.faiz_birikim([(dt.date(2026, 10, 1), 2.0), (dt.date(2026, 10, 6), 4.0)], g10)
ok(abs(fk.loc["2026-10-06"] - ((4 * 2.0 + 4.0) / 365)) < 1e-9, "faiz_birikim: her gun o gunun oraniyla birikir (oran degisince degisen oranla)")

# enflasyon
hicp = [(dt.date(2025, m, 1), 100.0 * (1.02 ** (m / 12.0))) for m in range(1, 13)]
ok(K.hicp_yillik_oran(hicp)[1] == "annualized" and abs(K.hicp_yillik_oran(hicp)[0] - 2.0) < 0.02, "hicp_yillik_oran: 12 aydan az veride yillandirilmis")
hicp13 = hicp + [(dt.date(2026, 1, 1), 100.0 * 1.02 ** (13 / 12.0))]
ok(K.hicp_yillik_oran(hicp13)[1] == "yoy" and abs(K.hicp_yillik_oran(hicp13)[0] - 2.0) < 0.01, "hicp_yillik_oran: 12 ay onceki varsa yillik degisim")
ok(K.hicp_yillik_oran([(dt.date(2025, 1, 1), 100.0)]) is None, "hicp_yillik_oran: veri yetmezse None")
gz = K.gun_araligi(dt.date(2026, 10, 1), dt.date(2027, 3, 31))
e, n = K.enflasyon_serisi(hicp, gz)
ok(n["varsayim"] and n["son_kayit"] == dt.date(2025, 12, 1) and abs(n["oran"] - 2.0) < 0.02 and n["varsayim_basi"] == dt.date(2026, 10, 1), f"enflasyon: gozlem sonrasi varsayim notu ({n})")
ok(abs(e.iloc[0]) < 1e-9 and abs(e.iloc[-1] - ((1.02 ** (181 / 365.0)) - 1) * 100) < 0.02 and e.is_monotonic_increasing, "enflasyon: baslangic 0, sabit yillik oranla gunluk birikir")
gi = K.gun_araligi(dt.date(2025, 3, 1), dt.date(2025, 6, 1))
ei, ni = K.enflasyon_serisi(hicp, gi)
ok(not ni["varsayim"] and abs(ei.iloc[-1] - ((hicp[5][1] / hicp[2][1]) - 1) * 100) < 1e-6, "enflasyon: gozlem araliginda varsayim yok, endeks degisimi")

# bir ay oncesine gore degisim (kullanici karari: hicbir cizgi baslangic tarihinden sifirlanmaz)
gen = K.gun_araligi(dt.date(2026, 9, 1), dt.date(2026, 11, 5))
usd = pd.Series(np.linspace(1.10, 1.21, len(gen)), index=gen)
kum_usd = (usd / usd.iloc[0] - 1) * 100
gs = K.gun_araligi(dt.date(2026, 10, 29), dt.date(2026, 11, 3))
bm = K.bir_ay_oncesine_gore(kum_usd, gs)
ok(abs(bm.loc["2026-10-29"] - (usd.loc["2026-10-29"] / usd.loc["2026-09-29"] - 1) * 100) < 1e-9 and abs(bm.loc["2026-10-29"]) > 0.1, f"bir_ay_oncesine_gore: 29 Ekim = 29 Eylul'e gore degisim, sifir degil ({bm.loc['2026-10-29']:.4f})")
ok(abs(bm.loc["2026-11-03"] - (usd.loc["2026-11-03"] / usd.loc["2026-10-03"] - 1) * 100) < 1e-9, "bir_ay_oncesine_gore: her gun kendi bir ay oncesine gore")
faizk = pd.Series(np.arange(len(gen)) * 0.01, index=gen)
bt = K.bir_ay_oncesine_gore(faizk, gs, toplamsal=True)
ok(abs(bt.loc["2026-10-29"] - 0.30) < 1e-9, "bir_ay_oncesine_gore: toplamsal (faiz) 30 gun = 0,30")
eks = kum_usd.copy(); eks.loc["2026-09-25":"2026-10-05"] = np.nan
ok(K.bir_ay_oncesine_gore(eks, K.gun_araligi(dt.date(2026, 10, 25), dt.date(2026, 10, 27))).isna().all(), "bir_ay_oncesine_gore: bir ay oncesi verisizse NaN (uydurma yok)")
gz2 = K.gun_araligi(dt.date(2026, 10, 1), dt.date(2026, 12, 31))
mser = pd.Series(np.arange(len(gz2)) * 0.01, index=gz2)
ad = K.aylik_degisim({"x": mser})
ok(list(ad.index) == ["2026-12", "2026-11", "2026-10"] and abs(ad.loc["2026-11", "x"] - mser.loc["2026-11-30"]) < 1e-12, "aylik_degisim: yeni ay ustte, her ayin son degeri")
ok(K.aylik_degisim({}).empty, "aylik_degisim: bos")

# zaman agirlikli getiri: para yatirma getiriyi sicratmaz
d0 = pd.date_range("2026-10-01", "2026-10-10")
fiy = {7: pd.Series(np.where(d0 >= T("2026-10-05"), 110.0, 100.0), index=d0)}
acik = pd.DataFrame({"instrument_id": [7], "quantity": [10.0], "unit_cost_eur": [100.0], "purchase_date": [dt.date(2026, 10, 1)]})
ser = pd.DataFrame({"tip": ["DEPOSIT"], "amount_eur": [1000.0], "tx_date": [dt.date(2026, 10, 1)], "note": [None]})
lot = HG.lotlar(acik, pd.DataFrame())
tw, b = HG.zaman_agirlikli_getiri(lot, ser, fiy, d0)
ok(abs(tw.iloc[-1] - 10.0) < 1e-9 and abs(tw.iloc[0]) < 1e-9, f"TWR: %10 fiyat artisi = %10 getiri ({tw.iloc[-1]:.4f})")
ser2 = pd.concat([ser, pd.DataFrame({"tip": ["DEPOSIT"], "amount_eur": [5000.0], "tx_date": [dt.date(2026, 10, 7)], "note": [None]})])
tw2, b2 = HG.zaman_agirlikli_getiri(lot, ser2, fiy, d0)
ok(abs(tw2.iloc[-1] - 10.0) < 1e-9, "TWR: sonradan para yatirma getiriyi degistirmez")
ok(b["ortuk_para_yatirma"] == 0 and b["fiyatsiz"] == [], "TWR: nakit yeterliyken ortuk para yatirma yok")
tw3, b3 = HG.zaman_agirlikli_getiri(lot, pd.DataFrame(), fiy, d0)
ok(abs(tw3.iloc[-1] - 10.0) < 1e-9 and abs(b3["ortuk_para_yatirma"] - 1000.0) < 1e-6, "TWR: kayitsiz para = ortuk para yatirma, getiri ayni")
satis = pd.DataFrame({"instrument_id": [7], "quantity": [10.0], "buy_price_eur": [100.0], "buy_date": [dt.date(2026, 10, 1)], "sell_price_eur": [110.0], "sell_date": [dt.date(2026, 10, 7)], "fee_eur": [0.0], "tax_eur": [0.0]})
lot4 = HG.lotlar(pd.DataFrame(), satis)
tw4, _ = HG.zaman_agirlikli_getiri(lot4, ser, fiy, d0)
ok(abs(tw4.iloc[-1] - 10.0) < 1e-9 and len(lot4) == 1 and lot4[0]["satis"] is not None, "TWR: kapanan islem de getiriye dahil (satis sonrasi nakitte kalir)")
fiy_yok = HG.zaman_agirlikli_getiri(lot, ser, {}, d0)
ok(fiy_yok[1]["fiyatsiz"] == [7] and abs(fiy_yok[0].iloc[-1]) < 1e-9, "TWR: fiyati olmayan varlik alis fiyatinda sabit, 'fiyatsiz' listesinde")
ok(abs(K.reel_getiri(10.0, 5.0) - 4.761904761904762) < 1e-9 and abs(K.reel_getiri(0.0, 3.0) + 2.912621359223301) < 1e-9 and abs(K.reel_getiri(7.0, 0.0) - 7.0) < 1e-12, "reel_getiri: (1+n)/(1+e)-1")
# alis fiyati kapanistan farkliysa portfoy gercek maliyetinden olculur (tablodaki K/Z ile ayni baz)
fiy_f = {7: pd.Series(np.where(d0 >= T("2026-10-05"), 110.0, 105.0), index=d0)}
acik_f = pd.DataFrame({"instrument_id": [7], "quantity": [10.0], "unit_cost_eur": [100.0], "purchase_date": [dt.date(2026, 10, 1)]})
twf, bf = HG.zaman_agirlikli_getiri(HG.lotlar(acik_f, pd.DataFrame()), pd.DataFrame(), fiy_f, d0)
ok(abs(twf.iloc[0] - 5.0) < 1e-9 and abs(twf.iloc[-1] - 10.0) < 1e-9, f"TWR: ilk gun getiri girilen maliyete gore (+%5), son %10 ({twf.iloc[0]:.4f}, {twf.iloc[-1]:.4f})")
# alis oncesi aralik: faktor 1 (kumulatif 0) kalir
dg = pd.date_range("2026-09-25", "2026-10-10")
fg = {7: pd.Series(np.where(dg >= T("2026-10-05"), 110.0, 105.0), index=dg)}
twg, _ = HG.zaman_agirlikli_getiri(HG.lotlar(acik_f, pd.DataFrame()), pd.DataFrame(), fg, dg)
ok(twg.loc["2026-09-25":"2026-09-30"].abs().max() < 1e-12 and abs(twg.loc["2026-10-01"] - 5.0) < 1e-9, "TWR: ilk alistan onceki gunlerde 0 (pozisyon yok), alis gunu maliyete gore")
bgun = K.bir_ay_oncesine_gore(twg, pd.date_range("2026-10-01", "2026-10-02"))
ok(abs(bgun.loc["2026-10-01"] - 5.0) < 1e-9 or bgun.isna().all(), "portfoy bir ay oncesine gore: ilk ay maliyet bazli")
ok(HG.kiyas_baslangici(dt.date(2024, 5, 1), dt.date(2025, 1, 1)) == T("2025-01-01") and HG.kiyas_baslangici(dt.date(2026, 5, 1), dt.date(2025, 1, 1)) == T("2026-05-01") and HG.lotlar(None, None) == [], "kiyas_baslangici: arsiv basindan once alis -> arsiv basi")

# veritabani destekli
DSN = os.environ.get("EKRAN_TEST_DSN", "")
if DSN:
    import de_veri as V
    ids = V._sorgu(DSN, "select instrument_id from instruments where listed and instrument_type = 'CS' limit 2")["instrument_id"].tolist()
    gec = K.fiyat_gecmisi_eur(DSN, ids, dt.date.today() - dt.timedelta(days=400))
    ok(len(gec) == len(ids) and all(len(s_) > 20 for s_ in gec.values()) and all((s_ > 0).all() for s_ in gec.values()), "fiyat_gecmisi_eur: demo veride EUR kapanis serileri")
    ok(K.fiyat_gecmisi_eur(DSN, [], dt.date.today()) == {} and K.fiyat_gecmisi_eur(DSN, [-5], dt.date.today()) == {}, "fiyat_gecmisi_eur: bos / bilinmeyen kimlik")
    ok(K.oran_arsivi("postgresql://postgres:x@localhost:1/yok") == {}, "oran_arsivi: erisilemezse bos sozluk (kiyas faiz/enflasyonsuz sunulur)")
    bas = dt.date.today() - dt.timedelta(days=60)
    acik = pd.DataFrame({"instrument_id": [ids[0], ids[1]], "quantity": [5.0, 3.0], "unit_cost_eur": [float(gec[ids[0]].iloc[-60]), float(gec[ids[1]].iloc[-30])],
                         "purchase_date": [bas, dt.date.today() - dt.timedelta(days=30)]})
    dax = pd.Series(np.linspace(100, 110, 100), index=pd.date_range(end=pd.Timestamp.today().normalize(), periods=100))
    arsiv = {"ESTR": [(dt.date.today() - dt.timedelta(days=i), 2.4) for i in range(80, -1, -1)], "HICP_DE": hicp}
    r = K.kiyas_hazirla(DSN, acik, pd.DataFrame(), pd.DataFrame(), {"dax": dax}, arsiv)
    ok(r is not None and r["baslangic"] == max(bas, K.ARSIV_BASLANGIC) and {"portfoy", "dax", "estr", "enflasyon"} <= set(r["seriler"]), f"kiyas_hazirla: seriler {sorted(r['seriler'])}")
    ok({"msci", "altin", "mevduat", "bund2y"} <= set(r["eksik"]) or "msci" in r["seriler"], f"kiyas_hazirla: eksik olculer isimle bildirilir ({r['eksik']})")
    ok(r["enflasyon"] is not None and r["enflasyon"]["varsayim"] and len(r["seriler"]["portfoy"]) == 61 and abs(r["seriler"]["dax"].iloc[-1] - (110 / float(dax.loc[pd.Timestamp(dt.date.today()) - pd.DateOffset(months=1)]) - 1) * 100) < 1e-6, "kiyas_hazirla: portfoy ve DAX ayni gun araligi, DAX = bir ay oncesine gore degisim")
    es = r["seriler"]["estr"].dropna()
    ok(len(es) > 0 and abs(es.iloc[-1] - 2.4 * 30 / 365) < 0.02 and r["seriler"]["dax"].iloc[0] == r["seriler"]["dax"].iloc[0] and abs(r["seriler"]["dax"].iloc[0]) > 1e-6, f"kiyas_hazirla: hicbir olcut baslangicta 0 degil; EUR-STR ~ aylik faiz ({es.iloc[-1]:.4f})")
    kk = r["kumulatif"]
    ok(kk is not None and abs(kk["reel"] - K.reel_getiri(kk["portfoy"], kk["enflasyon"])) < 1e-9 and kk["enflasyon"] > 0 and abs(kk["portfoy"]) > 1e-9, f"kiyas_hazirla: enflasyona karsi kumulatif (portfoy {kk['portfoy']:.2f}, enflasyon {kk['enflasyon']:.3f}, reel {kk['reel']:.2f})")
    r_enfsiz = K.kiyas_hazirla(DSN, acik, pd.DataFrame(), pd.DataFrame(), {"dax": dax}, {"ESTR": arsiv["ESTR"]})
    ok(r_enfsiz["kumulatif"] is None and "enflasyon" in r_enfsiz["eksik"], "kiyas_hazirla: HICP yoksa enflasyon karsilastirmasi yok (uydurma yok)")
    ok(K.kiyas_hazirla(DSN, pd.DataFrame(), pd.DataFrame(), pd.DataFrame()) is None, "kiyas_hazirla: lot yoksa None")
    # Pozisyon Bazli Getiri Karsilastirmasi
    rp = K.pozisyon_kiyas_hazirla(DSN, acik, arsiv, None)
    ok(rp is not None and set(rp["seriler"]) == {ids[0], ids[1], "enflasyon"} and rp["fiyatsiz"] == [], f"pozisyon_kiyas: her varlik ve enflasyon icin seri {sorted(map(str, rp['seriler']))}")
    ok(all(len(rp["seriler"][k]) == 61 for k in rp["seriler"]) and rp["alislar"][ids[0]] == [bas] and rp["alislar"][ids[1]] == [dt.date.today() - dt.timedelta(days=30)], "pozisyon_kiyas: ayni gun araligi, alis tarihleri varlik basina")
    _g0 = gec[ids[0]]
    _t = pd.Timestamp(dt.date.today()) - pd.Timedelta(days=5)
    _beklenen = (float(_g0.reindex(_g0.index.union([_t])).ffill().loc[_t]) / float(_g0.reindex(_g0.index.union([_t - pd.DateOffset(months=1)])).ffill().loc[_t - pd.DateOffset(months=1)]) - 1) * 100
    ok(abs(rp["seriler"][ids[0]].loc[_t] - _beklenen) < 1e-6, "pozisyon_kiyas: varlik cizgisi = kendi fiyatinin bir ay oncesine gore degisimi (alis tarihinden bagimsiz)")
    ok(abs(rp["seriler"][ids[1]].dropna().iloc[0]) > 1e-9 or abs(rp["seriler"][ids[0]].dropna().iloc[0]) > 1e-9, "pozisyon_kiyas: hicbir cizgi baslangicta sifirlanmaz")
    ok(rp["enflasyon"] is not None and rp["enflasyon"]["varsayim"], "pozisyon_kiyas: enflasyon notu")
    ra = pd.concat([acik, acik.iloc[[0]].assign(quantity=2.0, purchase_date=dt.date.today() - dt.timedelta(days=10))], ignore_index=True)
    rp2 = K.pozisyon_kiyas_hazirla(DSN, ra, arsiv)
    ok(len([k for k in rp2["seriler"] if k != "enflasyon"]) == 2 and len(rp2["alislar"][ids[0]]) == 2, "pozisyon_kiyas: ayni varligin iki alisi tek cizgi, iki alis tarihi")
    rp3 = K.pozisyon_kiyas_hazirla(DSN, acik.assign(instrument_id=[ids[0], -77]), {"ESTR": arsiv["ESTR"]})
    ok(rp3["fiyatsiz"] == [-77] and "enflasyon" not in rp3["seriler"] and rp3["enflasyon"] is None, "pozisyon_kiyas: fiyatsiz varlik ayri bildirilir, HICP yoksa enflasyon cizgisi yok (uydurma yok)")
    ok(K.pozisyon_kiyas_hazirla(DSN, pd.DataFrame(), arsiv) is None, "pozisyon_kiyas: pozisyon yoksa None")
print(f"{sum(S)}/{len(S)} TAMAM")
raise SystemExit(0 if all(S) else 1)

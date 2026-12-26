# -*- coding: utf-8 -*-
"""Portfoyum EKRANININ muhasebe bolumlerinin (Gerceklesmis K/Z, Sermaye ve Nakit) yogun veriyle bagimsiz denetimi: rastgele ama cok sayida islem (kesirli kripto adetleri,
kismi satislar, komisyon/vergi, para yatirma/cekme) modulle yazilir; ekranda gorunen metrikler ve tablolar kesin aritmetikli bagimsiz bir modelle karsilastirilir (3 dilde).
Kurulum: ekran_test_verisi.py ile sentetik veri + EKRAN_TEST_DSN; EKRAN_DEMO=1."""
import datetime as dt
import os
import random
from decimal import Decimal as D

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)
os.environ["NEON_DB_URL"] = DSN
os.environ.setdefault("EKRAN_DEMO", "1")

import de_auth as A
import de_i18n as I
import de_portfoy as PF
from streamlit.testing.v1 import AppTest

S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def tablo(at, ad):
    """Tablonun gecerli anahtari (app.tablo_anahtari): satis/silme sonrasi secim temizlenince surum artar."""
    s = (at.session_state["_tablo_surum"] if "_tablo_surum" in at.session_state else {}).get(ad, 0)
    return f"tbl_{ad}" + (f"_s{s}" if s else "")


A.sema_kur(DSN)
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-den@ornek.test",))
A.kayit(DSN, "ekran-den@ornek.test", "Gizli1234", "Ekran Denetim")
uid = int(A._calistir(DSN, "select id from app_users where email = %s", ("ekran-den@ornek.test",), "bir")["id"])
BUGUN = dt.date.today()
YIL_BASI = dt.date(BUGUN.year, 1, 1)
r = random.Random(11)
var = PF.varliklar(DSN)
iids = [int(x) for x in var["instrument_id"].head(6)]
satis_sayisi, brut, kom_t, ver_t, net = 0, D(0), D(0), D(0), D(0)
yat, cek, acik, alis_s, gelir = D(0), D(0), D(0), D(0), D(0)
kimlik = {"mnemonic": "X", "name": "X", "tur": "CS"}
lotlar = {}
for k in range(90):
    p = r.random()
    if p < 0.4 or not lotlar:
        q = D(r.randint(1, 40)) if r.random() < 0.5 else D(r.randint(1, 3 * 10 ** 8)) / D(10 ** 8)
        c = D(r.randint(1, 2 * 10 ** 6)) / D(10 ** r.choice([2, 4, 6]))
        t = YIL_BASI + dt.timedelta(days=r.randint(0, max(0, (BUGUN - YIL_BASI).days - 1)))
        f_ = D(r.randint(0, 500)) / D(100) if r.random() < 0.6 else D(0)
        sid = PF.ekle(DSN, uid, r.choice(iids), float(q), float(c), t, komisyon=float(f_))
        lotlar[sid] = [D(repr(float(q))), D(repr(float(c))), t, f_]
    elif p < 0.8:
        sid = r.choice(list(lotlar))
        q0, c0, t0, f0 = lotlar[sid]
        q = q0 if r.random() < 0.4 else (q0 * D(r.randint(1, 99)) / D(100)).quantize(D("0.00000001")) or q0
        t = t0 + dt.timedelta(days=r.randint(0, (BUGUN - t0).days))
        f = D(r.randint(1, 2 * 10 ** 6)) / D(10 ** r.choice([2, 4]))
        kom = D(r.randint(0, 400)) / D(100)
        ver = D(r.randint(0, 600)) / D(100)
        res = PF.sat(DSN, uid, sid, float(q), float(f), t, float(kom), float(ver), "", kimlik=kimlik)
        assert res["ok"], res
        s_q = min(q, q0)
        fq, fc = D(repr(float(f))), c0
        bf = D(repr(float(PF.satislar(DSN, uid).set_index("id").loc[res["sale_id"], "buy_fee_eur"])))       # alim komisyonu payi (modul belirler; payin 0,01 icinde orantili oldugu ayrica denetlenir)
        kalan = q0 - s_q
        assert bf <= f0 and abs(bf - (f0 if kalan <= D("1e-9") else f0 * s_q / q0)) <= D("0.0101"), (bf, f0)
        satis_sayisi += 1
        brut += (fq - fc) * s_q
        kom_t += kom + bf
        ver_t += ver
        net += (fq - fc) * s_q - bf - kom - ver
        alis_s += s_q * fc + bf
        gelir += s_q * fq - kom - ver
        if kalan <= D("1e-9"):
            del lotlar[sid]
        else:
            lotlar[sid][0] = kalan
            lotlar[sid][3] = f0 - bf
    else:
        tip = r.choice(["DEPOSIT", "DEPOSIT", "WITHDRAWAL"])
        v_ = D(r.randint(100, 2000000)) / D(100)
        PF.sermaye_ekle(DSN, uid, tip, float(v_), YIL_BASI + dt.timedelta(days=r.randint(0, max(0, (BUGUN - YIL_BASI).days))))
        if tip == "DEPOSIT":
            yat += v_
        else:
            cek += v_
acik = sum((l[0] * l[1] + l[3] for l in lotlar.values()), D(0))
nakit = yat - cek - acik - alis_s + gelir
ok(satis_sayisi > 15 and len(lotlar) > 3, f"yogun veri hazir: {satis_sayisi} satis, {len(lotlar)} acik lot, nakit {nakit:.2f}")

kul = {"id": uid, "email": "ekran-den@ornek.test", "full_name": "Ekran Denetim", "phone": None, "plan": "premium", "is_active": True, "is_admin": True, "lang": "tr", "strategy": "trend_risk", "ayar": {}}
sayi = lambda x: x.replace(".", "").replace(",", ".").replace("+", "")
for dil in ("tr", "de", "en"):
    at = AppTest.from_file("app.py", default_timeout=90)
    at.session_state["kullanici"] = dict(kul)
    at.session_state["dil"] = dil
    at.run()
    at.sidebar.radio[0].set_value("portfolio").run()
    ok(not at.exception, f"{dil}: Portfoyum yogun veriyle hatasiz acilir")
    mt = {m.label: m.value for m in at.metric}
    f2 = lambda x: float(I.sayi(float(x), 2, dil).replace(".", "").replace(",", ".")) if dil != "en" else float(I.sayi(float(x), 2, dil).replace(",", ""))
    def oku(v_):
        v_ = v_.replace("+", "")
        return float(v_.replace(".", "").replace(",", ".")) if dil != "en" else float(v_.replace(",", ""))
    ok(mt.get(I.t("re_count", dil)) == "%d" % satis_sayisi, f"{dil}: gerceklesmis K/Z islem sayisi {mt.get(I.t('re_count', dil))} == {satis_sayisi}")
    ok(abs(oku(mt[I.t("re_net", dil)]) - float(net)) <= 0.0051 * satis_sayisi + 0.006, f"{dil}: gerceklesmis net K/Z {mt.get(I.t('re_net', dil))} ~ {float(net):.2f}")
    ok(abs(oku(mt[I.t("re_gross", dil)]) - float(brut)) <= 0.0051 * satis_sayisi + 0.006, f"{dil}: brut K/Z {mt.get(I.t('re_gross', dil))} ~ {float(brut):.2f}")
    ok(abs(oku(mt[I.t("re_fee", dil)]) - float(kom_t)) < 0.011 and abs(oku(mt[I.t("re_tax", dil)]) - float(ver_t)) < 0.011, f"{dil}: komisyon ve vergi toplamlari")
    ok(abs(oku(mt[I.t("cap_m_net", dil)]) - float(yat - cek)) < 0.011, f"{dil}: net sermaye {mt.get(I.t('cap_m_net', dil))} == {float(yat - cek):.2f}")
    ok(abs(oku(mt[I.t("cap_m_cash", dil)]) - float(nakit)) < 0.011, f"{dil}: nakit {mt.get(I.t('cap_m_cash', dil))} ~ {float(nakit):.2f}")
    gecmis = [d.value for d in at.dataframe if I.t("re_col_selldate", dil) in d.value.columns]
    ay = [d.value for d in at.dataframe if I.t("re_col_month", dil) in d.value.columns]
    ok(len(gecmis) == 1 and len(gecmis[0]) == satis_sayisi, f"{dil}: islem gecmisi tablosu {len(gecmis[0]) if gecmis else 0} satir == {satis_sayisi}")
    ok(len(ay) == 1 and sum(int(x.replace(".", "").replace(",", "")) for x in ay[0][I.t("re_col_count", dil)]) == satis_sayisi, f"{dil}: aylik ozet islem toplami")
    if gecmis:
        t_net = sum(oku(x) for x in gecmis[0][I.t("re_col_net", dil)])
        ok(abs(t_net - float(net)) <= 0.0051 * satis_sayisi + 0.006, f"{dil}: tablodaki satir net K/Z'lerin toplami {t_net:.2f} ~ {float(net):.2f}")

# ---- komisyon ve vergi ayari: kaydet, formlar oneriyle dolsun, alim komisyonu muhasebeye yazilsin (TR)
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-kv@ornek.test",))
A.kayit(DSN, "ekran-kv@ornek.test", "Gizli1234", "Ekran KV")
uid2 = int(A._calistir(DSN, "select id from app_users where email = %s", ("ekran-kv@ornek.test",), "bir")["id"])
kul2 = dict(kul, id=uid2, email="ekran-kv@ornek.test")
at = AppTest.from_file("app.py", default_timeout=90)
at.session_state["kullanici"] = dict(kul2); at.session_state["dil"] = "tr"; at.run()
at.sidebar.radio[0].set_value("portfolio").run()
ok(not at.exception and any(e.label == I.t("kv_title", "tr") for e in at.expander), "ayar: Komisyon ve Vergi Ayarlari bolumu gorunur")
ok(at.text_input(key="kv_oran_CS").value in ("0", "0,00") and at.text_input(key="kv_vergi").value in ("0", "0,00"), "ayar: hicbir oran varsayilmaz (hepsi 0)")
at.text_input(key="kv_oran_CS").set_value("0,1"); at.text_input(key="kv_sabit_CS").set_value("1"); at.text_input(key="kv_oran_CRYPTO").set_value("-5")
[b for b in at.button if b.key == "kv_kaydet_btn"][0].click().run()
ok(any(I.t("kv_err", "tr") in e.value for e in at.error), "ayar: gecersiz oran (-5) reddedilir")
_k = lambda: [u for u in A.kullanicilar(DSN) if u["id"] == uid2][0]["ayar"]
ok(PF.AYAR_ANAHTAR not in _k(), "ayar: reddedilen ayar kaydedilmedi")
at.text_input(key="kv_oran_CRYPTO").set_value("0,25"); at.text_input(key="kv_vergi").set_value("26,5")
[b for b in at.button if b.key == "kv_kaydet_btn"][0].click().run()
kay = PF.ayar_oku(_k())
ok(not at.exception and abs(kay["kom"]["CS"]["oran"] - 0.1) < 1e-9 and abs(kay["kom"]["CS"]["sabit"] - 1.0) < 1e-9 and abs(kay["kom"]["CRYPTO"]["oran"] - 0.25) < 1e-9 and abs(kay["vergi"] - 26.5) < 1e-9 and kay["kom"]["FX"] == {"oran": 0.0, "sabit": 0.0}, f"ayar: kaydedildi {kay}")
# alim formu: hisse 10 adet x 50 EUR = 500 EUR -> komisyon onerisi 0,1% x 500 + 1 = 1,50
var2 = PF.varliklar(DSN)
cs2 = var2[var2["tur"] == "CS"].iloc[0]
at.selectbox(key="pf_varlik").set_value(int(cs2["instrument_id"])).run()
at.text_input(key="pf_adet").set_value("10"); at.text_input(key=f"pf_maliyet_{int(cs2['instrument_id'])}").set_value("50"); at.run()
ok(at.text_input(key="pf_kom").value == "1,50", f"alim formu: komisyon onerisi 1,50 ({at.text_input(key='pf_kom').value})")
ok(any(I.t("pf_fee_total", "tr", toplam=I.sayi(501.5, 2, "tr"), kom=I.sayi(1.5, 2, "tr")) in c.value for c in at.caption), "alim formu: komisyon dahil toplam maliyet gorunur")
[b for b in at.button if b.key == "pf_ekle_btn"][0].click().run()
l2 = PF.listele(DSN, uid2)
ok(len(l2) == 1 and abs(l2["fee_eur"].iloc[0] - 1.5) < 1e-9 and abs(PF.acik_maliyet(l2) - 501.5) < 1e-9, "alim: komisyon (1,50) pozisyona yazildi, acik maliyet 501,50")
# satis formu: 4 adet x 60 EUR -> satis komisyonu onerisi 0,1% x 240 + 1 = 1,24; vergi onerisi (brut 40 - alis payi 0,60 - 1,24) x %26,5 = 10,22 (2 ondalik)
at.session_state[tablo(at, "portfoy")] = {"selection": {"rows": [0], "columns": []}}; at.run()
sid2 = int(l2["id"].iloc[0])
[b for b in at.button if b.key == f"pf_sat_ac_{sid2}"][0].click().run()
at.text_input(key=f"sat_adet_{sid2}").set_value("4"); at.text_input(key=f"sat_fiyat_{sid2}").set_value("60"); at.run()
ok(at.text_input(key=f"sat_kom_{sid2}").value == "1,24", f"satis formu: komisyon onerisi 1,24 ({at.text_input(key=f'sat_kom_{sid2}').value})")
beklenen_vergi = round(max(0.0, 40.0 - 0.6 - 1.24) * 0.265, 2)
ok(at.text_input(key=f"sat_ver_{sid2}").value == I.sayi(beklenen_vergi, 2, "tr"), f"satis formu: vergi onerisi {beklenen_vergi} ({at.text_input(key=f'sat_ver_{sid2}').value})")
_on = I.t("sell_preview_bf", "tr", brut=I.sayi(40.0, 2, "tr"), bf=I.sayi(0.6, 2, "tr"), fee=I.sayi(1.24, 2, "tr"), tax=I.sayi(beklenen_vergi, 2, "tr"), net=I.sayi(round(40.0 - 0.6 - 1.24 - beklenen_vergi, 2), 2, "tr"))
ok(any(c.value == _on for c in at.caption), f"satis formu: onizleme alis komisyonu payini gosterir ({_on})")
[b for b in at.button if b.key == f"sat_onay_{sid2}"][0].click().run()
sv2 = PF.satislar(DSN, uid2)
ok(len(sv2) == 1 and abs(sv2["buy_fee_eur"].iloc[0] - 0.6) < 1e-9 and abs(sv2["fee_eur"].iloc[0] - 1.24) < 1e-9 and abs(sv2["tax_eur"].iloc[0] - beklenen_vergi) < 1e-9
   and abs(sv2["net_pl"].iloc[0] - round(40.0 - 0.6 - 1.24 - beklenen_vergi, 2)) < 1e-9 and abs(PF.listele(DSN, uid2)["fee_eur"].iloc[0] - 0.9) < 1e-9, "satis: alis komisyonu payi 0,60, kalan lotta 0,90; net K/Z komisyon ve vergi dusulmus")
# kripto: ayri kural (%0,25, sabit 0); doviz: kuralsiz -> 0
ok(PF.komisyon_hesapla(1000, "CRYPTO", kay) == 2.5 and PF.komisyon_hesapla(1000, "FX", kay) == 0.0 and PF.komisyon_hesapla(1000, "ETF", kay) == 0.0 and PF.komisyon_hesapla(1000, "ETC", kay) == PF.komisyon_hesapla(1000, "ETN", kay), "ayar: kripto %0,25 kuralindan, doviz ve fon kuralsiz 0")
for _dil in ("de", "en"):
    at.session_state["dil"] = _dil; at.run()
    ok(not at.exception and any(e.label == I.t("kv_title", _dil) for e in at.expander), f"ayar {_dil}: hatasiz acilir")
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-kv@ornek.test",))

# ---- aracı kurum secenegi + Almanya vergi profili (TR): kaydet, alim/satis formlari, kripto bir yil kurali
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-de@ornek.test",))
A.kayit(DSN, "ekran-de@ornek.test", "Gizli1234", "Ekran DE")
uid3 = int(A._calistir(DSN, "select id from app_users where email = %s", ("ekran-de@ornek.test",), "bir")["id"])
kul3 = dict(kul, id=uid3, email="ekran-de@ornek.test")
at = AppTest.from_file("app.py", default_timeout=90)
at.session_state["kullanici"] = dict(kul3); at.session_state["dil"] = "tr"; at.run()
at.sidebar.radio[0].set_value("portfolio").run()
ok(at.radio(key="kv_mod").value == "elle" and at.selectbox(key="kv_araci").value == "elle", "profil: varsayilan elle mod, aracı kurum yok (hicbir sey varsayilmaz)")
at.selectbox(key="kv_araci").set_value("tr_best").run()
ok(at.text_input(key="kv_sabit_CS").value == "1,00" and at.text_input(key="kv_sabit_FON").value == "1,00" and at.text_input(key="kv_oran_CS").value == "0" and at.text_input(key="kv_sabit_CRYPTO").value == "0,00" and not at.exception, "aracı kurum: Trade Republic secilince hisse ve fon sabit 1,00, kripto ve doviz degismez")
at.radio(key="kv_mod").set_value("de").run()
ok(not at.exception and at.selectbox(key="kv_kilise").value == 0 and at.selectbox(key="kv_pausch").value == 0 and not any(" 27," in c.value or "27,99" in c.value for c in at.caption if I.t("kv_church", "tr") in c.value), "profil: Almanya modunda kilise ve vergisiz tutar secenekleri (varsayilan yok)")
at.selectbox(key="kv_kilise").set_value(9); at.selectbox(key="kv_pausch").set_value(1000)
[b for b in at.button if b.key == "kv_kaydet_btn"][0].click().run()
kay3 = PF.ayar_oku([u for u in A.kullanicilar(DSN) if u["id"] == uid3][0]["ayar"])
ok(not at.exception and kay3["mod"] == "de" and kay3["kilise"] == 9 and kay3["pausch"] == 1000 and kay3["araci"] == "tr_best" and kay3["kom"]["CS"]["sabit"] == 1.0 and kay3["kom"]["FON"]["sabit"] == 1.0, f"profil: kaydedildi {kay3['mod']}/{kay3['kilise']}/{kay3['pausch']}/{kay3['araci']}")
ok(any("27,995" in c.value for c in at.caption), "profil: kayittan sonra kilise %9 icin toplam oran notu 27,995")
var3 = PF.varliklar(DSN)
cs3 = var3[var3["tur"] == "CS"].iloc[0]
at.selectbox(key="pf_varlik").set_value(int(cs3["instrument_id"])).run()
at.text_input(key="pf_adet").set_value("10"); at.text_input(key=f"pf_maliyet_{int(cs3['instrument_id'])}").set_value("50"); at.run()
ok(at.text_input(key="pf_kom").value == "1,00", "profil: alim formunda Trade Republic emir ucreti 1,00 onerilir")
[b for b in at.button if b.key == "pf_ekle_btn"][0].click().run()
l3 = PF.listele(DSN, uid3); sid3 = int(l3["id"].iloc[0])
at.session_state[tablo(at, "portfoy")] = {"selection": {"rows": [0], "columns": []}}; at.run()
[b for b in at.button if b.key == f"pf_sat_ac_{sid3}"][0].click().run()
# 4 adet x 60: brut 40, alis payi 0,40, satis komisyonu 1,00 -> kazanc 38,60 < 1000 -> vergi 0
at.text_input(key=f"sat_adet_{sid3}").set_value("4"); at.text_input(key=f"sat_fiyat_{sid3}").set_value("60"); at.run()
ok(at.text_input(key=f"sat_kom_{sid3}").value == "1,00" and at.text_input(key=f"sat_ver_{sid3}").value == "0,00", f"profil: kucuk kazanc vergisiz tutar icinde, vergi onerisi 0 ({at.text_input(key=f'sat_ver_{sid3}').value})")
[b for b in at.button if b.key == f"sat_onay_{sid3}"][0].click().run()
sv3 = PF.satislar(DSN, uid3)
ok(len(sv3) == 1 and abs(sv3["net_pl"].iloc[0] - 38.6) < 1e-9 and abs(sv3["buy_fee_eur"].iloc[0] - 0.4) < 1e-9, "profil: ilk satis kaydedildi (net 38,60)")
# kalan 6 adet x 500: brut 2700, alis payi 0,60, komisyon 1,00 -> kazanc 2698,40; o yil onceki 38,60; vergi = (38,60+2698,40-1000) x 27,995% 
l3 = PF.listele(DSN, uid3); sid3b = int(l3["id"].iloc[0])
at.session_state[tablo(at, "portfoy")] = {"selection": {"rows": [0], "columns": []}}; at.run()
[b for b in at.button if b.key == f"pf_sat_ac_{sid3b}"][0].click().run()
at.text_input(key=f"sat_fiyat_{sid3b}").set_value("500"); at.run()
beklenen3 = round((38.6 + 2698.4 - 1000.0) * (100 / 4.09 * 1.145) / 100, 2)
ok(at.text_input(key=f"sat_ver_{sid3b}").value == I.sayi(beklenen3, 2, "tr"), f"profil: kilise %9 + vergisiz tutar + onceki satis -> vergi onerisi {beklenen3} ({at.text_input(key=f'sat_ver_{sid3b}').value})")
[b for b in at.button if b.key == f"sat_onay_{sid3b}"][0].click().run()
sv3 = PF.satislar(DSN, uid3)
ok(len(sv3) == 2 and abs(sv3["tax_eur"].sum() - beklenen3) < 1e-9, "profil: ikinci satis vergiyle kaydedildi")
# kripto: bir yildan uzun elde tutulan lot -> 0 ve aciklama; bir yil icindeki lot -> oran girilmediyse 0 ve uyari, girildiyse kisisel oran
kr = var3[var3["tur"] == "CRYPTO"].iloc[0]
def kripto_formu(lot_tarihi, ayar_, adet, fiyat):
    for _l in PF.listele(DSN, uid3)["id"]:
        PF.sil(DSN, uid3, int(_l))
    PF.ekle(DSN, uid3, int(kr["instrument_id"]), float(adet), 100.0, lot_tarihi)
    kid_ = int(PF.listele(DSN, uid3)["id"].iloc[0])
    at_ = AppTest.from_file("app.py", default_timeout=90)
    at_.session_state["kullanici"] = dict(kul3); at_.session_state["dil"] = "tr"; at_.session_state["_kv_ayar"] = ayar_; at_.run()
    at_.sidebar.radio[0].set_value("portfolio").run()
    at_.session_state[tablo(at_, "portfoy")] = {"selection": {"rows": [0], "columns": []}}; at_.run()
    [b for b in at_.button if b.key == f"pf_sat_ac_{kid_}"][0].click().run()
    at_.text_input(key=f"sat_adet_{kid_}").set_value(str(adet)); at_.text_input(key=f"sat_fiyat_{kid_}").set_value(str(fiyat)); at_.run()
    return at_, kid_
at, kid = kripto_formu(dt.date.today() - dt.timedelta(days=800), kay3, 2, 300)
ok(not at.exception and at.text_input(key=f"sat_ver_{kid}").value == "0,00" and any(c.value == I.t("sell_tax_free", "tr") for c in at.caption), "kripto: 1 yildan uzun elde tutulan lot -> vergi 0 ve aciklama")
at, kid = kripto_formu(dt.date.today() - dt.timedelta(days=30), dict(kay3, vergi=30.0), 1, 200)
ok(at.text_input(key=f"sat_ver_{kid}").value == I.sayi(30.0, 2, "tr") and any(c.value == I.t("sell_tax_personal", "tr") for c in at.caption), "kripto: bir yil icinde satis -> kisisel oran %30 ile 30,00 onerilir")
at, kid = kripto_formu(dt.date.today() - dt.timedelta(days=30), kay3, 1, 200)
ok(any(c.value == I.t("sell_tax_personal0", "tr") for c in at.caption) and at.text_input(key=f"sat_ver_{kid}").value == "0,00", "kripto: kisisel oran girilmediyse vergi 0 ve uyari")
for _dil in ("de", "en"):
    at.session_state["dil"] = _dil; at.run()
    ok(not at.exception, f"profil {_dil}: satis formu ve ayar bolumu hatasiz")
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-de@ornek.test",))
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-den@ornek.test",))
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

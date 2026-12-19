# -*- coding: utf-8 -*-
"""Portfoyum muhasebe modulunun (de_portfoy) bagimsiz denetimi: rastgele islem dizileri (alim, kismi/tam satis, komisyon/vergi, lot duzeltme/silme, para yatirma/cekme,
satis silme +/- geri acma) iki kullanici icin ic ice uygulanir; her adimdan sonra modulun cikti(lari) kesin aritmetikli (Decimal) BAGIMSIZ bir modelle karsilastirilir.
Kullanim: EKRAN_TEST_DSN=postgresql://... python test_muhasebe_denetim.py"""
import datetime as dt
import os
import random
from decimal import Decimal as D

import pandas as pd

import de_auth as A
import de_portfoy as PF

DSN = os.environ.get("EKRAN_TEST_DSN", "")
S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


if not DSN:
    print("EKRAN_TEST_DSN yok: atlandi")
    raise SystemExit(0)

A.sema_kur(DSN)
BUGUN = dt.date.today()
TOL_KUR = D("0.0051")            # tek satislik K/Z yuvarlama toleransi (2 ondalik)


def kullanici(e):
    A._calistir(DSN, "delete from app_users where email = %s", (e,))
    A.kayit(DSN, e, "Gizli1234", "Denetim")
    return int(A._calistir(DSN, "select id from app_users where email = %s", (e,), "bir")["id"])


class Model:
    """Bagimsiz muhasebe: kesin aritmetik, modulun kodunu kullanmaz."""

    def __init__(self):
        self.lot, self.satis, self.sermaye = {}, {}, {}

    def nakit(self):
        yat = sum((v for t, v in self.sermaye.values() if t == "DEPOSIT"), D(0))
        cek = sum((v for t, v in self.sermaye.values() if t == "WITHDRAWAL"), D(0))
        acik = sum((l["q"] * l["c"] + l["f"] for l in self.lot.values()), D(0))
        satilan = sum((s["q"] * s["alis"] + s["bf"] for s in self.satis.values()), D(0))
        gelir = sum((s["q"] * s["fiyat"] - s["kom"] - s["ver"] for s in self.satis.values()), D(0))
        return yat - cek - acik - satilan + gelir

    def gerceklesen_net(self):
        return sum(((s["fiyat"] - s["alis"]) * s["q"] - s["bf"] - s["kom"] - s["ver"] for s in self.satis.values()), D(0))


def kes(x, n=10):
    return D(repr(float(x))).quantize(D(1).scaleb(-n))


def rastgele_adet(r):
    """Tam adet (hisse/ETF) ya da 8 ondalikli kesirli adet (kripto)."""
    return D(r.randint(1, 60)) if r.random() < 0.6 else D(r.randint(1, 5 * 10 ** 8)) / D(10 ** 8)


def rastgele_fiyat(r):
    return D(r.randint(1, 3 * 10 ** 6)) / D(10 ** r.choice([2, 4, 6]))


def karsilastir(ad, uid, m, bugun_fiyat):
    """Modul ile modeli karsilastirir; hata sayisini dondurur."""
    hata = []
    lots = PF.listele(DSN, uid)
    if len(lots) != len(m.lot):
        hata.append(f"lot sayisi {len(lots)} != {len(m.lot)}")
    else:
        for r in lots.itertuples():
            l = m.lot.get(int(r.id))
            if l is None or abs(D(repr(r.quantity)) - l["q"]) > D("1e-9") or abs(D(repr(r.unit_cost_eur)) - l["c"]) > D("1e-9") or r.purchase_date != l["t"] or int(r.instrument_id) != l["iid"] or abs(D(repr(r.fee_eur)) - l["f"]) > D("0.0001"):
                hata.append(f"lot {r.id} farkli")
    sv = PF.satislar(DSN, uid)
    if len(sv) != len(m.satis):
        hata.append(f"satis sayisi {len(sv)} != {len(m.satis)}")
    else:
        for r in sv.itertuples():
            s = m.satis.get(int(r.id))
            if s is None:
                hata.append(f"satis {r.id} modelde yok"); continue
            brut = (s["fiyat"] - s["alis"]) * s["q"]
            if abs(D(repr(r.gross_pl)) - brut) > TOL_KUR or abs(D(repr(r.net_pl)) - (brut - s["bf"] - s["kom"] - s["ver"])) > TOL_KUR or abs(D(repr(r.buy_fee_eur)) - s["bf"]) > D("0.0001"):
                hata.append(f"satis {r.id} K/Z: modul {r.gross_pl}/{r.net_pl}, model {brut:.4f}")
            if abs(D(repr(r.quantity)) - s["q"]) > D("1e-9") or abs(D(repr(r.sell_price_eur)) - s["fiyat"]) > D("1e-9") or abs(D(repr(r.buy_price_eur)) - s["alis"]) > D("1e-9") or r.sell_date != s["t"] or r.buy_date != s["at"]:
                hata.append(f"satis {r.id} alanlari farkli")
    sm = PF.sermaye_listele(DSN, uid)
    if len(sm) != len(m.sermaye) or abs(D(repr(float(sm["amount_eur"].sum()))) - sum((v for _, v in m.sermaye.values()), D(0))) > D("0.0001"):
        hata.append("sermaye defteri farkli")
    acik_maliyet = PF.acik_maliyet(lots)
    n = PF.nakit_hesapla(sm, acik_maliyet, sv)
    beklenen = m.nakit()
    if abs(D(repr(n["nakit"])) - beklenen) > D("0.0061"):
        hata.append(f"nakit: modul {n['nakit']}, model {beklenen:.4f}")
    # tarih ozeti ve donem ozeti satir toplamlariyla ayni
    oz = PF.tarih_ozeti(sv)
    if oz["islem"] != len(sv) or abs(oz["net"] - round(float(sv["net_pl"].sum()), 2)) > 0.0001 or abs(oz["brut"] - round(float(sv["gross_pl"].sum()), 2)) > 0.0001:
        hata.append("tarih_ozeti satir toplamindan farkli")
    if not sv.empty:
        ay = PF.donem_ozeti(sv, "%Y-%m")
        yil = PF.donem_ozeti(sv, "%Y")
        if abs(float(ay["net"].sum()) - oz["net"]) > 0.0051 * len(ay) or abs(float(yil["net"].sum()) - oz["net"]) > 0.0051 * len(yil) or int(ay["islem"].sum()) != len(sv):
            hata.append("donem_ozeti toplami farkli")
        # tarih araligi: en eski ve en yeni satis gununu dahil etmeli
        alt = PF.tarih_ozeti(sv, sv["sell_date"].min(), sv["sell_date"].min())
        if alt["islem"] != int((sv["sell_date"] == sv["sell_date"].min()).sum()):
            hata.append("tarih_ozeti: tek gun araligi yanlis")
    # degerleme: guncel fiyatla
    if not lots.empty:
        var = pd.DataFrame({"instrument_id": list(bugun_fiyat), "mnemonic": "X", "name": "X", "tur": "CS", "currency": "EUR", "price_eur": [float(p) for p in bugun_fiyat.values()], "fiyat_tarihi": BUGUN})
        dv = PF.degerle(lots, var)
        beklenen_deger = sum((m.lot[int(r.id)]["q"] * bugun_fiyat[int(r.instrument_id)] for r in lots.itertuples()), D(0))
        if abs(D(repr(float(dv["deger"].sum()))) - beklenen_deger) > D("0.0001") * (1 + len(lots)):
            hata.append("degerle: deger toplami farkli")
        if abs(float(dv["kz"].sum()) - (float(dv["deger"].sum()) - acik_maliyet)) > 1e-6 * (1 + abs(acik_maliyet)) or abs(float(dv["maliyet"].sum()) - acik_maliyet) > 1e-6 * (1 + abs(acik_maliyet)):
            hata.append("degerle: K/Z = deger - maliyet degil")
        deger_f = float(dv["deger"].sum())
    else:
        deger_f = 0.0
    # kimlik: servet - net sermaye = gerceklesen net + gerceklesmemis K/Z (iki K/Z olcusu birbirini tutmali; fark yalniz satir basi yuvarlama)
    servet = n["nakit"] + deger_f
    gerceklesmemis = deger_f - acik_maliyet
    beklenen_kz = float(m.gerceklesen_net()) + gerceklesmemis
    if abs((servet - n["net_sermaye"]) - beklenen_kz) > 0.0061 + 0.0001 * len(sv):
        hata.append(f"servet kimligi: {servet - n['net_sermaye']:.4f} != {beklenen_kz:.4f}")
    if abs(oz["net"] - float(m.gerceklesen_net())) > 0.0051 * max(1, len(sv)):
        hata.append("tarih_ozeti net != kesin gerceklesen net")
    return hata


def adim(r, uid, m, fiyat):
    """Rastgele bir islem uygular; (islem_adi, modul_cevabi_tamam_mi) dondurur."""
    p = r.random()
    if p < 0.28 or not m.lot and p < 0.7:
        iid = r.randint(1, 6)
        q, c = rastgele_adet(r), rastgele_fiyat(r)
        t = BUGUN - dt.timedelta(days=r.randint(0, 400))
        f = D(r.randint(0, 500)) / D(100) if r.random() < 0.6 else D(0)
        sid = PF.ekle(DSN, uid, iid, float(q), float(c), t, "x", komisyon=float(f))
        m.lot[int(sid)] = {"iid": iid, "q": kes(q), "c": kes(c), "t": t, "f": f}
        return "ekle", True
    if p < 0.62 and m.lot:
        sid = r.choice(list(m.lot))
        l = m.lot[sid]
        tam = r.random() < 0.4
        q = l["q"] if tam else (l["q"] * D(r.randint(1, 99)) / D(100)).quantize(D("0.00000001"))
        if q <= 0:
            q = l["q"]
        t = l["t"] + dt.timedelta(days=r.randint(0, max(0, (BUGUN - l["t"]).days)))
        fiyat = rastgele_fiyat(r)
        kom = D(r.randint(0, 500)) / D(100) if r.random() < 0.6 else D(0)
        ver = D(r.randint(0, 800)) / D(100) if r.random() < 0.4 else D(0)
        res = PF.sat(DSN, uid, sid, float(q), float(fiyat), t, float(kom), float(ver), "s", kimlik={"mnemonic": "X", "name": "X", "tur": "CS"})
        if not res.get("ok"):
            return "sat-reddedildi:" + str(res), False
        satilan = min(q, l["q"])
        kalan = l["q"] - satilan
        # alim komisyonu payi: tam satista hepsi, kismi satista orantili (+-0,01 yuvarlama); gercek deger DB'den okunur, toplam komisyonun korunmasi ayrica denetlenir
        satir = PF.satislar(DSN, uid).set_index("id").loc[int(res["sale_id"])]
        bf = D(repr(float(satir["buy_fee_eur"])))
        beklenen_pay = l["f"] if kalan <= D("1e-9") else l["f"] * satilan / l["q"]
        if abs(bf - beklenen_pay) > D("0.0101") or bf > l["f"]:
            return f"alim komisyonu payi {bf} (beklenen ~{beklenen_pay:.4f}, lot {l['f']})", False
        m.satis[int(res["sale_id"])] = {"iid": l["iid"], "q": kes(satilan), "alis": l["c"], "at": l["t"], "fiyat": kes(fiyat), "t": t, "kom": kom, "ver": ver, "bf": bf}
        if kalan <= D("1e-9"):
            del m.lot[sid]
        else:
            l["q"] = kes(kalan)
            l["f"] = l["f"] - bf
        return "sat", True
    if p < 0.78:
        tip = r.choice(["DEPOSIT", "DEPOSIT", "WITHDRAWAL"])
        v = D(r.randint(1, 500000)) / D(100)
        kid = PF.sermaye_ekle(DSN, uid, tip, float(v), BUGUN - dt.timedelta(days=r.randint(0, 400)))
        m.sermaye[int(kid)] = (tip, v)
        return "sermaye", True
    if p < 0.86 and m.satis:
        sid = r.choice(list(m.satis))
        geri = r.random() < 0.5
        s = m.satis.pop(sid)
        onceki = set(m.lot)
        if not PF.satis_sil(DSN, uid, sid, geri_ac=geri):
            return "satis_sil-basarisiz", False
        if geri:
            yeni = set(PF.listele(DSN, uid)["id"].astype(int)) - onceki
            if len(yeni) != 1:
                return "geri_ac: yeni lot sayisi", False
            nid = yeni.pop()
            m.lot[nid] = {"iid": s["iid"], "q": s["q"], "c": s["alis"], "t": s["at"], "f": s["bf"]}
        return "satis_sil", True
    if p < 0.93 and m.lot:
        sid = r.choice(list(m.lot))
        q, c, t = rastgele_adet(r), rastgele_fiyat(r), BUGUN - dt.timedelta(days=r.randint(0, 400))
        f = None if r.random() < 0.5 else D(r.randint(0, 500)) / D(100)
        if not PF.guncelle(DSN, uid, sid, float(q), float(c), t, "g", komisyon=None if f is None else float(f)):
            return "guncelle-basarisiz", False
        m.lot[sid].update(q=kes(q), c=kes(c), t=t)
        if f is not None:
            m.lot[sid]["f"] = f
        return "guncelle", True
    if p < 0.96 and m.lot:
        sid = r.choice(list(m.lot))
        if not PF.sil(DSN, uid, sid):
            return "sil-basarisiz", False
        del m.lot[sid]
        return "sil", True
    if m.sermaye:
        kid = r.choice(list(m.sermaye))
        if not PF.sermaye_sil(DSN, uid, kid):
            return "sermaye_sil-basarisiz", False
        del m.sermaye[kid]
        return "sermaye_sil", True
    return "bos", True


ADIM = int(os.environ.get("DENETIM_ADIM", "150"))
toplam_adim, hatalar, sayac = 0, [], {}
for tohum in (1, 2, 3, 4, 5):
    r = random.Random(tohum)
    ua, ub = kullanici(f"denetim-a{tohum}@ornek.test"), kullanici(f"denetim-b{tohum}@ornek.test")
    modeller = {ua: Model(), ub: Model()}
    fiyat = {i: D(r.randint(1, 500000)) / D(10 ** 4) for i in range(1, 7)}
    for k in range(ADIM):
        uid = r.choice([ua, ub])
        ad, tamam = adim(r, uid, modeller[uid], fiyat)
        sayac[ad] = sayac.get(ad, 0) + 1
        toplam_adim += 1
        if not tamam:
            hatalar.append(f"tohum {tohum} adim {k}: {ad}")
        for u in (ua, ub):
            h = karsilastir("k", u, modeller[u], fiyat)
            if h:
                hatalar.append(f"tohum {tohum} adim {k} ({ad}) kullanici {'A' if u == ua else 'B'}: {h[:3]}")
    # kullanici izolasyonu: A, B'nin lotuna/satisina/sermayesine dokunamaz
    if modeller[ub].lot:
        sid = next(iter(modeller[ub].lot))
        a_once = PF.listele(DSN, ub)
        ok(PF.sat(DSN, ua, sid, 0.5, 10.0, BUGUN)["hata"] == "bulunamadi" and PF.guncelle(DSN, ua, sid, 1, 1.0, BUGUN) is False and PF.sil(DSN, ua, sid) is False and PF.listele(DSN, ub).equals(a_once), f"tohum {tohum}: baska kullanicinin lotu satilamaz/degistirilemez/silinemez")
    if modeller[ub].satis:
        ok(PF.satis_sil(DSN, ua, next(iter(modeller[ub].satis))) is False, f"tohum {tohum}: baska kullanicinin satisi silinemez")
    if modeller[ub].sermaye:
        ok(PF.sermaye_sil(DSN, ua, next(iter(modeller[ub].sermaye))) is False, f"tohum {tohum}: baska kullanicinin sermaye kaydi silinemez")

ok(not hatalar, f"rastgele islem dizileri: {toplam_adim} adim x her adimda 2 kullanici karsilastirildi; fark {len(hatalar)}")
for h in hatalar[:15]:
    print("   ", h)
print("islem dagilimi:", sayac)
ok(sayac.get("sat", 0) > 100 and sayac.get("ekle", 0) > 100 and sayac.get("sermaye", 0) > 30 and sayac.get("satis_sil", 0) > 10 and sayac.get("guncelle", 0) > 10, "rastgele dizi tum islem turlerini yeterince kapsadi")

# hata yollari: reddedilen islem HICBIR seyi degistirmemeli
u = kullanici("denetim-h@ornek.test")
sid = PF.ekle(DSN, u, 1, 10, 5.0, BUGUN - dt.timedelta(days=10), "h")
once = (PF.listele(DSN, u).copy(), len(PF.satislar(DSN, u)))
kimlik = {"mnemonic": "X", "name": "X", "tur": "CS"}
durumlar = {
    "adet fazla": PF.sat(DSN, u, sid, 10.5, 6.0, BUGUN, kimlik=kimlik),
    "adet sifir": PF.sat(DSN, u, sid, 0, 6.0, BUGUN, kimlik=kimlik),
    "adet negatif": PF.sat(DSN, u, sid, -1, 6.0, BUGUN, kimlik=kimlik),
    "fiyat negatif": PF.sat(DSN, u, sid, 1, -6.0, BUGUN, kimlik=kimlik),
    "tarih alistan once": PF.sat(DSN, u, sid, 1, 6.0, BUGUN - dt.timedelta(days=11), kimlik=kimlik),
    "tarih gelecek": PF.sat(DSN, u, sid, 1, 6.0, BUGUN + dt.timedelta(days=1), kimlik=kimlik),
    "komisyon negatif": PF.sat(DSN, u, sid, 1, 6.0, BUGUN, -1.0, 0.0, kimlik=kimlik),
    "vergi negatif": PF.sat(DSN, u, sid, 1, 6.0, BUGUN, 0.0, -1.0, kimlik=kimlik),
    "olmayan satir": PF.sat(DSN, u, 99999999, 1, 6.0, BUGUN, kimlik=kimlik),
}
beklenen = {"adet fazla": "adet", "adet sifir": "adet", "adet negatif": "adet", "fiyat negatif": "fiyat", "tarih alistan once": "tarih", "tarih gelecek": "tarih",
            "komisyon negatif": "komisyon", "vergi negatif": "vergi", "olmayan satir": "bulunamadi"}
for k, v in durumlar.items():
    ok(v.get("ok") is False and v.get("hata") == beklenen[k], f"hatali satis reddedilir ({k}): {v}")
ok(PF.listele(DSN, u).equals(once[0]) and len(PF.satislar(DSN, u)) == once[1], "reddedilen satislar lotu ve satis kaydini degistirmedi (atomik)")
for ad_, args in {"ekle adet 0": (0, 1.0, BUGUN), "ekle maliyet negatif": (1, -1.0, BUGUN), "ekle gelecek tarih": (1, 1.0, BUGUN + dt.timedelta(days=1)), "ekle komisyon negatif": (1, 1.0, BUGUN, "", -0.5)}.items():
    try:
        PF.ekle(DSN, u, 1, *args)
        ok(False, f"{ad_} reddedilmeli")
    except ValueError:
        ok(True, f"{ad_} reddedilir")
ok(PF.sermaye_dogrula(0, BUGUN) == "tutar" and PF.sermaye_dogrula(5, BUGUN + dt.timedelta(days=1)) == "tarih" and PF.sermaye_dogrula(5, BUGUN) is None, "sermaye dogrulama")
try:
    PF.sermaye_ekle(DSN, u, "XYZ", 5, BUGUN)
    ok(False, "gecersiz sermaye tipi reddedilmeli")
except ValueError:
    ok(True, "gecersiz sermaye tipi reddedilir")
# tam satis lotu siler; satis kaydi lotun alis bilgisini korur
sid2 = PF.ekle(DSN, u, 1, 10, 5.0, BUGUN - dt.timedelta(days=10), "h", komisyon=2.0)
res0 = PF.sat(DSN, u, sid2, 4, 6.0, BUGUN, 1.0, 0.0, kimlik=kimlik)       # kismi satis: alim komisyonunun 4/10'u = 0,80 satisa, 1,20 lotta kalir
ok(res0["ok"] and abs(res0["net"] - (4 * 1.0 - 0.8 - 1.0)) < 1e-9 and abs(PF.listele(DSN, u).set_index("id").loc[sid2, "fee_eur"] - 1.2) < 1e-9, "kismi satis: alim komisyonu payi (0,80) net K/Z'ye dusulur, kalan 1,20 lotta")
res1 = PF.sat(DSN, u, sid2, 6, 6.0, BUGUN, 0.0, 0.0, kimlik=kimlik)       # kalan tamami: kalan 1,20 de satisa gecer; toplam 2,00 korunur
sv1 = PF.satislar(DSN, u)
ok(res1["ok"] and abs(res1["net"] - (6 * 1.0 - 1.2)) < 1e-9 and abs(float(sv1["buy_fee_eur"].sum()) - 2.0) < 1e-9 and PF.listele(DSN, u).set_index("id").index.tolist() == [sid], "tam satis: kalan alim komisyonu da satisa gecer, toplam komisyon korunur (2,00)")
for _sid in [int(x) for x in sv1["id"]]:
    PF.satis_sil(DSN, u, _sid)
res = PF.sat(DSN, u, sid, 10, 6.0, BUGUN, 1.0, 0.5, kimlik=kimlik)
sv = PF.satislar(DSN, u)
ok(res["ok"] and abs(sv["net_pl"].iloc[0] - (10 * 1.0 - 1.5)) < 1e-9 and sv["buy_date"].iloc[0] == BUGUN - dt.timedelta(days=10), "tam satis: lot silinir, satis kaydi alis fiyat/tarihini ve net K/Z'yi saklar")
# nakit hesabi: bos defter
ok(PF.nakit_hesapla(PF.sermaye_listele(DSN, kullanici("denetim-bos@ornek.test")), 0.0, pd.DataFrame(columns=PF.SATIS_SUTUNLAR))["nakit"] == 0.0, "bos defterde nakit 0")
A._calistir(DSN, "delete from app_users where email like 'denetim-%@ornek.test'")
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

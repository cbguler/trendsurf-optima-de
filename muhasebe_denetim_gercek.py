# -*- coding: utf-8 -*-
"""Portfoyum muhasebe denetimi, gercek fiyatlarla (GitHub Actions): simulasyon (8 yontem) secili donemlerde gun gun yeniden oynatilir; HER GUN SONUNDA muhasebe modulunun
(de_portfoy: listele / satislar / sermaye_listele / nakit_hesapla / tarih_ozeti) ciktilari simulasyonun kendi hesabiyla karsilastirilir. Gercek veri YALNIZ OKUNUR; muhasebe SIM_DB_URL'deki gecici veritabaninda.
Kullanim: python muhasebe_denetim_gercek.py   (DENETIM_DONEMLER=2025-01,2026-01 ile kisitlanabilir)"""
import datetime as dt
import math
import os
import time

import numpy as np
import pandas as pd

import de_auth as A
import de_portfoy as PF
import de_simulasyon as SM
import simulasyon_calistir as SC
import simulasyon_saglam as SG

SIM = os.environ.get("SIM_DB_URL", "")
CIKTI = "muhasebe_denetim_rapor"
DONEMLER = ["2024-07", "2025-01", "2026-01"]
VARYANTLAR = ["temel", "sert"]          # sert: gecikmeli islem + yeniden alim beklemesi + likit evren (farkli kod yollari)
TOL_NAKIT = 0.0061                      # nakit_hesapla 2 ondalik yuvarlar
TOL_SATIS = 0.0051                      # satis basina K/Z 2 ondalik yuvarlanir


class Denetci:
    def __init__(self, v, url, uid):
        self.v, self.url, self.uid = v, url, uid
        self.gun = 0
        self.max = {"lot": 0.0, "nakit": 0.0, "servet": 0.0, "kz": 0.0}
        self.ihlal = []
        self.takas_fark_max = 0.0
        self.takas_fark_gun = 0
        self.takas_fark_ort = []

    def __call__(self, i, gun, d):
        v = self.v
        self.gun += 1
        lots = PF.listele(self.url, self.uid)
        sv = PF.satislar(self.url, self.uid)
        sm = PF.sermaye_listele(self.url, self.uid)
        poz = d["pozlar"]
        # a) acik lotlar
        fark_lot = 0.0
        if len(lots) != len(poz):
            self.ihlal.append(f"{gun}: lot sayisi {len(lots)} != {len(poz)}")
        else:
            db = {int(r.instrument_id): r for r in lots.itertuples()}
            for iid, p in poz.items():
                r = db.get(int(iid))
                if r is None:
                    self.ihlal.append(f"{gun}: {iid} muhasebede yok"); continue
                fark_lot = max(fark_lot, abs(r.quantity - p["adet"]), abs(r.unit_cost_eur - p["maliyet"]))
                if r.purchase_date != p["alis_gun"]:
                    self.ihlal.append(f"{gun}: {iid} alis tarihi {r.purchase_date} != {p['alis_gun']}")
        self.max["lot"] = max(self.max["lot"], fark_lot)
        if fark_lot > 1e-8:
            self.ihlal.append(f"{gun}: lot miktar/maliyet farki {fark_lot:.3g}")
        # b) nakit: muhasebe satis bedelini islem gununde nakde cevirir (takas yok) -> hazir + bekleyen takas
        acik_maliyet = float((lots["quantity"] * lots["unit_cost_eur"]).sum()) if not lots.empty else 0.0
        n = PF.nakit_hesapla(sm, acik_maliyet, sv)
        sim_nakit = d["hazir"] + sum(x[1] for x in d["bekleyen"])
        f_nakit = abs(n["nakit"] - sim_nakit)
        self.max["nakit"] = max(self.max["nakit"], f_nakit)
        if f_nakit > TOL_NAKIT:
            self.ihlal.append(f"{gun}: nakit modul {n['nakit']} != sim {sim_nakit:.4f}")
        # c) toplam servet = nakit + acik pozisyon degeri (o gunun kapanisi)
        deger = sum(float(r.quantity) * float(v.C[i, v.kolon[int(r.instrument_id)]]) for r in lots.itertuples()) if not lots.empty else 0.0
        f_servet = abs(n["nakit"] + deger - d["toplam"])
        self.max["servet"] = max(self.max["servet"], f_servet)
        if f_servet > TOL_NAKIT:
            self.ihlal.append(f"{gun}: servet modul {n['nakit'] + deger:.4f} != sim {d['toplam']:.4f}")
        # d) gerceklesmis K/Z: simulasyonun kapanan islemlerinden bagimsiz hesap
        sat = [x for x in d["islemler"] if x["yon"] == "SAT"]
        if len(sv) != len(sat):
            self.ihlal.append(f"{gun}: satis sayisi {len(sv)} != {len(sat)}")
        beklenen_net = sum((x["fiyat"] - x["alis_fiyat"]) * x["adet"] for x in sat)
        oz = PF.tarih_ozeti(sv)
        f_kz = abs(oz["net"] - beklenen_net)
        self.max["kz"] = max(self.max["kz"], f_kz)
        if f_kz > TOL_SATIS * max(1, len(sat)):
            self.ihlal.append(f"{gun}: gerceklesen net {oz['net']} != {beklenen_net:.4f}")
        if not sv.empty:
            sf = float(((sv["quantity"] * (sv["sell_price_eur"] - sv["buy_price_eur"])) - sv["gross_pl"]).abs().max())
            if sf > TOL_SATIS:
                self.ihlal.append(f"{gun}: satis satiri K/Z yuvarlamasi {sf:.4f}")
        # e) takas bosluğu: muhasebe nakdi, gercekte henuz kullanilamayan (takas bekleyen) tutari da nakit sayar
        takas = sum(x[1] for x in d["bekleyen"])
        self.takas_fark_ort.append(takas / d["toplam"] * 100 if d["toplam"] else 0.0)
        if takas > 0.005:
            self.takas_fark_gun += 1
            self.takas_fark_max = max(self.takas_fark_max, takas)


def calis():
    t0 = time.time()
    etiketler = [x for x in DONEMLER if not os.environ.get("DENETIM_DONEMLER") or x in os.environ["DENETIM_DONEMLER"].split(",")]
    pen = [p for p in SG.pencereler() if p[0] in etiketler]
    fiyat, meta, onceki, n_bol, n_duz = SC.veri_oku()
    v = SM.veri_hazirla(fiyat, meta, onceki)
    del fiyat
    g = SM.gostergeler(v)
    gun_idx = [i for i, d in enumerate(v.dates) if any(b <= d.date() <= e for _, b, e in pen)]
    sk = SM.skorlari_hesapla(v, g, gun_idx, islem=max(1, os.cpu_count() or 1))
    print(f"skorlar hazir ({time.time() - t0:.0f} sn)", flush=True)
    A.sema_kur(SIM)
    satirlar, hepsi_ok, ihlaller = [], True, []
    for var in VARYANTLAR:
        for etiket, bas, bit in pen:
            if var != "temel" and etiket != "2025-01":
                continue
            for y in SM.YONTEMLER:
                e = f"den-{var}-{etiket}-{y}@ornek.test".lower()
                A._calistir(SIM, "delete from app_users where email = %s", (e,))
                A.kayit(SIM, e, "Gizli1234", f"Denetim {var} {etiket} {y}")
                uid = int(A._calistir(SIM, "select id from app_users where email = %s", (e,), "bir")["id"])
                den = Denetci(v, SIM, uid)
                sim = SM.simule_et(v, g, sk, y, bas, bit, SIM, uid, secenek=SG.VARYANTLAR[var][0], gun_sonu=den)
                if sim is None:
                    continue
                o = SM.olcutler(sim["egri"], sim["islemler"])
                sonuc = "TAMAM" if not den.ihlal else f"HATA ({len(den.ihlal)})"
                hepsi_ok &= not den.ihlal
                ihlaller += [f"{var} {etiket} {y}: {x}" for x in den.ihlal[:3]]
                satirlar.append([var, etiket, SM.YONTEMLER[y].split(" (")[0], den.gun, o["alim"] + o["satis"], SC.tr(den.max["lot"], 8), SC.tr(den.max["nakit"], 4), SC.tr(den.max["servet"], 4), SC.tr(den.max["kz"], 4),
                                 den.takas_fark_gun, SC.tr(den.takas_fark_max), SC.tr(float(np.mean(den.takas_fark_ort)), 1) + "%", sonuc])
                print(satirlar[-1], flush=True)
                A._calistir(SIM, "delete from app_users where id = %s", (uid,))
    m = ["# Portföyüm muhasebe denetimi (gerçek fiyatlarla, gün gün)", "",
         "Simülasyonun her işlemi Portföyüm muhasebe modülünden (ekle / sat / sermaye_ekle) geçirildi. Her günün sonunda modülün çıktıları (açık lotlar, nakit, toplam servet, gerçekleşmiş K/Z, satış sayısı) simülasyonun kendi hesabıyla karşılaştırıldı.", "",
         f"Genel sonuç: {'TÜM GÜNLER VE KOŞULLAR TAMAM' if hepsi_ok else 'FARK BULUNDU (aşağıya bakın)'}. Süre {(time.time() - t0) / 60:.0f} dk.", "",
         SC.tablo(["Varyant", "Dönem", "Yöntem", "Denetlenen gün", "İşlem", "Maks. lot farkı", "Maks. nakit farkı (EUR)", "Maks. servet farkı (EUR)", "Maks. gerçekleşmiş K/Z farkı (EUR)", "Takas bekleyen gün", "Maks. takas bekleyen (EUR)", "Ort. takas bekleyen / servet", "Sonuç"], satirlar),
         "Toleranslar: nakit ve servet için 0,0061 EUR (modül 2 ondalığa yuvarlar); gerçekleşmiş K/Z için satış başına 0,0051 EUR.", "",
         "## Takas boşluğu", "",
         "Portföyüm modülü satış bedelini işlem gününde nakde çevirir (takas/valör gecikmesini modellemez). Simülasyonda hisse, ETF, ETC ve tahvil satışlarının bedeli 2 iş günü sonra kullanılabilir. 'Takas bekleyen gün' sütunu, muhasebenin nakdi gerçekte henüz kullanılamayan tutarı da içerdiği günleri; sonraki iki sütun bu tutarın büyüklüğünü gösterir. Bu fark bir hesap hatası değil, modülün tasarım sınırıdır.", ""]
    if ihlaller:
        m += ["## Bulunan farklar (ilk örnekler)", ""] + [f"- {x}" for x in ihlaller[:40]] + [""]
    os.makedirs(CIKTI, exist_ok=True)
    with open(os.path.join(CIKTI, "muhasebe_denetim.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(m))
    print("\n".join(m), flush=True)
    return hepsi_ok


if __name__ == "__main__":
    raise SystemExit(0 if calis() else 1)

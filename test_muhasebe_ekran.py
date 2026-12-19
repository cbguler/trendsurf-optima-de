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
        sid = PF.ekle(DSN, uid, r.choice(iids), float(q), float(c), t)
        lotlar[sid] = [D(repr(float(q))), D(repr(float(c))), t]
    elif p < 0.8:
        sid = r.choice(list(lotlar))
        q0, c0, t0 = lotlar[sid]
        q = q0 if r.random() < 0.4 else (q0 * D(r.randint(1, 99)) / D(100)).quantize(D("0.00000001")) or q0
        t = t0 + dt.timedelta(days=r.randint(0, (BUGUN - t0).days))
        f = D(r.randint(1, 2 * 10 ** 6)) / D(10 ** r.choice([2, 4]))
        kom = D(r.randint(0, 400)) / D(100)
        ver = D(r.randint(0, 600)) / D(100)
        res = PF.sat(DSN, uid, sid, float(q), float(f), t, float(kom), float(ver), "", kimlik=kimlik)
        assert res["ok"], res
        s_q = min(q, q0)
        fq, fc = D(repr(float(f))), c0
        satis_sayisi += 1
        brut += (fq - fc) * s_q
        kom_t += kom
        ver_t += ver
        net += (fq - fc) * s_q - kom - ver
        alis_s += s_q * fc
        gelir += s_q * fq - kom - ver
        kalan = q0 - s_q
        if kalan <= D("1e-9"):
            del lotlar[sid]
        else:
            lotlar[sid][0] = kalan
    else:
        tip = r.choice(["DEPOSIT", "DEPOSIT", "WITHDRAWAL"])
        v_ = D(r.randint(100, 2000000)) / D(100)
        PF.sermaye_ekle(DSN, uid, tip, float(v_), YIL_BASI + dt.timedelta(days=r.randint(0, max(0, (BUGUN - YIL_BASI).days))))
        if tip == "DEPOSIT":
            yat += v_
        else:
            cek += v_
acik = sum((l[0] * l[1] for l in lotlar.values()), D(0))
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
A._calistir(DSN, "delete from app_users where email = %s", ("ekran-den@ornek.test",))
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

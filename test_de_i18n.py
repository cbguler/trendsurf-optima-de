"""Faz 1 ekran - cok dilli metin ve bicim testleri (ag, veritabani ve Streamlit gerekmez)."""
import datetime as dt
import re

import de_i18n as I

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


ok(I.eksik_ceviri() == [], f"her metin uc dilde dolu: {I.eksik_ceviri()[:3]}")
# yer tutucular dillerde ayni olmali
sorun = []
for k, m in I.METIN.items():
    kume = {d: set(re.findall(r"\{(\w+)\}", m[d])) for d in I.DILLER}
    if len({frozenset(v) for v in kume.values()}) != 1:
        sorun.append(k)
ok(not sorun, f"yer tutucular ({{n}}, {{total}} ...) uc dilde ayni: {sorun}")
ok(I.t("rows_shown", "de", n=3, total=9) == "3 Aktien angezeigt (gesamt 9)", "yer tutucu doldurma")
ok(I.t("yok_boyle_bir_anahtar", "de") == "yok_boyle_bir_anahtar", "eksik anahtar kendisine duser")
ok(I.t("page_stocks", "fr") == "Hisseler", "bilinmeyen dil Turkceye duser")
ok(I.sayi(1234567.891, 2, "tr") == "1.234.567,89" and I.sayi(1234567.891, 2, "de") == "1.234.567,89" and I.sayi(1234567.891, 2, "en") == "1,234,567.89", "sayi bicimi: tr/de nokta-virgul, en virgul-nokta")
ok(I.sayi(-1234.5, 1, "de") == "-1.234,5" and I.sayi(-0.004, 2, "en") == "0.00", "negatif sayi; yuvarlayinca sifir olanda eksi yok")
ok(I.sayi(None) == "" and I.sayi(float("nan"), 2, "en") == "", "bos deger bos metin")
ok(I.yuzde(1.234, 2, "tr") == "+1,23" and I.yuzde(-3.5, 1, "en") == "-3.5" and I.yuzde(0.001, 2, "de") == "0,00", "yuzde isareti")
ok(I.tarih("2026-12-09", "tr") == "09.12.2026" and I.tarih(dt.date(2026, 12, 9), "de") == "09.12.2026" and I.tarih(dt.date(2026, 12, 9), "en") == "2026-12-09", "tarih bicimi")
ok(I.tarih(None) == "", "bos tarih")
def _hata(m, d):
    try:
        raise RuntimeError(m)
    except Exception:
        return I.t("acc_err_db", d)


ok(all(_hata("ERROR: Your account or project has exceeded the quota.", d) == I.METIN["acc_err_quota"][d] for d in I.DILLER), "Neon kotasi doluyken uc dilde kota mesaji")
ok(all(_hata("timeout expired", d) == I.METIN["acc_err_db"][d] for d in I.DILLER) and I.t("acc_err_db", "tr") == I.METIN["acc_err_db"]["tr"], "baska baglanti hatasinda genel mesaj")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

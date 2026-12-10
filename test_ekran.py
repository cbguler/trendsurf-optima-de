"""Faz 1 ekran - butunlesik test (yerel Postgres + sentetik veri gerekir). Ortam degiskeni EKRAN_TEST_DSN yoksa ATLANIR.
Kurulum: ekran_test_verisi.py ile sentetik veriyi yukleyin, sonra EKRAN_TEST_DSN=<dsn> python test_ekran.py"""
import os
import sys

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)

import de_veri as V
from streamlit.testing.v1 import AppTest

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


o = V.ozet(DSN)
ok(o["hisse"] > 0 and o["guvenilir"] <= o["fiyatli_hisse"], f"ozet tutarli: {o['hisse']} hisse, {o['guvenilir']} guvenilir")
h = V.hisseler(DSN)
ok(len(h) == o["fiyatli_hisse"], "hisse listesi satir sayisi ozetle ayni")
ok(h["reliable"].sum() == o["guvenilir"], "guvenilir sayisi ozetle ayni")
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
    for sayfa in ("home", "stocks", "funds", "fx", "health", "help"):
        at = AppTest.from_file("app.py", default_timeout=60)
        at.session_state["dil"] = dil
        at.run()
        at.sidebar.radio[0].set_value(sayfa).run()
        ok(not at.exception and len(at.title) == 1, f"sayfa {dil}/{sayfa} hatasiz acilir")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

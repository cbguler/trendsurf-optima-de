import glob
import re
import sys

import neon_kota as N

s = []


def ok(k, ad):
    s.append(bool(k)); print("TAMAM " if k else "HATA  ", ad)


class B:
    def close(self): pass


def hata(m):
    def f(u): raise RuntimeError(m)
    return f


ok(N.yokla("x", hata('connection to server failed: ERROR:  Your account or project has exceeded the quota. Upgrade your plan to increase limits.')), "kota mesaji: atlanir")
ok(not N.yokla("x", hata("password authentication failed")), "sifre hatasi: atlanmaz, is hata verir")
ok(not N.yokla("x", hata("timeout expired")), "zaman asimi: atlanmaz")
ok(not N.yokla("x", lambda u: B()), "baglanti var: is calisir")
for f in "haber_izle fiyat_yukle fx_yukle kripto_yukle skor_hesapla kiyas_izle arz_deger_hesapla halka_arz_yukle temettu_takvim temel_yukle edgar_yukle".split():
    m = open(f".github/workflows/{f}.yml", encoding="utf-8").read()
    adim = [a for a in re.split(r"\n      - ", m.split("steps:")[1]) if "NEON_DB_URL" in a and "neon_kota.py" not in a]
    ok("run: python neon_kota.py" in m and adim and all("steps.kota.outputs.dolu" in a for a in adim), f"{f}: veritabani adimlari kota kosullu ({len(adim)})")
ok("neon_kota" not in open(".github/workflows/aylik_temizlik.yml", encoding="utf-8").read(), "aylik temizlik sessizce atlanmaz")
print(f"{sum(s)}/{len(s)} TAMAM"); sys.exit(0 if all(s) else 1)

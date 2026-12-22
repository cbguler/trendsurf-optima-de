"""de_yorum testleri: hesap Turkiye _grafik_teknik_analiz ile ayni veride birebir ayni; metin 3 dilde eksiksiz, sayilar uydurulmaz."""
import ast
import os

import numpy as np
import pandas as pd

import de_yorum as Y

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


def seri(n, tohum, baslangic=100.0, vol=True, kucuk=1.0):
    r = np.random.default_rng(tohum)
    c = baslangic * np.exp(np.cumsum(r.normal(0.001, 0.03, n))) * kucuk
    o = c * (1 + r.normal(0, 0.01, n))
    h = np.maximum(o, c) * (1 + abs(r.normal(0, 0.012, n)))
    l = np.minimum(o, c) * (1 - abs(r.normal(0, 0.012, n)))
    return pd.DataFrame({"d": pd.date_range("2026-01-01", periods=n).date, "open": o, "high": h, "low": l, "close": c,
                         "volume": r.integers(1000, 90000, n).astype(float) if vol else np.zeros(n)})


# 1) Turkiye ile birebir ayni hesap
tr_yol = "/home/claude/trendsurf-optima/app.py"
tr_fn = None
if os.path.exists(tr_yol):
    src = open(tr_yol, encoding="utf-8").read()
    agac = ast.parse(src)
    for dugum in agac.body:
        if isinstance(dugum, ast.FunctionDef) and dugum.name == "_grafik_teknik_analiz":
            ns = {"pd": pd}
            exec(compile(ast.Module([dugum], []), tr_yol, "exec"), ns)
            tr_fn = ns["_grafik_teknik_analiz"]
if tr_fn:
    esit = True
    for n, tohum in ((200, 1), (90, 2), (45, 3), (30, 4), (400, 5), (120, 6)):
        df = seri(n, tohum)
        h = Y.hazirla(df)
        a, b = Y.analiz(h), tr_fn(h)
        esit &= (repr(a) == repr(b))
    ok(esit, "analiz: Turkiye _grafik_teknik_analiz ile 6 rastgele seride birebir ayni")
else:
    print("(Turkiye deposu yok: karsilastirma atlandi)")

# 2) yetersiz veri
ok(Y.analiz(Y.hazirla(seri(15, 1))) == {} and "20" in Y.yorum({}, "X", "tr"), "20 gunden az veri: bos analiz ve mesaj")
ok(all(Y.M[d]["yetersiz"] for d in ("tr", "de", "en")) and set(Y.M["tr"]) == set(Y.M["de"]) == set(Y.M["en"]), "uc dilde ayni anahtarlar")

# 3) metin: her dil, yukselen/dusen, MA50 var/yok, hacim var/yok
def kontrol(df, dil, ad="Beispiel"):
    t = Y.analiz(Y.hazirla(df))
    m = Y.yorum(t, ad, dil, "EUR")
    return t, m


for dil in ("tr", "de", "en"):
    for n, tohum, vol in ((200, 1, True), (200, 7, True), (45, 3, True), (200, 8, False)):
        t, m = kontrol(seri(n, tohum, vol=vol), dil)
        bos_yer_tutucu = "{" in m or "}" in m
        ok(t and not bos_yer_tutucu and m.count("|---|---|---|") == 1 and "EUR" in m and "Beispiel" in m, f"metin {dil} n={n} tohum={tohum} hacim={vol}: yer tutucu kalmadi, tablo ve birim var")
t, m = kontrol(seri(200, 1), "de")
ok("Hauptwiderstand" in m and "Aufwärtstrend" in m or "Abwärtstrend" in m, "de metni Almanca")
t, m = kontrol(seri(200, 1), "en")
ok("Main resistance" in m and "not investment advice" in m, "en metni Ingilizce, uyari var")

# 4) sayilar: metindeki fiyatlar analizden gelir (uydurma yok); kucuk fiyatlar anlamli basamakla
df = seri(200, 1, kucuk=0.00003)
t = Y.analiz(Y.hazirla(df))
m = Y.yorum(t, "Beam", "tr")
ok(Y.fiyat_bicim(t["son_fiyat"], "tr") in m and "0,00 EUR" not in m, f"kucuk fiyat (0,00x) anlamli basamakla yazilir ({Y.fiyat_bicim(t['son_fiyat'], 'tr')})")
ok(Y.fiyat_bicim(1234.6, "tr") == "1.235" and Y.fiyat_bicim(1234.6, "en") == "1,235" and Y.fiyat_bicim(12.3456, "de") == "12,35" and Y.fiyat_bicim(0.0033, "tr") == "0,003300", "fiyat bicimi dile ve buyukluge gore")
ok(Y.tarih_uzun("2026-05-21", "tr") == "21 Mayıs 2026" and Y.tarih_uzun("2026-05-21", "de") == "21. Mai 2026" and Y.tarih_uzun("2026-05-21", "en") == "21 May 2026", "uzun tarih her dilde")

# 5) dilimleme
h = Y.hazirla(seri(300, 2))
d, g = Y.dilimle(h, gun=90)
ok(g == 90 and d.index[-1] == h.index[-1] and (d.index[-1] - d.index[0]).days <= 90, "dilimle: son 90 takvim gunu")
d2, g2 = Y.dilimle(h, bas=h.index[100], bit=h.index[160])
ok(len(d2) == 61 and g2 == 60, "dilimle: gorunen aralik (bas/bit)")
d3, g3 = Y.dilimle(h, bas=h.index[100], bit=h.index[102], gun=90)
ok(g3 == 90, "dilimle: cok dar aralik (<5 satir) gun'e duser")

# 6) hazirla: High/Low/Volume yoksa kapanisa duser
mini = pd.DataFrame({"d": pd.date_range("2026-01-01", periods=60).date, "close": np.linspace(10, 20, 60)})
hm = Y.hazirla(mini)
ok(list(hm.columns) == ["Close", "High", "Low", "Volume"] and (hm["High"] == hm["Close"]).all() and Y.analiz(hm), "hazirla: yalniz kapanisla da analiz yapilir")

# 7) metin gercekle celismez: tepe dipten onceyse 'dipten zirveye' demez; MA50 yalniz dogru taraftaysa destek/direnc; teyit yalniz ortalamalar uyunca
gercek, dort = True, set()
for tohum in range(400):
    t = Y.analiz(Y.hazirla(seri(110, tohum)))
    up, m5 = t["fiyat_ma_ustunde"], t["ma50"]
    zd = t["donem_en_yuksek"]["tarih"] < t["donem_en_dusuk"]["tarih"]
    for dil in ("tr", "de", "en"):
        m = Y.yorum(t, "X", dil, "EUR")
        uyum = (t["ma20_ma50_iliski"] == "MA20_USTUNDE_MA50") == up and (t["son_fiyat"] > m5) == up
        gercek &= ("(MA50) |" in m) == ((m5 < t["son_fiyat"]) == up)
        gercek &= any(x in m for x in ("teyit etmemektedir", "trend noch nicht", "does not confirm")) == (not uyum)
        gercek &= any(x in m for x in ("sonra toparlanmaktadır", "erholt sich seitdem", "recovering since")) == (up and zd)
        gercek &= any(x in m for x in ("sonra gerilemektedir", "gibt seitdem nach", "declining since")) == (not up and not zd)
        gercek &= "{" not in m and ("(MA20) |" in m) == ((t["ana_destek"]["fiyat"] < t["ma20"]) if up else (t["ana_direnc"]["fiyat"] > t["ma20"]))
    dort.add((up, zd, uyum))
ok(gercek and len(dort) >= 6, f"metin tepe/dip sirasi, MA50 tarafi ve teyit ile celismez (400 seri, 3 dil, {len(dort)} durum)")
ok("EKBOLUM\n\n*Bu otomatik" in Y.yorum(t, "X", "tr", "EUR", ek="EKBOLUM"), "ek bolum uyaridan once yazilir")
print(f"{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

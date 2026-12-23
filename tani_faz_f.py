import datetime as dt
import de_canli as DC, uyari_motoru as M
V = [(1, "CS", "SAP", "DE0007164600", "EUR", "SAP.DE", 150.0, 150.0), (2, "ETF", "EUNL", "IE00B4L5Y983", "EUR", "EUNL.DE", 110.0, 110.0), (3, "ETC", "4GLD", "DE000A0S9GB0", "EUR", "4GLD.DE", 110.0, 110.0),
     (4, "CRYPTO", "BTC", "BITVAVO:BTC-EUR", "EUR", None, 70000.0, 70000.0), (6, "FX", "USDEUR", "FXUSDEUR", "EUR", None, 0.86, 0.86), (5, "CS", "RDC", "DE000A3E5D64", "EUR", "YOKBOYLE.DE", 1.0, 1.0)]
s = dt.datetime.now(dt.timezone.utc); print("simdi", s, "borsa acik", M.borsa_acik(s))
for v in V:
    if v[5]: d = DC.yahoo_getir(v[5]); print(v[2], d, "gecikme dk", round((s.timestamp() - d["zaman"]) / 60, 1) if d and d.get("zaman") else None)
print("SONUC", M.fiyatlar(V, s))
h = DC.bitvavo_getir(); print("BTC", h.get("BTC-EUR"), len(h)); import doviz_yukle as DV; print("FX", DV.yahoo_sembol("USDEUR"), DC.yahoo_getir(DV.yahoo_sembol("USDEUR")))

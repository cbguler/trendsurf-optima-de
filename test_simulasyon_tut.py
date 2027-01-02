# -*- coding: utf-8 -*-
"""simulasyon_tut: pencereler ve onceden sabitlenen karar kurali (ag/DB gerektirmez)."""
import datetime as dt

import pandas as pd

import de_optimizasyon as O
import simulasyon_tut as T

S_ = []


def ok(k, ad):
    S_.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


p6, p12 = T.pencereler(6), T.pencereler(12)
ok(len(p6) == 39 and len(p12) == 33 and p12[0] == (12, "2023-05", dt.date(2023, 5, 1), dt.date(2024, 4, 30)) and p12[-1][3] == dt.date(2026, 12, 31), "pencereler: 6 ay 39, 12 ay 33; son pencere veriyle biter")


def tablo(f6, f12, haric=1.0):
    """f6/f12: {yontem: pencere sirasi -> getiri}"""
    r = [{"ayar": "ana", "ay": ay, "pencere": e, "yontem": y, "getiri": float(f(i)), "haric": haric, "mdd": 0, "alim": 5} for ay, pen, g in ((6, p6, f6), (12, p12, f12)) for i, (_, e, _, _) in enumerate(pen) for y, f in g.items()]
    return pd.DataFrame(r)


s = {O.DENGELI: lambda i: 5}
ok(T.karar(tablo({**s, "min_varyans": lambda i: 6}, {**s, "min_varyans": lambda i: 7}))[0] == "min_varyans", "dort kosul saglaninca yontem varsayilan olur")
ok(T.karar(tablo({**s, "min_varyans": lambda i: 4}, {**s, "min_varyans": lambda i: 7}))[0] == O.DENGELI, "6 ayda geride ise sepet kalir")
ok(T.karar(tablo({**s, "min_varyans": lambda i: 6}, {**s, "min_varyans": lambda i: 300 if i < 5 else 1}))[0] == O.DENGELI, "birkac parlak pencere yetmez (%60 kosulu)")
ok(T.karar(tablo({**s, "min_varyans": lambda i: 6}, {**s, "min_varyans": lambda i: 7}, haric=-1))[0] == O.DENGELI, "kazanc tek varliktan geliyorsa sepet kalir")
ok(T.karar(tablo({**s, "min_varyans": lambda i: 6, "trend_risk": lambda i: 6}, {**s, "min_varyans": lambda i: 7, "trend_risk": lambda i: 9}))[0] == "trend_risk", "birden cok gecerse 12 ay ortalamasi yuksek olan")
print(f"{sum(S_)}/{len(S_)} TAMAM")
raise SystemExit(0 if all(S_) else 1)

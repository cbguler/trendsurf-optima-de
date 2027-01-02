import datetime as dt
import sys

import xetra_takvim as X

S = []
D = dt.date


def ok(k, ad):
    S.append(bool(k)); print("TAMAM " if k else "HATA  ", ad)


ok([X.paskalya(y) for y in (2024, 2025, 2026, 2027, 2028)] == [D(2024, 3, 31), D(2025, 4, 20), D(2026, 4, 5), D(2027, 3, 28), D(2028, 4, 16)], "Paskalya tarihleri")
ok(X.hafta_ici_tatiller(D(2026, 1, 1), D(2026, 12, 31)) == [D(2026, 1, 1), D(2026, 4, 3), D(2026, 4, 6), D(2026, 5, 1), D(2026, 12, 24), D(2026, 12, 25), D(2026, 12, 31)], "2026: borsanin yayimladigi kapali gunlerle ayni")
ok(X.hafta_ici_tatiller(D(2025, 1, 1), D(2025, 12, 31)) == [D(2025, 1, 1), D(2025, 4, 18), D(2025, 4, 21), D(2025, 5, 1), D(2025, 12, 24), D(2025, 12, 25), D(2025, 12, 26), D(2025, 12, 31)], "2025: borsanin yayimladigi kapali gunlerle ayni")
ok(X.onceki_islem_gunu(D(2027, 1, 2)) == D(2026, 12, 30) and X.sonraki_islem_gunu(D(2027, 1, 2)) == D(2027, 1, 4), "2 Ocak 2027: son islem 30 Aralik, sonraki 4 Ocak")
ok(X.islem_gunu_mu(D(2026, 12, 30)) and not X.islem_gunu_mu(D(2026, 12, 27)) and X.islem_gunu_mu(D(2026, 10, 3)) is False, "kisa seans acik; hafta sonu kapali")
print(f"{sum(S)}/{len(S)} TAMAM"); sys.exit(0 if all(S) else 1)

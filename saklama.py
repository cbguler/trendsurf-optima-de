"""Faz 1 - veri saklama kurali (Bahri karari, 10.12.2026): 10 yillik veri tutulur; her yeni yila girerken en eski yil silinir.
Yil Y'de tutulan veri: tarih >= (Y-10)-01-01. Ornek: 2026'da 2016-01-01'den itibaren; 01.01.2027'de 2016 silinir.
Yil icinde pencere 10'dan 11 takvim yilina buyur (yil basinda 10 tam yil, yil sonunda 11)."""
import datetime as dt

SAKLAMA_YIL = 10


def kesim_tarihi(bugun, yil=SAKLAMA_YIL):
    """Bu tarihten (dahil) onceki veriler saklanmaz."""
    return dt.date(bugun.year - yil, 1, 1)

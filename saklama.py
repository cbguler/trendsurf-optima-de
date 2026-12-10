"""Faz 1 - veri saklama kurali (Bahri karari, 10.12.2026): tam 10 yillik pencere, AYLIK takip.
Her ayin 1'inde (zamanlanmis calisma gecikse de ayni ay icinde sonuc ayni) (yil-10) yilinin ayni ayinin 1'inden onceki her sey silinir.
Ornek: 01.01.2027'de 2017-01-01'den onceki (Aralik 2016) silinir; 01.02.2027'de Ocak 2017 silinir. Her ay tam bir ay silinir.
Pencere hep 10 yil + icinde bulunulan ay kadardir."""
import datetime as dt

SAKLAMA_YIL = 10


def kesim_tarihi(bugun, yil=SAKLAMA_YIL):
    """Bu tarihten (dahil) onceki veriler saklanmaz: (yil - 10) yilinin bugunun ayindaki 1'i."""
    return dt.date(bugun.year - yil, bugun.month, 1)

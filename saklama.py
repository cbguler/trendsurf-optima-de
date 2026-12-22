"""Veri saklama kurali: tam 5 yillik pencere, AYLIK takip (Bahri karari, 21-22.12.2026; onceki kural 10 yildi, 10.12.2026).
Her ayin 1'inde (zamanlanmis calisma gecikse de ayni ay icinde sonuc ayni) (yil-5) yilinin ayni ayinin 1'inden onceki her sey silinir.
Ornek: 01.01.2027'de 2022-01-01'den onceki silinir; 01.02.2027'de Ocak 2022 silinir. Her ay tam bir ay silinir.
Pencere hep 5 yil + icinde bulunulan ay kadardir."""
import datetime as dt

SAKLAMA_YIL = 5


def kesim_tarihi(bugun, yil=SAKLAMA_YIL):
    """Bu tarihten (dahil) onceki veriler saklanmaz: (yil - SAKLAMA_YIL) yilinin bugunun ayindaki 1'i."""
    return dt.date(bugun.year - yil, bugun.month, 1)


# Silinen fiyat satirlari sayilir: Optima skorundaki yas kademesi (260/520/780 islem gunu) ve simulasyon, enstrumanin GERCEK gecmis uzunlugunu bilmeye devam eder.
SILINEN_SQL = """create table if not exists prices_silinen (instrument_id integer primary key, adet integer not null, ilk date not null);
alter table prices_silinen enable row level security;"""


def silinen_adet(cur):
    """{instrument_id: saklama kuraliyla silinmis fiyat satiri sayisi}; tablo henuz yoksa bos."""
    cur.execute("select to_regclass('prices_silinen') is not null")
    if not cur.fetchone()[0]:
        return {}
    cur.execute("select instrument_id, adet from prices_silinen")
    return {int(i): int(n) for i, n in cur.fetchall()}

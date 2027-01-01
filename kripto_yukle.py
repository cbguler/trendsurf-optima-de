# -*- coding: utf-8 -*-
"""Faz 1 - Kripto: Bitvavo EUR gunluk mumlarini Neon'a yazar (instruments tur 'CRYPTO' + prices).

Kaynak: Bitvavo halka acik REST API (/markets, /assets, /{market}/candles?interval=1d). Anahtar gerekmez.
Kurallar (Bahri'nin kararlari, 11.12.2026):
  * Yalniz Bitvavo'nun KENDI EUR cifti kullanilir; baska para biriminden capraz/sentetik fiyat uretilmez.
  * Stabil (EURC, USDC, ...) ve altin tokenlari (PAXG, XAUT) evrene alinmaz (Turkiye'deki TR_HARIC_KRIPTO karsiligi).
  * Yalniz KAPANMIS UTC gunleri yazilir (bugunun yarim mumu atilir).
  * prices.close = EUR kapanis; prices.volume = EUR cirosu (taban hacim x kapanis, yuvarlanmis) - bigint'e sigmasi icin.
  * Gecmis en fazla GECMIS_GUN (1100) gun tutulur (skor en fazla 780 gunluk yas kademesine bakar; Neon 1 GB siniri).
  * Evren degisimi: pazar artik islemde degilse listed=false; evren_yukle.py CRYPTO satirlarina DOKUNMAZ.
  * Sicrama denetimi YALNIZ RAPORLANIR, veri silinmez/duzeltilmez (karar Bahri'nin).
Calistirma: YAZ=1 ise yazar, aksi halde yalniz rapor. PILOT=N ilk N pazar. NEON_DB_URL ortam degiskeni (rapor icin de okuma yapar)."""
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

TABAN = "https://api.bitvavo.com/v2"
UA = {"User-Agent": "Mozilla/5.0 (TrendSurfOptimaDE)"}
STABIL = {"USDT", "USDC", "DAI", "EURC", "EURT", "TUSD", "PYUSD", "USDG", "FDUSD", "USDE", "USD1", "RLUSD", "EURQ", "EURI", "AEUR"}
ALTIN = {"PAXG", "XAUT"}
PARA_ON_EK = ("EUR", "USD")        # EUROP, EURCV, USDCV gibi yeni para tokenlari listeye yazilmasa da elenir (1.01.2027: EUROP butce onerisine girmisti)
GECMIS_GUN = 1100
ID_TABAN = 2_000_000_000          # Xetra kimlikleriyle cakismasin; prices.instrument_id integer (en fazla 2.147.483.647)
ISIN_ON_EK = "BITVAVO:"
SICRAMA_YUKARI, SICRAMA_ASAGI = 3.0, -0.75     # tek gunluk getiri (+%300 / -%75)
GERI_DONUS_ORANI = 0.5                          # sicramanin en az yarisi 2 gun icinde geri alinirsa 'ani sicrama'


def evrene_girer(base, quote, status):
    return quote == "EUR" and status == "trading" and base not in STABIL and not base.startswith(PARA_ON_EK) and base not in ALTIN


def isin_of(market):
    return ISIN_ON_EK + market


def kapali_gunler(mumlar, bugun_utc):
    """[(tarih, kapanis, eur_ciro)] yalniz bugun_utc'den ONCEKI gunler, tarihe gore artan; kapanis <= 0 olanlar atilir."""
    cikti = {}
    for m in mumlar:
        g = dt.datetime.fromtimestamp(int(m[0]) / 1000, dt.timezone.utc).date()
        if g >= bugun_utc:
            continue
        kapanis = float(m[4])
        if kapanis <= 0:
            continue
        cikti[g] = (g, kapanis, round(float(m[5]) * kapanis))
    return [cikti[g] for g in sorted(cikti)]


def gunici_gunler(mumlar, bugun_utc):
    """[(tarih, o_bp, h_bp, l_bp)] yalniz bugun_utc'den ONCEKI gunler (kapali_gunler ile ayni gun kumesi); de_gunici.kodla ile kodlanir."""
    import de_gunici as GI
    cikti = {}
    for m in mumlar:
        g = dt.datetime.fromtimestamp(int(m[0]) / 1000, dt.timezone.utc).date()
        if g >= bugun_utc or float(m[4]) <= 0:
            continue
        kod = GI.kodla(float(m[4]), float(m[1]), float(m[2]), float(m[3]))
        if kod is not None:
            cikti[g] = (g,) + kod
    return [cikti[g] for g in sorted(cikti)]


def sicramalar(satirlar):
    """Tek gunluk buyuk hareketler: [(tarih, getiri, ani)] - ani=True: hareketin yarisindan fazlasi 2 gun icinde geri alindi.
    Geri donusun kendisi (ayni sicramanin ikinci yarisi) ayrica listelenmez."""
    sonuc, atla = [], -1
    for i in range(1, len(satirlar)):
        if i <= atla:
            continue
        onceki, bu = satirlar[i - 1][1], satirlar[i][1]
        r = bu / onceki - 1
        if r > SICRAMA_YUKARI or r < SICRAMA_ASAGI:
            ani = False
            for j in (i + 1, i + 2):
                if j < len(satirlar):
                    # hareketin (log olcekte) yarisindan fazlasi geri alindiysa ani sicrama
                    if abs(math.log(satirlar[j][1] / onceki)) < (1 - GERI_DONUS_ORANI) * abs(math.log(bu / onceki)):
                        ani = True
                        atla = j
                        break
            sonuc.append((satirlar[i][0], r, ani))
    return sonuc


def yeni_idler(mevcut_isin_id, isinler, en_buyuk):
    """Yeni isin'lere ardisik kimlik: en_buyuk (mevcut en buyuk CRYPTO kimligi, yoksa ID_TABAN-1) + 1 ..."""
    atama, n = {}, max(en_buyuk, ID_TABAN - 1)
    for isin in sorted(isinler):
        if isin in mevcut_isin_id:
            continue
        n += 1
        atama[isin] = n
    return atama


def get(yol, tekrar=4):
    for i in range(tekrar):
        try:
            with urllib.request.urlopen(urllib.request.Request(TABAN + yol, headers=UA), timeout=30) as r:
                return json.loads(r.read()), int(r.headers.get("bitvavo-ratelimit-remaining", "1000"))
        except urllib.error.HTTPError as e:
            time.sleep(20 if e.code == 429 else 2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None, 0


def mumlari_cek(market, son_gun, bugun_utc):
    """son_gun None ise tam gecmis (GECMIS_GUN ile sinirli), degilse son_gun'den bu yana (en az 10 gun ust uste) mumlar."""
    if son_gun is None:
        hedef = GECMIS_GUN + 1
    else:
        hedef = min(1000, (bugun_utc - son_gun).days + 10)
    hepsi, bitis = [], None
    while len(hepsi) < hedef:
        limit = min(1000, hedef - len(hepsi))
        d, kalan = get(f"/{market}/candles?interval=1d&limit={limit}" + (f"&end={bitis}" if bitis else ""))
        if kalan < 80:
            time.sleep(30)
        if not d or isinstance(d, dict):
            break
        hepsi += d
        if len(d) < limit:
            break
        bitis = d[-1][0] - 1
        time.sleep(0.15)
    return hepsi


SEMA_SQL = """
alter table instruments drop constraint if exists instruments_instrument_type_check;
alter table instruments add constraint instruments_instrument_type_check
    check (instrument_type in ('CS','ETF','ETC','ETN','CRYPTO','FX'));
"""


def main():
    import psycopg2
    from psycopg2.extras import execute_values
    url = os.environ.get("NEON_DB_URL", "").strip()
    if not url:
        print("HATA: NEON_DB_URL tanimli degil"); sys.exit(1)
    yaz = os.environ.get("YAZ", "0") == "1"
    pilot = int(os.environ.get("PILOT", "0") or 0)
    bugun_utc = dt.datetime.now(dt.timezone.utc).date()
    print(f"Mod: {'YAZ' if yaz else 'YALNIZ RAPOR'}; pilot={pilot}; bugun (UTC) {bugun_utc}")
    marketler, _ = get("/markets")
    varliklar, _ = get("/assets")
    if not marketler:
        print("HATA: /markets alinamadi"); sys.exit(1)
    ad = {a["symbol"]: a.get("name") or a["symbol"] for a in (varliklar or [])}
    evren = sorted((m["market"], m["base"]) for m in marketler if evrene_girer(m["base"], m["quote"], m["status"]))
    if pilot:
        evren = evren[:pilot]
    print(f"Evren (EUR, islemde, stabil/altin haric): {len(evren)}")
    conn = psycopg2.connect(url, connect_timeout=30)
    cur = conn.cursor()
    cur.execute("select to_regclass('instruments') is not null and to_regclass('prices') is not null")
    if not cur.fetchone()[0]:
        print("HATA: instruments/prices tablolari yok (once evren_yukle ve fiyat_yukle)"); sys.exit(1)
    cur.execute("select isin, instrument_id from instruments where instrument_type = 'CRYPTO'")
    mevcut = dict(cur.fetchall())
    cur.execute("select coalesce(max(instrument_id), 0) from instruments where instrument_id >= %s", (ID_TABAN,))
    en_buyuk = cur.fetchone()[0]
    atama = yeni_idler(mevcut, [isin_of(m) for m, _ in evren], en_buyuk)
    idler = {**mevcut, **atama}
    cur.execute("select instrument_id, max(d) from prices where instrument_id >= %s group by 1", (ID_TABAN,))
    son = dict(cur.fetchall())
    print(f"Mevcut CRYPTO: {len(mevcut)}, yeni: {len(atama)}")
    t0 = time.time()
    satir_say, sorunlu, ani, kalici, kisa = 0, [], [], [], []
    yazilacak, gunici_kayit = [], {}
    for market, base in evren:
        iid = idler[isin_of(market)]
        mumlar = mumlari_cek(market, son.get(iid), bugun_utc)
        satirlar = kapali_gunler(mumlar, bugun_utc)
        if son.get(iid):
            satirlar = [s for s in satirlar if s[0] >= son[iid] - dt.timedelta(days=9)]   # son 10 gunu yeniden yaz (duzeltmeler)
        if not satirlar:
            sorunlu.append(market); continue
        if son.get(iid) is None and len(satirlar) < 30:
            kisa.append((market, len(satirlar)))
        if son.get(iid) is None:
            for g, r, a in sicramalar(satirlar):
                (ani if a else kalici).append((market, str(g), round(r, 2)))
        satir_say += len(satirlar)
        yazilacak.append((market, base, iid, satirlar))
        gi = gunici_gunler(mumlar, bugun_utc)
        gunici_kayit[iid] = [x for x in gi if x[0] >= son[iid] - dt.timedelta(days=9)] if son.get(iid) else gi
    print(f"Mum cekme: {time.time() - t0:.0f} sn; yazilacak pazar {len(yazilacak)}, satir {satir_say}; mumu olmayan {len(sorunlu)}: {sorunlu[:10]}")
    print(f"Yeni pazarlardan 30 gunden kisa gecmisli: {len(kisa)} {kisa[:8]}")
    print(f"Sicrama (+%300/-%75): ani (geri alinan) {len(ani)}: {ani[:12]}; kalici {len(kalici)}: {kalici[:12]}")
    cur.execute("select pg_database_size(current_database())/1048576.0")
    print(f"Veritabani simdi {cur.fetchone()[0]:.0f} MB (sinir 1024); tahmini ek yazim ~{satir_say * 48 / 1048576:.0f} MB")
    if not yaz:
        print("YALNIZ RAPOR: veritabanina yazilmadi (YAZ=1 ile yazilir)")
        return
    cur.execute(SEMA_SQL)
    bugun = dt.date.today()
    kayit = [(iid, isin_of(market), base, ad.get(base, base), "CRYPTO", "trading", "EUR", bugun, bugun)
             for market, base, iid, _ in yazilacak]
    execute_values(cur, "insert into instruments (instrument_id, isin, mnemonic, name, instrument_type, status, currency, first_seen, last_seen) "
                        "values %s on conflict (instrument_id) do update set name = excluded.name, status = 'trading', listed = true, "
                        "last_seen = excluded.last_seen, updated_at = now()", kayit, page_size=500)
    evren_isin = {isin_of(m) for m, _ in evren}
    if not pilot:   # evrenden dusenler (islemde degil, stabil listesine girdi vb.) listeden cikarilir
        cikan = [iid for isin, iid in mevcut.items() if isin not in evren_isin]
        if cikan:
            cur.execute("update instruments set listed = false, status = 'delisted', updated_at = now() where instrument_id = any(%s)", (cikan,))
            print(f"Listeden cikarilan CRYPTO: {len(cikan)}")
    for market, base, iid, satirlar in yazilacak:
        execute_values(cur, "insert into prices (instrument_id, d, close, volume) values %s "
                            "on conflict (instrument_id, d) do update set close = excluded.close, volume = excluded.volume",
                       [(iid, g, k, c) for g, k, c in satirlar], page_size=1000)
    conn.commit()
    try:        # gun ici veri YAN ISLEVDIR: hata fiyat yuklemesini bozmaz
        import de_gunici as GI
        cur.execute(GI.SEMA_SQL)
        print("Gun ici (acilis/yuksek/dusuk) yazilan enstruman-yil:", GI.toplu_yaz(cur, gunici_kayit))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("UYARI: gun ici veri yazilamadi (fiyatlar yazildi):", type(e).__name__, str(e).splitlines()[0][:160])
    cur.execute("select count(*), count(distinct instrument_id), min(d), max(d) from prices where instrument_id >= %s", (ID_TABAN,))
    print("YAZILDI: prices (CRYPTO) satir, pazar, ilk, son:", cur.fetchone())
    cur.execute("select pg_database_size(current_database())/1048576.0")
    print(f"Veritabani {cur.fetchone()[0]:.0f} MB")


if __name__ == "__main__":
    main()

"""Fiyat verisinin KENDI KENDINI denetimi (Bahri, 23.12.2026: "bunu uygulama kendisi check etsin"). fiyat_yukle.py'den hemen sonra calisir.
1) Islem gunleri: son PENCERE_GUN gunde fiyatli enstrumanlarin en az yarisinda fiyat bulunan gunler.
2) Eksik gun: durumu 'ok' olan enstrumanin ilk ve son fiyati arasinda, islem gunu oldugu halde satiri olmayan gun.
3) Eksikler Yahoo'dan yeniden sorulur. Gunluk kapanis artik varsa yazilir (tamamlandi). Yoksa saatlik veriye bakilir: islem varsa 'yahoo_bos' (Yahoo'nun gunluk mumu bos; sonraki gunlerde yeniden denenir),
   islem de yoksa 'islem_yok' (ince varlik; yeniden sorulmaz). Saatlik son fiyat gercek kapanis olmadigi icin `prices` tablosuna YAZILMAZ.
4) Kapsam: son islem gununde bir turun fiyatli enstruman sayisi onceki gunlerin ortancasinin ALARM_ORAN'inin altindaysa alarm. Sonuc Admin Paneli > Veri Sagligi'nda ve alarm varsa yoneticiye her sayfada gorunur.
Gunluklere kisisel bilgi yazilmaz (depo herkese acik)."""
import collections
import datetime as dt
import os
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor

PENCERE_GUN = 45
ALARM_ORAN = 0.85
AZAMI_ISTEK = 500                 # bir calismada en cok bu kadar enstruman yeniden sorulur (en yeni eksikler once)
ETKIN_ESIK = 0.5

SEMA_SQL = """
create table if not exists veri_bosluk (
    instrument_id integer not null, d date not null, durum text not null, kontrol date not null, primary key (instrument_id, d));
create table if not exists veri_denetim (
    zaman timestamptz primary key default now(), son_gun date, islem_gunu integer, eksik integer, sorulan integer, tamamlanan integer, yahoo_bos integer, islem_yok integer, alarm text not null default '');
alter table veri_bosluk enable row level security;
alter table veri_denetim enable row level security;
"""

GUN_SQL = """select p.d, i.instrument_type, count(*) from prices p join instruments i using (instrument_id)
where p.d >= %s and i.instrument_type not in ('CRYPTO', 'FX') group by 1, 2"""

EKSIK_SQL = """select s.instrument_id, s.symbol, i.currency, g.d from price_status s join instruments i using (instrument_id) cross join unnest(%(g)s::date[]) as g(d)
where s.status = 'ok' and i.listed and i.instrument_type not in ('CRYPTO', 'FX') and g.d between s.first_date and s.last_date
  and not exists (select 1 from prices p where p.instrument_id = s.instrument_id and p.d = g.d)
  and not exists (select 1 from veri_bosluk b where b.instrument_id = s.instrument_id and b.d = g.d and (b.durum = 'islem_yok' or b.kontrol = %(b)s))"""


def islem_gunleri(sayim):
    """{(gun, tur): adet} -> sirali islem gunleri (toplami en yuksek gunun yarisindan cok olanlar): tatiller 'eksik' sayilmaz."""
    top = collections.Counter()
    for (g, _t), a in sayim.items():
        top[g] += a
    ust = max(top.values(), default=0)
    return sorted(g for g, a in top.items() if a >= ETKIN_ESIK * ust and ust > 0)


def alarmlar(sayim, gunler, oran=ALARM_ORAN):
    """Son islem gununde kapsami dusen turler: [(tur, son adet, ortanca)]. Karsilastirma icin en az 3 onceki gun gerekir."""
    if len(gunler) < 4:
        return []
    son, once = gunler[-1], gunler[-11:-1]
    s = []
    for tur in sorted({t for _g, t in sayim}):
        ort = statistics.median(sayim.get((g, tur), 0) for g in once)
        a = sayim.get((son, tur), 0)
        if ort >= 20 and a < oran * ort:
            s.append((tur, a, int(ort)))
    return s


def degerlendir(eksik, barlar, saatlik_gunler):
    """Saf karar: eksik gunler, Yahoo'nun simdi verdigi gunluk satirlar {gun: (gun, kapanis, hacim)} ve saatlik verisi olan gunler -> (yazilacak satirlar, {gun: durum})."""
    yaz = [barlar[g] for g in eksik if g in barlar]
    return yaz, {g: "yahoo_bos" if g in saatlik_gunler else "islem_yok" for g in eksik if g not in barlar}


def _sor(is_):
    """(iid, sembol, para, [gunler]) -> (iid, satirlar | None, {gun: durum}, gun ici); ag hatasinda None (yarin yeniden denenir)."""
    import fiyat_yukle as F
    import yahoo_ohlc as Y
    iid, sym, para, gunler, bugun, sonra = is_
    kod, j = F._getir((sym, int(dt.datetime.combine(min(gunler) - dt.timedelta(days=5), dt.time(0), dt.timezone.utc).timestamp())))
    if kod != 200:
        return iid, None, {}, []
    s = F.yahoo_ayristir(j, para, bugun, sonra)
    if s["durum"] != "ok":
        return iid, None, {}, []
    bar = {x[0]: x for x in s["bars"]}
    kalan = [g for g in gunler if g not in bar]
    saat = set()
    if kalan:
        try:
            r = F._oturum().get(Y.CHART.format(sym=sym), params={"range": "3mo", "interval": "1h"}, timeout=(10, 40))
            if r.status_code != 200:
                raise RuntimeError(r.status_code)
            d = Y.saatlikten(r.json(), kalan)
            saat = set() if d is None else set(d["d"])
        except Exception:                              # saatlik sorulamadi: bulunan kapanislar yazilir, kalanlara hukum verilmez
            return iid, [bar[g] for g in gunler if g in bar], {}, [x for x in s["gunici"] if x[0] in set(gunler)]
    yaz, durum = degerlendir(gunler, bar, saat)
    return iid, yaz, durum, [x for x in s["gunici"] if x[0] in set(gunler)]


def calistir(url, bugun=None, sor=_sor, paralel=4):
    import psycopg2
    from psycopg2.extras import execute_values
    from zoneinfo import ZoneInfo
    simdi = dt.datetime.now(ZoneInfo("Europe/Berlin"))
    bugun = bugun or simdi.date()
    conn = psycopg2.connect(url, connect_timeout=30)
    try:
        cur = conn.cursor()
        cur.execute(SEMA_SQL)
        conn.commit()
        cur.execute(GUN_SQL, (bugun - dt.timedelta(days=PENCERE_GUN),))
        sayim = {(g, t): a for g, t, a in cur.fetchall()}
        gunler = islem_gunleri(sayim)
        eksik = collections.defaultdict(list)
        if gunler:
            cur.execute(EKSIK_SQL, {"g": gunler, "b": bugun})
            for iid, sym, para, g in cur.fetchall():
                eksik[(iid, sym, para)].append(g)
        toplam = sum(map(len, eksik.values()))
        isler = [(iid, sym, para, sorted(g), bugun, simdi.time() >= dt.time(17, 45)) for (iid, sym, para), g in sorted(eksik.items(), key=lambda x: (max(x[1]), len(x[1])), reverse=True)][:AZAMI_ISTEK]
        tamam, say, hata = 0, collections.Counter(), 0
        with ThreadPoolExecutor(max_workers=paralel) as ex:
            for b in range(0, len(isler), 100):
                satir, bos, gunici = [], [], {}
                for iid, yaz, durum, gi in ex.map(sor, isler[b:b + 100]):
                    if yaz is None:
                        hata += 1; continue
                    satir += [(iid, x[0], x[1], x[2]) for x in yaz]
                    bos += [(iid, g, d, bugun) for g, d in durum.items()]
                    say.update(durum.values())
                    if gi:
                        gunici[iid] = gi
                if satir:
                    execute_values(cur, "insert into prices (instrument_id, d, close, volume) values %s on conflict do nothing", satir)
                    execute_values(cur, "delete from veri_bosluk b using (values %s) as v(i, d) where b.instrument_id = v.i and b.d = v.d::date", [(x[0], x[1]) for x in satir])
                    tamam += len(satir)
                if bos:
                    execute_values(cur, "insert into veri_bosluk (instrument_id, d, durum, kontrol) values %s on conflict (instrument_id, d) do update set durum = excluded.durum, kontrol = excluded.kontrol", bos)
                conn.commit()
                if gunici:
                    try:
                        import de_gunici as GI
                        GI.toplu_yaz(cur, gunici); conn.commit()
                    except Exception as e:
                        conn.rollback(); print("UYARI: gun ici veri yazilamadi:", type(e).__name__)
        cur.execute("delete from veri_bosluk where d < %s", (bugun - dt.timedelta(days=PENCERE_GUN),))
        cur.execute("select count(*) filter (where durum = 'yahoo_bos'), count(*) filter (where durum = 'islem_yok') from veri_bosluk")
        y_bos, i_yok = cur.fetchone()
        al = alarmlar(sayim, gunler)
        metin = ";".join(f"{t}:{a}:{o}" for t, a, o in al)
        cur.execute("insert into veri_denetim (zaman, son_gun, islem_gunu, eksik, sorulan, tamamlanan, yahoo_bos, islem_yok, alarm) values (now(), %s, %s, %s, %s, %s, %s, %s, %s)",
                    (gunler[-1] if gunler else None, len(gunler), toplam, len(isler), tamam, y_bos, i_yok, metin))
        cur.execute("delete from veri_denetim where zaman < now() - interval '60 days'")
        conn.commit()
        print(f"VERI DENETIMI ({bugun}): islem gunu {len(gunler)}, son {gunler[-1] if gunler else '-'}; sorulmayi bekleyen eksik gun {toplam} ({len(eksik)} enstruman), sorulan {len(isler)} enstruman; "
              f"tamamlanan {tamam}; Yahoo gunluk mumu bos {say['yahoo_bos']}; islem yok {say['islem_yok']}; sorulamayan enstruman {hata}")
        for t, a, o in al:
            print(f"ALARM: {t} son islem gununde {a} fiyat, onceki gunlerin ortancasi {o}")
        return {"eksik": toplam, "sorulan": len(isler), "tamamlanan": tamam, "yahoo_bos": y_bos, "islem_yok": i_yok, "alarm": al}
    finally:
        conn.close()


if __name__ == "__main__":
    u = os.environ.get("NEON_DB_URL")
    if not u:
        sys.exit("NEON_DB_URL tanimli degil")
    calistir(u)

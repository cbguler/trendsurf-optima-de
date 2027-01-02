"""AV hesap sistemi - veri katmani (kayit, giris, oturum, profil, sifre, admin islemleri).
Streamlit'e bagimli degildir; her fonksiyon (url, ...) alir. Tablolar AV'ye ozeldir (app_ oneki), TV Supabase'e dokunulmaz.
Guvenlik: sifre scrypt ile (standart kutuphane, ek paket yok), oturum jetonu DB'de yalniz SHA-256 ozeti olarak durur,
ust uste hatali giriste gecici kilit. Yonetici e-postasi koda yazilmaz: secret'tan (admin_eposta) gelir."""
import hashlib
import hmac
import json
import re
import secrets

PLANLAR = ("free", "premium")
STRATEJILER = ("dengeli_sepet", "dunya_endeksi", "maks_sharpe", "risk_paritesi", "min_varyans", "kuresel", "kategori_guvenceli", "trend_risk", "esit_agirlik", "optima_skor")
DILLER = ("tr", "de", "en")
MIN_SIFRE = 8
OTURUM_GUN = 7
HATIRLA_GUN = 90
HATA_ESIK = 5          # ust uste bu kadar hatali giriste kilit
KILIT_DAKIKA = 15
_EPOSTA = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SEMA_SQL = """
create table if not exists app_users (
    id            serial primary key,
    email         text unique not null,
    pw_hash       text not null,
    full_name     text not null,
    phone         text,
    plan          text not null default 'free',
    is_active     boolean not null default false,
    is_admin      boolean not null default false,
    lang          text not null default 'tr',
    strategy      text not null default 'dengeli_sepet',
    ayar          jsonb not null default '{}'::jsonb,
    fail_count    integer not null default 0,
    locked_until  timestamptz,
    created_at    timestamptz not null default now(),
    last_login    timestamptz
);
create table if not exists app_sessions (
    token_hash text primary key,
    user_id    integer not null references app_users(id) on delete cascade,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null
);
create index if not exists app_sessions_user on app_sessions(user_id);
create table if not exists app_portfolio (
    id            serial primary key,
    user_id       integer not null references app_users(id) on delete cascade,
    instrument_id integer not null,
    quantity      numeric(28,10) not null check (quantity > 0),
    unit_cost_eur numeric(28,10) not null check (unit_cost_eur >= 0),
    purchase_date date not null,
    note          text,
    created_at    timestamptz not null default now()
);
create index if not exists app_portfolio_user on app_portfolio(user_id);
create table if not exists app_sales (
    id            serial primary key,
    user_id       integer not null references app_users(id) on delete cascade,
    instrument_id integer,
    mnemonic      text,
    name          text,
    tur           text,
    quantity      numeric(28,10) not null check (quantity > 0),
    buy_price_eur numeric(28,10) not null check (buy_price_eur >= 0),
    buy_date      date not null,
    sell_price_eur numeric(28,10) not null check (sell_price_eur >= 0),
    sell_date     date not null,
    fee_eur       numeric(28,2) not null default 0 check (fee_eur >= 0),
    tax_eur       numeric(28,2) not null default 0 check (tax_eur >= 0),
    gross_pl      numeric(28,2) not null,
    net_pl        numeric(28,2) not null,
    note          text,
    created_at    timestamptz not null default now()
);
create index if not exists app_sales_user on app_sales(user_id, sell_date);
create table if not exists app_capital (
    id         serial primary key,
    user_id    integer not null references app_users(id) on delete cascade,
    tip        text not null check (tip in ('DEPOSIT', 'WITHDRAWAL')),
    amount_eur numeric(28,2) not null check (amount_eur > 0),
    tx_date    date not null,
    note       text,
    created_at timestamptz not null default now()
);
create index if not exists app_capital_user on app_capital(user_id, tx_date);
alter table app_portfolio add column if not exists fee_eur numeric(28,2) not null default 0 check (fee_eur >= 0);
alter table app_sales add column if not exists buy_fee_eur numeric(28,2) not null default 0 check (buy_fee_eur >= 0);
"""


# ---------- temel ----------
def _baglan(url):
    import psycopg2
    return psycopg2.connect(url, connect_timeout=20)


def _calistir(url, sql, params=None, getir=None):
    """getir: None (sonuc yok), 'bir' (tek satir sozluk), 'hepsi' (sozluk listesi)."""
    conn = _baglan(url)
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        sonuc = None
        if getir and cur.description:
            kol = [c[0] for c in cur.description]
            satirlar = [dict(zip(kol, r)) for r in cur.fetchall()]
            sonuc = (satirlar[0] if satirlar else None) if getir == "bir" else satirlar
        conn.commit()
        return sonuc
    finally:
        conn.close()


def sema_kur(url):
    """Tablolari olusturur (idempotent)."""
    _calistir(url, SEMA_SQL)


def sifre_ozeti(sifre):
    tuz = secrets.token_bytes(16)
    h = hashlib.scrypt(sifre.encode("utf-8"), salt=tuz, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${tuz.hex()}${h.hex()}"


def sifre_dogru_mu(sifre, ozet):
    try:
        ad, tuz, h = ozet.split("$")
        if ad != "scrypt":
            return False
        yeni = hashlib.scrypt(sifre.encode("utf-8"), salt=bytes.fromhex(tuz), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(yeni.hex(), h)
    except Exception:
        return False


def _jeton_ozeti(jeton):
    return hashlib.sha256(jeton.encode("utf-8")).hexdigest()


def eposta_duzenle(e):
    return (e or "").strip().lower()


def _kullanici_ozeti(r):
    """Disariya verilecek kullanici sozlugu (sifre ozeti ve kilit alanlari olmadan)."""
    if not r:
        return None
    return {k: r[k] for k in ("id", "email", "full_name", "phone", "plan", "is_active", "is_admin", "lang", "strategy", "ayar", "created_at", "last_login")}


# ---------- kayit / giris ----------
def kayit(url, eposta, sifre, ad, admin_eposta=None):
    """Yeni hesap. Donus: {"ok", "kod", "yonetici"}. kod: ok | eposta | sifre | ad | var.
    admin_eposta ile ayni adres kaydolursa hesap hemen aktif ve yonetici olur (ilk yonetici icin); digerleri pasif baslar, admin onayi bekler."""
    e = eposta_duzenle(eposta)
    if not _EPOSTA.match(e) or len(e) > 200:
        return {"ok": False, "kod": "eposta"}
    if len(sifre or "") < MIN_SIFRE or len(sifre) > 200:
        return {"ok": False, "kod": "sifre"}
    ad = (ad or "").strip()
    if not ad or len(ad) > 120:
        return {"ok": False, "kod": "ad"}
    yonetici = bool(admin_eposta) and e == eposta_duzenle(admin_eposta)
    r = _calistir(url, "insert into app_users (email, pw_hash, full_name, is_active, is_admin) values (%s,%s,%s,%s,%s) "
                       "on conflict (email) do nothing returning id", (e, sifre_ozeti(sifre), ad, yonetici, yonetici), "bir")
    if not r:
        return {"ok": False, "kod": "var"}
    return {"ok": True, "kod": "ok", "yonetici": yonetici, "id": r["id"]}


def giris(url, eposta, sifre, hatirla=False, admin_eposta=None):
    """Donus: {"ok", "kod", "jeton", "kullanici"}. kod: ok | hatali | onay_bekliyor | kilitli."""
    e = eposta_duzenle(eposta)
    r = _calistir(url, "select *, (locked_until is not null and locked_until > now()) as kilitli from app_users where email=%s", (e,), "bir")
    if not r:
        sifre_dogru_mu(sifre or "", "scrypt$00$00")        # zamanlama farkini azalt
        return {"ok": False, "kod": "hatali"}
    if r["kilitli"]:
        return {"ok": False, "kod": "kilitli"}
    if not sifre_dogru_mu(sifre or "", r["pw_hash"]):
        _calistir(url, "update app_users set "
                       "locked_until = case when fail_count + 1 >= %s then now() + make_interval(mins => %s) else locked_until end, "
                       "fail_count = case when fail_count + 1 >= %s then 0 else fail_count + 1 end where id=%s",
                  (HATA_ESIK, KILIT_DAKIKA, HATA_ESIK, r["id"]))
        return {"ok": False, "kod": "hatali"}
    if admin_eposta and e == eposta_duzenle(admin_eposta) and not (r["is_active"] and r["is_admin"]):
        # yonetici e-postasi (secret) kayittan sonra tanimlandiysa / duzeltildiyse hesap giriste yonetici + aktif olur (sifre dogrulandiktan sonra)
        _calistir(url, "update app_users set is_active=true, is_admin=true where id=%s", (r["id"],))
        r = dict(r, is_active=True, is_admin=True)
    if not r["is_active"]:
        return {"ok": False, "kod": "onay_bekliyor"}
    jeton = secrets.token_urlsafe(32)
    gun = HATIRLA_GUN if hatirla else OTURUM_GUN
    _calistir(url, "delete from app_sessions where expires_at < now()")
    _calistir(url, "insert into app_sessions (token_hash, user_id, expires_at) values (%s,%s, now() + make_interval(days => %s))", (_jeton_ozeti(jeton), r["id"], gun))
    _calistir(url, "update app_users set fail_count=0, locked_until=null, last_login=now() where id=%s", (r["id"],))
    return {"ok": True, "kod": "ok", "jeton": jeton, "kullanici": _kullanici_ozeti(r), "gun": gun}


def oturum_kullanicisi(url, jeton):
    """Gecerli, suresi dolmamis oturumun aktif kullanicisi; yoksa None."""
    if not jeton:
        return None
    r = _calistir(url, "select u.* from app_sessions s join app_users u on u.id = s.user_id "
                       "where s.token_hash=%s and s.expires_at > now() and u.is_active", (_jeton_ozeti(jeton),), "bir")
    return _kullanici_ozeti(r)


def cikis(url, jeton):
    if jeton:
        _calistir(url, "delete from app_sessions where token_hash=%s", (_jeton_ozeti(jeton),))


def tum_oturumlari_kapat(url, kullanici_id):
    _calistir(url, "delete from app_sessions where user_id=%s", (kullanici_id,))


# ---------- profil / tercih ----------
def profil_guncelle(url, kullanici_id, ad, telefon):
    ad = (ad or "").strip()
    if not ad or len(ad) > 120:
        return False
    _calistir(url, "update app_users set full_name=%s, phone=%s where id=%s", (ad, (telefon or "").strip()[:40] or None, kullanici_id))
    return True


def sifre_degistir(url, kullanici_id, eski, yeni, mevcut_jeton=None):
    """Donus: ok | eski | yeni. Basarida diger tum oturumlar kapanir (mevcut_jeton korunur)."""
    r = _calistir(url, "select pw_hash from app_users where id=%s", (kullanici_id,), "bir")
    if not r or not sifre_dogru_mu(eski or "", r["pw_hash"]):
        return "eski"
    if len(yeni or "") < MIN_SIFRE or len(yeni) > 200:
        return "yeni"
    _calistir(url, "update app_users set pw_hash=%s where id=%s", (sifre_ozeti(yeni), kullanici_id))
    if mevcut_jeton:
        _calistir(url, "delete from app_sessions where user_id=%s and token_hash <> %s", (kullanici_id, _jeton_ozeti(mevcut_jeton)))
    else:
        tum_oturumlari_kapat(url, kullanici_id)
    return "ok"


def tercih_kaydet(url, kullanici_id, dil=None, strateji=None, ayar=None):
    """Dil, butce stratejisi ve serbest ayar (jsonb; uyari/e-posta tercihleri sonraki adimlarda) alanlarini gunceller; gecersiz deger yok sayilir."""
    if dil in DILLER:
        _calistir(url, "update app_users set lang=%s where id=%s", (dil, kullanici_id))
    if strateji in STRATEJILER:
        _calistir(url, "update app_users set strategy=%s where id=%s", (strateji, kullanici_id))
    if isinstance(ayar, dict):
        _calistir(url, "update app_users set ayar = ayar || %s::jsonb where id=%s", (json.dumps(ayar), kullanici_id))


# ---------- yonetici ----------
def kullanicilar(url):
    return _calistir(url, "select id,email,full_name,phone,plan,is_active,is_admin,lang,strategy,ayar,created_at,last_login from app_users order by created_at desc", None, "hepsi")


def bekleyen_sayisi(url):
    """Onay bekleyen (hic giris yapmamis, pasif) kayit sayisi."""
    return _calistir(url, "select count(*) as n from app_users where not is_active and last_login is null", None, "bir")["n"]


def yonetici_guncelle(url, kullanici_id, aktif=None, plan=None, yonetici=None):
    if aktif is not None:
        _calistir(url, "update app_users set is_active=%s where id=%s", (bool(aktif), kullanici_id))
        if not aktif:
            tum_oturumlari_kapat(url, kullanici_id)
    if plan in PLANLAR:
        _calistir(url, "update app_users set plan=%s where id=%s", (plan, kullanici_id))
    if yonetici is not None:
        _calistir(url, "update app_users set is_admin=%s where id=%s", (bool(yonetici), kullanici_id))


def kullanici_sil(url, kullanici_id):
    _calistir(url, "delete from app_users where id=%s", (kullanici_id,))

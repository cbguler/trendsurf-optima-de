"""AV hesap sistemi veri katmani testi (yerel Postgres gerekir; EKRAN_TEST_DSN yoksa ATLANIR). Test tablolari 'app_' onekli, gercek veriye dokunmaz."""
import os
import time

DSN = os.environ.get("EKRAN_TEST_DSN", "")
if not DSN:
    print("ATLANDI: EKRAN_TEST_DSN tanimli degil")
    raise SystemExit(0)
import de_auth as A

SONUC = []


def ok(k, ad):
    SONUC.append(bool(k))
    print(("TAMAM " if k else "HATA  ") + ad)


A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
A.sema_kur(DSN)
A.sema_kur(DSN)
ok(True, "sema iki kez kurulur (idempotent)")

# sifre
o = A.sifre_ozeti("Gizli1234")
ok(o.startswith("scrypt$") and "Gizli1234" not in o, "sifre ozeti duz metin icermez")
ok(A.sifre_dogru_mu("Gizli1234", o) and not A.sifre_dogru_mu("gizli1234", o) and not A.sifre_dogru_mu("x", "bozuk"), "sifre dogrulama")
ok(A.sifre_ozeti("Gizli1234") != o, "ayni sifre farkli tuz")

# kayit
ok(A.kayit(DSN, "kotu", "Gizli1234", "Ali")["kod"] == "eposta", "gecersiz e-posta reddedilir")
ok(A.kayit(DSN, "a@b.de", "kisa", "Ali")["kod"] == "sifre", "kisa sifre reddedilir")
ok(A.kayit(DSN, "a@b.de", "Gizli1234", "  ")["kod"] == "ad", "bos ad reddedilir")
r = A.kayit(DSN, " Ali@Ornek.DE ", "Gizli1234", "Ali Veli")
ok(r["ok"] and not r["yonetici"], "kayit basarili, yonetici degil")
ok(A.kayit(DSN, "ali@ornek.de", "Baska12345", "X")["kod"] == "var", "ayni e-posta (buyuk/kucuk harf farksiz) ikinci kez kaydolamaz")
ay = A.kayit(DSN, "Admin@Ornek.de", "Yonetici123", "Yonetici", admin_eposta="admin@ornek.de")
ok(ay["ok"] and ay["yonetici"], "admin_eposta ile kayit: hemen yonetici")
ok(A.giris(DSN, "admin@ornek.de", "Yonetici123")["ok"], "yonetici onay beklemeden girer")

# onay bekleme
g = A.giris(DSN, "ali@ornek.de", "Gizli1234")
ok(not g["ok"] and g["kod"] == "onay_bekliyor", "onaylanmamis hesap giremez")
ali = [u for u in A.kullanicilar(DSN) if u["email"] == "ali@ornek.de"][0]
ok(ali["is_active"] is False and ali["plan"] == "free", "yeni hesap pasif ve free")
A.yonetici_guncelle(DSN, ali["id"], aktif=True)
g = A.giris(DSN, "ALI@ornek.de", "Gizli1234")
ok(g["ok"] and g["jeton"] and g["kullanici"]["email"] == "ali@ornek.de" and "pw_hash" not in g["kullanici"], "onaydan sonra giris; sifre ozeti disari verilmez")
jeton = g["jeton"]
satir = A._calistir(DSN, "select token_hash from app_sessions where user_id=%s", (ali["id"],), "hepsi")
ok(len(satir) == 1 and satir[0]["token_hash"] != jeton and jeton not in satir[0]["token_hash"], "DB'de jeton duz metin degil, ozeti saklanir")
ok(A.oturum_kullanicisi(DSN, jeton)["id"] == ali["id"], "jeton ile oturum kullanicisi bulunur")
ok(A.oturum_kullanicisi(DSN, "uydurma") is None and A.oturum_kullanicisi(DSN, None) is None, "gecersiz jeton None")

# hatali giris ve kilit
for i in range(A.HATA_ESIK - 1):
    h = A.giris(DSN, "ali@ornek.de", "yanlis")
    assert h["kod"] == "hatali"
ok(A.giris(DSN, "ali@ornek.de", "yanlis")["kod"] == "hatali", "hatali sifre: hatali")
ok(A.giris(DSN, "ali@ornek.de", "Gizli1234")["kod"] == "kilitli", f"{A.HATA_ESIK} hatali denemeden sonra dogru sifre de kilitli")
A._calistir(DSN, "update app_users set locked_until = now() - interval '1 minute' where id=%s", (ali["id"],))
ok(A.giris(DSN, "ali@ornek.de", "Gizli1234")["ok"], "kilit suresi dolunca giris acilir")
ok(A.giris(DSN, "yok@ornek.de", "x")["kod"] == "hatali", "olmayan kullanici: ayni hata")

# sure
g2 = A.giris(DSN, "ali@ornek.de", "Gizli1234", hatirla=True)
ok(g2["gun"] == 90 and A.giris(DSN, "ali@ornek.de", "Gizli1234")["gun"] == 7, "beni hatirla 90 gun, yoksa 7 gun")
A._calistir(DSN, "update app_sessions set expires_at = now() - interval '1 hour' where token_hash=%s", (A._jeton_ozeti(g2["jeton"]),))
ok(A.oturum_kullanicisi(DSN, g2["jeton"]) is None, "suresi dolan oturum gecersiz")

# cikis
A.cikis(DSN, jeton)
ok(A.oturum_kullanicisi(DSN, jeton) is None, "cikis oturumu siler")

# profil, tercih
ok(A.profil_guncelle(DSN, ali["id"], "Ali Yilmaz", "+49 111") and not A.profil_guncelle(DSN, ali["id"], "", ""), "profil guncelle; bos ad reddedilir")
A.tercih_kaydet(DSN, ali["id"], dil="de", strateji="kuresel", ayar={"mail": True})
A.tercih_kaydet(DSN, ali["id"], dil="xx", strateji="saçma", ayar={"esik": 3})
u = [x for x in A.kullanicilar(DSN) if x["id"] == ali["id"]][0]
ok(u["lang"] == "de" and u["strategy"] == "kuresel" and u["full_name"] == "Ali Yilmaz" and u["phone"] == "+49 111", "tercihler kaydedilir, gecersiz deger yok sayilir")
ok(u["ayar"] == {"mail": True, "esik": 3}, "ayar jsonb birlestirilir")

# sifre degistir
a1 = A.giris(DSN, "ali@ornek.de", "Gizli1234")["jeton"]
a2 = A.giris(DSN, "ali@ornek.de", "Gizli1234")["jeton"]
ok(A.sifre_degistir(DSN, ali["id"], "yanlis", "YeniSifre123", a1) == "eski", "sifre degistir: eski sifre yanlis")
ok(A.sifre_degistir(DSN, ali["id"], "Gizli1234", "kisa", a1) == "yeni", "sifre degistir: yeni sifre kisa")
ok(A.sifre_degistir(DSN, ali["id"], "Gizli1234", "YeniSifre123", a1) == "ok", "sifre degistirildi")
ok(A.oturum_kullanicisi(DSN, a1) is not None and A.oturum_kullanicisi(DSN, a2) is None, "sifre degisince diger oturumlar kapanir, mevcut kalir")
ok(not A.giris(DSN, "ali@ornek.de", "Gizli1234")["ok"] and A.giris(DSN, "ali@ornek.de", "YeniSifre123")["ok"], "eski sifre gecmez, yenisi gecer")

# yonetici islemleri
A.yonetici_guncelle(DSN, ali["id"], plan="premium")
A.yonetici_guncelle(DSN, ali["id"], plan="baska")
ok([x for x in A.kullanicilar(DSN) if x["id"] == ali["id"]][0]["plan"] == "premium", "plan guncelle (gecersiz plan yok sayilir)")
A.yonetici_guncelle(DSN, ali["id"], aktif=False)
ok(A.oturum_kullanicisi(DSN, a1) is None and A.giris(DSN, "ali@ornek.de", "YeniSifre123")["kod"] == "onay_bekliyor", "pasife alinca oturumlar kapanir, giris olmaz")
A.kullanici_sil(DSN, ali["id"])
ok(all(x["email"] != "ali@ornek.de" for x in A.kullanicilar(DSN)) and A._calistir(DSN, "select count(*) as n from app_sessions where user_id=%s", (ali["id"],), "bir")["n"] == 0, "kullanici silinince oturumlari da silinir")
# yonetici e-postasi kayittan sonra tanimlanirsa giriste yonetici olur (yanlis sifreyle olmaz)
A.kayit(DSN, "gec@ornek.de", "Gizli1234", "Gec Admin")
ok(A.giris(DSN, "gec@ornek.de", "yanlis", False, "gec@ornek.de")["kod"] == "hatali", "admin_eposta: yanlis sifre yonetici yapmaz")
ok(A.giris(DSN, "gec@ornek.de", "Gizli1234")["kod"] == "onay_bekliyor", "admin_eposta tanimsizken pasif kalir")
g = A.giris(DSN, "GEC@ornek.de", "Gizli1234", False, " Gec@Ornek.de ")
ok(g["ok"] and g["kullanici"]["is_admin"] and g["kullanici"]["is_active"], "admin_eposta sonradan tanimlandi: giriste aktif ve yonetici")
ok(not A.giris(DSN, "ali@ornek.de", "YeniSifre123", False, "gec@ornek.de")["ok"], "baskasinin hesabi yonetici olmaz")
A._calistir(DSN, "drop table if exists app_capital; drop table if exists app_sales; drop table if exists app_portfolio; drop table if exists app_sessions; drop table if exists app_users;")
print(f"\n{sum(SONUC)}/{len(SONUC)} TAMAM")
raise SystemExit(0 if all(SONUC) else 1)

# -*- coding: utf-8 -*-
"""wake_app.py - Almanya uygulamasini (Streamlit Community Cloud) uyanik tutar.

Ucretsiz katman, bir sure ziyaret edilmeyen uygulamayi uyutur ("Zzzz - This app has gone to sleep").
curl/requests uygulamayi uyandirmaz (WebSocket gerekir), bu yuzden gercek headless Chromium kullanilir
(Turkiye uygulamasindaki wake_app.py ile ayni yontem).

Davranis:
1. APP_URL adresini acar (ortam degiskeni APP_URL, yoksa asagidaki varsayilan).
2. "Yes, get this app back up!" butonu varsa tiklar ve uygulamanin yuklenmesini bekler.
3. Uygulama uyaniksa sayfayi oturum acik kalacak kadar (WebSocket baglansin diye) bekler; bu da uyku sayacini sifirlar.
4. "does not exist / no access" sayfasi gorulurse (yanlis adres) ya da uygulama beklenen surede acilmazsa
   cikis kodu 1 verir: sessizce yesil gorunmesin, GitHub e-postasi gelsin."""
import os
import sys
import time

APP_URL = os.environ.get("APP_URL") or "https://trendsurfoptima-de.streamlit.app/"
ILK_YUKLEME_MS = 60_000
UYANMA_BEKLEME_SN = 150
UYANIK_BEKLEME_SN = 15
UYANDIR = ["button:has-text('get this app back up')", "text=Yes, get this app back up!"]
HATA_METINLERI = ["You do not have access to this app", "this app does not exist", "app does not exist"]
ACIK_GOSTERGE = "[data-testid='stApp']"


def uyku_butonu(sayfa):
    for secici in UYANDIR:
        try:
            aday = sayfa.locator(secici).first
            if aday.count() > 0 and aday.is_visible(timeout=2000):
                return aday
        except Exception:
            continue
    return None


def hata_sayfasi(sayfa):
    try:
        govde = sayfa.inner_text("body", timeout=3000)
    except Exception:
        return False
    return any(m.lower() in govde.lower() for m in HATA_METINLERI)


def uygulama_acik(sayfa):
    """Uyku ekrani yok ve Streamlit uygulama kabugu goruluyor."""
    try:
        if uyku_butonu(sayfa) is not None:
            return False
        # Community Cloud uygulamayi bir iframe icinde sunar: tum cerceveleri tara
        return any(f.locator(ACIK_GOSTERGE).count() > 0 for f in sayfa.frames)
    except Exception:
        return False


def main():
    from playwright.sync_api import sync_playwright
    print(f"[wake_app] adres: {APP_URL}")
    with sync_playwright() as p:
        tarayici = p.chromium.launch(headless=True)
        sayfa = tarayici.new_page()
        sayfa.set_default_timeout(ILK_YUKLEME_MS)
        sayfa.goto(APP_URL, wait_until="domcontentloaded")
        sayfa.wait_for_timeout(5000)

        if hata_sayfasi(sayfa):
            print("[wake_app] HATA: adres yanlis ya da uygulama yok ('does not exist' sayfasi).")
            try:
                print("[wake_app] sayfa metni:", " | ".join(sayfa.inner_text("body", timeout=3000).split("\n"))[:600])
            except Exception:
                pass
            tarayici.close()
            return 1

        buton = uyku_butonu(sayfa)
        if buton is not None:
            print("[wake_app] uygulama uykuda; uyandirma butonuna tiklaniyor")
            buton.click(timeout=5000)
            bas = time.time()
            while time.time() - bas < UYANMA_BEKLEME_SN:
                sayfa.wait_for_timeout(3000)
                if uygulama_acik(sayfa):
                    print(f"[wake_app] uyandi ({time.time() - bas:.0f} sn)")
                    break
            else:
                print(f"[wake_app] HATA: {UYANMA_BEKLEME_SN} sn icinde uygulama acilmadi.")
                tarayici.close()
                return 1
        else:
            print("[wake_app] uygulama zaten uyanik")
            if not uygulama_acik(sayfa):
                # kabuk gec gelebilir: biraz bekle
                sayfa.wait_for_timeout(10000)
                if not uygulama_acik(sayfa):
                    print("[wake_app] HATA: uyku ekrani yok ama uygulama kabugu da gorulmuyor.")
                    print("[wake_app] cerceveler:", [f.url[:80] for f in sayfa.frames])
                    tarayici.close()
                    return 1
        # oturum acik kalsin: WebSocket baglantisi uyku sayacini sifirlar
        sayfa.wait_for_timeout(UYANIK_BEKLEME_SN * 1000)
        print("[wake_app] tamam")
        tarayici.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

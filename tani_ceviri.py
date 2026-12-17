"""Tani (salt okunur): GitHub Actions'tan hangi ucretsiz cevirmen calisiyor? Anahtar/DB kullanmaz."""
import time
from deep_translator import GoogleTranslator, MyMemoryTranslator, LingvaTranslator, PonsTranslator
import requests

DE = "Die Bundesbank erwartet eine schwächere Konjunktur im kommenden Jahr."
EN = "The European Central Bank selected a design for new euro banknotes."
ADAYLAR = {
    "Google": lambda k, h: GoogleTranslator(source=k, target=h),
    "MyMemory": lambda k, h: MyMemoryTranslator(source={"de": "de-DE", "en": "en-GB"}[k], target={"tr": "tr-TR", "de": "de-DE", "en": "en-GB"}[h]),
    "Lingva": lambda k, h: LingvaTranslator(source=k, target=h),
}
for ad, uret in ADAYLAR.items():
    for k, h, m in (("de", "tr", DE), ("en", "tr", EN), ("de", "en", DE), ("en", "de", EN)):
        t0 = time.time()
        try:
            c = uret(k, h).translate(m)
            print(f"{ad:9s} {k}>{h} OK {time.time()-t0:.1f}s {c[:70]!r}")
        except Exception as e:
            print(f"{ad:9s} {k}>{h} HATA {type(e).__name__}: {str(e)[:120]}")
        time.sleep(1)
for ad, url in [("lingva.ml", "https://lingva.ml/api/v1/de/tr/Hallo"), ("lingva.thedaviddelta", "https://lingva.thedaviddelta.com/api/v1/de/tr/Hallo"),
                ("libretranslate.com", "https://libretranslate.com/languages"), ("mymemory", "https://api.mymemory.translated.net/get?q=Hallo&langpair=de|tr")]:
    try:
        r = requests.get(url, timeout=15)
        print(f"{ad}: HTTP {r.status_code} {r.text[:80]!r}")
    except Exception as e:
        print(f"{ad}: HATA {type(e).__name__}")

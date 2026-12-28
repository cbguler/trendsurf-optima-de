"""Is basinda Neon kota yoklamasi. Kota dolunca Neon baglantiyi reddeder; o donemde is atlanir, her calisma icin ayri hata e-postasi gelmez.
Yalniz kota mesajinda atlar (GITHUB_OUTPUT: dolu=1). Baska her hatada dolu=0: is kendi hatasini verir ve e-posta gelir. Baglanti bilgisi yazdirilmaz."""
import os


def kota_mi(mesaj):
    return "exceeded the quota" in str(mesaj).lower()


def yokla(url, baglan=None):
    if baglan is None:
        import psycopg2
        baglan = lambda u: psycopg2.connect(u, connect_timeout=30)
    try:
        baglan(url).close()
        return False
    except Exception as e:
        return kota_mi(e)


if __name__ == "__main__":
    dolu = yokla(os.environ.get("NEON_DB_URL", ""))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"dolu={int(dolu)}\n")
    print("::warning::NEON KOTASI DOLU: veritabani kota yenilenene kadar kapali, is atlandi" if dolu else "Neon kotasi: engel yok")

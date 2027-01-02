# -*- coding: utf-8 -*-
"""Xetra islem gunu takvimi (hesapla bulunur, internet gerekmez). Kaynak kural: Deutsche Börse islem takvimi; islem yapilmayan gunler:
1 Ocak, Karfreitag, Ostermontag, 1 Mayis, 24, 25, 26 ve 31 Aralik; ayrica hafta sonlari. Kisaltilmis seans (30 Aralik) islem gunudur."""
import datetime as dt


def paskalya(yil):
    """Gregoryen Paskalya pazari (Meeus/Jones/Butcher)."""
    a, b, c = yil % 19, yil // 100, yil % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    ay, gun = divmod(h + m - 7 * n + 114, 31)
    return dt.date(yil, ay, gun + 1)


def tatil_mi(d):
    """Hafta sonu disindaki kapali gunler (hafta sonuna denk gelen tatil de True doner)."""
    p = paskalya(d.year)
    return (d.month, d.day) in {(1, 1), (5, 1), (12, 24), (12, 25), (12, 26), (12, 31)} or d in (p - dt.timedelta(days=2), p + dt.timedelta(days=1))


def islem_gunu_mu(d):
    return d.weekday() < 5 and not tatil_mi(d)


def onceki_islem_gunu(d):
    """d'den ONCEKI son islem gunu."""
    d -= dt.timedelta(days=1)
    while not islem_gunu_mu(d):
        d -= dt.timedelta(days=1)
    return d


def sonraki_islem_gunu(d):
    d += dt.timedelta(days=1)
    while not islem_gunu_mu(d):
        d += dt.timedelta(days=1)
    return d


def hafta_ici_tatiller(bas, bit):
    """[bas, bit] araligindaki hafta ici kapali gunler."""
    return [g for g in (bas + dt.timedelta(days=i) for i in range((bit - bas).days + 1)) if g.weekday() < 5 and tatil_mi(g)]

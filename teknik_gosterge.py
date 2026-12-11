"""Faz 1 ekran - grafik icin gosterge SERILERI (saf pandas). Skor motorundaki son-deger fonksiyonlariyla ayni tanimlar:
RSI(14) basit hareketli ortalamali (Wilder DEGIL), MACD 12-26-9 (ewm span, adjust varsayilani), Bollinger 20 gun ve 2 standart sapma (ornek std)."""
import pandas as pd


def rsi_serisi(close, p=14):
    d = close.diff()
    g = d.where(d > 0, 0.0).rolling(p).mean()
    l = (-d.where(d < 0, 0.0)).rolling(p).mean()
    rsi = 100 - 100 / (1 + g / l)
    rsi = rsi.where(~((l == 0) & (g > 0)), 100.0)     # kayip hic yoksa 100 (skor_motoru.calc_rsi ile ayni)
    return rsi.where(close.notna())


def macd_serisi(close):
    m = close.ewm(span=12).mean() - close.ewm(span=26).mean()
    s = m.ewm(span=9).mean()
    return m, s, m - s


def bollinger(close, n=20, k=2.0):
    orta = close.rolling(n).mean()
    sd = close.rolling(n).std()
    return orta - k * sd, orta, orta + k * sd


def ortalama(close, n):
    return close.rolling(n).mean()

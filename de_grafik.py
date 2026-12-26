"""3B pasta grafik (SVG) - Turkiye uygulamasindaki cizimle ayni geometri; yalniz yuzde bicimleyici parametre olarak verilir."""
import math
import html as _html_mod

_esc = _html_mod.escape


def _ton(hex_renk, faktor):
    hex_renk = hex_renk.lstrip("#")
    r, g, b = int(hex_renk[0:2],16), int(hex_renk[2:4],16), int(hex_renk[4:6],16)
    if faktor >= 0:
        r, g, b = r+(255-r)*faktor, g+(255-g)*faktor, b+(255-b)*faktor
    else:
        r, g, b = r*(1+faktor), g*(1+faktor), b*(1+faktor)
    r, g, b = max(0,min(255,int(r))), max(0,min(255,int(g))), max(0,min(255,int(b)))
    return f"#{r:02x}{g:02x}{b:02x}"

def _nokta(cx, cy, rx, ry, aci_derece):
    a = math.radians(aci_derece)
    return cx + rx*math.cos(a), cy + ry*math.sin(a)


def pasta_svg(etiketler, degerler, renkler, baslik, fmt, genislik=700, yukseklik=410, baslangic_aci=-90.0):
    toplam = sum(degerler)
    cx0, cy0 = genislik*0.42, yukseklik*0.44
    rx, ry = genislik*0.235, yukseklik*0.265
    derinlik = ry*0.34

    acilar, basla = [], baslangic_aci
    for v in degerler:
        bit = basla + (v/toplam)*360.0
        acilar.append((basla, bit))
        basla = bit
    acilar = [(a0, min(a1, a0 + 359.99)) for (a0, a1) in acilar]

    dilimler = []
    for i, ((a0, a1), renk) in enumerate(zip(acilar, renkler)):
        orta = (a0+a1)/2.0
        dilimler.append(dict(i=i, a0=a0, a1=a1, orta=orta, renk=renk))

    sirali = sorted(dilimler, key=lambda w: math.sin(math.radians(w["orta"])))

    parcalar = ['<svg viewBox="@KUTU@" width="100%" '
                f'xmlns="http://www.w3.org/2000/svg" style="font-family:Segoe UI,Arial,sans-serif;">']
    parcalar.append(f'<text x="{genislik/2:.1f}" y="26" font-size="15" font-weight="700" fill="#1b2a4a" text-anchor="middle">{_esc(baslik)}</text>')

    for w in sirali:
        a0, a1, renk = w["a0"], w["a1"], w["renk"]
        buyuk_yay = 1 if (a1-a0) > 180 else 0
        ust_renk = _ton(renk, 0.14)
        govde_renk = _ton(renk, -0.34)

        p0 = _nokta(cx0, cy0, rx, ry, a0)
        p1 = _nokta(cx0, cy0, rx, ry, a1)
        p0a = (p0[0], p0[1]+derinlik)
        p1a = (p1[0], p1[1]+derinlik)

        govde_yolu = (f"M {p0[0]:.2f},{p0[1]:.2f} "
                      f"A {rx},{ry} 0 {buyuk_yay} 1 {p1[0]:.2f},{p1[1]:.2f} "
                      f"L {p1a[0]:.2f},{p1a[1]:.2f} "
                      f"A {rx},{ry} 0 {buyuk_yay} 0 {p0a[0]:.2f},{p0a[1]:.2f} Z")
        parcalar.append(f'<path d="{govde_yolu}" fill="{govde_renk}"/>')

        ust_yolu = (f"M {cx0:.2f},{cy0:.2f} L {p0[0]:.2f},{p0[1]:.2f} "
                    f"A {rx},{ry} 0 {buyuk_yay} 1 {p1[0]:.2f},{p1[1]:.2f} Z")
        parcalar.append(f'<path d="{ust_yolu}" fill="{ust_renk}" stroke="#ffffff" stroke-width="1.5">'
                         f'<title>{etiketler[w["i"]]}: %{fmt(degerler[w["i"]]/toplam*100, 1)}</title></path>')


    _sirali_acilar = sorted(dilimler, key=lambda w: w["orta"] % 360)
    _esik_derece = 28.0
    _kademe_haritasi, _son_aci_kademe, _kademe_simdi = {}, None, 0
    for w in _sirali_acilar:
        _bu_aci = w["orta"] % 360
        if _son_aci_kademe is not None and (_bu_aci - _son_aci_kademe) % 360 < _esik_derece:
            _kademe_simdi = (_kademe_simdi + 1) % 2
        else:
            _kademe_simdi = 0
        _kademe_haritasi[w["i"]] = _kademe_simdi
        _son_aci_kademe = _bu_aci

    sol, sag = 0.0, float(genislik)                         # uzun etiketler (or. "ETF (endeks fonu)") kesilmesin: cizim alani gerekirse genisler
    for w in dilimler:
        rad = math.radians(w["orta"])

        _kademe_bu = _kademe_haritasi.get(w["i"], 0)
        _yaricap_carpani = 1.30 + _kademe_bu * 0.26
        lx = cx0 + math.cos(rad)*(rx*_yaricap_carpani)
        ly = cy0 + math.sin(rad)*(ry*_yaricap_carpani) + derinlik*max(0.0, math.sin(rad))*1.3
        yuzde = degerler[w["i"]]/toplam*100
        hiza = "start" if math.cos(rad) >= 0 else "end"
        en = 7.4*max(len(str(etiketler[w["i"]])), 6)
        sol, sag = min(sol, lx - (en if hiza == "end" else 0) - 6), max(sag, lx + (en if hiza == "start" else 0) + 6)
        if _kademe_bu > 0:
            _bag_x0 = cx0 + math.cos(rad)*(rx*1.02)
            _bag_y0 = cy0 + math.sin(rad)*(ry*1.02) + derinlik*max(0.0, math.sin(rad))*1.3
            parcalar.append(f'<line x1="{_bag_x0:.1f}" y1="{_bag_y0:.1f}" x2="{lx:.1f}" y2="{ly-4:.1f}" '
                             f'stroke="#b7c3d9" stroke-width="1"/>')
        parcalar.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="12.5" fill="#1b2a4a" '
                         f'text-anchor="{hiza}" font-weight="600">{_esc(etiketler[w["i"]])}</text>')
        parcalar.append(f'<text x="{lx:.1f}" y="{ly+15:.1f}" font-size="11.5" fill="#5a6a8a" '
                         f'text-anchor="{hiza}">%{fmt(yuzde, 1)}</text>')

    parcalar.append("</svg>")
    return "".join(parcalar).replace("@KUTU@", f"{sol:.0f} 0 {sag - sol:.0f} {yukseklik}", 1)

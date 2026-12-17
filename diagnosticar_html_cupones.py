#!/usr/bin/env python3
"""Diagnóstico limitado de estructura HTML pública; NO captura cookies, cuentas o HTML."""
import re
from bs4 import BeautifulSoup
from descubrir_oficial import fetch_respecting_robots, text_from_html

URL='https://www.mercadolibre.com.mx/cupones'
try:
    raw=fetch_respecting_robots(URL)
    soup=BeautifulSoup(raw,'html.parser')
    text=text_from_html(raw)
    scripts=soup.find_all('script')
    print('DIAG_CUPONES_PÚBLICOS',{
        'bytes_html':len(raw),
        'caracteres_texto_visible':len(text),
        'title':(soup.title.get_text(' ',strip=True) if soup.title else '')[:100],
        'contador_descripcion_montos':len(re.findall(r'\\b(?:OFF|tope|compra m[ií]nima|vence|cupones?)\\b',text,re.I)),
        'cupones_dom':len(soup.select('[class*="coupon"],[class*="cupon"],[data-testid*="coupon"]')),
        'scripts_totales':len(scripts),
        'scripts_con_cupon':sum(bool(re.search(r'coupon|cupon',e.get_text(' ',strip=True),re.I)) for e in scripts),
        'enlaces_buscar':sum('buscar' in a.get_text(' ',strip=True).lower() for a in soup.select('a[href]')),
        'login_texto':bool(re.search(r'iniciar sesi[oó]n|ingresar a tu cuenta',text,re.I)),
        'montos_en_texto':len(re.findall(r'\\$\\s*[0-9]+',text)),
    })
except Exception as err:
    print('DIAG_CUPONES_NO_DISPONIBLE:',type(err).__name__,str(err)[:160])

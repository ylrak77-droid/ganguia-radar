#!/usr/bin/env python3
"""Revisa páginas oficiales de dos bancos sin inventar cupones.
Solo renueva verificado_el si siguen publicadas TODAS las condiciones clave.
Si no puede acceder o comprobar texto, NO renueva la ficha. No toca GOLD.
"""
import csv
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from actualizar_catalogo import BASE, TZ, FIELDS

USER_AGENT='GanguiaRadarOfficialCheck/1.0 (+read-only; promos publicas)'
OFFICIAL={
 'Banamex': {'host':'www.banamex.com', 'keywords':['mercado libre','3 meses sin intereses','31 de diciembre','2026','sin monto minimo'], 'max_bytes':1_400_000},
 'Falabella': {'host':'www.falabella.com.mx','keywords':['mercado libre','15% de reembolso','$1,500','31 de diciembre','2026','inscribirse'], 'max_bytes':1_400_000},
}

def norm(t):
    s=unicodedata.normalize('NFD',str(t)).lower()
    s=''.join(c for c in s if unicodedata.category(c)!='Mn')
    return ' '.join(s.split())

def check_url(url, rule):
    u=urlparse(url)
    if u.scheme!='https' or u.hostname!=rule['host']:raise ValueError('Sitio oficial inesperado')
    base=f'{u.scheme}://{u.hostname}'
    rp=RobotFileParser();rp.set_url(base+'/robots.txt')
    try:rp.read()
    except Exception as ex:raise ValueError('No se pudo comprobar robots.txt: '+str(ex))
    if not rp.can_fetch(USER_AGENT,url):raise ValueError('robots.txt no permite la consulta')
    req=urllib.request.Request(url,headers={'User-Agent':USER_AGENT,'Accept':'text/html'})
    with urllib.request.urlopen(req,timeout=20) as r:
        if r.status!=200:raise ValueError('HTTP '+str(r.status))
        data=r.read(rule['max_bytes']+1)
    if len(data)>rule['max_bytes']:raise ValueError('HTML demasiado grande')
    content=BeautifulSoup(data,'html.parser').get_text(' ',strip=True)
    normalized=norm(content)
    missing=[v for v in rule['keywords'] if norm(v) not in normalized]
    if missing:raise ValueError('Condiciones incompletas en HTML: '+', '.join(missing))
    return True

def main():
    path=BASE/'entradas.csv';rows=[];updated=[];failed=[]
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f);rows=list(r)
    for row in rows:
        bank=row.get('banco','')
        if row.get('tipo')!='banco' or row.get('codigo') or bank not in OFFICIAL:continue
        try:
            check_url(row['url_fuente'],OFFICIAL[bank])
            row['verificado_el']=datetime.now(TZ).isoformat(timespec='seconds')
            updated.append(bank)
        except Exception as e:failed.append(f'{bank}: {e}')
    if updated:
        tmp=path.with_suffix('.tmp')
        with tmp.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
        os.replace(tmp,path)
    print('Bancos con condiciones oficiales confirmadas:',','.join(updated) or 'ninguno')
    for s in failed:print('SIN ACTUALIZACIÓN:',s)
    return 0 # No quebrar el refresco de expiraciones por caídas externas.
if __name__=='__main__':sys.exit(main())

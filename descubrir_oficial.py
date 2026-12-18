#!/usr/bin/env python3
"""Descubre cupones desde páginas oficiales públicas, sin iniciar sesión.

Seguridad:
- Respeta robots.txt; no evita bloqueos ni CAPTCHA.
- No lee páginas de otros agregadores ni convierte sus links de afiliado.
- Admite SOLO condiciones completas, explícitas en la fuente; lo demás va a pendientes.
- NO renueva códigos viejos por encontrar un texto parcial.
- Una lectura correcta no significa aceptación comprobada en checkout.
"""
import argparse
import html as html_lib
import json
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from actualizar_catalogo import BASE, TZ, FIELDS, parse_item, atomic
from importar_feed import import_records

UA = 'GanguiaRadar/1.0 (+catalogo publico, solo lectura; sin eludir restricciones)'
OFFICIAL_HOSTS = {'www.mercadolibre.com.mx', 'mercadolibre.com.mx', 'www.mercadopago.com.mx'}
MAX_BYTES = 1_500_000
MONTHS = {'enero':1,'febrero':2,'marzo':3,'abril':4,'mayo':5,'junio':6,
          'julio':7,'agosto':8,'septiembre':9,'setiembre':9,'octubre':10,
          'noviembre':11,'diciembre':12}
MONTH = r'(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)'
CODES = [
    re.compile(r'\b([A-Z][A-Z0-9_-]{3,30})\s+Copiar\s+(?:el\s+)?c[oó]digo\b',re.I),
    re.compile(r'\bC[oó]digo\s*[:\-]\s*([A-Z][A-Z0-9_-]{3,30})\b',re.I),
    re.compile(r'\b(?:cup[oó]n|c[oó]digo)\s+([A-Z][A-Z0-9_-]{3,30})\s+(?:al\s+momento|para\s+obtener|antes\s+de\s+pagar)\b',re.I)
]
MIN_RE = re.compile(r'(?:compras?\s+(?:m[ií]nima(?:s)?|igual(?:es)?\s+o\s+superior(?:es)?)\s*(?:de|a)?|compra\s*desde)\s*\$?\s*([\d,.]+)',re.I)
CAP_RE = re.compile(r'(?:descuento\s+topad[oa]\s+a|tope\s+(?:de\s+descuento\s+)?(?:de|m[aá]ximo)?|m[aá]ximo\s+de\s+descuento\s+de|limitad[oa]\s+a\s+un\s+monto\s+m[aá]ximo\s+de\s+descuento\s+de)\s*\$?\s*([\d,.]+)',re.I)
PCT_RE = re.compile(r'\b(\d{1,2})(?:\.\d+)?\s*%\s*(?:OFF|de\s+descuento|descuento)',re.I)
SPAN_RE = re.compile(r'\bdel\s+(\d{1,2})\s+al\s+(\d{1,2})\s+de\s+' + MONTH + r'\s+de\s+(20\d\d)',re.I)
END_RE = re.compile(r'(?:hasta\s+(?:las\s+\d{1,2}:\d{2}\s*(?:horas)?\s*(?:del)?\s*)?|al\s+)(\d{1,2})\s+de\s+' + MONTH + r'\s+de\s+(20\d\d)',re.I)
START_RE = re.compile(r'(?:desde\s+)?(?:el\s+|del\s+)(\d{1,2})\s+de\s+' + MONTH + r'\s+de\s+(20\d\d)',re.I)


def normalized_number(s):
    return float(s.replace(',',''))


def explicit_dates(text):
    """Exige fecha de inicio y fin explícitas; nunca asume 'hoy' o año actual."""
    spans=list(SPAN_RE.finditer(text))
    if spans:
        a=spans[0];month=MONTHS[a.group(3).lower()];yr=int(a.group(4))
        return date(yr,month,int(a.group(1))),date(yr,month,int(a.group(2)))
    starts=list(START_RE.finditer(text)); ends=list(END_RE.finditer(text))
    if not starts or not ends: return None
    a,b=starts[0],ends[-1]
    try:
        begin=date(int(a.group(3)),MONTHS[a.group(2).lower()],int(a.group(1)))
        end=date(int(b.group(3)),MONTHS[b.group(2).lower()],int(b.group(1)))
    except ValueError:return None
    return begin,end


def text_from_html(raw):
    soup=BeautifulSoup(raw,'html.parser')
    for e in soup(['script','style','nav','footer','noscript']):e.decompose()
    return ' '.join(soup.stripped_strings)


def extract_official_coupon(html_doc, url, fetched_at):
    """Parser conservador: máximo 1 código por página y condiciones no ambiguas.

    Devuelve (fila CSV, motivo). Si falta cualquier dato, NO crea fila publicable.
    """
    urlp=urlsplit(url)
    if urlp.hostname not in OFFICIAL_HOSTS or urlp.scheme!='https':
        return None,'Fuente no oficial'
    text=text_from_html(html_doc)
    found=set()
    for pat in CODES:
        for m in pat.finditer(text):
            val=m.group(1).upper()
            if val not in {'CODIGO','CUPON','MERCADO','LIBRE','PAGAR','DESC','DESCUENTO'}:
                found.add(val)
    if not found:return None,'No aparece código con indicador explícito'
    if len(found)!=1:return None,'Hay varios códigos; requiere separar las condiciones: '+', '.join(sorted(found))
    code=next(iter(found))
    # Una sola campaña por página: los datos deben ser singulares, sin mezclar varias ofertas.
    mins={normalized_number(v) for v in MIN_RE.findall(text)}
    caps={normalized_number(v) for v in CAP_RE.findall(text)}
    pcts={float(v) for v in PCT_RE.findall(text)}
    if len(mins)!=1 or len(caps)!=1 or len(pcts)!=1:
        return None,f'Condiciones ambiguas: mínimos={sorted(mins)}, topes={sorted(caps)}, %={sorted(pcts)}'
    minimum,cap,pct=next(iter(mins)),next(iter(caps)),next(iter(pcts))
    if not (0<pct<=100 and 0<minimum<1_000_000 and 0<cap<100_000):
        return None,'Porcentaje, mínimo o tope fuera de límites'
    pair=explicit_dates(text)
    if not pair:return None,'Falta inicio y fin absolutos explícitos'
    begin,end=pair
    if end<begin or (end-begin).days>93:
        return None,'Fechas inconsistentes'
    if not (begin<=fetched_at.date()<=end):
        return None,'Campaña aún no iniciada o ya vencida'
    row={k:'' for k in FIELDS}
    row.update(tipo='general',codigo=code,descripcion='Cupón publicado en una página oficial; confirmar productos participantes y disponibilidad en carrito.',
               porcentaje=str(pct),compra_minima=str(minimum),tope=str(cap),
               fecha_inicio=begin.isoformat(),fecha_fin=end.isoformat(),verificado_el=fetched_at.isoformat(timespec='seconds'),
               url_fuente=url,url_destino='https://www.mercadolibre.com.mx/ofertas/cupones',
               afiliado_confirmado='no')
    # Detectar condiciones bancarias; NO publicar como general si exige tarjeta.
    bank_match=re.search(r'\b(Santander|Banamex|BBVA|HSBC|Afirme|Openbank|BanCoppel|Falabella|Nu|American Express)\b',text,re.I)
    if bank_match:
        row.update(tipo='banco',banco=bank_match.group(1),titulo=f'{pct:g}% de descuento con {bank_match.group(1)}',tipo_beneficio='descuento')
    try: parse_item(row,fetched_at)
    except Exception as e:return None,'Validación rechazada: '+str(e)
    return row,None


def fetch_respecting_robots(url, timeout=18):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname not in OFFICIAL_HOSTS or u.username or u.password or u.port:
        raise ValueError('URL no permitida: solo páginas HTTPS oficiales y sin puertos')
    robots=f'{u.scheme}://{u.hostname}/robots.txt'
    # En caso de no poder leer robots.txt, NO consultamos la página.
    req=urllib.request.Request(robots,headers={'User-Agent':UA})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        if r.status!=200:raise ValueError('robots.txt respondió '+str(r.status))
        rules=r.read(250_000)
    rp=RobotFileParser();rp.parse(rules.decode('utf-8','replace').splitlines())
    if not rp.can_fetch(UA,url):raise ValueError('robots.txt no autoriza esta ruta')
    req=urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'text/html'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        if r.status!=200:raise ValueError('HTTP '+str(r.status))
        if urlsplit(r.url).hostname not in OFFICIAL_HOSTS:raise ValueError('Redirección fuera de fuente oficial')
        raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('HTML supera límite')
    return raw


def discover(config, fetcher=fetch_respecting_robots, now=None):
    now=now or datetime.now(TZ)
    if not isinstance(config,dict) or not isinstance(config.get('fuentes'),list):raise ValueError('Configuración inválida')
    records=[]; details=[]
    for node in config['fuentes'][:15]:
        if not node.get('habilitada'):continue
        url=node['url'];item={'url':url,'consulta_utc':now.astimezone(timezone.utc).isoformat()}
        try:
            raw=fetcher(url)
            # HTTP 200 con formulario de inicio de sesion no equivale a cupones publicos.
            title=re.search(rb'<title[^>]*>(.*?)</title>',raw,re.I|re.S)
            if title and re.search(rb'iniciar sesi|log[ -]?in|sign[ -]?in',title.group(1),re.I):
                raise ValueError('Mercado Libre requiere iniciar sesion; no hay cupones publicos en esta respuesta')
            body=text_from_html(raw)[:550]
            if re.search(r'para continuar,?\s+ingresa a tu cuenta',body,re.I) and re.search(r'soy nuevo\s+ya tengo cuenta',body,re.I):
                raise ValueError('La página requiere inicio de sesión. Disponibilidad desconocida.')
            item['consulta']='correcta'
            row,reason=extract_official_coupon(raw,url,now)
            if row:
                item.update(resultado='cupón_con_condiciones_completas',codigo=row['codigo'])
                records.append(row)
            else:item.update(resultado='sin_cupón_publicable',detalle=reason)
        except Exception as e:item.update(consulta='fallida',resultado='sin_datos',detalle=str(e)[:240])
        details.append(item)
    # Deduplicar códigos: si alguna fuente discrepa, se bloquea el código.
    counts={}
    for r in records: counts[r['codigo']]=counts.get(r['codigo'],0)+1
    accepted=[r for r in records if counts[r['codigo']]==1]
    if len(accepted)!=len(records):
        details.append({'alerta':'Código duplicado en páginas distintas: se retira por precaución'})
    return accepted,details


def run(config_path=BASE/'fuentes_oficiales.json', csv_path=BASE/'entradas.csv',
        status_path=BASE/'estado_fuentes.json', fetcher=fetch_respecting_robots, now=None):
    now=now or datetime.now(TZ)
    config=json.loads(Path(config_path).read_text(encoding='utf-8'))
    records,details=discover(config,fetcher,now)
    count_new=count_updated=0
    if records:
        # Se admite publicación solo de entradas completamente verificadas en la FUENTE,
        # no en el carrito. import_records hace escritura atómica o rechaza todo.
        count_new,count_updated=import_records({'formato':'ganguia-cupones-v1','promociones':records},Path(csv_path),now)
    state={'ultima_ejecucion_utc':now.astimezone(timezone.utc).isoformat(),
           'consultas_exitosas':sum(v.get('consulta')=='correcta' for v in details),
           'consultas_fallidas':sum(v.get('consulta')=='fallida' for v in details),
           'codigos_publicables':len(records),'nuevos':count_new,'actualizados':count_updated,
           'estado':'fuentes_consultadas' if any(v.get('consulta')=='correcta' for v in details) else 'sin_fuentes_consultadas',
           'detalle':details}
    atomic(Path(status_path),json.dumps(state,ensure_ascii=False,indent=2)+'\n')
    return state


def main():
    ap=argparse.ArgumentParser(description='Explorar solo fuentes oficiales: sin credenciales ni GOLD')
    ap.add_argument('--config',default=str(BASE/'fuentes_oficiales.json'))
    ap.add_argument('--csv',default=str(BASE/'entradas.csv'))
    ap.add_argument('--estado',default=str(BASE/'estado_fuentes.json'))
    a=ap.parse_args()
    try:
        state=run(a.config,a.csv,a.estado)
        print(f"Fuentes consultadas={state['consultas_exitosas']}; fallidas={state['consultas_fallidas']}; "+
              f"cupones con condiciones completas={state['codigos_publicables']}; nuevos={state['nuevos']}; actualizados={state['actualizados']}")
        for item in state['detalle']:print(json.dumps(item,ensure_ascii=False))
        return 0 if state['consultas_exitosas'] else 1
    except Exception as e:
        print('ERROR DEL EXPLORADOR, NINGÚN NUEVO CUPÓN:',e,file=sys.stderr);return 2

if __name__=='__main__':sys.exit(main())

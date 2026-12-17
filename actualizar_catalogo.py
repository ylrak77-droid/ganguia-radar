#!/usr/bin/env python3
# Ganguía V11: generador CSV -> catálogo estático. No usa Chrome, GOLD ni APIs privadas.
import argparse
import csv
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    TZ = ZoneInfo('America/Merida')
except ZoneInfoNotFoundError:
    # Yucatán usa UTC-6 sin horario de verano; útil en Windows sin paquete tzdata.
    TZ = timezone(timedelta(hours=-6))
BASE = Path(__file__).resolve().parent
FIELDS = [
    'tipo','codigo','titulo','tienda','banco','descripcion','porcentaje',
    'descuento_fijo','compra_minima','tope','precio_antes','precio_actual',
    'fecha_inicio','fecha_fin','verificado_el','url_fuente','url_destino',
    'categoria','tipo_beneficio','pasos','afiliado_confirmado'
]
LIMIT_H = {'general': 48, 'tienda': 48, 'activable': 48, 'banco': 168, 'oferta': 24}
DEFAULT_LINKS = {
    'telegram':'https://t.me/ganguia', # Debe confirmarse que sea el canal correcto.
    'whatsapp':'https://whatsapp.com/channel/0029Vb94UHFEgGfL3gbKI63u',
    'perfil_mercado_libre':'https://www.mercadolibre.com.mx/social/quka5872617'
}
COLORS={'BBVA':'#004481','BANAMEX':'#C41230','HSBC':'#DB0011','SANTANDER':'#EC0000','AMEX':'#0070B9','NU':'#820AD1','AFIRME':'#08733D','OPENBANK':'#193B5B','FALABELLA':'#157F4B'}

def esc(x):
    return html.escape(str(x or '').strip(),quote=True)

def num(x):
    if not str(x or '').strip(): return 0.0
    return float(str(x).replace(',','').replace('$','').strip())

def dt(x, end_of_day=True):
    s=str(x or '').strip()
    if not s: return None
    if len(s)==10: return datetime.fromisoformat(s+('T23:59:59' if end_of_day else 'T00:00:00')).replace(tzinfo=TZ)
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    return t.replace(tzinfo=TZ) if t.tzinfo is None else t.astimezone(TZ)

def valid_url(u,required=False):
    u=str(u or '').strip()
    if not u:
        if required: raise ValueError('falta URL requerida')
        return ''
    q=urlparse(u)
    if q.scheme != 'https' or not q.hostname or q.username or q.password:
        raise ValueError('URL no segura (se requiere https)')
    if q.hostname.lower() in {'localhost','127.0.0.1'}:
        raise ValueError('URL local no permitida')
    return u

def ml_url(u):
    q=urlparse(u)
    h=(q.hostname or '').lower()
    return h=='meli.la' or h=='mercadolibre.com.mx' or h.endswith('.mercadolibre.com.mx')

def parse_item(row, now):
    ty=str(row.get('tipo','')).strip().lower()
    if ty not in LIMIT_H: raise ValueError('tipo inválido: '+ty)
    if str(row.get('afiliado_confirmado','')).lower().strip() not in {'si','sí','no',''}:
        raise ValueError('afiliado_confirmado debe ser si/no')
    checked=dt(row.get('verificado_el'))
    if checked is None: raise ValueError('falta verificado_el')
    hours=(now-checked).total_seconds()/3600
    if hours < -0.25 or hours > LIMIT_H[ty]:
        raise ValueError('verificación futura o desactualizada (límite '+str(LIMIT_H[ty])+' h)')
    ends=dt(row.get('fecha_fin'))
    if ends is None or ends < now: raise ValueError('fecha_fin ausente o promoción vencida')
    starts=dt(row.get('fecha_inicio'), end_of_day=False) if row.get('fecha_inicio') else None
    if starts and starts > now: raise ValueError('aún no inicia')
    if starts and ends < starts: raise ValueError('fecha_fin anterior al inicio')
    src=valid_url(row.get('url_fuente'), True)
    dest=valid_url(row.get('url_destino'))
    item={'verificado_el':checked.strftime('%Y-%m-%d %H:%M %Z'),
          'fecha_fin':ends.strftime('%Y-%m-%d %H:%M %Z'),
          'vence_iso':ends.isoformat(), 'revisado_iso':checked.isoformat(),
          'origen_estado':'reportado_por_fuente_externa',
          'url_fuente':src,'url_destino':dest}
    desc=esc(row.get('descripcion'))
    title=esc(row.get('titulo'))
    if ty in {'general','tienda'}:
        code=str(row.get('codigo','')).strip().upper()
        # Los cupones de vendedor sin codigo requieren enlace oficial a participantes.
        no_code=(ty=='tienda' and not code and
                 str(row.get('tipo_beneficio','')).strip().lower()=='sin_codigo')
        if not no_code and not re.fullmatch(r'[A-Z0-9_-]{4,36}',code):
            raise ValueError('codigo ausente o invalido')
        if no_code and (not dest or not ml_url(dest) or
                        urlparse(src).hostname not in {'mercadolibre.com.mx','www.mercadolibre.com.mx'} or
                        urlparse(dest).path in {'/','/cupones'}):
            raise ValueError('cupon sin codigo requiere fuente oficial y URL especifica de participantes')
        mini,pct,fixed,cap=[num(row.get(k)) for k in ['compra_minima','porcentaje','descuento_fijo','tope']]
        if mini <= 0 or cap <= 0 or ((pct <= 0)==(fixed <= 0)) or pct > 100:
            raise ValueError('mínimo/tope/descuento inválidos: poner porcentaje O fijo')
        item.update({'code':code,'sin_codigo':no_code,'pct':pct,'fixed':fixed,'min':mini,'cap':cap,
                     'status':'reported','note':desc or 'Productos participantes'})
        if ty=='tienda':
            if not row.get('tienda','').strip(): raise ValueError('falta tienda')
            item.update({'store':esc(row.get('tienda')),'title':title or esc(row.get('tienda'))})
    elif ty=='activable':
        if not title: raise ValueError('falta título')
        if not dest: raise ValueError('falta URL oficial de activación')
        if not ml_url(dest): raise ValueError('activación debe dirigir a Mercado Libre')
        steps=[esc(v) for v in str(row.get('pasos') or '').split('|') if v.strip()]
        if not steps: raise ValueError('faltan pasos de activación')
        item.update({'off':esc(row.get('codigo')) or 'ACTIVAR','title':title,'cond':desc,
                     'steps':steps})
    elif ty=='banco':
        b=esc(row.get('banco')); kind=(row.get('tipo_beneficio') or '').lower().strip()
        if not b or not title or kind not in {'bonificacion','msi','descuento'}:
            raise ValueError('banco, título o tipo_beneficio inválido')
        code=str(row.get('codigo','')).strip().upper()
        pct,mini,cap=[num(row.get(k)) for k in ['porcentaje','compra_minima','tope']]
        if kind=='descuento':
            if not re.fullmatch(r'[A-Z0-9_-]{4,36}',code) or pct<=0 or pct>100 or mini<=0 or cap<=0:
                raise ValueError('cupón bancario requiere código, porcentaje, mínimo y tope')
        elif code: raise ValueError('beneficios sin código no deben simular cupones')
        official=(kind!='descuento' and urlparse(src).hostname in {'www.banamex.com','www.falabella.com.mx'})
        item.update({'bank':b,'ini':b[0].upper(),'color':COLORS.get(b.upper(),'#022E52'),
                     'kind':kind,'tag':{'msi':'Meses sin intereses','bonificacion':'Reembolso posterior','descuento':'Cupón bancario'}[kind],
                     'benefit':title,'cond':desc,'code':code,'pct':pct,'min':mini,'cap':cap,
                     'origen_estado':'condiciones_en_sitio_oficial' if official else 'reportado_por_fuente_externa'})
    elif ty=='oferta':
        if str(row.get('tipo_beneficio','')).strip().lower() in ('relampago','relámpago'):
            if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?(Z|[+-]\d\d:\d\d)', str(row.get('fecha_fin','')).strip()) or ends <= now:
                raise ValueError('Relámpago requiere cierre futuro con hora y zona ISO 8601')
            item['relampago']=True
        before,price=num(row.get('precio_antes')),num(row.get('precio_actual'))
        if not title or before<=price or price<=0: raise ValueError('título o precios inválidos')
        if not dest or not ml_url(dest): raise ValueError('falta enlace individual de producto de Mercado Libre')
        if str(row.get('afiliado_confirmado','')).lower().strip() not in {'si','sí'}:
            raise ValueError('afiliado_confirmado debe ser si: valide en su cuenta')
        cat=str(row.get('categoria') or 'hogar').lower().strip()
        if cat not in {'audio','hogar','reloj','tenis','arte'}:cat='hogar'
        item.update({'title':title,'before':before,'now':price,'mins':max(0,int(hours*60)),
                     'ship':desc,'art':cat,'bg':'#EAFBF0'})
    return ty,item

def atomic(path, content):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(content,encoding='utf-8')
    os.replace(tmp,path)

def write_catalog(dest, items, now, links):
    result={'version':12,'modo':'real','actualizado_utc':now.astimezone(timezone.utc).isoformat(),
            'enlaces':links,'generales':items['general'],'tiendas':items['tienda'],
            'activables':items['activable'],'bancos':items['banco'],'ofertas':items['oferta']}
    payload=json.dumps(result,ensure_ascii=False,indent=2).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    # 'actualizado_utc' es fecha de generación, NO certifica que se descubrieron cupones.
    atomic(dest/'catalogo.js','window.GANGUIA_CATALOGO_V8 = '+payload+';\n')
    atomic(dest/'catalogo.json',payload+'\n')
    return result

def main():
    ap=argparse.ArgumentParser(description='Actualizador del Radar Ganguía V11. NO descarga ni inventa promociones.')
    ap.add_argument('--csv',default=str(BASE/'entradas.csv'))
    ap.add_argument('--salida',default=str(BASE))
    args=ap.parse_args()
    path=Path(args.csv); dest=Path(args.salida)
    if not path.is_file():
        print('No existe la entrada:',path); return 2
    dest.mkdir(exist_ok=True,parents=True)
    now=datetime.now(TZ)
    result={k:[] for k in LIMIT_H}; errors=[]; seen=set()
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or any(k not in reader.fieldnames for k in FIELDS):
            print('Encabezados CSV incorrectos; comprueba entradas.csv'); return 2
        for i,row in enumerate(reader,2):
            if not any((v or '').strip() for v in row.values()): continue
            try:
                ty,item=parse_item(row,now)
                key=((ty,item.get('store'),item.get('url_destino'),item['min'],item['pct'],item['fixed'])
                     if ty=='tienda' and item.get('sin_codigo')
                     else (ty,item.get('code') or item.get('title') or item.get('benefit') or ''))
                if key in seen: raise ValueError('duplicado')
                seen.add(key);result[ty].append(item)
            except Exception as e:
                errors.append(f'Fila {i}: {str(e)}')
    links=DEFAULT_LINKS.copy()
    conf=BASE/'enlaces.json'
    if conf.exists():
        try:
            loaded=json.loads(conf.read_text(encoding='utf-8'))
            for k in links:
                if k in loaded:links[k]=valid_url(loaded[k],True)
        except Exception as e:
            print('Error en enlaces.json:',e); return 2
    # Estado del explorador oficial: no simular conexiones si no se ejecutó o falló.
    state_path=BASE/'estado_fuentes.json'
    source_state={'estado':'no_ejecutado','consultas_exitosas':0,'consultas_fallidas':0,
                  'codigos_publicables':0,'nuevos':0,'actualizados':0,'ultima_ejecucion_utc':None}
    if state_path.exists():
        try:
            raw=json.loads(state_path.read_text(encoding='utf-8'))
            for key in source_state:source_state[key]=raw.get(key,source_state[key])
        except (OSError,ValueError):pass
    # Se publica información operativa sin exponer URLs internas ni errores detallados.
    output=write_catalog(dest,result,now,links)
    output['fuentes']=source_state
    safe_payload=json.dumps(output,ensure_ascii=False,indent=2).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    atomic(dest/'catalogo.js','window.GANGUIA_CATALOGO_V8 = '+safe_payload+';\n')
    atomic(dest/'catalogo.json',safe_payload+'\n')
    total=sum(len(a) for a in result.values())
    report='RADAR GANGUÍA V12 - '+now.isoformat()+'\n'+f'Aceptadas: {total}; Excluidas: {len(errors)}\n'+'\n'.join(errors)+'\n'
    report+='\nFuentes oficiales: '+json.dumps(source_state,ensure_ascii=False)+'\n'
    atomic(dest/'REPORTE_ACTUALIZACION.txt',report)
    print(report)
    print('Generados: catalogo.js + catalogo.json (sin modificar GOLD).')
    return 0

if __name__=='__main__':sys.exit(main())

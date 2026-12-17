#!/usr/bin/env python3
"""Importa un feed JSON autorizado y de confianza a entradas.csv de Ganguía.

No extrae de sitios de terceros ni convierte 'publicado' en 'validado en carrito'.
El feed DEBE ser controlado por Ganguía o suministrado con autorización de uso.
Si falla, el CSV queda intacto. Requiere los 21 campos del esquema V11.
"""
import argparse
import csv
import json
import os
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from actualizar_catalogo import FIELDS, TZ, BASE, parse_item, valid_url

MAX_BYTES=1_000_000

def load_json(args):
    if args.archivo:
        raw=Path(args.archivo).read_bytes()
    else:
        url=valid_url(args.url, True)
        parts=urlparse(url)
        if parts.port not in (None,443) or (parts.hostname or '').endswith(('.local','.internal')):
            raise ValueError('El feed requiere dominio público y puerto HTTPS estándar')
        # Solo se configura por el responsable de Ganguía. No aceptar entradas de visitantes.
        headers={'User-Agent':'GanguiaRadarFeed/1.0','Accept':'application/json'}
        # Token de un proveedor autorizado: NUNCA escribirlo en el repositorio ni en logs.
        token=os.environ.get('GANGUIA_FEED_TOKEN','').strip()
        if token:
            if len(token)>4096 or any(ord(ch)<33 or ord(ch)>126 for ch in token):
                raise ValueError('Credencial del feed malformada')
            headers['Authorization']='Bearer '+token
        req=urllib.request.Request(url,headers=headers)
        # Impedir que un redirect lleve la credencial a otro dominio.
        class _RedirectSeguro(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, request, fp, code, msg, resp_headers, newurl):
                dest=urlparse(newurl)
                if dest.scheme!='https' or dest.hostname!=parts.hostname or dest.port not in (None,443):
                    raise ValueError('Redirección fuera del proveedor autorizado')
                return super().redirect_request(request,fp,code,msg,resp_headers,newurl)
        with urllib.request.build_opener(_RedirectSeguro()).open(req,timeout=20) as r:
            if r.status != 200: raise ValueError('Estado HTTP '+str(r.status))
            raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('Feed demasiado grande')
    return json.loads(raw.decode('utf-8-sig'))

def import_records(doc, csv_path, now=None):
    now=now or datetime.now(TZ)
    if not isinstance(doc,dict) or doc.get('formato')!='ganguia-cupones-v1':
        raise ValueError('Formato de feed no reconocido')
    records=doc.get('promociones')
    if not isinstance(records,list) or len(records)>500:raise ValueError('Se requieren máximo 500 promociones')
    if not records: return (0,0)
    existing=[]
    if csv_path.exists():
        with csv_path.open('r',encoding='utf-8-sig',newline='') as f:
            rd=csv.DictReader(f)
            if not set(FIELDS).issubset(rd.fieldnames or []):raise ValueError('El CSV local no tiene las columnas del esquema')
            existing=[{k:r.get(k,'') for k in FIELDS} for r in rd]
    def row_key(r):
        if r.get('tipo')=='tienda' and not r.get('codigo','').strip():
            return ('tienda','sin_codigo',r.get('tienda',''),r.get('url_destino',''),
                    r.get('compra_minima',''),r.get('descuento_fijo',''),r.get('porcentaje',''))
        return (r.get('tipo',''),r.get('codigo','') or r.get('titulo',''))
    by_key={row_key(r):i for i,r in enumerate(existing)}
    accepted=[]; dup=set()
    for i,entry in enumerate(records,1):
        if not isinstance(entry,dict):raise ValueError('Entrada no es objeto #'+str(i))
        if any(k not in FIELDS for k in entry):raise ValueError('Campo no permitido #'+str(i))
        r={k:str(entry.get(k,'') if entry.get(k,'') is not None else '') for k in FIELDS}
        try:
            ty,item=parse_item(r,now)
        except Exception as e:
            raise ValueError('Feed rechazado completo en entrada '+str(i)+': '+str(e)) from e
        key=row_key(r)
        if key in dup:raise ValueError('Duplicado en feed: '+str(key))
        dup.add(key);accepted.append((key,r))
    # Todo-o-nada: los nuevos registros no modifican el CSV si falla una validación.
    new=upd=0
    for key,r in accepted:
        if key in by_key:existing[by_key[key]]=r;upd+=1
        else: existing.append(r);by_key[key]=len(existing)-1;new+=1
    csv_path.parent.mkdir(parents=True,exist_ok=True)
    tmp=csv_path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(existing)
    os.replace(tmp,csv_path)
    return new,upd

def main():
    ap=argparse.ArgumentParser(description='Importar un feed JSON autorizado de Ganguía (NO scraping)')
    src=ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--archivo')
    src.add_argument('--url')
    ap.add_argument('--csv',type=Path,default=BASE/'entradas.csv')
    args=ap.parse_args()
    try:
        n,u=import_records(load_json(args),args.csv)
        print(f'Feed de Ganguía: nuevos={n} actualizados={u}; registros revisados conservan su fecha real.')
        return 0
    except Exception as e:
        print('FEED RECHAZADO, CSV INTACTO:',e,file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())

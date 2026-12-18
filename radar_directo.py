"""LAB sin publicación. Fuentes públicas oficiales ya configuradas."""
from descubrir_oficial import (BeautifulSoup, CODES, TZ, BASE, extract_official_coupon,
                               fetch_respecting_robots, text_from_html)
import re, json
from datetime import datetime
from collections import defaultdict

def scan(raw,url,now):
    soup=BeautifulSoup(raw,'html.parser')
    title=soup.title.get_text(' ',strip=True) if soup.title else ''
    text=text_from_html(raw)
    if re.search(r'para continuar,?\s+ingresa a tu cuenta|account.verification|captcha|inicia[r]? sesi[oó]n|ingresa tu e.mail|verifica que|verificaci[oó]n de (?:tu )?cuenta|validar tu identidad|comprobaci[oó]n de seguridad',title+' '+text[:170],re.I):
        return 'acceso restringido',[]
    if len(text)<35:
        return 'contenido insuficiente',[]
    cards=soup.select('article,[data-coupon-id],.coupon-card,.andes-card')
    cards=[c for c in cards if not c.select_one('article,[data-coupon-id],.coupon-card,.andes-card')]
    blocks=[str(c) for c in cards] or [raw]
    events=[]
    for block in blocks:
        body=text_from_html(block)
        codes={m.group(1).upper() for pat in CODES for m in pat.finditer(body)}
        if len(codes)!=1:
            if codes: events.extend((k,'ambiguo',None) for k in codes)
            continue
        code=codes.pop()
        if re.search(r'\b(agotad[oa]s?|sin cupos|vencid[oa]|finalizad[oa]|no disponible|ya no hay|termin[oó] la promoci[oó]n)\b',body,re.I):
            events.append((code,'retirar',None))
            continue
        try:
            row,_=extract_official_coupon(block,url,now)
        except (ValueError,OverflowError):
            row=None
        if not row or not cards or re.search(r'\b(?:personalizado|primera compra|usuarios seleccionados|meli\+|exclusiv\w*|tarjeta|solo para|s[oó]lo en|agotamiento|por usuario|reintegro)|\d+:\d+|\d+[.,]\d+\s*%',body,re.I):
            events.append((code,'revisar',None))
        else:
            events.append((code,'candidato',row))
    return ('sin evidencia de códigos' if not events else 'detectados'),events

def evaluar(events):
    groups=defaultdict(list)
    for k,state,row in events:groups[k].append((state,row))
    result={}
    for k,items in groups.items():
        if any(state=='retirar' for state,_ in items): result[k]='retirar'
        elif any(state!='candidato' for state,_ in items): result[k]='revisar'
        else:
            keys={tuple(row[f] for f in ('tipo','banco','porcentaje','compra_minima','tope','fecha_inicio','fecha_fin')) for _,row in items}
            result[k]='candidato' if len(keys)==1 else 'conflicto'
    return result

def test():
    t=datetime(2026,12,17,12,tzinfo=TZ)
    u='https://www.mercadolibre.com.mx/ofertas/cupones'
    a='<article>LABUNO Copiar código. 10% OFF. Compra mínima de $600. Tope de $75. Del 1 al 20 de diciembre de 2026.</article>'
    b=a.replace('LABUNO','LABDOS').replace('$600','$900')
    def go(x): return scan(x,u,t)[1]
    assert len(go(a+b))==2
    assert float(go(a+b)[1][2]['compra_minima'])==900
    assert evaluar(go(a+a))=={'LABUNO':'candidato'}
    assert evaluar(go(a+a.replace('$75','$45')))=={'LABUNO':'conflicto'}
    assert evaluar(go(a+a.replace('10%','Agotado 10%')))=={'LABUNO':'retirar'}
    assert evaluar(go(a.replace('20 de','12 de')))=={'LABUNO':'revisar'}
    assert evaluar(go(a.replace('$75','')))=={'LABUNO':'revisar'}
    assert scan('<title>Ingresa tu e-mail</title>'+a,u,t)[0]=='acceso restringido'
    assert evaluar(go(a.replace('10%','primera compra 10%')))=={'LABUNO':'revisar'}
    wall='<title>Mercado Libre</title>¡Hola! Para continuar, ingresa a tu cuenta Soy nuevo Ya tengo cuenta'
    assert scan(wall,u,t)==('acceso restringido',[])
    import tempfile
    from pathlib import Path
    from descubrir_oficial import run
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        csv=d/'entradas.csv'
        csv.write_text('conservar')
        state=run(csv_path=csv,status_path=d/'estado.json',fetcher=lambda _:wall.encode(),now=t)
        assert state['consultas_exitosas']==0 and state['consultas_fallidas']==3
        assert csv.read_text()=='conservar'
    print('LAB 12 pruebas OK')

if __name__=='__main__':
    test()
    now=datetime.now(TZ)
    for config in json.loads((BASE/'fuentes_oficiales.json').read_text())['fuentes']:
        if not config.get('habilitada'):continue
        url=config['url']
        try:
            raw=fetch_respecting_robots(url)
            state,events=scan(raw,url,now)
            soup=BeautifulSoup(raw,'html.parser')
            title=soup.title.get_text(strip=True) if soup.title else ''
            print('LAB',url,state,'bytes',len(raw),'texto',len(text_from_html(raw)),'titulo',repr(title[:70]),'marcas',len(re.findall('cup[oó]n',text_from_html(raw),re.I)),evaluar(events))
        except Exception as e:print('LAB',url,type(e).__name__)

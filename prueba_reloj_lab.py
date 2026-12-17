from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, shutil, os
from actualizar_catalogo import TZ,parse_item,write_catalog,LIMIT_H
from importar_feed import import_records
from playwright.sync_api import sync_playwright
with TemporaryDirectory() as tmp, sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_BIN') or shutil.which('google-chrome') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page()
    page.route('https://**/*',lambda route: route.abort())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    root=Path(tmp)
    shutil.copy('index.html',root)
    now=datetime.now(TZ).replace(microsecond=0)
    page.clock.install(time=now)
    page.clock.pause_at(now+timedelta(seconds=2))
    base=dict(verificado_el=now.isoformat(),fecha_fin=(now+timedelta(seconds=10)).isoformat(),url_fuente='https://www.mercadolibre.com.mx/cupones')
    offer=dict(base,tipo='oferta',titulo='Ejemplo LAB',precio_antes=500,precio_actual=300,tipo_beneficio='relampago',afiliado_confirmado='si',url_destino='https://www.mercadolibre.com.mx/p/MLM123456')
    coupon=dict(base,tipo='general',codigo='LABTEST',porcentaje=10,compra_minima=500,tope=100)
    store=dict(coupon,tipo='tienda',tienda='LAB',codigo='',tipo_beneficio='sin_codigo',url_destino=offer['url_destino'])
    regular=dict(offer,titulo='Normal LAB',tipo_beneficio='',fecha_fin=(now+timedelta(hours=2)).isoformat())
    target=root/'entradas.csv'
    def feed(rows):
        return import_records(dict(formato='ganguia-cupones-v1',promociones=rows),target,now)
    assert feed([coupon,store,offer,regular])==(4,0)
    previous=target.read_bytes()
    for end in [now.date().isoformat(),now.replace(tzinfo=None).isoformat(),now.isoformat(),(now-timedelta(hours=1)).isoformat()]:
        try: feed([dict(coupon,tope=80),dict(offer,fecha_fin=end)])
        except ValueError: pass
        else: raise AssertionError(end)
        assert previous==target.read_bytes()
    items={k:[] for k in LIMIT_H}
    with target.open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            k,v=parse_item(r,now)
            items[k].append(v)
    write_catalog(root,items,now,{})
    page.goto((root/'index.html').as_uri())
    assert not errors,errors
    assert page.evaluate("GENERALES.some(c=>c.code==='LABTEST') && TIENDAS.some(c=>c.sin_codigo)")
    timer=page.locator('.flash-time')
    assert timer.count()==1,page.locator('#offerGrid').inner_text()
    assert timer.inner_text().endswith('00:00:08'),timer.inner_text()
    page.clock.fast_forward(4000)
    assert timer.inner_text().endswith('00:00:04')
    page.clock.fast_forward(4000)
    assert timer.count()==0 and page.locator('#offerGrid article').count()==1
    assert 'Normal LAB' in page.locator('#offerGrid').inner_text()
    assert not errors,errors
    print('PASS feed, 4 rechazos sin alterar CSV, cronómetro 8→4→retiro, oferta normal conservada')
    browser.close()

from playwright.sync_api import sync_playwright
from pathlib import Path
import json,os,hashlib
d=Path(os.getenv('DIR','radarC/extension')).resolve()
import base64
(d/'etiqueta.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAEgAAABICAMAAABiM0N1AAAAolBMVEVHcEzBaU//2YP/2YPBaU/BaU//2YP/2YP/2YP/2YP/2YP/2YPBaU//2YP/2YP/2YPBaU/ZnoLZnoL/2YP/2YP/2YPBaU/ZnoLBaU/ZnoLXmX3ZnoLZnoLZnoLZnoLZnoLLgGX/2YPZnoLBaU/svIP4zoP91YP2yoPlsILepYLjrYLbooLntILuv4P70oDNflnor3DYm3/Gc1nQim/ruH/60oMBhmuYAAAAIXRSTlMAYM8QEM9g7zCf3yCAgK9Av+8wj1C/QM9wv5/fj4AQn3AxamReAAABdklEQVR4Xu3Rx07DQBSF4bENSXBJQuidM65pdN7/1cg44cqSFbCvzoIF/2o280lH1/zSeewZRl6aph7JSackJ41JzuHBH3X+nSREs5faeX4CECZBD+cMexyX311K9jl9pd2uYr1aLLJcHPSWUJctretdnIY06uREcK1s25GG3STnZC1HIQEomrvePgCVBGDtmIvHrfM6h04CUDloFm8dawudBGCxcW6Mt3NsCYUkkL03l9P42r1yqKTvoz1s0NmxgwCVBCC3rqu729qpoJOw2yaV0EkO+lxaKQN0Elz5vOEoJdQVWU1VJaCV5ENRyt1VEno2nJAgYLAHYklgSWBJYElgSWBJYEkhSzoBSQpCmuRDXcSSjgxLMiwpYkkTQ5JMq2gIRb5pN9JIp4YiueszJHH0kjgMSRy9JA5DEkcvicOQxNFL4jAkcfSSOAxJHL0kDkMSRy+Jw5DE0UviUKSxMRTJDwxFEkcvicOQxuIoC5LQzRr8CHwB8vhFHWXJfGsAAAAASUVORK5CYII='))
rr=[(20,400,20),(15,300,15),(10,200,10)]+[(60,1200,60)]*5+[(40,800,40),('5%',100,10000),('5%',1168,60),(10,200,10),(150,3000,150),(10,200,10),('5%',1000,60)]
def cards():
 for i,(val,minimum,cap) in enumerate(rr):
  tag=['<a href="https://listado.mercadolibre.com.mx/tienda">Buscar</a>','<button>Buscar</button>','<a href="https://listado.mercadolibre.com.mx/test?token=secret">Buscar</a>'][i%3]
  yield f'<article><div>{f"$ {val}" if isinstance(val,int) else val} OFF</div><div>En productos de Tienda{i}</div><div>Compra mínima ${minimum:,}</div><div>Tope de ${cap:,}</div><div>Vence {"el miércoles" if i%2 else "16 de enero"}</div>{tag}</article>'
html='<main>'+''.join(cards())+'</main>'
with sync_playwright() as p:
 live=bool(os.getenv('LIVE'))
 opts=dict(headless=True,args=['--no-sandbox','--disable-extensions-except='+str(d),'--load-extension='+str(d)])
 if live: opts['channel']='chromium'
 assert live
 c=p.chromium.launch_persistent_context('',**opts)
 t=c.new_page();t.route('**/*',lambda r:r.fulfill(content_type="text/html; charset=utf-8",body=html))
 t.goto('https://www.mercadolibre.com.mx/cupones#nav-header')
 if not live:
  t.evaluate("window.chrome={};window.chrome.storage={local:{get:async()=>({radar:window.r}),set:async x=>window.r=x.radar}}")
  t.add_script_tag(path=str(d/'lector.js'))
 else:
  key=hashlib.sha256(str(d).encode()).hexdigest()[:32].translate(str.maketrans('0123456789abcdef','abcdefghijklmnop'))
  panel=c.new_page();panel.goto('chrome-extension://'+key+'/panel.html');t.bring_to_front()
  assert panel.evaluate("async()=>await chrome.action.getBadgeText({})")=='%'
  print("LAB distintivo OK")
 def read():
  t.wait_for_timeout(1000)
  return panel.evaluate("async()=> (await chrome.storage.local.get('radar')).radar") if live else t.evaluate('window.r')
 r=read();a=r['tarjetas'];print(len(a),a[0],a[-1]);assert len(a)==15
 assert all(o['minimo']==m and o['tope']==cap and o['tienda']=='Tienda'+str(i) for i,(o,(_,m,cap)) in enumerate(zip(a,rr)))
 assert sum(o['valor']==60 for o in a)==5 and sum(not o['fijo'] for o in a)==3 and 'secret' not in str(a)
 assert sum(o['enlace'].startswith('https') for o in a)==5
 if live:
  with panel.expect_download(timeout=4000) as download:panel.click('#resumen')
  summary=json.load(open(download.value.path()));assert summary['tarjetas']==15 and 'Tienda' not in str(summary);print(summary)
  t.bring_to_front()
 t.evaluate("document.querySelector('article').insertAdjacentHTML('afterbegin','<div>Agotado</div>')")
 r=read();assert r['cambios']==1
 t.evaluate("document.querySelector('article').remove()")
 r=read();assert r['ausentes']==1 and len(r['tarjetas'])==14
 t.evaluate("document.body.innerHTML='<main>Para continuar, ingresa a tu cuenta</main>'")
 r=read();assert r['historico'] and len(r['tarjetas'])==14 and r['estado']=='acceso restringido'
 t.evaluate("""document.body.innerHTML='<main><article>10% OFF <div>Código: PRUEBA01</div>Compra mínima $600 Tope de $75 Vence 19 de diciembre de 2026 <button>Buscar</button></article></main>'""")
 r=read();assert r['tarjetas'][0]['codigo']=='PRUEBA01'
 t.evaluate("""document.body.innerHTML='<main>'+Array.from({length:904},(_,i)=>'<article><div>$60 OFF <span>En productos de Tienda'+i+'</span></div><div>$60 de descuento</div><div>Compra mínima $1,200</div><div>Tope de $60</div>Vence 16 de enero <button>Buscar</button></article>').join('')+'</main>'""")
 t.wait_for_timeout(1800)
 r=read()
 assert len(r['tarjetas'])==904 and all(a['minimo']==1200 and a['tope']==60 and a['vence']=='16 de enero' for a in r['tarjetas'])
 print('LAB 904 OK')
 t.evaluate("""document.body.innerHTML='<main><article><div>$20 OFF <div>En productos de TiendaA</div></div><div>Compra mínima Compra mínima $400</div><div>Tope de $20</div><footer>Vence 31 de diciembre<button>Buscar</button></footer></article><article><div>$15 OFF En productos de TiendaB</div>Compra mínima $300 Tope de $15 Vence 31 de diciembre<button>Buscar</button></article></main>'""")
 r=read()
 assert [(v['minimo'],v['tope'],v['vence']) for v in r['tarjetas']]==[(400,20,'31 de diciembre'),(300,15,'31 de diciembre')]
 print('LAB dos tarjetas con etiquetas duplicadas OK')
 t.evaluate("""document.body.innerHTML='<main>'+Array.from({length:961},(_,i)=>'<article><section>$20 OFF En productos de Tienda'+(i%907)+'</section><section>$20 OFF En productos de Tienda'+(i%907)+'</section><div>Compra mínima $400</div><div>Tope de $20</div><footer>Vence 31 de diciembre<button>Buscar</button></footer></article>').join('')+'</main>'""")
 t.wait_for_timeout(1500)
 r=read()
 print('LAB 961',r['diag'],len(r['tarjetas']),sum(bool(a['vence']) for a in r['tarjetas']))
 assert len(r['tarjetas'])==907 and r['diag']['duplicadas']==54 and all(a['minimo']==400 and a['tope']==20 and a['vence']=='31 de diciembre' and a['tienda']=='Tienda'+str(i) for i,a in enumerate(r['tarjetas']))
 t.evaluate("""document.querySelectorAll('section')[1].textContent='$15 OFF En productos de Tienda0';document.querySelectorAll('section')[3].textContent='$20 OFF En productos de Otra'""")
 r=read()
 assert r['diag']['conflictos']==2
 print('LAB OK extensión, panel y exportación')
 c.close()

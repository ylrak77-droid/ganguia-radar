"""Prueba aislada. Sin cookies, catálogo, publicación ni activación de cupones."""
import re
import time
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError
from urllib.parse import urlsplit
from bs4 import BeautifulSoup

UA = 'GanguiaRadar/1.0'
urls = [
    'https://www.mercadolibre.com.mx/ofertas?promotion_type=lightning',
    'https://listado.mercadolibre.com.mx/_Container_items-con-cupon-multivertical-general-merch_promotion%2Atype_lightning',
    'https://listado.mercadolibre.com.mx/sweaters-fabrica-de-sueteres-mayoreo',
    'https://www.mercadolibre.com.mx/ofertas/navidad',
]
class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def read(url):
    with build_opener(Direct).open(Request(url, headers={'User-Agent':UA}), timeout=15) as r:
        data = r.read(5000001)
        if len(data) > 5000000:
            raise ValueError('demasiado grande')
        return data.decode('utf8', 'replace')

def inspect(html):
    page = BeautifulSoup(html, 'html.parser')
    title = page.title.get_text(strip=True) if page.title else ''
    if re.search('ingresa|iniciar sesi|captcha|verifica que|seguridad', title, re.I):
        return {'estado':'acceso restringido'}
    cards = page.select('li.ui-search-layout__item') or page.select('.poly-card')
    result = dict(tarjetas=len(cards), cupon=0, relampago=0, cierre=0, cierre_con_enlace=0)
    for card in cards:
        s = ' '.join((card.get('aria-label','') + ' ' + card.get_text(' ', strip=True) + ' ' + ' '.join(
            e['aria-label'] for e in card.select('[aria-label]'))).lower().split())
        if re.search(r'\bcup[oó]n\b', s):
            result['cupon'] += 1
        if re.search(r'oferta rel[aá]mpago', s):
            result['relampago'] += 1
            dates = set(re.findall(r'termina el \d{1,2} de [a-z]+ de 2,?\d{3} a las \d{1,2} horas? \d{1,2} minutos?', s))
            if len(dates) == 1:
                result['cierre'] += 1
                if card.select_one('a[href]'):
                    result['cierre_con_enlace'] += 1
                result.setdefault('muestra_sin_zona', next(iter(dates)))
    result['estado'] = 'lectura' if cards else 'sin tarjetas reconocidas'
    return result

if __name__ == '__main__':
    sample = '<li class="ui-search-layout__item"><a href="/p">Oferta relámpago termina el 17 de diciembre de 2,026 a las 5 horas 59 minutos</a></li>'
    assert inspect(sample)['cierre_con_enlace'] == 1
    assert inspect(sample.replace('termina','finaliza'))['cierre'] == 0
    assert inspect('<div class="poly-card">$60 OFF con Cupón</div>')['cupon'] == 1
    assert inspect('<title>Ingresa tu e-mail</title>')['estado'] == 'acceso restringido'
    assert inspect('<div class="poly-card" aria-label="Oferta relámpago termina el 17 de diciembre de 2026 a las 5 horas 59 minutos"></div>')['cierre'] == 1
    assert inspect('<html></html>')['tarjetas'] == 0
    print('LAB 6 pruebas OK')
    for url in urls:
        print('LAB', url)
        phase = 'robots'
        try:
            root = 'https://' + urlsplit(url).netloc
            robot = RobotFileParser()
            rules = read(root + '/robots.txt')
            if 'user-agent:' not in rules.lower():
                print('LAB robots no reconocido')
                continue
            robot.parse(rules.splitlines())
            if not robot.can_fetch(UA, url):
                print('LAB excluido por robots')
                continue
            time.sleep(max(2, robot.crawl_delay(UA) or 0))
            phase = 'listado'
            print('LAB', inspect(read(url)))
        except HTTPError as exc:
            print('LAB', phase, exc.code, 'login' if 'login' in exc.headers.get('Location','') else '')
        except Exception as exc:
            print('LAB', phase, type(exc).__name__)
        time.sleep(2)

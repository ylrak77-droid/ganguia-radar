"""Pruebas locales del descubridor. No afirman pruebas en producción."""
import csv
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from actualizar_catalogo import TZ,FIELDS,parse_item
from descubrir_oficial import extract_official_coupon,discover,run

OFFICIAL='https://www.mercadolibre.com.mx/ofertas/cupon-quincena'
GOOD='''<html><body><main>Cupon quincena
10% OFF con cupón QUINCENA Copiar código
Obtén 10% de descuento con el cupón QUINCENA.
Aplica en compras mínimas de $1,800. Descuento topado a $190 por usuario.
Vigencia de la promoción: del 30 al 31 de octubre de 2026, o hasta agotar existencias.
</main></body></html>'''.encode()
NOW=datetime(2026,10,30,18,0,tzinfo=TZ)

class TestDescubridor(unittest.TestCase):
    def test_tienda_sin_codigo_oficial_participantes(self):
        row=dict.fromkeys(FIELDS,'')
        row.update(tipo='tienda',tienda='Vendedor de prueba',codigo='',tipo_beneficio='sin_codigo',
                   descuento_fijo='60',compra_minima='1200',tope='60',
                   fecha_inicio='2026-10-29',fecha_fin='2026-10-31',
                   verificado_el=NOW.isoformat(),
                   url_fuente='https://www.mercadolibre.com.mx/cupones',
                   url_destino='https://listado.mercadolibre.com.mx/participantes-de-prueba')
        ty,item=parse_item(row,NOW)
        self.assertEqual(ty,'tienda')
        self.assertTrue(item['sin_codigo'])
        self.assertEqual(item['code'],'')
    def test_tienda_sin_codigo_rechaza_destino_general(self):
        row=dict.fromkeys(FIELDS,'')
        row.update(tipo='tienda',tienda='Vendedor de prueba',tipo_beneficio='sin_codigo',
                   descuento_fijo='60',compra_minima='1200',tope='60',
                   fecha_fin='2026-10-31',verificado_el=NOW.isoformat(),
                   url_fuente='https://www.mercadolibre.com.mx/cupones',
                   url_destino='https://www.mercadolibre.com.mx/cupones')
        with self.assertRaisesRegex(ValueError,'URL especifica'):
            parse_item(row,NOW)
    def test_pantalla_login_no_es_fuente_publica(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            conf=root/'fuentes.json'
            conf.write_text(json.dumps({'fuentes':[{'url':'https://www.mercadolibre.com.mx/cupones','habilitada':True}]}),encoding='utf-8')
            state=run(conf,root/'cupones.csv',root/'estado.json',
                      fetcher=lambda _:b'<html><head><title>Ingresa tu e-mail o telefono para iniciar sesion</title></head></html>',now=NOW)
            self.assertEqual(state['consultas_fallidas'],1)
            self.assertEqual(state['consultas_exitosas'],0)
            self.assertEqual(state['codigos_publicables'],0)
    def test_real_official_format_parsed(self):
        r,err=extract_official_coupon(GOOD,OFFICIAL,NOW)
        self.assertIsNone(err)
        self.assertEqual(r['codigo'],'QUINCENA')
        self.assertEqual((r['fecha_inicio'],r['fecha_fin']),('2026-10-30','2026-10-31'))
        self.assertEqual(float(r['compra_minima']),1800)
        self.assertEqual(float(r['tope']),190)
    def test_expired_never_freshened(self):
        _,why=extract_official_coupon(GOOD,OFFICIAL,datetime(2026,12,17,12,tzinfo=TZ))
        self.assertIn('vencida',why)
    def test_no_fictitious_expiration(self):
        html=GOOD.replace(b'Vigencia de la promoci',b'Antes de cualquier promoci')
        r,why=extract_official_coupon(html.replace(b'30 al 31 de octubre de 2026',b'hoy'),OFFICIAL,NOW)
        self.assertIsNone(r);self.assertIn('Falta inicio',why)
    def test_reject_multiple_codes_same_page(self):
        r,why=extract_official_coupon(GOOD.replace(b'</main>',b' CODIGOB Copiar codigo </main>'),OFFICIAL,NOW)
        self.assertIsNone(r);self.assertIn('varios códigos',why)
    def test_no_third_party_source(self):
        r,why=extract_official_coupon(GOOD,'https://otroscupones.com/cupons',NOW)
        self.assertIsNone(r)
    def test_successful_mock_ingestion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            conf=root/'fuentes.json';conf.write_text(json.dumps({'fuentes':[{'url':OFFICIAL,'habilitada':True}]}),encoding='utf-8')
            csv_path=root/'datos.csv';status=root/'estado.json'
            r=run(conf,csv_path,status,fetcher=lambda url:GOOD,now=NOW)
            self.assertEqual((r['nuevos'],r['consultas_exitosas']),(1,1))
            with csv_path.open(encoding='utf-8-sig',newline='') as f:
                self.assertEqual(next(csv.DictReader(f))['codigo'],'QUINCENA')
            state=json.loads(status.read_text(encoding='utf-8'))
            self.assertEqual(state['codigos_publicables'],1)
    def test_failure_does_not_update_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);conf=root/'fuentes.json';conf.write_text(json.dumps({'fuentes':[{'url':OFFICIAL,'habilitada':True}]}))
            csv_path=root/'datos.csv';csv_path.write_text('NO TOCAR',encoding='utf-8')
            def fail(url):raise ConnectionError('simulated network error')
            r=run(conf,csv_path,root/'estado.json',fetcher=fail,now=NOW)
            self.assertEqual((r['consultas_exitosas'],r['nuevos']),(0,0))
            self.assertEqual(csv_path.read_text(encoding='utf-8'),'NO TOCAR')
    def test_official_bank_coupon_classification(self):
        html=GOOD.replace(b'Cupon quincena',b'Promocion con Tarjeta de credito Santander')
        r,why=extract_official_coupon(html,OFFICIAL,NOW)
        self.assertIsNone(why);self.assertEqual(r['banco'],'Santander')
        self.assertEqual(r['tipo'],'banco')

if __name__=='__main__':unittest.main()

# Abastecimiento diario de cupones — Ganguía

**Estado (17 dic 2026):** el sitio y la ejecución programada funcionan; el descubridor oficial consultó 3 páginas de Mercado Libre y publicó **0** códigos. Dos beneficios bancarios se cargan por separado. Aún **no hay feed externo autorizado conectado**.

## Por qué ocurre

La página oficial de Mercado Libre no entrega en HTML estático un listado completo de códigos con mínimo, tope y vencimiento. El sistema exige datos suficientes para no publicar falsos códigos. Las API de promociones documentadas por Mercado Libre están orientadas a la cuenta del vendedor, no a un catálogo público de todos los cupones de compradores.

**No** reutilizar automáticamente la base de un competidor sin permiso. El Ofertólogo MX, por ejemplo, indica que su contenido se puede compartir mediante enlaces pero no republicar como propio.

## Plan de fuentes, por prioridad

1. **Canales oficiales de Mercado Libre / Mercado Pago y bancos:** cuando una página o comunicado publique condiciones explícitas; sin eludir límites de acceso.
2. **Feed de datos con permiso de reutilización:** convenio con un proveedor. Se identificó CuponHub Public API (consulta `/entries?geo=mx`, con token para socios); aún se requiere autorización, revisar cobertura de diciembre 2026 y desarrollar/adaptar su formato. No asumir que proporciona todos los cupones.
3. **Cola de candidatos informativos:** permite investigar códigos reportados por terceros con referencia, pero no publicarlos como verificados sin contrastar condiciones, ni usar sus enlaces afiliados.

## Integración de un feed autorizado al Radar (ya preparada)

- En Settings → Secrets and variables → Actions → **Variables**, agregar `GANGUIA_FEED_URL` con URL HTTPS del proveedor **que entregue el contrato Ganguía v1**.
- En **Secrets**, agregar `GANGUIA_FEED_TOKEN` solo si ese proveedor exige un bearer token. No enviar credenciales por chat, commits, páginas públicas ni capturas.
- Formato exigido (ejemplo de esquema, **datos ficticios**):

```json
{
  "formato": "ganguia-cupones-v1",
  "promociones": [
    {
      "tipo": "general",
      "codigo": "EJEMPLOSOLOPRUEBA",
      "porcentaje": "10",
      "compra_minima": "1000",
      "tope": "100",
      "fecha_inicio": "2099-01-01",
      "fecha_fin": "2099-01-02",
      "verificado_el": "2099-01-01T10:00:00-06:00",
      "url_fuente": "https://www.mercadolibre.com.mx/ofertas/cupones",
      "url_destino": "https://www.mercadolibre.com.mx/ofertas/cupones",
      "afiliado_confirmado": "no"
    }
  ]
}
```

Nota: el ejemplo es ilustrativo, NO se debe publicar como cupón real. Se requiere que cada registro pase la validación de `parse_item`, incluida frescura, mínimos, topes, vigencia, dominio y datos obligatorios del tipo.

`importar_feed.py` y `actualizar_catalogo.py` importan/regeneran el catálogo; el workflow cada día intenta buscar, validar y publicar. Si falta el feed o falla, no se agregan cupones inventados. Los cupones vencidos se ocultan por fecha.

## Qué queda pendiente (bloqueante para tener un portal con códigos nuevos)

- **Obtener autorización y acceso a un feed de terceros o conexión oficial equivalente.**
- Verificar que el proveedor realmente entregue cupones de **Mercado Libre México** con mínimo, descuento, tope, vencimiento y fuente.
- Transformar la respuesta de ese proveedor al formato Ganguía v1, si fuera distinto. El ejemplo de CuponHub **no usa el mismo formato** y su ejemplo no trae siempre vencimiento: no se puede conectar solo pegando la URL.
- Ejecutar en GitHub Actions y comprobar **nuevos > 0** con evidencia durante varios días.
- Verificar los enlaces con atribución de afiliado antes de prometer comisión.

## Fuentes revisadas
- https://developers.mercadolibre.com.mx/es_mx/central-de-promociones
- https://developers.mercadolibre.com.mx/es_ar/autenticacion-y-autorizacion/
- https://github.com/tomasCalletce/cuponhub-public-api
- https://elofertologo.com.mx/terminos

Ganguía es una marca independiente, no afiliada oficialmente con Mercado Libre ni los bancos por mostrar sus promociones.


## Hallazgo 17 diciembre 2026: página /cupones requiere sesión

El portal de Mercado Libre `https://www.mercadolibre.com.mx/cupones` muestra cupones de tienda sin código al usuario conectado, pero GitHub Actions sin sesión recibió una página con título «Ingresa tu e-mail o teléfono para iniciar sesión». Diagnóstico: 0 tarjetas y 0 importes en HTML público. No debemos marcar HTTP 200 como una consulta exitosa del catálogo ni subir cookies personales a un repositorio público.

El Radar ahora admite registros de tienda `tipo_beneficio=sin_codigo` con condiciones explícitas, fuente oficial y vínculo específico a participantes; el importador y las tarjetas no inventan códigos. Esto NO soluciona el descubrimiento automático; exige un feed autorizado u otra fuente pública.

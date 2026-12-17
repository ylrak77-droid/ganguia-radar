# Radar · Laboratorio de ofertas relámpago · 17 diciembre 2026

Rama independiente de main. Sin publicación ni lecturas de Mercado Libre. No requiere extensión ni acceso a la sesión. Para revertir en laboratorio basta volver al commit base 48b8c14223605c84f62f3fe84cfb61d963cee1bc.

Se mantiene el formato ganguia-cupones-v1 de importar_feed.py. Para una oferta verificada usar tipo oferta, tipo_beneficio relampago y fecha_fin ISO 8601 con T, hora y zona explícita (Z o desplazamiento). Los demás campos mantienen la validación de actualizar_catalogo.py. No inferir hora de cierre por una fecha sin hora. No marcar afiliado_confirmado sin validar el enlace propio. No distribuir promociones personalizadas como generales.

El flujo existente admite GANGUIA_FEED_URL y el secreto opcional GANGUIA_FEED_TOKEN. No se ha conectado ningún proveedor. El intervalo de varias horas no garantiza captar promociones breves. El importador conserva filas ausentes y usa título o código como clave para ofertas. Antes de producción hay que resolver bajas por agotamiento, identificadores estables y frecuencia con el proveedor. El reloj depende de la hora del dispositivo y no comprueba stock.

Prueba local con Python, Playwright y CHROME_BIN apuntando a Chromium mediante python prueba_reloj_lab.py. Usa un directorio temporal y datos sintéticos. Valida cupones con y sin código, reversión de lote inválido, reloj y retiro al vencimiento. No se cambia el catálogo real.

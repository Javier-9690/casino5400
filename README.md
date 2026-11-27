# Casino 5400
Subir los archivos de esta carpeta a un repositorio GitHub privado. En Render crear un Blueprint desde el repositorio o crear manualmente una base PostgreSQL y un Web Service Python. Build: `pip install -r requirements.txt`. Start: `gunicorn --workers 1 --threads 4 --timeout 180 app:app`. Variables: DATABASE_URL (Internal Database URL), SECRET_KEY (aleatoria), ADMIN_PASSWORD (clave robusta). El Blueprint propone una base de pago; revisar precio y disponibilidad antes de aprobar. No subir archivos reales con RUT a GitHub. Ingresar al sistema e importar el Excel desde el navegador. No se incluye información personal en este proyecto. Para pruebas locales: instalar requirements, definir ADMIN_PASSWORD y ejecutar python app.py; SQLite local. El dashboard cuenta registros de acceso, incluyendo filas sin evento explícito, no raciones verificadas. Duplicados exactos se omiten; accesos múltiples por RUT/día/servicio se informan sin eliminarlos. Realizar respaldos de PostgreSQL y limitar acceso a personal autorizado. 

## Versión 3 — Casino exclusivamente

Basada en la primera versión. No incluye rutas ni tablas nuevas de censo; las tablas que pudieran existir en una base anterior no se borran. Mantener DATABASE_URL para conservar los consumos. Estética basada en Reportabilidad5400 (cabecera roja, navegación centrada, tarjetas y filtros). Los nombres de marca se muestran como texto. Gráficos SVG de líneas sin dependencias externas: total diario, servicios diarios y distribución horaria acumulada. Los días sin registros filtrados no se muestran como cero; el gráfico conecta fechas observadas. Se pueden ocultar series y consultar puntos. Los accesos no confirman entrega de raciones.

## Versión 4
Logos originales incluidos en static/img y etiquetas numéricas permanentes en cada punto de los gráficos. Se conserva el desplazamiento horizontal y la leyenda interactiva. No se modifica el esquema de base de datos.

## Versión 7.0 — Filtro Aramark
En el dashboard y registros, seleccionar Incluir Aramark (predeterminado) o Excluir Aramark y pulsar Filtrar. La exclusión opera sobre el campo Company, sin distinguir mayúsculas, buscando la cadena Aramark. Las empresas vacías se conservan. Los indicadores, gráficos, conclusiones y CSV respetan el filtro. No elimina registros ni modifica tablas. Si se combina con una empresa específica, ambos filtros se aplican simultáneamente.

### V8: registros compactos
Tabla de 11 columnas con ajuste de texto, encabezado fijo, desplazamiento vertical y botón de eliminación compacto. Se mantienen 50 registros por página y los filtros al navegar. En pantallas pequeñas se permite desplazamiento horizontal.

### Versión 9 — Eliminación masiva
En Registros, aplica filtros y selecciona «Eliminar registros filtrados». Se muestra el alcance y número total de filas de todas las páginas. Introduce ADMIN_PASSWORD (la misma clave de ingreso) y confirma. Sin filtros restrictivos se advierte explícitamente que se eliminarán todos los registros actuales. La confirmación caduca a los 30 minutos. No se permite eliminar durante una importación activa en la misma instancia. No requiere migraciones de base de datos. Realiza un respaldo antes de eliminar; la operación es irreversible.


## V10: exportación
Excel (.xlsx) con columnas separadas, encabezados, autofiltro, fechas y RUT/tarjetas como texto. CSV con BOM UTF-8 y directiva sep=; para Excel de escritorio; otros lectores CSV pueden requerir omitir la primera línea. Ambos respetan los filtros aplicados y exportan todas las páginas.

## V11: acceso móvil
Mantener SECRET_KEY fija en Render y acceder mediante HTTPS. Las páginas no se almacenan en caché. Si el token CSRF caduca, se presenta un formulario actualizado; no se autentica una solicitud sin token válido. Permitir cookies propias del sitio.

## V12 — Rendimiento
Mantener DATABASE_URL, SECRET_KEY y ADMIN_PASSWORD. El primer arranque crea cuatro índices adicionales sobre la tabla existente; en una base grande puede tardar y bloquear temporalmente escrituras. No borra datos. Dashboard agregado en SQL, inserción atómica por lotes de 500 con ON CONFLICT DO NOTHING, exportación por bloques, eliminación directa y conteo único de registros. Usar un solo worker con cuatro hilos para mantener el seguimiento de importación en memoria y permitir solicitudes de progreso concurrentes. No usar varios workers ni instancias sin migrar el seguimiento a almacenamiento compartido. Los recursos estáticos públicos se cachean durante una hora y los datos privados no se cachean. No se ha medido el rendimiento en Render; los arranques en frío y la capacidad de la base y del servicio siguen dependiendo del plan. Hacer respaldo antes de actualizar.

## V13 — Control de bandejas
Nuevo módulo /bandejas, con un control editable por fecha y servicio. La tabla tray_control se crea al iniciar; no modifica la tabla Entry. Total = inicio + rechazadas; entregadas = total - término; entregadas sin Aramark = entregadas - Aramark y subcontratos; sin marca = entregadas sin Aramark - venta sin Aramark (cantidad, no pesos). Se conservan diferencias negativas. Dashboard propio con filtros de fecha y servicio; los filtros individuales de consumos no se aplican al control agregado. Eliminar un control requiere la contraseña de ingreso. Mantener DATABASE_URL, SECRET_KEY, ADMIN_PASSWORD y gunicorn --workers 1 --threads 4 --timeout 180 app:app.

## V14 — Supervisores de bandejas
Selector obligatorio en nuevos controles; catálogo administrable en Control de bandejas. Retirar un supervisor no modifica registros históricos. Los controles previos quedan Sin asignar hasta editarlos. La migración agrega la columna supervisor sin borrar datos y configura las dos opciones iniciales una sola vez.

## V15 - Corrección de guardado de bandejas
Se valida el supervisor antes de adjuntar el nuevo control a la sesión SQLAlchemy, evitando una inserción prematura por autoflush. Se conservan los datos y las tablas existentes.

## V16 — Fecha persistente en control de bandejas
Tras guardar correctamente un control, la fecha queda seleccionada durante la sesión de acceso. Las cantidades se limpian y los demás campos mantienen su comportamiento anterior. No requiere cambios de base de datos.

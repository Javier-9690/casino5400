# Casino 5400
Subir los archivos de esta carpeta a un repositorio GitHub privado. En Render crear un Blueprint desde el repositorio o crear manualmente una base PostgreSQL y un Web Service Python. Build: `pip install -r requirements.txt`. Start: `gunicorn --workers 1 --timeout 180 app:app`. Variables: DATABASE_URL (Internal Database URL), SECRET_KEY (aleatoria), ADMIN_PASSWORD (clave robusta). El Blueprint propone una base de pago; revisar precio y disponibilidad antes de aprobar. No subir archivos reales con RUT a GitHub. Ingresar al sistema e importar el Excel desde el navegador. No se incluye información personal en este proyecto. Para pruebas locales: instalar requirements, definir ADMIN_PASSWORD y ejecutar python app.py; SQLite local. El dashboard cuenta registros de acceso, incluyendo filas sin evento explícito, no raciones verificadas. Duplicados exactos se omiten; accesos múltiples por RUT/día/servicio se informan sin eliminarlos. Realizar respaldos de PostgreSQL y limitar acceso a personal autorizado. 

## Versión 3 — Casino exclusivamente

Basada en la primera versión. No incluye rutas ni tablas nuevas de censo; las tablas que pudieran existir en una base anterior no se borran. Mantener DATABASE_URL para conservar los consumos. Estética basada en Reportabilidad5400 (cabecera roja, navegación centrada, tarjetas y filtros). Los nombres de marca se muestran como texto. Gráficos SVG de líneas sin dependencias externas: total diario, servicios diarios y distribución horaria acumulada. Los días sin registros filtrados no se muestran como cero; el gráfico conecta fechas observadas. Se pueden ocultar series y consultar puntos. Los accesos no confirman entrega de raciones.

## Versión 4
Logos originales incluidos en static/img y etiquetas numéricas permanentes en cada punto de los gráficos. Se conserva el desplazamiento horizontal y la leyenda interactiva. No se modifica el esquema de base de datos.

## Versión 7.0 — Filtro Aramark
En el dashboard y registros, seleccionar Incluir Aramark (predeterminado) o Excluir Aramark y pulsar Filtrar. La exclusión opera sobre el campo Company, sin distinguir mayúsculas, buscando la cadena Aramark. Las empresas vacías se conservan. Los indicadores, gráficos, conclusiones y CSV respetan el filtro. No elimina registros ni modifica tablas. Si se combina con una empresa específica, ambos filtros se aplican simultáneamente.

# Arquitectura de Nexo BI, versión 2

Navegador → React/TypeScript → FastAPI → fuente analítica del caso. Elite original usa SQLite; CSV normalizados y Olist usan JSON. La demostración es sintética y permanece separada. La conexión ODBC consulta el DW de SQL Server si se configura; no ejecuta su script ni certifica el ETL.

La carga del ZIP original construye una nueva base temporal y la sustituye tras validar. Las transacciones conservan IDs, fecha diaria, categoría, cantidades y valores derivados del catálogo. Los clientes se seudonimizan; no se exponen contactos. Las consultas usan parámetros y devuelven agregados y hasta 2.000 productos del catálogo, no el millón de filas al navegador.

Los resúmenes completos y rankings usan caché por revisión de archivo. Cada filtro define su universo; el top se calcula después de filtrar por unidades y se desempata por ID. La evidencia temporal de clientes está vinculada al hash del ZIP y no se reaplica a otra carga.

## Contratos

- `GET /api/salud`: estado básico sin credenciales.
- `GET /api/casos/{elite|olist}/resumen`: parámetros `mode`, `start`, `end`, `category`, `region`, `store_type`, `store`, `top=0|100|200`.
- `GET /api/casos/{caso}/exportar`: mismos filtros y `kind=categorias|productos`.
- `GET /api/casos/elite/validacion-clientes`: disponibilidad y reporte ligado a la fuente.
- `POST /api/casos/{caso}/importar`: multipart con CSV/ZIP; reemplaza solo una fuente válida.
- `POST /api/casos/elite/sincronizar-sqlserver`: consulta fija de solo lectura, requiere configuración.
- `POST /api/escenarios`: selección, producto opcional, descuento, cambio supuesto e inversión.
- `POST /api/escenarios/manual`: ejemplo hipotético con precio, costo y cantidad explícitos.

OpenAPI en `/openapi.json` y documentación interactiva en `/documentacion`.

## Límites

Entrega académica local, sin autenticación ni auditoría multiusuario. Antes de publicar: control de acceso, HTTPS y persistencia; deshabilitar cargas si no están protegidas. Las cachés pueden recalcularse. No hay optimizador matemático ni pronóstico. El DW original es mensual y requiere una adecuación para análisis diarios. Se utilizan ISO/IEEE como referencias, sin certificación.

Los detalles y evidencia están en [ACTUALIZACION_V2.md](ACTUALIZACION_V2.md).

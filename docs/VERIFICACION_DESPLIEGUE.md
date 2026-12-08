# Verificación de despliegue · 8 de diciembre de 2026

Se cargó el DW remoto de MonsterASP.NET mediante ODBC Driver 18 con Encrypt=yes y TrustServerCertificate=no. Se conservaron las restricciones e índices del esquema base, con event_date y etl_carga como extensiones documentadas.

Conteos: 100.000 clientes en la dimensión, 2.000 productos, 100 proveedores, 20 establecimientos, 500 empleados, 12 meses, 4 medios de pago y 1.000.000 de registros en fact_ventas. Las ventas contienen 10.508.971 unidades; valor comercial estimado 8.621.562.381,26 u. m.; margen bruto estimado 6.447.386.728,67 u. m.

Los archivos de datos y log asignados al finalizar la carga suman 352.321.536 bytes (336 MiB), por debajo de la cuota de 1.024 MB del proveedor. Es una medición posterior a la carga, no la estimación inicial.

Se comparó SQL Server con la base analítica original para: todo el dataset; Toys + Express + top 200; tienda 14 del 3 al 30 de noviembre de 2025; y una selección sin datos desde enero de 2026. Coinciden registros, unidades, clientes, productos, valor, costo y margen, con tolerancia de 0,01 para importes. También coincide el número de cruces categoría–establecimiento. Detalle: deploy/verificacion-sqlserver.json.

El backend pasó las 20 pruebas existentes y el frontend compiló con TypeScript y Vite. Las credenciales y logs de carga están excluidos de Git; no se introdujeron credenciales en el frontend. Las cargas desde la página pública están deshabilitadas.

Los indicadores siguen siendo estimaciones a partir del catálogo. El despliegue no demuestra respuesta a campañas ni convierte los escenarios de Excel/Solver en resultados comerciales realizados.

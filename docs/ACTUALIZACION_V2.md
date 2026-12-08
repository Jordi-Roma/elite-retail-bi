# Actualización del 7 de diciembre de 2026

## Problema y alcance

La información del caso permite contar ventas y estimar márgenes, pero no comprobar el cobro ni el costo histórico de cada transacción. La solución evalúa condiciones promocionales; no afirma que la empresa tenga pérdidas ni reconstruye datos inexistentes.

Los análisis de clientes se mantienen como evidencia exploratoria. No se usa RFM ni preferencia de categoría como promesa de respuesta superior: la comparación temporal no la respaldó.

## Fuentes y arquitectura

Frontend React/TypeScript → FastAPI → SQLite de solo lectura por consulta para el original publicado. Las fuentes pequeñas CSV y Olist conservan el almacenamiento JSON anterior. La fuente de cada caso y la demostración son independientes.

`app/publicado.py` importa el ZIP original: valida dimensiones, relaciones y cantidades; conserva diferencias empleado–tienda y actividad de productos inactivos como incidencias; guarda solo campos analíticos e identificadores de cliente seudonimizados. Construye una base temporal y la sustituye al terminar. Las claves repetidas de dimensiones se rechazan, en lugar de sobrescribirse silenciosamente.

Las consultas del original son parametrizadas. El top se restringe a 0/100/200 y se calcula por unidades después de filtrar. El conjunto elegido se materializa temporalmente para las agregaciones. Los resúmenes completos y tops se guardan en caché por revisión del archivo; la caché no altera los hechos.

La base local no reemplaza el DW de SQL Server. Su creación, ETL y validación requieren evidencia propia. El script del ingeniero se conserva sin cambios.

## Indicadores y semántica

- Elite cuenta registros transaccionales, no pedidos/cestas independientes. Unidades y clientes son agregados diferentes.
- Valor y margen usan el catálogo. No se presenta GBP como moneda confirmada; `XXX` representa moneda no especificada y la interfaz muestra u. m.
- Margen por unidad = margen acumulado / unidades acumuladas, no promedio simple de porcentajes.
- Los gráficos y tablas indican alcance: todas las ventas o top, fechas, categoría, región y formato.
- Olist conserva pedidos distintos, precios de ítems entregados sin flete y margen no disponible.

## Validación de clientes

`evidencia/validacion_clientes.json` contiene grupos calculados con historial y evaluados después. Cortes: enero–junio frente a julio–diciembre, primer frente a segundo trimestre, tercero frente a cuarto trimestre. No son tres replicaciones independientes.

La referencia principal incluye 99.300 clientes con historia en el primer semestre. Margen posterior promedio: alto 32.397,45, intermedio 32.432,23 y bajo 32.415,91. La categoría histórica coincide con el 10,07 % de registros posteriores frente al 10,76 % de la referencia Electrónica. No es una tasa de conversión ni un experimento de ofertas.

El endpoint verifica el hash del ZIP contra el de la evidencia. Otra carga no recibe conclusiones de esta fuente. Los resultados históricos no cambian al aplicar filtros comerciales: la pantalla lo identifica explícitamente.

## Modelo promocional

Sean R el valor de referencia, C su costo de catálogo, Q las unidades, d el descuento y I la inversión:

- Q' = redondeo a unidades enteras de Q × (1 + cambio supuesto).
- R' = (R/Q) × (1 − d) × Q'.
- C' = (C/Q) × Q'.
- Contribución = R' − C' − I.
- Diferencia = contribución − (R − C).
- Si el margen unitario promocional es positivo, unidades necesarias = techo de ((R − C + I) / margen unitario promocional).

Para carteras se supone mezcla constante y el umbral no asigna unidades a cada SKU. No hay optimizador ni pronóstico. El ejemplo manual se identifica como independiente del dataset.

Comprobación: precio 100, costo 60, Q=100, descuento 10 %, I=500 y aumento supuesto 50 % → Q'=150, contribución 4.000 y variación 0. Sin aumento de unidades, contribución 2.500. Sin I, el umbral es 134 unidades.

## Evidencia de pruebas

20 pruebas unitarias aprobadas: reglas anteriores más umbrales, inversión, ausencia de costos, carga atómica, filtros, conciliación, seudonimización y vinculación de evidencia. Compilación TypeScript/Vite correcta. Navegador: recorrido de las seis secciones, producto 1132, ejemplo de 150 unidades, cambio de período de validación, incidencias de calidad y Olist sin costo. Vista 1440 y 390 px; sin desbordamiento horizontal del documento ni errores JavaScript observados.

Quedan pendientes pruebas de carga de producción, auditorías formales y la validación de SQL Server. Los importes y los supuestos no se convierten en resultados reales de una campaña.

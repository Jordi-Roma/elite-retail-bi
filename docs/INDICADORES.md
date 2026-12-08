# Indicadores y escenarios

Elite original: registros transaccionales identificados por `txn_id`; no se supone una cesta/pedido independiente. La moneda no está confirmada: u. m. Olist: pedidos distintos y BRL, con ítems entregados y sin flete. Las fuentes no se consolidan.

| Indicador | Cálculo |
|---|---|
| Unidades | Suma de cantidades; en Olist cada ítem es una unidad. |
| Valor comercial estimado Elite | Cantidad × precio de catálogo. |
| Margen bruto estimado Elite | Cantidad × (precio de catálogo − costo unitario). |
| Margen por unidad | Margen acumulado / unidades acumuladas. |
| Margen porcentual | Margen / valor comercial × 100, con denominador positivo. |
| Registros Elite | Cantidad de txn_id distintos cargados. |
| Clientes | Identificadores distintos de la selección. |
| Unidades por establecimiento | Unidades del formato / establecimientos con actividad en la selección. |

Faltar costos produce margen no disponible, nunca costo cero. Los precios del catálogo no reconstruyen descuentos o costos históricos. Los nombres de productos se conservan como en la fuente, aunque algunos no parezcan descripciones comerciales naturales.

## Clientes

Los segmentos descriptivos de demostración no se presentan como predictores. Para el original, RFM usa quintiles del historial, con score alto >=12, intermedio 8–11 y bajo <=7. Se evalúan compras posteriores, incluyendo clientes sin actividad posterior. La recencia se calcula al cierre de cada período de formación, sin utilizar el futuro.

La preferencia de categoría requiere al menos tres registros anteriores, dos en la categoría líder y ausencia de empate. La comparación no mide conversión ni resultados de promociones. El reporte completo y sus límites están en `backend/evidencia/validacion_clientes.json`.

## Modelo de escenarios

R = valor de referencia, C = costo de referencia, Q = unidades, d = descuento decimal, I = inversión.

Q' = redondeo entero de Q × (1 + cambio supuesto). R' = R/Q × (1−d) × Q'. C' = C/Q × Q'. Contribución = R' − C' − I. Variación = contribución − (R−C).

Si R/Q × (1−d) − C/Q > 0, unidades necesarias = techo de ((R−C+I) / margen unitario promocional). El descuento máximo para conservar la referencia con Q' se calcula despejando d en esa ecuación; si es negativo, no hay descuento no negativo viable con esos supuestos.

Para una cartera se mantiene su mezcla. El modelo no asigna unidades por SKU, no estima elasticidad, no incorpora gastos no declarados y no resuelve una optimización. La cantidad adicional y la inversión son supuestos. Ver [ACTUALIZACION_V2.md](ACTUALIZACION_V2.md).

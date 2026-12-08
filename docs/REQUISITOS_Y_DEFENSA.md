# Requisitos y defensa

Problema: la información disponible no permite comprobar cobros, descuentos y costos históricos por venta. La solución compara condiciones promocionales mediante estimaciones explícitas; no declara pérdidas de la empresa ni recupera hechos ausentes.

| ID | Requisito y aceptación |
|---|---|
| RF01 | Casos y modos separados; cambiar a Olist no conserva cifras ni moneda de Elite. |
| RF02 | Fuente, cobertura y origen de precios/costos visibles. |
| RF03 | Totales originales: 1.000.000 registros, 10.508.971 unidades y margen estimado 6.447.386.728,67. |
| RF04 | Filtros y top definen el universo; no se presenta top 200 como todo el catálogo. |
| RF05 | Validación de clientes vinculada al hash de fuente y con resultado negativo visible. |
| RF06 | Descuento y volumen son independientes; se muestra umbral e inversión. |
| RF07 | Sin costos no se calcula contribución; una carga inválida preserva la anterior. |
| RF08 | Exportación conserva alcance, moneda, fuente y etiquetas estimadas. |
| RNF01 | Interfaz en español, menú móvil, etiquetas y tablas desplazables. |
| RNF02 | No se muestran resultados obsoletos tras cambiar supuestos. |
| RNF03 | Credenciales fuera del código; interfaz sin datos de contacto de clientes. |

## Fases

1. Problema y objetivos: definidos para evaluar contribución y promociones.
2. Datos: fuente original integrada en la base analítica; DW/ETL en SQL Server pendientes de evidencia propia.
3. Análisis: indicadores, validación temporal y modelo determinista implementados. La segmentación no mostró una ventaja posterior clara.
4. Finanzas/marketing: herramienta disponible; oferta, duración, público y presupuesto empresariales por definir.
5. Optimización: pendiente de alternativas y restricciones reales o supuestos documentados. El simulador no se presenta como optimizador.
6. BI: interfaz integrada; recomendación final y piloto pendientes de completar la propuesta.

ISO/IEC/IEEE 29148 orienta requisitos; ISO/IEC 25010 calidad; ISO/IEC/IEEE 42010 arquitectura; ISO/IEC/IEEE 29119 pruebas. No existe declaración de certificación.

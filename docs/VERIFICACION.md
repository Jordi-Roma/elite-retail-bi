# Verificación de la actualización

Fecha de revisión: 7 de diciembre de 2026.

- 20 pruebas unitarias aprobadas. Comando: `python -m unittest discover -s tests -v` desde backend.
- TypeScript y compilación Vite de producción correctos.
- Totales de la carga original conciliados: 1.000.000 registros; 10.508.971 unidades; valor estimado 8.621.562.381,26; margen estimado 6.447.386.728,67.
- Top 200: 200 productos; Juguetes lidera margen estimado con 91.170.961,38. Se utiliza el mismo desempate por ID del análisis.
- Evidencia de clientes vinculada a la huella de la fuente. Una fuente diferente no recibe su validación.
- Ejemplo financiero: precio 100, costo 60, 100 unidades base, descuento 10 %, inversión 500 y aumento supuesto 50 % → 150 unidades y contribución 4.000. Sin aumento, contribución 2.500.
- Chrome: navegación de las seis secciones, selección de producto, ejemplo manual, cambio de corte temporal, calidad y Olist sin costos.
- Vista 1440 px y móvil 390 px. Sin errores JavaScript observados ni desbordamiento horizontal global. Las tablas amplias tienen desplazamiento interno.
- Los resultados se invalidan al cambiar supuestos; no se conserva una evaluación de parámetros anteriores.

Se conservaron los archivos originales. No se ejecutó el script de SQL Server, no se realizó un despliegue externo ni una prueba real de campañas. No se efectuó auditoría formal de accesibilidad, seguridad o carga de producción. Estos controles no certifican conformidad ISO/IEEE.

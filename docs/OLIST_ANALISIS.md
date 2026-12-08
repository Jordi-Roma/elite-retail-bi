# Olist: evidencia y alcance de la entrega

Olist es un caso independiente en BRL. Fuente: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce. Los autores lo publican bajo CC BY-NC-SA 4.0; esta implementación es académica. Se mantiene la atribución y no se presentan datos actuales de la empresa.

El DW SQLite conserva los hechos de pedido, artículo, pago y primera reseña, con dimensiones de cliente, producto, vendedor y fecha. Los datos se sirven como un lote versionado, no en vivo. Elite mantiene SQL Server: no se afirma una carga remota de Olist.

## Reproducir el análisis

Descargar el ZIP original como `olist_original.zip` en una carpeta de trabajo. Definir `OLIST_WORKDIR` con esa carpeta. Instalar pandas, NumPy, SciPy y scikit-learn en un entorno de análisis; ejecutar `deploy/olist/analizar_olist.py` y después `deploy/olist/modelos_olist.py`. La primera ejecución produce el DW y la evidencia; la segunda añade pruebas temporales y las ocho alternativas binarias. El ZIP y los entornos de análisis no se publican en el repositorio.

Se excluyen coordenadas y comentarios libres. Los IDs de clientes se seudonimizan. Los índices únicos y las relaciones se validaron para el lote de la entrega. `base_datos/DW_Olist_SQLite.sql` conserva el esquema final. El seed comprimido incluye la base validada y `backend/evidencia/olist_analisis.json` sus resultados.

El servidor descomprime el seed en DATA_DIR al arrancar. Cargas públicas deshabilitadas. Si se reemplaza la fuente, reconstruir evidencia y seed de forma conjunta; no mezclar una prueba antigua con otra carga.

## Reglas

- Ventas: price de artículos de pedidos entregados; flete y pagos por separado.
- Puntualidad: un pedido con fechas válidas; comparar días calendario.
- Reseñas: primera por fecha de creación, respuesta e ID. Última como sensibilidad.
- Modelo de riesgo: entrenamiento temporal con etiquetas conocidas antes de la prueba; no usar reseñas ni entrega final como predictores.
- Optimización: maximizar retrasos potencialmente evitados bajo presupuesto, horas y dos acciones; no equivale a rentabilidad.
- Beneficios económicos, costos y eficacia del piloto son supuestos. El piloto no fue ejecutado.

## Verificación

Backend: desde backend, `python -m unittest discover -s tests -v`. Frontend: desde frontend, `npm run build`. Las pruebas contrastan conteos del seed, sumas, filtros, denominadores de pedido, fuentes sin costos y las ocho combinaciones.

Las pantallas de investigación usan el universo completo y lo identifican; los filtros comerciales no recalculan la prueba temporal. No se afirma haber creado Power BI o ejecutado Excel Solver para este caso.

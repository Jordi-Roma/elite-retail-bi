# Despliegue académico gratuito

- Frontend: https://elite-retail-bi-jordi.onrender.com
- Backend: https://elite-retail-api-jordi.onrender.com
- SQL Server: base db86010 en MonsterASP.NET, cifrado y verificación de certificado.
- Repositorio privado: https://github.com/Jordi-Roma/elite-retail-bi

El backend sirve las consultas de Elite desde SQL Server cuando ANALYTICS_SOURCE=sqlserver. Sin esa variable, conserva el comportamiento analítico local. No cambia automáticamente a SQLite si falla el DW: informa la indisponibilidad. Olist conserva su caso separado.

La carga `deploy/cargar_dw.py` utiliza el esquema del docente sin crear otra base en el servidor compartido. Añade event_date a fact_ventas para preservar el día original y etl_carga para controlar la fuente y la conciliación. txn_id se mapea a sale_id y sale_detail_id sin afirmar que represente una cesta. Se omiten datos personales de contacto; los IDs de cliente y empleado mantienen las relaciones.

La carga se ejecuta en lotes de 5.000 filas con commit. Puede reiniciarse: consulta las claves naturales y omite las existentes. Las restricciones FK y las comprobaciones de cantidades y precios permanecen activas. Solo marca la carga completa si filas, unidades, valor y costo coinciden con el archivo de origen y todas las transacciones conservan su fecha diaria.

Variables del backend: SQLSERVER_CONNECTION_STRING (secreta), ANALYTICS_SOURCE=sqlserver, CORS_ORIGINS=https://elite-retail-bi-jordi.onrender.com, ALLOW_DATA_IMPORT=false. El contenedor incluye ODBC Driver 18 y corre con usuario sin privilegios. El frontend solo recibe VITE_API_URL=https://elite-retail-api-jordi.onrender.com.

No publicar archivos .env ni sus exportaciones. backend/.env.deployment es una configuración local de administración excluida de Git. El secreto SQL nunca se incluye en el frontend. La caché de resultados del DW se conserva en memoria durante la vida del proceso; un reinicio invalida esa caché.

La imagen contiene una copia analítica reproducible del dataset publicado para la demostración local y la validación de procedencia. Los indicadores de Elite en modo SQL se calculan mediante consultas al DW, no desde esa copia. Los importes siguen siendo estimaciones de catálogo, no precios cobrados.

Limitaciones: Render Free puede suspender el backend por inactividad. La primera visita o consulta puede tardar. El plan gratuito de MonsterASP.NET es para pruebas académicas y no incluye backups automáticos garantizados. Mantener el ZIP original y los scripts permite reconstruir el DW. No se contrató ningún servicio de pago. Excel Solver y Power BI siguen siendo artefactos locales separados.

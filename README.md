# Nexo BI · Evaluación de decisiones comerciales

Aplicación académica con backend Python/FastAPI y frontend React/TypeScript/Vite. Diseño celeste adaptable a computadora y celular. **Elite Retail es el caso principal**; Olist se conserva como aplicación adicional e independiente.

## Sitio publicado

Frontend: https://elite-retail-bi-jordi.onrender.com. Backend: https://elite-retail-api-jordi.onrender.com. El despliegue permite activar las consultas al DW de SQL Server con `ANALYTICS_SOURCE=sqlserver`. La fuente activa y el estado real del DW se comprueban en `/api/salud` y `/api/dw/estado`. Ver [despliegue y carga](docs/DESPLIEGUE.md).

## Iniciar la aplicación

En esta entrega las dependencias ya están instaladas en la carpeta final. Abrí `iniciar-backend.cmd` y `iniciar-frontend.cmd`, uno en cada ventana. Después ingresá a **http://localhost:5173**. API y contrato OpenAPI: **http://127.0.0.1:8000/documentacion**.

También podés usar dos terminales de VS Code desde la raíz del proyecto:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm.cmd run dev
```

## Qué cambió en esta versión

- Elite inicia en **Datos publicados**, con **1.000.000 de registros originales, 10.508.971 unidades, 2.000 productos y 99.996 clientes con actividad**.
- En modo local las transacciones se consultan en SQLite. En el despliegue, al activar SQL Server, los indicadores se calculan directamente sobre el DW y el navegador recibe agregados. La carga y conciliación se realizan con `deploy/cargar_dw.py`.
- Se muestran ventas y margen **estimados** con precios y costos del catálogo. Los CSV no confirman una moneda: la interfaz usa **u. m.**, sin atribuir automáticamente GBP.
- Hay filtros de fechas, categoría, región y tipo de establecimiento, más comparación de todos los productos o top 100/200 por unidades. El desempate del original utiliza ID ascendente.
- Se pueden explorar categorías, productos y formatos; distinguir total y promedio por establecimiento; buscar productos y llevar uno al simulador.
- La sección de clientes expone la validación temporal RFM y de preferencia de categoría: **no se validó una ventaja comercial de esos métodos**. No se promete respuesta a campañas.
- El simulador calcula contribución tras inversión, variación, unidades necesarias, aumento de volumen, descuento máximo compatible y sensibilidad. Permite cartera, producto o ejemplo hipotético.
- El informe y el roadmap distinguen implementación de pendientes: el optimizador con restricciones empresariales y la carga del DW no se presentan como terminados.

## Procedencia y límites

Fuente Elite: [Noah Taylson, Elite Retail Transaction Dataset – UK](https://www.kaggle.com/datasets/noahtaylson/elite-retail-transaction-dataset-uk). El original descargado tiene SHA-256 `0e34a3242fbb3d7292387379d2ad7d336b002aa75a6b03e6dea8004d21ec2d7d`. La procedencia operativa no está verificada como operaciones auténticas de una empresa. Son los archivos publicados, no una demostración generada por esta app.

El original no registra precios cobrados, descuentos, costos históricos, stock o respuesta a campañas. El modelo evalúa condiciones bajo supuestos y no recupera información ausente. No se pronostica demanda ni se demuestra causalidad. La inversión y el volumen futuro son parámetros hipotéticos.

Olist: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Se conserva su importación y demostración, separadas de Elite. Solo se analizan pedidos entregados, sin flete; no se inventan costos ni margen. Respetá las licencias y condiciones de las fuentes al redistribuirlas.

## Cargar o sustituir datos

Desde **Fuentes y calidad**, Elite acepta el ZIP original con sus siete CSV o un CSV normalizado con los encabezados de `datos_ejemplo/elite_plantilla.csv`. Máximo 30 MB comprimidos y 180 MB descomprimidos. La nueva fuente solo sustituye la anterior si la validación termina correctamente.

También se puede reconstruir la base analítica desde el ZIP:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.publicado "C:\ruta\elite_original.zip"
```

La validación de clientes de `backend/evidencia/validacion_clientes.json` se muestra únicamente cuando la fuente cargada coincide con su hash. Si cambiás de archivo o usás CSV/SQL Server, no se presentan resultados temporales de otra fuente.

Para Olist: ZIP con pedidos, ítems, clientes y productos; opcionales pagos, reseñas y traducción de categorías. Excluí geolocalización si el ZIP completo supera el límite.

## SQL Server y DW

`base_datos/DW_Elite_Retail_Destino.sql` es el esquema base del ingeniero. El cargador `deploy/cargar_dw.py` crea sus tablas en la base alojada, añade la fecha diaria y el control de carga, e integra los CSV por lotes. Omite nombres y datos de contacto personales. No se ejecuta automáticamente al iniciar el backend. `base_datos/exportar_elite.sql` es una consulta de solo lectura. Configurá `SQLSERVER_CONNECTION_STRING` en `backend/.env` e instalá Microsoft ODBC Driver 18 si vas a sincronizar.

El esquema original tiene tiempo mensual. Para análisis diarios o recencia desde el DW debe preservarse la fecha original. `txn_id` no demuestra la existencia de una cesta. Debe documentarse su mapeo a la tabla de hechos y la procedencia de los precios/costos de referencia. Las dimensiones SCD1 no reconstruyen historia ausente.

## Verificación

```powershell
cd backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
cd frontend
npm.cmd run build
```

Se verificaron 20 pruebas de negocio y carga, conciliación de totales, filtros, top 200, validación vinculada a la fuente, navegación, ejemplo financiero, vista móvil y ausencia de margen inventado en Olist. La documentación está en `docs/`.

## Instalación en otra computadora

Requisitos: Python 3.11/3.12 y Node.js 20.19+ o 22.12+.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
Copy-Item .env.example .env
```

```powershell
cd frontend
npm.cmd ci
```

Si no copiaste los datos, reconstruí la base con el ZIP. La demostración se mantiene disponible por separado. El primer cálculo de una selección amplia puede tardar; los resúmenes generales y rankings se guardan en caché junto a la fuente y se invalidan al cambiarla.

## Alcance de publicación

Aplicación académica local, sin autenticación ni permisos multiusuario. Antes de publicarla agregá controles de acceso y almacenamiento persistente o deshabilitá importaciones con `ALLOW_DATA_IMPORT=false`. No subas `.env` ni datos personales. No se realizó un despliegue externo.

`VITE_API_URL` configura el origen HTTPS del backend sin `/api`; `CORS_ORIGINS` permite los orígenes del frontend. `DATA_DIR` contiene fuentes y cachés y necesita persistencia. La base importada está excluida del repositorio por `.gitignore`; debe aprovisionarse al desplegar.

Se usan ISO/IEEE como referencias de documentación y calidad, sin afirmar certificación ni cumplimiento formal.

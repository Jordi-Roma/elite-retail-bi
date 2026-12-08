"""Carga reproducible de los CSV originales y consultas agregadas, sin exponer PII."""
import csv
import hashlib
import io
import json
import math
import os
import sqlite3
import uuid
import zipfile
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from .data import DATA_DIR, anonymous

DB = DATA_DIR / 'elite_original.sqlite'
EVIDENCE = Path(__file__).resolve().parents[1] / 'evidencia' / 'validacion_clientes.json'
SOURCE_URL = 'https://www.kaggle.com/datasets/noahtaylson/elite-retail-transaction-dataset-uk'


def connect(path=None):
    path=DB if path is None else path
    connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def available():
    if not DB.exists():
        return False
    legacy = DATA_DIR / 'elite.json'
    return not legacy.exists() or DB.stat().st_mtime_ns >= legacy.stat().st_mtime_ns


def metadata():
    with closing(connect()) as db:
        return json.loads(db.execute('SELECT value FROM configuracion WHERE name=?', ('metadata',)).fetchone()[0])


def import_archive(raw):
    """Sustituye la fuente solo después de validar y cerrar la nueva base completa."""
    required = {
        'sales_raw_oltp.csv': {'txn_id', 'customer_id', 'product_id', 'store_id', 'staff_id', 'quantity', 'payment_method', 'event_time'},
        'customers_master.csv': {'customer_id'},
        'products_catalog.csv': {'product_id', 'product_name', 'category_id', 'supplier_id', 'retail_price', 'unit_cost', 'is_active'},
        'product_categories.csv': {'category_id', 'category_name'},
        'store_locations.csv': {'store_id', 'store_name', 'store_type', 'region'},
        'staff_records.csv': {'staff_id', 'store_id'},
        'supplier_directory.csv': {'supplier_id', 'country'},
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = DATA_DIR / f'elite_{uuid.uuid4().hex}.sqlite.tmp'
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive, closing(sqlite3.connect(temporary)) as db:
            if sum(f.file_size for f in archive.infolist()) > 180 * 1024 * 1024:
                raise ValueError('El ZIP supera 180 MB descomprimidos.')
            names = {}
            for name in archive.namelist():
                basename = Path(name).name
                if basename in names and basename in required:
                    raise ValueError(f'El ZIP contiene dos archivos llamados {basename}.')
                names[basename] = name
            missing = required.keys() - names.keys()
            if missing:
                raise ValueError('Faltan archivos originales: ' + ', '.join(sorted(missing)))

            def read(name):
                stream = io.TextIOWrapper(archive.open(names[name]), encoding='utf-8-sig', newline='')
                reader = csv.DictReader(stream)
                missing_fields = required[name] - set(reader.fieldnames or [])
                if missing_fields:
                    raise ValueError(f'Columnas faltantes en {name}: ' + ', '.join(sorted(missing_fields)))
                return reader

            def dimension(name, key):
                records = {}
                for row in read(name):
                    if not row[key] or row[key] in records:
                        raise ValueError(f'Clave vacía o repetida en {name}. Revisá {key}.')
                    records[row[key]] = row
                if not records:
                    raise ValueError(f'{name} está vacío.')
                return records

            customers = dimension('customers_master.csv', 'customer_id')
            products = dimension('products_catalog.csv', 'product_id')
            categories = dimension('product_categories.csv', 'category_id')
            stores = dimension('store_locations.csv', 'store_id')
            staff = dimension('staff_records.csv', 'staff_id')
            suppliers = dimension('supplier_directory.csv', 'supplier_id')
            db.executescript('''
                CREATE TABLE ventas(txn TEXT PRIMARY KEY,customer TEXT NOT NULL,product TEXT NOT NULL,
                    store TEXT NOT NULL,staff TEXT NOT NULL,qty INTEGER NOT NULL,payment TEXT NOT NULL,
                    day TEXT NOT NULL,category TEXT NOT NULL,region TEXT NOT NULL,revenue REAL NOT NULL,cost REAL NOT NULL,tier TEXT);
                CREATE TABLE productos(product TEXT PRIMARY KEY,name TEXT,category TEXT,supplier TEXT,country TEXT,unit_price REAL,unit_cost REAL,active INTEGER);
                CREATE TABLE tiendas(store TEXT PRIMARY KEY,name TEXT,type TEXT,region TEXT);
                CREATE TABLE configuracion(name TEXT PRIMARY KEY,value TEXT);
            ''')
            catalog = []
            for key, p in products.items():
                if p['category_id'] not in categories or p['supplier_id'] not in suppliers:
                    raise ValueError('Un producto no tiene categoría o proveedor relacionado.')
                price, cost = float(p['retail_price']), float(p['unit_cost'])
                if not math.isfinite(price) or not math.isfinite(cost) or min(price, cost) < 0:
                    raise ValueError('El catálogo contiene precios o costos inválidos.')
                p['_price'], p['_cost'] = price, cost
                p['_category'] = categories[p['category_id']]['category_name']
                catalog.append((key, p['product_name'], p['_category'], p['supplier_id'], suppliers[p['supplier_id']]['country'], price, cost, int(p['is_active'])))
            db.executemany('INSERT INTO productos VALUES (?,?,?,?,?,?,?,?)', catalog)
            db.executemany('INSERT INTO tiendas VALUES (?,?,?,?)', [(k, s['store_name'], s['store_type'], s['region']) for k, s in stores.items()])
            quality = Counter()
            batch = []
            customer_hash = {k: anonymous(k) for k in customers}

            def flush():
                before = db.total_changes
                db.executemany('INSERT OR IGNORE INTO ventas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', batch)
                quality['duplicates'] += len(batch) - (db.total_changes - before)
                batch.clear()

            for row in read('sales_raw_oltp.csv'):
                quality['original_rows'] += 1
                try:
                    p, s, e, c = products[row['product_id']], stores[row['store_id']], staff[row['staff_id']], customers[row['customer_id']]
                    if not row['txn_id']:
                        raise ValueError()
                    qty = int(row['quantity'])
                    day = date.fromisoformat(row['event_time'][:10]).isoformat()
                    if qty <= 0:
                        raise ValueError()
                    revenue, cost = qty * p['_price'], qty * p['_cost']
                    if not math.isfinite(revenue) or not math.isfinite(cost):
                        raise ValueError()
                    if e['store_id'] != row['store_id']:
                        quality['employee_store_mismatch'] += 1
                    if p['is_active'] == '0':
                        quality['inactive_product_events'] += 1
                    batch.append((row['txn_id'], customer_hash[row['customer_id']], row['product_id'], row['store_id'], row['staff_id'], qty,
                                  row['payment_method'] or 'Sin información', day, p['_category'], s['region'], revenue, cost, c.get('loyalty_tier', 'Sin información')))
                except (KeyError, ValueError, TypeError):
                    quality['rejected_rows'] += 1
                if len(batch) >= 10000:
                    flush()
            flush()
            count = db.execute('SELECT COUNT(*) FROM ventas').fetchone()[0]
            if not count:
                raise ValueError('No se encontraron transacciones válidas.')
            meta = dict(source='publicado', label='Elite Retail · archivos originales de Kaggle', currency='XXX',
                        currency_confirmed=False, grain='transaccion', source_url=SOURCE_URL,
                        source_sha256=hashlib.sha256(raw).hexdigest(), snapshot_id=uuid.uuid4().hex,
                        imported_at=datetime.now(timezone.utc).isoformat(), original_rows=quality['original_rows'],
                        loaded_rows=count, rejected_rows=quality['rejected_rows'], duplicates=quality['duplicates'],
                        source_files=[dict(name=n, rows=quality['original_rows'] if n == 'sales_raw_oltp.csv' else len(v)) for n, v in [
                            ('sales_raw_oltp.csv', []), ('customers_master.csv', customers), ('products_catalog.csv', products),
                            ('product_categories.csv', categories), ('store_locations.csv', stores), ('staff_records.csv', staff), ('supplier_directory.csv', suppliers)]],
                        quality=dict(quality), exclusions=[], notes=[
                            'Se consultan los CSV originales publicados; su procedencia operativa real no está verificada.',
                            'Los importes usan retail_price y unit_cost del catálogo. No son cobros ni costos históricos comprobados.',
                            'La moneda no está declarada explícitamente en los CSV: se muestran unidades monetarias (u. m.).',
                            'txn_id identifica un registro transaccional, no una cesta o pedido independiente.',
                            'Se conservan ventas con diferencias empleado–tienda y productos actualmente inactivos; no se presume que sean inválidas.',
                            'Esta base analítica SQLite permite explorar el dataset. No acredita una carga del DW en SQL Server.',
                        ])
            db.execute('INSERT INTO configuracion VALUES (?,?)', ('metadata', json.dumps(meta, ensure_ascii=False)))
            db.executescript('CREATE INDEX ix_ventas_day ON ventas(day); CREATE INDEX ix_ventas_product ON ventas(product); CREATE INDEX ix_ventas_category ON ventas(category); CREATE INDEX ix_ventas_store ON ventas(store);')
            db.commit()
        os.replace(temporary, DB)
        summarize_cached.cache_clear()
        return meta
    finally:
        if temporary.exists():
            temporary.unlink()


def summary(filters):
    revision = DB.stat().st_mtime_ns
    return summarize_cached(revision, *(filters.get(k, '') for k in ('start', 'end', 'category', 'region', 'store_type', 'store', 'product')), int(filters.get('top', 0)))


@lru_cache(maxsize=24)
def summarize_cached(revision, start, end, category, region, store_type, store, product, top):
    disk_cache=DATA_DIR / f'elite_resumen_v3_{revision}_{top}.json' if not any((start,end,category,region,store_type,store,product)) else None
    if disk_cache and disk_cache.exists():
        return json.loads(disk_cache.read_text(encoding='utf8'))
    clauses, params = [], []
    for field, value, op in [('v.day', start, '>='), ('v.day', end, '<='), ('v.category', category, '='), ('v.region', region, '='), ('s.type', store_type, '='), ('v.store', store, '='), ('v.product', product, '=')]:
        if value:
            clauses.append(f'{field} {op} ?')
            params.append(value)
    where = ' AND '.join(clauses) or '1=1'
    base = f'base AS NOT MATERIALIZED (SELECT v.*,s.type store_type,s.name store_name FROM ventas v JOIN tiendas s ON s.store=v.store WHERE {where})'
    if top:
        base += f', selected AS (SELECT * FROM base WHERE product IN (SELECT product FROM base GROUP BY product ORDER BY SUM(qty) DESC,CAST(product AS INTEGER),product LIMIT {top}))'
    else:
        base += ', selected AS (SELECT * FROM base)'
    with closing(connect()) as db:
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('CREATE TEMP TABLE selected AS WITH '+base+' SELECT * FROM selected',params)
        def query(sql):
            return [dict(r) for r in db.execute(sql)]
        meta = json.loads(db.execute('SELECT value FROM configuracion WHERE name=?', ('metadata',)).fetchone()[0])
        overall = dict(db.execute('SELECT COUNT(*) total_loaded,SUM(qty) units,MIN(day) start,MAX(day) end FROM ventas').fetchone())
        k = query('SELECT COUNT(*) events,COALESCE(SUM(qty),0) units,COALESCE(SUM(revenue),0) revenue,COALESCE(SUM(cost),0) cost,COUNT(DISTINCT customer) customers,MIN(day) start,MAX(day) end,COUNT(DISTINCT product) products FROM selected')[0]
        def group(field):
            return query(f'''SELECT {field} name,ROUND(SUM(revenue),2) revenue,SUM(qty) units,COUNT(*) orders,
                         ROUND(SUM(revenue-cost),2) margin,ROUND(SUM(revenue-cost)/SUM(qty),2) margin_per_unit,
                         COUNT(DISTINCT product) products FROM selected GROUP BY {field} ORDER BY revenue DESC''')
        monthly = query("SELECT substr(day,1,7) month,ROUND(SUM(revenue),2) revenue,ROUND(SUM(revenue-cost),2) margin,COUNT(*) orders,SUM(qty) units FROM selected GROUP BY month ORDER BY month")
        products = query('''SELECT v.product id,p.name,p.category,COUNT(*) events,SUM(v.qty) units,
                         ROUND(SUM(v.revenue),2) revenue,ROUND(SUM(v.cost),2) cost,ROUND(SUM(v.revenue-v.cost),2) margin,
                         ROUND(SUM(v.revenue-v.cost)/SUM(v.qty),2) margin_per_unit,p.unit_price,p.unit_cost
                         FROM selected v JOIN productos p ON p.product=v.product GROUP BY v.product
                         ORDER BY units DESC,CAST(v.product AS INTEGER),v.product''')
        stores = query('''SELECT store id,store_name name,store_type type,region,COUNT(*) orders,SUM(qty) units,
                       ROUND(SUM(revenue),2) revenue,ROUND(SUM(revenue-cost),2) margin FROM selected GROUP BY store ORDER BY revenue DESC''')
        store_categories = query('''SELECT store store_id,store_name,store_type,region,category,SUM(qty) units,
                         ROUND(SUM(revenue-cost),2) margin,ROUND(SUM(revenue-cost)/SUM(qty),2) margin_per_unit
                         FROM selected GROUP BY store,category ORDER BY store_name,category''')
        people = query('''SELECT COUNT(*) customers,SUM(n>=2) repeats FROM (SELECT customer,COUNT(*) n FROM selected GROUP BY customer)''')[0]
        categories = group('category'); types = group('store_type')
        for row in types:
            nstores = sum(s['type'] == row['name'] for s in stores)
            row.update(stores=nstores,units_per_store=row['units']/nstores if nstores else None)
        findings = []
        if categories:
            lead = max(categories, key=lambda c: c['margin'])
            per_unit = max(categories, key=lambda c: c['margin_per_unit'])
            findings.extend([
                dict(title='Contribución total y por unidad', text=f"{lead['name']} lidera el margen estimado total; {per_unit['name']} presenta el mayor margen promedio por unidad dentro de esta selección.", kind='observado'),
                dict(title='Promociones con condiciones visibles', text='Los datos históricos no prueban la respuesta a un descuento. El simulador calcula el volumen necesario bajo supuestos explícitos.', kind='alcance'),
            ])
        revenue, cost, count = k['revenue'], k['cost'], k['events']
        margin = revenue-cost if count else None
        options = dict(categories=[r[0] for r in db.execute('SELECT DISTINCT category FROM productos ORDER BY category')],
                       regions=[r[0] for r in db.execute('SELECT DISTINCT region FROM tiendas ORDER BY region')],
                       store_types=[r[0] for r in db.execute('SELECT DISTINCT type FROM tiendas ORDER BY type')],
                       stores=[dict(r) for r in db.execute('SELECT store id,name,type,region FROM tiendas ORDER BY CAST(store AS INTEGER)')],
                       start=overall['start'], end=overall['end'])
        result=dict(metadata=meta, kpis=dict(revenue=round(revenue,2), cost=round(cost,2), orders=count, units=k['units'], customers=k['customers'],
                    product_count=k['products'],average_order=round(revenue/count,2) if count else None,gross_margin=round(margin,2) if margin is not None else None,
                    margin_rate=margin/revenue*100 if count and revenue else None, margin_per_unit=margin/k['units'] if count else None,
                    repeat_rate=people['repeats']/people['customers']*100 if people['customers'] else None,
                    late_rate=None,review=None,delivery_days=None,delivery_denominator=0,review_denominator=0),
                    trend=monthly,categories=categories,regions=group('region'),payments=group('payment'),store_types=types,stores=stores,store_categories=store_categories,products=products,
                    segments=[],profiles=[],reference_date=k['end'],findings=findings,
                    limitations=['Margen y valor comercial estimados con valores del catálogo; no equivalen a utilidad neta ni a cobros observados.',
                                 'La moneda de los CSV no está confirmada. u. m. significa unidades monetarias.',
                                 'No hay evidencia de respuesta a campañas ni stock disponible: el volumen futuro y la inversión son supuestos.',
                                 'Los resultados cambian con los filtros; un top de productos no representa todo el catálogo.'],
                    quality=dict(total_loaded=overall['total_loaded'],selected_rows=count,missing_cost=0,missing_category=0),options=options,
                    scope=dict(top=top,product_count=k['products'],estimated=True))
        if disk_cache:
            tmp=disk_cache.with_name(disk_cache.name+'.'+uuid.uuid4().hex+'.tmp')
            tmp.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')
            tmp.replace(disk_cache)
        return result


def validation():
    if not available() or not EVIDENCE.exists():
        return dict(available=False, reason='La validación temporal está vinculada a una carga específica del dataset original, no a la demostración.')
    report=json.loads(EVIDENCE.read_text(encoding='utf8'))
    if report.get('source_sha256') != metadata()['source_sha256']:
        return dict(available=False, reason='Esta fuente es diferente de la utilizada en la validación. No se reutilizan resultados de otra carga.')
    return dict(available=True, report=report)


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Importar el ZIP original de Elite Retail en la base analítica local.')
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    result=import_archive(args.archive.read_bytes())
    print(json.dumps(dict(loaded=result['loaded_rows'],source_sha256=result['source_sha256'],database=str(DB)),indent=2))

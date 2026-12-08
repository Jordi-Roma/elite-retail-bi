"""Carga incremental y verificable del dataset publicado en el DW alojado.

No carga nombres, correos, teléfonos ni direcciones personales. Las claves
de cliente conservan la integridad referencial. La fecha diaria se conserva
como extensión del esquema mensual proporcionado por el docente.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def rows(archive, name):
    return csv.DictReader(io.TextIOWrapper(archive.open(name), encoding='utf-8-sig'))


def insert(cursor, table, columns, values):
    if not values:
        return
    cursor.fast_executemany = True
    cursor.executemany(f"INSERT INTO dbo.{table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", values)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    load_dotenv(ROOT / 'backend/.env.deployment')
    connection = pyodbc.connect(os.environ['SQLSERVER_CONNECTION_STRING'], timeout=30)
    cursor = connection.cursor()
    connection.timeout = 180
    schema = (ROOT / 'base_datos/DW_Elite_Retail_Destino.sql').read_text(encoding='utf-8-sig')
    schema = schema[schema.index("IF OBJECT_ID(N'dbo.dim_tiempo'"):]
    for batch in re.split(r'^GO\s*$', schema, flags=re.MULTILINE):
        if batch.strip() and 'CREATE INDEX IX_fact_' not in batch and '-- Comprobación' not in batch:
            cursor.execute(batch)
    if not cursor.execute("SELECT COL_LENGTH('dbo.fact_ventas','event_date')").fetchval():
        cursor.execute('ALTER TABLE dbo.fact_ventas ADD event_date date NULL')
    cursor.execute("IF OBJECT_ID('dbo.etl_carga') IS NULL CREATE TABLE dbo.etl_carga (source_sha256 varchar(64) PRIMARY KEY, filas bigint NOT NULL, unidades bigint NOT NULL, valor decimal(28,4) NOT NULL, costo decimal(28,4) NOT NULL, estado varchar(20) NOT NULL, actualizado datetime2 NOT NULL DEFAULT SYSUTCDATETIME())")
    connection.commit()
    fingerprint = hashlib.file_digest(args.archive.open('rb'), 'sha256').hexdigest()
    with zipfile.ZipFile(args.archive) as archive:
        files = {Path(n).name: n for n in archive.namelist() if n.endswith('.csv')}
        def read(name):
            return rows(archive, files[name])
        categories = {r['category_id']: r for r in read('product_categories.csv')}
        products = {r['product_id']: r for r in read('products_catalog.csv')}
        staff = {r['staff_id']: r for r in read('staff_records.csv')}
        months = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
        # Natural keys make a restart safe; existing rows are never removed.
        def missing(table, key):
            return {str(r[0]) for r in cursor.execute(f'SELECT {key} FROM dbo.{table}')}
        existing = missing('dim_tiempo', 'tiempo_key')
        insert(cursor, 'dim_tiempo', ['tiempo_key','mes','nombre_mes','semestre','año'], [(202500+m,m,months[m-1],1 if m<=6 else 2,2025) for m in range(1,13) if str(202500+m) not in existing])
        existing = missing('dim_cliente', 'customer_id')
        insert(cursor, 'dim_cliente', ['customer_id','full_name','loyalty_tier_name','country','registration_date'], [(int(r['customer_id']),f"Cliente {r['customer_id']}",r['loyalty_tier'],r['country'],date.fromisoformat(r['registration_date'][:10])) for r in read('customers_master.csv') if r['customer_id'] not in existing])
        existing = missing('dim_producto', 'product_id')
        insert(cursor, 'dim_producto', ['product_id','product_name','sku_code','brand','color','material','weight_kg','reorder_level','is_active','category_name','department','category_manager'], [(int(r['product_id']),r['product_name'],r['sku_code'],r['brand'],r['color'],r['material'],Decimal(r['weight_kg']),int(r['reorder_level']),r['is_active'].lower() in ('true','1'),categories[r['category_id']]['category_name'],categories[r['category_id']]['department'],None) for r in products.values() if r['product_id'] not in existing])
        existing = missing('dim_proveedor', 'supplier_id')
        insert(cursor, 'dim_proveedor', ['supplier_id','company_name','city','country','credit_limit','payment_terms'], [(int(r['supplier_id']),r['company_name'],r['city'],r['country'],Decimal(r['credit_limit']),r['payment_terms']) for r in read('supplier_directory.csv') if r['supplier_id'] not in existing])
        existing = missing('dim_tienda', 'store_id')
        insert(cursor, 'dim_tienda', ['store_id','store_name','store_type','region','manager_name','opening_year','square_footage'], [(int(r['store_id']),r['store_name'],r['store_type'],r['region'],f"Empleado {r['manager_id']}",int(r['opening_year']),Decimal(r['square_footage'])) for r in read('store_locations.csv') if r['store_id'] not in existing])
        existing = missing('dim_empleado', 'staff_id')
        insert(cursor, 'dim_empleado', ['staff_id','staff_name','job_title','hire_date','is_full_time'], [(int(r['staff_id']),f"Empleado {r['staff_id']}",r['job_title'],date.fromisoformat(r['hire_date'][:10]),r['is_full_time'].lower() in ('true','1')) for r in staff.values() if r['staff_id'] not in existing])
        payments = sorted({r['payment_method'] for r in read('sales_raw_oltp.csv')})
        existing = missing('dim_metodo_pago', 'payment_method_id')
        insert(cursor, 'dim_metodo_pago', ['payment_method_id','payment_method_name'], [(i,p) for i,p in enumerate(payments,1) if str(i) not in existing])
        connection.commit()
        def mapping(table, natural, surrogate):
            return {str(r[0]):r[1] for r in cursor.execute(f'SELECT {natural},{surrogate} FROM dbo.{table}')}
        customers = mapping('dim_cliente','customer_id','cliente_key')
        prodkeys = mapping('dim_producto','product_id','producto_key')
        suppliers = mapping('dim_proveedor','supplier_id','proveedor_key')
        stores = mapping('dim_tienda','store_id','tienda_key')
        employees = mapping('dim_empleado','staff_id','empleado_key')
        paymentkeys = mapping('dim_metodo_pago','payment_method_name','metodo_pago_key')
        existing_txns = {r[0] for r in cursor.execute('SELECT sale_detail_id FROM dbo.fact_ventas')}
        columns = ['sale_id','sale_detail_id','tiempo_key','cliente_key','producto_key','proveedor_key','tienda_key','empleado_key','metodo_pago_key','quantity','unit_price','unit_cost','event_date']
        batch = []
        count = units = 0
        value = cost = Decimal(0)
        for r in read('sales_raw_oltp.csv'):
            txn, quantity = int(r['txn_id']), int(r['quantity'])
            product = products[r['product_id']]
            price, unitcost = Decimal(product['retail_price']), Decimal(product['unit_cost'])
            count += 1
            units += quantity
            value += price*quantity
            cost += unitcost*quantity
            if txn in existing_txns:
                continue
            day = date.fromisoformat(r['event_time'][:10])
            batch.append((txn,txn,day.year*100+day.month,customers[r['customer_id']],prodkeys[r['product_id']],suppliers[product['supplier_id']],stores[r['store_id']],employees[r['staff_id']],paymentkeys[r['payment_method']],quantity,price,unitcost,day))
            if len(batch)>=5000:
                insert(cursor,'fact_ventas',columns,batch)
                connection.commit()
                batch.clear()
                print(f'Cargados {count:,} registros de origen', flush=True)
        insert(cursor,'fact_ventas',columns,batch)
        connection.commit()
        actual = cursor.execute('SELECT COUNT_BIG(*),SUM(CONVERT(bigint,quantity)),SUM(sales_amount),SUM(cost_amount),COUNT_BIG(event_date) FROM dbo.fact_ventas').fetchone()
        assert tuple(actual[:4]) == (count,units,value,cost), f'Diferencia de conciliación: {actual}'
        assert actual[4] == count, 'Faltan fechas diarias'
        for name, column in [('tiempo','tiempo_key'),('producto','producto_key'),('tienda','tienda_key')]:
            cursor.execute(f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.fact_ventas') AND name='IX_fact_ventas_{name}') CREATE INDEX IX_fact_ventas_{name} ON dbo.fact_ventas({column})")
        cursor.execute('DELETE FROM dbo.etl_carga WHERE source_sha256=?',fingerprint)
        cursor.execute("INSERT INTO dbo.etl_carga(source_sha256,filas,unidades,valor,costo,estado) VALUES(?,?,?,?,?,'completo')",fingerprint,count,units,value,cost)
        connection.commit()
        size = cursor.execute('SELECT SUM(CONVERT(bigint,size))*8192 FROM sys.database_files').fetchval()
        print(json.dumps(dict(registros=count,unidades=units,valor=str(value),margen=str(value-cost),bytes_archivos=size,source_sha256=fingerprint),ensure_ascii=False),flush=True)
    connection.close()


if __name__=='__main__':
    main()


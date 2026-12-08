"""Consulta del DW alojado; las credenciales nunca se envían al navegador."""
import copy
import os
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache

import pyodbc

from . import publicado


def enabled():
    return os.getenv('ANALYTICS_SOURCE') == 'sqlserver'


def connect():
    return pyodbc.connect(os.environ['SQLSERVER_CONNECTION_STRING'], timeout=20)


def records(cursor, sql, params=()):
    cursor.execute(sql, params)
    names = [c[0] for c in cursor.description]
    def value(v):
        if isinstance(v, Decimal): return float(v)
        if isinstance(v, (date,datetime)): return v.isoformat()[:10]
        return v
    return [dict(zip(names, (value(v) for v in row))) for row in cursor.fetchall()]


def status():
    with closing(connect()) as db:
        row = db.cursor().execute("SELECT TOP 1 filas,unidades,estado FROM dbo.etl_carga WHERE estado='completo' ORDER BY actualizado DESC").fetchone()
        return dict(connected=True,loaded=bool(row),records=int(row[0]) if row else 0,units=int(row[1]) if row else 0)


def summary(filters):
    return summarize(*(filters.get(k,'') for k in ('start','end','category','region','store_type','store','product')),int(filters.get('top',0)))


@lru_cache(maxsize=24)
def summarize(start,end,category,region,store_type,store,product,top):
    with closing(connect()) as db:
        c = db.cursor()
        db.timeout=120
        source = records(c,"SELECT TOP 1 source_sha256,filas,unidades,CONVERT(varchar(33),actualizado,126)+'Z' imported_at FROM dbo.etl_carga WHERE estado='completo' ORDER BY actualizado DESC")
        if not source or source[0]['source_sha256'] != publicado.metadata()['source_sha256']:
            raise RuntimeError('El DW no tiene una carga completa que coincida con la fuente validada.')
        conditions=[]
        values=[]
        for field,value,op in [('f.event_date',start,'>='),('f.event_date',end,'<='),('p.category_name',category,'='),('s.region',region,'='),('s.store_type',store_type,'='),('s.store_id',store,'='),('p.product_id',product,'=')]:
            if value:
                conditions.append(f'{field}{op}?')
                values.append(value)
        where=' AND '.join(conditions) or '1=1'
        base_sql=f'''SELECT f.sale_detail_id txn,cl.customer_id customer,p.product_id product,s.store_id store,
            s.store_name,s.store_type,s.region,p.category_name category,f.quantity qty,
            f.event_date day,CAST(f.sales_amount AS float) revenue,CAST(f.cost_amount AS float) cost,
            mp.payment_method_name payment,p.product_name,pkey=p.producto_key
            INTO #base FROM dbo.fact_ventas f JOIN dbo.dim_cliente cl ON cl.cliente_key=f.cliente_key
            JOIN dbo.dim_producto p ON p.producto_key=f.producto_key
            JOIN dbo.dim_tienda s ON s.tienda_key=f.tienda_key
            JOIN dbo.dim_metodo_pago mp ON mp.metodo_pago_key=f.metodo_pago_key WHERE {where}'''
        # ODBC ejecuta consultas con parámetros en un ámbito preparado. Crear
        # la tabla fuera de ese ámbito evita que desaparezca al terminar.
        c.execute(base_sql.split(' WHERE ')[0].replace('SELECT ','SELECT TOP 0 ',1)+' WHERE 1=0')
        c.execute('INSERT INTO #base '+base_sql.replace('INTO #base ',''),values)
        if top:
            c.execute(f'SELECT * INTO #selected FROM #base WHERE product IN (SELECT TOP {top} product FROM #base GROUP BY product ORDER BY SUM(qty) DESC,product)')
        else:
            c.execute('SELECT * INTO #selected FROM #base')
        def query(sql):return records(c,sql)
        k=query('SELECT COUNT_BIG(*) events,COALESCE(SUM(qty),0) units,COALESCE(SUM(revenue),0) revenue,COALESCE(SUM(cost),0) cost,COUNT(DISTINCT customer) customers,MIN(day) start,MAX(day) [end],COUNT(DISTINCT product) products FROM #selected')[0]
        def group(field):
            return query(f'''SELECT {field} name,ROUND(SUM(revenue),2) revenue,SUM(qty) units,COUNT_BIG(*) orders,
                ROUND(SUM(revenue-cost),2) margin,ROUND(SUM(revenue-cost)/NULLIF(SUM(qty),0),2) margin_per_unit,
                COUNT(DISTINCT product) products FROM #selected GROUP BY {field} ORDER BY revenue DESC''')
        monthly=query("SELECT CONVERT(char(7),day,126) month,ROUND(SUM(revenue),2) revenue,ROUND(SUM(revenue-cost),2) margin,COUNT_BIG(*) orders,SUM(qty) units FROM #selected GROUP BY CONVERT(char(7),day,126) ORDER BY month")
        products=query('''SELECT CONVERT(varchar(20),v.product) id,MAX(v.product_name) name,MAX(v.category) category,COUNT_BIG(*) events,
            SUM(v.qty) units,ROUND(SUM(v.revenue),2) revenue,ROUND(SUM(v.cost),2) cost,ROUND(SUM(v.revenue-v.cost),2) margin,
            ROUND(SUM(v.revenue-v.cost)/NULLIF(SUM(v.qty),0),2) margin_per_unit,
            SUM(v.revenue)/NULLIF(SUM(v.qty),0) unit_price,SUM(v.cost)/NULLIF(SUM(v.qty),0) unit_cost
            FROM #selected v GROUP BY v.product ORDER BY units DESC,v.product''')
        stores=query('''SELECT CONVERT(varchar(20),store) id,store_name name,store_type type,region,COUNT_BIG(*) orders,SUM(qty) units,
            ROUND(SUM(revenue),2) revenue,ROUND(SUM(revenue-cost),2) margin FROM #selected GROUP BY store,store_name,store_type,region ORDER BY revenue DESC''')
        crosses=query('''SELECT CONVERT(varchar(20),store) store_id,store_name,store_type,region,category,SUM(qty) units,
            ROUND(SUM(revenue-cost),2) margin,ROUND(SUM(revenue-cost)/NULLIF(SUM(qty),0),2) margin_per_unit
            FROM #selected GROUP BY store,store_name,store_type,region,category ORDER BY store_name,category''')
        people=query('SELECT COUNT(*) customers,SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) repeats FROM (SELECT customer,COUNT_BIG(*) n FROM #selected GROUP BY customer) t')[0]
        categories=group('category')
        types=group('store_type')
        for row in types:
            n=sum(s['type']==row['name'] for s in stores)
            row.update(stores=n,units_per_store=row['units']/n if n else None)
        result=copy.deepcopy(publicado.summary({}))
        meta=result['metadata']
        meta['label']='DW SQL Server · datos publicados'
        meta['analytics_engine']='sqlserver'
        meta['imported_at']=source[0]['imported_at']
        meta['notes']=[n for n in meta.get('notes',[]) if 'SQLite' not in n]
        meta['notes'].append('Consultas al DW alojado en SQL Server. Las fechas diarias se conservan en event_date. Se omitieron los datos de contacto personales en la carga académica.')
        revenue,cost,count=k['revenue'],k['cost'],k['events']
        margin=revenue-cost if count else None
        result['kpis'].update(revenue=round(revenue,2),cost=round(cost,2),orders=count,units=k['units'],customers=k['customers'],product_count=k['products'],
            average_order=round(revenue/count,2) if count else None,gross_margin=round(margin,2) if margin is not None else None,
            margin_rate=margin/revenue*100 if revenue else None,margin_per_unit=margin/k['units'] if k['units'] else None,
            repeat_rate=people['repeats']/people['customers']*100 if people['customers'] else None)
        result.update(trend=monthly,categories=categories,regions=group('region'),payments=group('payment'),store_types=types,stores=stores,store_categories=crosses,products=products,reference_date=k['end'])
        result['scope'].update(top=top,product_count=k['products'])
        result['quality'].update(total_loaded=source[0]['filas'],selected_rows=count)
        result['findings']=[]
        if categories:
            lead=max(categories,key=lambda r:r['margin'])
            per_unit=max(categories,key=lambda r:r['margin_per_unit'])
            result['findings']=[dict(title='Contribución total y por unidad',text=f"{lead['name']} lidera el margen estimado total; {per_unit['name']} presenta el mayor margen promedio por unidad dentro de esta selección.",kind='observado')]
        return result


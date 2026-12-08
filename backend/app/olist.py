"""Olist warehouse queries. Separate order/item/payment grains; never infer margin."""
import copy
import itertools
import json
import os
import sqlite3
from functools import lru_cache
from contextlib import closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.getenv('DATA_DIR',str(ROOT/'datos')))
DB=DATA/'olist_dw.sqlite'
EVIDENCE=ROOT/'evidencia'/'olist_analisis.json'

def available(): return DB.exists() and EVIDENCE.exists()

@lru_cache(maxsize=1)
def investigation():
    return json.loads(EVIDENCE.read_text(encoding='utf8'))

def connect():
    db=sqlite3.connect(f'file:{DB.as_posix()}?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    source=db.execute('SELECT source_sha256 FROM etl_carga_olist LIMIT 1').fetchone()
    if not source or source[0]!=investigation()['source_sha256']:
        db.close()
        raise RuntimeError('El lote de Olist no coincide con la evidencia analítica.')
    return db

def query(db,sql,args=()): return [dict(r) for r in db.execute(sql,args)]

def summary(filters, include_products=False):
    return _summary(*(filters.get(k,'') for k in ['start','end','category','region','store_type','store','product']),int(filters.get('top',0)),include_products)

@lru_cache(maxsize=12)
def _summary(start,end,category,region,store_type,store,product,top,include_products):
    evidence=investigation()
    with closing(connect()) as db:
        conditions=["o.order_status='delivered'"]
        values=[]
        for col,value,op in [('o.date',start,'>='),('o.date',end,'<='),('p.category',category,'='),('o.customer_state',region,'='),('i.product_id',product,'=')]:
            if value:conditions.append(f'{col}{op}?');values.append(value)
        if store and store!='Marketplace':conditions.append('0=1')
        if store_type and store_type!='Comercio electrónico':conditions.append('0=1')
        db.execute('''CREATE TEMP TABLE selected AS SELECT i.order_id,i.order_item_id,i.product_id,p.category,
            o.customer_unique_id customer,o.customer_state region,o.date,i.price revenue,i.freight_value freight,
            o.late,o.delivery_days,o.review_score review,COALESCE(o.payment_types,'Sin información') payment
            FROM fact_item_olist i JOIN fact_pedido_olist o ON o.order_id=i.order_id
            JOIN dim_producto_olist p ON p.product_id=i.product_id WHERE '''+' AND '.join(conditions),values)
        if top:
            db.execute('DELETE FROM selected WHERE product_id NOT IN (SELECT product_id FROM selected GROUP BY product_id ORDER BY COUNT(*) DESC,product_id LIMIT ?)',(top,))
        k=query(db,'SELECT COUNT(*) units,COUNT(DISTINCT order_id) orders,COUNT(DISTINCT customer) customers,COUNT(DISTINCT product_id) product_count,COALESCE(SUM(revenue),0) revenue FROM selected')[0]
        dedup=query(db,'SELECT AVG(late)*100 late_rate,COUNT(late) delivery_denominator,AVG(review) review,COUNT(review) review_denominator,AVG(delivery_days) delivery_days FROM (SELECT DISTINCT order_id,late,review,delivery_days FROM selected)')[0]
        k.update(dedup);k.update(average_order=k['revenue']/k['orders'] if k['orders'] else None,gross_margin=None,margin_rate=None,margin_per_unit=None)
        k['repeat_rate']=query(db,'SELECT AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0 END)*100 rate FROM (SELECT customer,COUNT(DISTINCT order_id) n FROM selected GROUP BY customer)')[0]['rate']
        def groups(col):
            return query(db,f'SELECT {col} name,ROUND(SUM(revenue),2) revenue,COUNT(*) units,COUNT(DISTINCT order_id) orders,NULL margin,COUNT(DISTINCT product_id) products,NULL margin_per_unit FROM selected GROUP BY {col} ORDER BY revenue DESC')
        categories=groups('category');regions=groups('region');payments=groups('payment')
        trend=query(db,"SELECT substr(date,1,7) month,ROUND(SUM(revenue),2) revenue,COUNT(DISTINCT order_id) orders,COUNT(*) units,NULL margin FROM selected GROUP BY month ORDER BY month")
        products=query(db,'''SELECT product_id id,substr(product_id,1,12) name,category,COUNT(*) units,COUNT(*) events,
            ROUND(SUM(revenue),2) revenue,NULL cost,NULL margin,NULL margin_per_unit,AVG(revenue) unit_price,NULL unit_cost
            FROM selected GROUP BY product_id,category ORDER BY units DESC,id''') if include_products or top else []
        reference=query(db,'SELECT MAX(date) d FROM selected')[0]['d']
        profiles=query(db,'''SELECT substr(customer,1,8) id,COUNT(DISTINCT order_id) frequency,
            CAST(julianday(?)-julianday(MAX(date)) AS INTEGER) recency,ROUND(SUM(revenue),2) value,
            CASE WHEN COUNT(DISTINCT order_id)>=2 THEN CASE WHEN julianday(?)-julianday(MAX(date))<=90 THEN 'Recurrentes recientes' ELSE 'Recurrentes por reactivar' END
            ELSE CASE WHEN julianday(?)-julianday(MAX(date))<=90 THEN 'Una compra reciente' ELSE 'Una compra antigua' END END segment
            FROM selected GROUP BY customer ORDER BY value DESC''',(reference,reference,reference))
        segments={}
        for p in profiles:
            g=segments.setdefault(p['segment'],dict(name=p['segment'],customers=0,revenue=0));g['customers']+=1;g['revenue']+=p['value']
        options=dict(categories=[r['category'] for r in query(db,'SELECT DISTINCT category FROM dim_producto_olist ORDER BY category')],
            regions=[r['customer_state'] for r in query(db,'SELECT DISTINCT customer_state FROM fact_pedido_olist ORDER BY customer_state')],
            start=evidence['coverage']['delivered_start'],end=evidence['coverage']['delivered_end'],store_types=['Comercio electrónico'],stores=[dict(id='Marketplace',name='Marketplace',type='Comercio electrónico',region='Brasil')])
        metadata=dict(source='publicado',label='DW Olist, fuente independiente',currency='BRL',currency_confirmed=True,grain='item de pedido entregado',
            original_rows=evidence['coverage']['delivered_items'],rejected_rows=0,duplicates=evidence['quality']['item_duplicates'],
            source_url=evidence['source_url'],snapshot_id=evidence['source_sha256'],imported_at=evidence.get('built_at'),source_files=evidence['source_files'],quality=evidence['quality'],
            notes=['Ventas: suma de price de ítems entregados; el flete y los pagos se concilian por separado.',
            'Indicadores de entrega y reseñas: un voto por pedido, aunque contenga varios artículos.',
            'La primera reseña se selecciona por fecha de creación, respuesta e ID; se comprobó sensibilidad con la última.',
            'La investigación logística utiliza todos los pedidos entregados elegibles; los filtros comerciales no modifican esa evidencia.',
            'DW relacional independiente de Elite. No se mezclan monedas, clientes ni resultados.',
            'La ausencia de costos no se sustituye por cero: margen, ganancia neta, CAC y ROAS no disponibles.'])
        findings=[]
        if categories:findings.append(dict(title='Concentración de valor de productos',text=f"{categories[0]['name']} encabeza la selección por valor de artículos. Esto no acredita mayor ganancia.",kind='observado'))
        if k['late_rate'] is not None:findings.append(dict(title='Entrega y satisfacción',text=f"{k['late_rate']:.2f}% de {k['delivery_denominator']:,} pedidos con fechas válidas llegó después del día prometido. La investigación contrasta su asociación con reseñas bajas.",kind='observado'))
        return dict(metadata=metadata,kpis=k,trend=trend,categories=categories,regions=regions,payments=payments,products=products,
            stores=[dict(id='Marketplace',name='Marketplace',type='Comercio electrónico',region='Brasil',orders=k['orders'],units=k['units'],revenue=k['revenue'],margin=None)],
            store_types=[],store_categories=[],segments=list(segments.values()),profiles=profiles[:100],reference_date=reference,findings=findings,
            limitations=['No hay costos de adquisición: valor de ventas y pagos no son ganancias ni ingresos netos de Olist.',
            'Reseñas bajas y retrasos muestran asociación observacional, no un efecto causal demostrado.',
            'Los resultados describen 2016–2018. No representan el desempeño actual de Olist.',
            'Pagos y flete no se suman otra vez al valor de artículos; no se conocen costos reales de transporte ni de campañas.'],
            quality=dict(total_loaded=evidence['coverage']['delivered_items'],selected_rows=k['units'],missing_cost=k['units'],missing_category=sum(r['units'] for r in categories if r['name']=='Sin categoría')),
            options=options,scope=dict(top=top,product_count=k['product_count'],estimated=False))

def optimize(budget=7000,effectiveness=0.2,max_actions=2,hours=80):
    """Cost-effectiveness, not profit. Alternatives have disjoint destination states."""
    plan=investigation()['optimization'];actions=plan['actions'];rows=[]
    for bits in itertools.product([0,1],repeat=len(actions)):
        cost=sum(a['cost']*x for a,x in zip(actions,bits));benefit=sum(a['baseline_late']*a['coverage']*effectiveness*x for a,x in zip(actions,bits))
        work=sum(a['hours']*x for a,x in zip(actions,bits))
        rows.append(dict(code='+'.join(a['id'] for a,x in zip(actions,bits) if x) or 'Sin piloto',selection=list(bits),cost=round(cost,2),hours=work,avoided_late=round(benefit,4),feasible=cost<=budget and sum(bits)<=max_actions and work<=hours))
    best=max((r for r in rows if r['feasible']),key=lambda r:(r['avoided_late'],-r['cost']))
    return dict(budget=budget,effectiveness=effectiveness,max_actions=max_actions,hours_available=hours,actions=actions,alternatives=rows,best=best,
        note='Escenario académico de costo-efectividad. Costos, cobertura y eficacia son supuestos. No es pronóstico ni ganancia real. A eficacia cero, no ejecutar minimiza el gasto.')

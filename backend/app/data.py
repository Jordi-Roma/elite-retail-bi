"""Normalización y trazabilidad. No se ejecuta SQL suministrado por usuarios."""
import csv
import hashlib
import io
import json
import os
import random
import threading
import zipfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv('DATA_DIR', str(ROOT / 'datos'))).resolve()
LOCK = threading.RLock()
MAX_FILE = 30 * 1024 * 1024

def anonymous(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:16]

def normalize_number(value):
    return float(str(value).strip())

def demo(case):
    """Escenario enteramente sintético y reproducible, nunca derivado de Kaggle."""
    rng = random.Random(108 if case == 'elite' else 209)
    categories = ['Tecnología', 'Hogar', 'Moda', 'Deportes', 'Belleza']
    regions = ['London', 'North West', 'South East', 'Scotland'] if case == 'elite' else ['SP', 'RJ', 'MG', 'PR']
    rows = []
    for i in range(760):
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        category = rng.choice(categories)
        quantity = rng.randint(1, 4)
        price = round(rng.uniform(18, 160) * (1.6 if category == 'Tecnología' else 1), 2)
        customer = anonymous(f'{case}-{rng.randrange(215)}')
        order = f'DEMO-{i:05}'
        cost = round(price * rng.uniform(.50, .85), 2) if case == 'elite' else None
        late = case == 'olist' and rng.random() < .17
        rows.append(dict(id=order + '-1', order=order, date=day.isoformat(), customer=customer,
            category=category, product=f'{category[:3].upper()}-{rng.randrange(1,14):02}', region=rng.choice(regions),
            store=rng.choice(['Central', 'Norte', 'Sur']) if case == 'elite' else 'Marketplace',
            quantity=quantity, revenue=round(price*quantity, 2), cost=round(cost*quantity,2) if cost is not None else None,
            payment=rng.choice(['Tarjeta', 'Transferencia', 'Efectivo'] if case == 'elite' else ['credit_card','boleto','debit_card']),
            late=late if case == 'olist' else None, delivery_days=rng.randint(15,32) if late else rng.randint(3,14) if case == 'olist' else None,
            review=rng.choice([1,2,3]) if late else rng.choice([3,4,5]) if case == 'olist' else None))
    return dict(rows=rows, metadata=dict(source='simulado', label='Demostración sintética', imported_at=None,
        currency='GBP' if case == 'elite' else 'BRL', original_rows=len(rows), rejected_rows=0, duplicates=0,
        exclusions=[], notes=['Datos generados para probar la plataforma. No representan a Elite Retail ni a Olist.']))

def load(case, mode):
    if mode == 'demo': return demo(case)
    path = DATA_DIR / f'{case}.json'
    with LOCK:
        if not path.exists(): return dict(rows=[], metadata=dict(source='sin_datos', label='Sin fuente importada', currency='GBP' if case=='elite' else 'BRL', original_rows=0, rejected_rows=0, duplicates=0, notes=[]))
        return json.loads(path.read_text(encoding='utf8'))

def persist(case, payload):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LOCK:
        tmp = DATA_DIR / f'{case}.tmp'
        tmp.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding='utf8')
        tmp.replace(DATA_DIR / f'{case}.json')

def csv_rows(raw):
    text = raw.decode('utf-8-sig')
    return [{k: (v if v is not None else '') for k,v in row.items() if k is not None} for row in csv.DictReader(io.StringIO(text))]

def parse_elite(raw):
    records = csv_rows(raw)
    required = {'sale_detail_id','sale_id','date','customer_id','product_name','category_name','region','store_name','quantity','unit_price','unit_cost'}
    if not records: raise ValueError('El CSV no contiene registros.')
    missing = required - set(records[0])
    if missing: raise ValueError('Faltan columnas: ' + ', '.join(sorted(missing)) + '. Usá la plantilla o la consulta de exportación incluida.')
    rows, seen, rejected, duplicates = [], set(), 0, 0
    for r in records:
        try:
            key = str(r['sale_detail_id']).strip()
            if not key or not r['sale_id'].strip() or not r['customer_id'].strip(): raise ValueError()
            if key in seen: duplicates += 1; continue
            day = date.fromisoformat(r['date'][:10]).isoformat()
            qty = int(r['quantity']); price = normalize_number(r['unit_price']); cost = normalize_number(r['unit_cost']) if r['unit_cost'].strip() else None
            if qty <= 0 or price < 0 or (cost is not None and cost < 0): raise ValueError()
            import math
            if not math.isfinite(price) or (cost is not None and not math.isfinite(cost)): raise ValueError()
            rows.append(dict(id=key, order=str(r['sale_id']), date=day, customer=anonymous(r['customer_id']),
                category=r['category_name'].strip() or 'Sin categoría', product=r['product_name'].strip() or 'Sin nombre',
                region=r['region'].strip() or 'Sin región', store=r['store_name'].strip() or 'Sin tienda',
                quantity=qty, revenue=round(qty*price,4), cost=round(qty*cost,4) if cost is not None else None,
                payment=r.get('payment_method_name','Sin especificar'), late=None, delivery_days=None, review=None))
            seen.add(key)
        except (ValueError, TypeError, KeyError): rejected += 1
    if not rows: raise ValueError('No hay líneas válidas. Revisá fechas ISO, números con punto decimal y cantidades positivas.')
    return rows, dict(original_rows=len(records), rejected_rows=rejected, duplicates=duplicates, exclusions=[], notes=[
        'Los identificadores de clientes se almacenan como hash. No se importan nombres, correos ni teléfonos.',
        'El CSV debe representar una fila por sale_detail_id. Los registros con ese ID repetido se excluyen y se informan.',
        'No se incluyen devoluciones con cantidades negativas. El margen solo se informa con costos completos.'])

def parse_olist(raw):
    """Une a nivel ítem. Agrega pagos y reseñas por pedido antes de unir para evitar multiplicación."""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(f.file_size for f in z.infolist()) > 180*1024*1024: raise ValueError('El contenido descomprimido supera 180 MB.')
        names = {Path(n).name: n for n in z.namelist()}
        required = ['olist_orders_dataset.csv','olist_order_items_dataset.csv','olist_customers_dataset.csv','olist_products_dataset.csv']
        missing = [n for n in required if n not in names]
        if missing: raise ValueError('Faltan archivos en el ZIP: '+', '.join(missing))
        schemas={
            required[0]: {'order_id','customer_id','order_status','order_purchase_timestamp'},
            required[1]: {'order_id','order_item_id','product_id','price'},
            required[2]: {'customer_id','customer_unique_id'},
            required[3]: {'product_id','product_category_name'},
            'product_category_name_translation.csv': {'product_category_name','product_category_name_english'},
            'olist_order_payments_dataset.csv': {'order_id','payment_type'},
            'olist_order_reviews_dataset.csv': {'order_id','review_score'},
        }
        def read(n):
            result=csv_rows(z.read(names[n])) if n in names else []
            if result and schemas[n]-set(result[0]):
                raise ValueError('Columnas faltantes en '+n+': '+', '.join(sorted(schemas[n]-set(result[0]))))
            return result
        orders = {r['order_id']:r for r in read(required[0])}
        items = read(required[1]); customers={r['customer_id']:r for r in read(required[2])}; products={r['product_id']:r for r in read(required[3])}
        translations={r['product_category_name']:r['product_category_name_english'] for r in read('product_category_name_translation.csv')}
        payments={}
        for r in read('olist_order_payments_dataset.csv'): payments.setdefault(r['order_id'],set()).add(r['payment_type'])
        reviews={}
        for r in read('olist_order_reviews_dataset.csv'):
            if r['order_id'] not in reviews or r.get('review_creation_date','') < reviews[r['order_id']].get('review_creation_date',''): reviews[r['order_id']]=r
        rows=[]; seen=set(); rejected=duplicates=0; excluded=Counter()
        for r in items:
            try:
                o=orders.get(r['order_id'])
                if not o: excluded['Sin pedido relacionado']+=1; continue
                if o['order_status']!='delivered': excluded['Ítems de pedidos no entregados']+=1; continue
                c=customers.get(o['customer_id'])
                if not c or not c.get('customer_unique_id'): excluded['Sin cliente único relacionado']+=1; continue
                key=r['order_id']+'-'+r['order_item_id']
                if key in seen: duplicates+=1;continue
                day=date.fromisoformat(o['order_purchase_timestamp'][:10])
                delivered=date.fromisoformat(o['order_delivered_customer_date'][:10]) if o.get('order_delivered_customer_date') else None
                expected=date.fromisoformat(o['order_estimated_delivery_date'][:10]) if o.get('order_estimated_delivery_date') else None
                price=float(r['price'])
                import math
                if not math.isfinite(price) or price<0: raise ValueError()
                category=products.get(r['product_id'],{}).get('product_category_name') or 'Sin categoría'
                score=reviews.get(r['order_id'],{}).get('review_score')
                if score and not 1<=int(score)<=5: raise ValueError()
                rows.append(dict(id=key,order=r['order_id'],date=day.isoformat(),customer=anonymous(c['customer_unique_id']),
                    category=translations.get(category,category),product=r['product_id'],region=c.get('customer_state') or 'Sin región',store='Marketplace',
                    quantity=1,revenue=price,cost=None,payment=', '.join(sorted(payments.get(r['order_id'],{'Sin información'}))),
                    late=(delivered>expected) if delivered and expected else None,delivery_days=(delivered-day).days if delivered else None,
                    review=int(score) if score else None))
                seen.add(key)
            except (ValueError,KeyError,TypeError):rejected+=1
        if not rows:raise ValueError('El ZIP no produjo ítems válidos de pedidos entregados.')
        return rows,dict(original_rows=len(items),rejected_rows=rejected,duplicates=duplicates,exclusions=[dict(reason=k,count=v) for k,v in excluded.items()],notes=[
            'Solo se analizan ítems de pedidos entregados. El valor comercial suma price y excluye freight_value.',
            'La recompra usa customer_unique_id, no customer_id. Los pagos se agrupan antes de unir y no se suman al valor de los ítems.',
            'Se conserva la primera reseña por fecha de creación. Las medias de reseña y entrega se calculan por pedido.',
            'Olist no contiene costo de adquisición por producto. Margen bruto, utilidad neta, CAC y ROAS no están disponibles.'])

from collections import defaultdict


def enrich(rows,result,case,top=0):
    """Campos adicionales para fuentes pequeñas CSV/demo; el original se consulta en SQLite."""
    products=defaultdict(list)
    stores=defaultdict(list)
    for row in rows:
        products[row['product']].append(row);stores[row['store']].append(row)
    p=[]
    for key,items in products.items():
        units=sum(x['quantity'] for x in items);value=sum(x['revenue'] for x in items)
        cost=sum(x['cost'] for x in items) if all(x['cost'] is not None for x in items) else None
        margin=value-cost if cost is not None else None
        p.append(dict(id=key,name=items[0].get('product_name',key),category=items[0]['category'],units=units,events=len(items),revenue=round(value,2),cost=round(cost,2) if cost is not None else None,
                      margin=round(margin,2) if margin is not None else None,margin_per_unit=margin/units if margin is not None else None,unit_price=value/units,unit_cost=cost/units if cost is not None else None))
    for category in result['categories']:
        category['products']=sum(x['category']==category['name'] for x in p)
        category['margin_per_unit']=category['margin']/category['units'] if category['margin'] is not None and category['units'] else None
    s=[]
    for key,items in stores.items():
        s.append(dict(id=key,name=key,type=items[0].get('store_type','Sin clasificar'),region=items[0]['region'],orders=len({x['order'] for x in items}),units=sum(x['quantity'] for x in items),revenue=round(sum(x['revenue'] for x in items),2),margin=None))
    pairs=defaultdict(list)
    for row in rows:
        pairs[(row['store'],row['category'])].append(row)
    store_categories=[]
    for (store,category),items in pairs.items():
        units=sum(r['quantity'] for r in items)
        margin=sum(r['revenue']-r['cost'] for r in items) if all(r['cost'] is not None for r in items) else None
        store_categories.append(dict(store_id=store,store_name=store,store_type=items[0].get('store_type','Sin clasificar'),
                                     region=items[0]['region'],category=category,units=units,
                                     margin=round(margin,2) if margin is not None else None,
                                     margin_per_unit=round(margin/units,2) if margin is not None and units else None))
    result['store_categories']=store_categories
    for month in result['trend']:
        items=[r for r in rows if r['date'].startswith(month['month'])]
        month['margin']=round(sum(r['revenue']-r['cost'] for r in items),2) if all(r['cost'] is not None for r in items) else None
        month['units']=sum(r['quantity'] for r in items)
    result.update(products=sorted(p,key=lambda x:(-x['units'],x['id'])),stores=s,store_types=[],scope=dict(top=top,product_count=len(p),estimated=case=='elite'))
    result['options'].update(store_types=sorted({x['type'] for x in s}),stores=[dict(id=x['id'],name=x['name'],type=x['type'],region=x['region']) for x in s])
    k=result['kpis'];k['product_count']=len(p);k['margin_per_unit']=k['gross_margin']/k['units'] if k['gross_margin'] is not None and k['units'] else None
    if case=='elite':
        result['metadata'].setdefault('grain','transaccion')
        result['metadata']['currency']='XXX' if result['metadata']['source']!='simulado' else 'GBP'
        for finding in result['findings']:
            finding['text']=finding['text'].replace('pedidos','registros transaccionales')
    return result

from collections import defaultdict
from datetime import date
from statistics import mean

def analyze(rows,meta,case,filters):
    selected=[r for r in rows if (not filters['start'] or r['date']>=filters['start']) and (not filters['end'] or r['date']<=filters['end']) and (not filters['category'] or r['category']==filters['category']) and (not filters['region'] or r['region']==filters['region'])]
    revenue=sum(r['revenue'] for r in selected); units=sum(r['quantity'] for r in selected)
    orders={r['order']:r for r in selected}; customers=defaultdict(set)
    for r in selected:customers[r['customer']].add(r['order'])
    costs_complete=bool(selected) and all(r['cost'] is not None for r in selected)
    cost=sum(r['cost'] for r in selected) if costs_complete else None
    late=[r['late'] for r in orders.values() if r['late'] is not None]
    reviews=[r['review'] for r in orders.values() if r['review'] is not None]
    delivery=[r['delivery_days'] for r in orders.values() if r['delivery_days'] is not None]
    def group(key):
        groups=defaultdict(list)
        for r in selected:groups[r[key]].append(r)
        result=[]
        for k,v in groups.items():
            rev=sum(x['revenue'] for x in v); complete=all(x['cost'] is not None for x in v)
            result.append(dict(name=k,revenue=round(rev,2),units=sum(x['quantity'] for x in v),orders=len({x['order'] for x in v}),margin=round(rev-sum(x['cost'] for x in v),2) if complete else None))
        return sorted(result,key=lambda x:x['revenue'],reverse=True)
    trend=defaultdict(list)
    for r in selected:trend[r['date'][:7]].append(r)
    monthly=[dict(month=k,revenue=round(sum(x['revenue'] for x in v),2),orders=len({x['order'] for x in v})) for k,v in sorted(trend.items())]
    people=defaultdict(list)
    for r in selected:people[r['customer']].append(r)
    reference=max((r['date'] for r in selected),default=None)
    profiles=[]
    for k,v in people.items():
        frequency=len({r['order'] for r in v});last=max(r['date'] for r in v);recency=(date.fromisoformat(reference)-date.fromisoformat(last)).days
        segment='Recurrentes recientes' if frequency>=2 and recency<=90 else 'Recurrentes por reactivar' if frequency>=2 else 'Una compra reciente' if recency<=90 else 'Una compra antigua'
        profiles.append(dict(id=k[:8].upper(),frequency=frequency,recency=recency,value=round(sum(r['revenue'] for r in v),2),segment=segment))
    segment_counts=defaultdict(lambda:dict(customers=0,revenue=0))
    for p in profiles:segment_counts[p['segment']]['customers']+=1;segment_counts[p['segment']]['revenue']+=p['value']
    categories=group('category'); regions=group('region')
    findings=[]
    if categories:
        top=categories[0];share=top['revenue']/revenue*100 if revenue else 0
        findings.append(dict(title='Concentración por categoría',text=f"{top['name']} representa el {share:.1f}% del valor comercial de la selección. Revisá unidades y margen antes de priorizar una campaña.",kind='observado'))
    if people:
        repeat=sum(len(v)>=2 for v in customers.values())/len(customers)*100
        findings.append(dict(title='Recompra observada',text=f'{repeat:.1f}% de los clientes seleccionados registra al menos dos pedidos en el período. Cambiar el período modifica esta medida.',kind='observado'))
    if late:findings.append(dict(title='Experiencia de entrega',text=f'{sum(late)/len(late)*100:.1f}% de {len(late):,} pedidos con ambas fechas llegó después de la fecha prometida. Esta asociación no demuestra una causa de insatisfacción.',kind='observado'))
    limits=['Las cifras responden al período y los filtros activos. Los importes de países distintos no se consolidan.','No hay datos de exposición a campañas ni inversión publicitaria para calcular conversión, CAC o ROAS.']
    if not costs_complete:limits.append('Costo unitario incompleto o no disponible: no se calcula margen bruto ni se sustituye por cero.')
    return dict(metadata=meta,kpis=dict(revenue=round(revenue,2),orders=len(orders),units=units,customers=len(customers),average_order=round(revenue/len(orders),2) if orders else None,
        gross_margin=round(revenue-cost,2) if cost is not None else None,margin_rate=(revenue-cost)/revenue*100 if cost is not None and revenue else None,
        repeat_rate=sum(len(v)>=2 for v in customers.values())/len(customers)*100 if customers else None,
        late_rate=sum(late)/len(late)*100 if late else None,review=mean(reviews) if reviews else None,delivery_days=mean(delivery) if delivery else None,
        delivery_denominator=len(late),review_denominator=len(reviews)),trend=monthly,categories=categories,regions=regions,payments=group('payment'),
        segments=[dict(name=k,customers=v['customers'],revenue=round(v['revenue'],2)) for k,v in segment_counts.items()],
        profiles=sorted(profiles,key=lambda x:x['value'],reverse=True)[:100],reference_date=reference,findings=findings,limitations=limits,
        quality=dict(total_loaded=len(rows),selected_rows=len(selected),missing_cost=sum(r['cost'] is None for r in rows),missing_category=sum(r['category']=='Sin categoría' for r in rows)),
        options=dict(categories=sorted({r['category'] for r in rows}),regions=sorted({r['region'] for r in rows}),start=min((r['date'] for r in rows),default=''),end=max((r['date'] for r in rows),default='')))

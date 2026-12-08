"""Reproducible Olist analysis. Only public anonymised source data are read.
No causal impact or acquisition costs are manufactured.
"""
from pathlib import Path
import hashlib, json, zipfile, sqlite3, math
import numpy as np
import pandas as pd

import os
OUT=Path(os.getenv('OLIST_WORKDIR', str(Path(__file__).resolve().parent))).resolve()
SOURCE=OUT/'olist_original.zip'
def records(df):
    return json.loads(df.to_json(orient='records',date_format='iso'))
def wilson(k,n):
    if not n:return [None,None]
    z=1.95996398454;p=k/n;den=1+z*z/n
    a=(p+z*z/(2*n))/den;b=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [a-b,a+b]
def binary_comparison(df,exposure='late',outcome='bad_review'):
    a=df.loc[df[exposure]==1,outcome];b=df.loc[df[exposure]==0,outcome]
    n1,n0=len(a),len(b);k1,k0=int(a.sum()),int(b.sum());p1,p0=k1/n1,k0/n0
    se=math.sqrt(p1*(1-p1)/n1+p0*(1-p0)/n0)
    rr=p1/p0;se_log=math.sqrt(1/k1-1/n1+1/k0-1/n0)
    return dict(n_exposed=n1,n_reference=n0,events_exposed=k1,events_reference=k0,
                rate_exposed=p1,rate_reference=p0,risk_difference=p1-p0,
                difference_ci95=[p1-p0-1.96*se,p1-p0+1.96*se],risk_ratio=rr,
                risk_ratio_ci95=[math.exp(math.log(rr)-1.96*se_log),math.exp(math.log(rr)+1.96*se_log)],
                exposed_ci95=wilson(k1,n1),reference_ci95=wilson(k0,n0))

def main():
    with zipfile.ZipFile(SOURCE) as z:
        frames={Path(n).name:pd.read_csv(z.open(n),encoding='utf-8-sig',dtype={'customer_zip_code_prefix':str,'seller_zip_code_prefix':str,'geolocation_zip_code_prefix':str}) for n in z.namelist() if n.endswith('.csv') and 'geolocation' not in n}
        geo_rows=sum(1 for _ in z.open('olist_geolocation_dataset.csv'))-1
    orders=frames['olist_orders_dataset.csv'].copy();items=frames['olist_order_items_dataset.csv'].copy()
    customers=frames['olist_customers_dataset.csv'];products=frames['olist_products_dataset.csv'];sellers=frames['olist_sellers_dataset.csv']
    payments=frames['olist_order_payments_dataset.csv'];reviews=frames['olist_order_reviews_dataset.csv'];translations=frames['product_category_name_translation.csv']
    source_counts={n:len(f) for n,f in frames.items()};source_counts['olist_geolocation_dataset.csv']=geo_rows
    for col in [c for c in orders if c.endswith('_date') or c.endswith('_timestamp')]:orders[col]=pd.to_datetime(orders[col],errors='coerce')
    for col in ['review_creation_date','review_answer_timestamp']:reviews[col]=pd.to_datetime(reviews[col],errors='coerce')
    # Stable earliest available review. An alternate latest-review sensitivity is computed below.
    sort=['order_id','review_creation_date','review_answer_timestamp','review_id']
    first_review=reviews.sort_values(sort,na_position='last').drop_duplicates('order_id',keep='first')
    last_review=reviews.sort_values(sort,na_position='first').drop_duplicates('order_id',keep='last')
    prod=products.merge(translations,on='product_category_name',how='left',validate='many_to_one')
    prod['category']=prod.product_category_name_english.fillna(prod.product_category_name).fillna('Sin categoría')
    it=items.merge(prod[['product_id','category','product_weight_g']],on='product_id',how='left',validate='many_to_one').merge(sellers[['seller_id','seller_state']],on='seller_id',how='left',validate='many_to_one')
    it['weight_g']=it.product_weight_g.fillna(0)
    agg=it.groupby('order_id').agg(item_value=('price','sum'),freight=('freight_value','sum'),units=('order_item_id','size'),seller_count=('seller_id','nunique'),weight_g=('weight_g','sum'))
    dominant=it.sort_values(['order_id','price','product_id'],ascending=[True,False,True]).drop_duplicates('order_id').set_index('order_id')[['category','seller_state']]
    pay=payments.groupby('order_id').agg(payment_value=('payment_value','sum'),payment_rows=('payment_sequential','size'),installments=('payment_installments','max'))
    pay['payment_types']=payments.groupby('order_id').payment_type.apply(lambda x:', '.join(sorted(set(x))))
    o=orders.merge(customers,on='customer_id',validate='many_to_one').merge(agg,on='order_id',how='left',validate='one_to_one').merge(dominant,on='order_id',how='left',validate='one_to_one').merge(pay,on='order_id',how='left',validate='one_to_one').merge(first_review[['order_id','review_score']],on='order_id',how='left',validate='one_to_one')
    o['date']=o.order_purchase_timestamp.dt.strftime('%Y-%m-%d');o['month']=o.date.str[:7]
    actual=o.order_delivered_customer_date.dt.normalize();promise=o.order_estimated_delivery_date.dt.normalize();purchase=o.order_purchase_timestamp.dt.normalize()
    o['delivery_days']=(actual-purchase).dt.days;o['promise_days']=(promise-purchase).dt.days
    o['late_days']=(actual-promise).dt.days
    o['late']=np.where(actual.notna()&promise.notna()&(o.delivery_days>=0), (actual>promise).astype(float),np.nan)
    o['bad_review']=np.where(o.review_score.between(1,5), (o.review_score<=2).astype(float),np.nan)
    o['freight_share']=o.freight/(o.item_value+o.freight)
    delivered=o[(o.order_status=='delivered')&o.item_value.notna()].copy()
    valid=delivered[delivered.late.notna()].copy();paired=valid[valid.bad_review.notna()].copy()
    overall=binary_comparison(paired)
    states=valid.groupby('customer_state').agg(orders=('order_id','size'),late_orders=('late','sum'),item_value=('item_value','sum'),freight=('freight','sum'),delivery_median=('delivery_days','median'),delivery_p90=('delivery_days',lambda x:x.quantile(.9)))
    states['late_rate']=states.late_orders/states.orders;states['share_late']=states.late_orders/states.late_orders.sum()
    states['ci95_low']=[wilson(k,n)[0] for k,n in zip(states.late_orders,states.orders)];states['ci95_high']=[wilson(k,n)[1] for k,n in zip(states.late_orders,states.orders)]
    states=states.join(paired.groupby('customer_state').agg(reviewed=('order_id','size'),bad_reviews=('bad_review','sum')))
    states['bad_review_rate']=states.bad_reviews/states.reviewed
    monthly=valid.groupby('month').agg(orders=('order_id','size'),late_orders=('late','sum'),item_value=('item_value','sum'),freight=('freight','sum'))
    monthly['late_rate']=monthly.late_orders/monthly.orders
    dit=it[it.order_id.isin(delivered.order_id)].copy()
    categories=dit.groupby('category').agg(units=('order_item_id','size'),orders=('order_id','nunique'),item_value=('price','sum'),freight=('freight_value','sum'),products=('product_id','nunique'))
    categories['value_share']=categories.item_value/categories.item_value.sum()
    # Order-level category attribution is to the highest-priced item, not every category.
    cat_experience=paired.groupby('category').agg(reviewed=('order_id','size'),late_rate=('late','mean'),bad_review_rate=('bad_review','mean'))
    categories=categories.join(cat_experience)
    all_pay=delivered[delivered.payment_value.notna()].copy();all_pay['diff']=all_pay.payment_value-all_pay.item_value-all_pay.freight
    review_dup=reviews.order_id.value_counts()
    # Mantel-Haenszel association, controlling coarse region, month, dominant category.
    mh_num=mh_den=0.;strata_used=strata_orders=0
    for _,g in paired.groupby(['customer_state','month','category']):
        a=((g.late==1)&(g.bad_review==1)).sum();b=((g.late==1)&(g.bad_review==0)).sum();c=((g.late==0)&(g.bad_review==1)).sum();d=((g.late==0)&(g.bad_review==0)).sum();n=a+b+c+d
        if (a+b)>0 and (c+d)>0:
            mh_num+=a*d/n;mh_den+=b*c/n;strata_used+=1;strata_orders+=n
    alt=valid.drop(columns='review_score').merge(last_review[['order_id','review_score']],on='order_id',how='left')
    alt['bad_review']=np.where(alt.review_score.between(1,5),(alt.review_score<=2).astype(float),np.nan)
    robust=binary_comparison(alt[alt.bad_review.notna()])
    # Historical RFM descriptive segmentation, explicitly not campaign response.
    rec=delivered.groupby('customer_unique_id').agg(frequency=('order_id','nunique'),value=('item_value','sum'),last=('date','max'))
    cutoff=pd.Timestamp(delivered.date.max());rec['recency']=(cutoff-pd.to_datetime(rec['last'])).dt.days
    rec['segment']=np.where(rec.frequency>=2,np.where(rec.recency<=90,'Recurrentes recientes','Recurrentes por reactivar'),np.where(rec.recency<=90,'Una compra reciente','Una compra antigua'))
    seg=rec.groupby('segment').agg(customers=('frequency','size'),orders=('frequency','sum'),item_value=('value','sum'))
    # Genuine temporal check: scores from 2017, outcomes Jan-Mar 2018.
    hist=delivered[delivered.date.between('2017-01-01','2017-12-31')].groupby('customer_unique_id').agg(frequency=('order_id','size'),value=('item_value','sum'),last=('date','max'))
    hist['recency']=(pd.Timestamp('2017-12-31')-pd.to_datetime(hist['last'])).dt.days
    hist['score']=hist.frequency.rank(pct=True)+hist.value.rank(pct=True)+(1-hist.recency.rank(pct=True))
    hist['group']=pd.qcut(hist.score.rank(method='first'),3,labels=['Bajo','Intermedio','Alto'])
    future=delivered[delivered.date.between('2018-01-01','2018-03-31')].groupby('customer_unique_id').agg(future_orders=('order_id','size'),future_value=('item_value','sum'))
    hist=hist.join(future).fillna({'future_orders':0,'future_value':0});hist['active']=(hist.future_orders>0).astype(int)
    temporal=hist.groupby('group',observed=True).agg(customers=('frequency','size'),future_active=('active','sum'),future_value=('future_value','mean'))
    temporal['active_rate']=temporal.future_active/temporal.customers
    # Write a separate relational warehouse: dimensions + different fact grains.
    db=OUT/'olist_dw.sqlite'
    with sqlite3.connect(db) as con:
        cust=customers[['customer_id','customer_unique_id','customer_state','customer_city']].copy()
        for c in ['customer_id','customer_unique_id']:cust[c]=cust[c].map(lambda x:hashlib.sha256(str(x).encode()).hexdigest()[:24])
        cust.to_sql('dim_cliente_olist',con,if_exists='replace',index=False)
        prod[['product_id','category','product_weight_g','product_length_cm','product_height_cm','product_width_cm']].to_sql('dim_producto_olist',con,if_exists='replace',index=False)
        sellers[['seller_id','seller_state','seller_city']].to_sql('dim_vendedor_olist',con,if_exists='replace',index=False)
        warehouse=o.copy();warehouse['customer_id']=warehouse.customer_id.map(lambda x:hashlib.sha256(str(x).encode()).hexdigest()[:24]);warehouse['customer_unique_id']=warehouse.customer_unique_id.map(lambda x:hashlib.sha256(str(x).encode()).hexdigest()[:24])
        warehouse.drop(columns=['customer_zip_code_prefix'],errors='ignore').to_sql('fact_pedido_olist',con,if_exists='replace',index=False)
        items.to_sql('fact_item_olist',con,if_exists='replace',index=False)
        payments.to_sql('fact_pago_olist',con,if_exists='replace',index=False)
        first_review[['order_id','review_score','review_creation_date','review_answer_timestamp']].to_sql('fact_resena_olist',con,if_exists='replace',index=False)
        for table,col in [('fact_pedido_olist','order_id'),('fact_item_olist','order_id'),('fact_item_olist','product_id'),('fact_pago_olist','order_id'),('fact_resena_olist','order_id')]:con.execute(f'CREATE INDEX IF NOT EXISTS ix_{table}_{col} ON {table}({col})')
        for table,columns in [('dim_cliente_olist','customer_id'),('dim_producto_olist','product_id'),('dim_vendedor_olist','seller_id'),('fact_pedido_olist','order_id'),('fact_item_olist','order_id,order_item_id'),('fact_pago_olist','order_id,payment_sequential'),('fact_resena_olist','order_id')]:
            con.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS ux_{table} ON {table}({columns})')
        dates=pd.DataFrame({'date':pd.date_range(o.date.min(),o.date.max()).strftime('%Y-%m-%d')})
        dt=pd.to_datetime(dates.date)
        for col,values in [('year',dt.dt.year),('month',dt.dt.month),('quarter',dt.dt.quarter),('day',dt.dt.day),('weekday',dt.dt.dayofweek)]:dates[col]=values
        dates.to_sql('dim_fecha_olist',con,if_exists='replace',index=False)
        con.execute('CREATE UNIQUE INDEX IF NOT EXISTS ux_dim_fecha_olist ON dim_fecha_olist(date)')
        con.execute('CREATE TABLE IF NOT EXISTS etl_carga_olist (source_sha256 TEXT NOT NULL)')
        con.execute('DELETE FROM etl_carga_olist')
        con.execute('INSERT INTO etl_carga_olist(source_sha256) VALUES (?)',
                    (hashlib.file_digest(SOURCE.open('rb'),'sha256').hexdigest(),))

    for name,frame in [('estados',states),('categorias',categories),('mensual',monthly),('segmentos',seg),('rfm_temporal',temporal)]:frame.reset_index().to_csv(OUT/f'{name}.csv',index=False)
    report=dict(source_url='https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce',source_sha256=hashlib.file_digest(SOURCE.open('rb'),'sha256').hexdigest(),source_files=[dict(name=n,rows=v) for n,v in source_counts.items()],
        quality=dict(order_duplicates=int(orders.order_id.duplicated().sum()),item_duplicates=int(items.duplicated(['order_id','order_item_id']).sum()),orphan_items=int((~items.order_id.isin(orders.order_id)).sum()),missing_category_products=int(products.product_category_name.isna().sum()),missing_review_orders=int(o.review_score.isna().sum()),orders_multiple_reviews=int((review_dup>1).sum()),review_rows_discarded=int(len(reviews)-len(first_review)),delivered_missing_dates=int(delivered.late.isna().sum()),negative_delivery_days=int((delivered.delivery_days<0).sum()),unknown_cost_items=int(len(dit)),payments_missing_delivered=int(delivered.payment_value.isna().sum()),payment_discrepancy_orders=int((all_pay['diff'].abs()>.02).sum()),payment_discrepancy_net=float(all_pay['diff'].sum())),
        coverage=dict(all_orders=len(o),delivered_orders=len(delivered),delivered_items=len(dit),delivered_customers=int(delivered.customer_unique_id.nunique()),products=int(dit.product_id.nunique()),sellers=int(dit.seller_id.nunique()),categories=int(dit.category.nunique()),states=int(delivered.customer_state.nunique()),start=str(o.date.min()),end=str(o.date.max()),delivered_start=str(delivered.date.min()),delivered_end=str(delivered.date.max()),statuses=orders.order_status.value_counts().to_dict()),
        kpis=dict(item_value=float(delivered.item_value.sum()),freight=float(delivered.freight.sum()),payments=float(delivered.payment_value.sum()),ticket=float(delivered.item_value.mean()),late_orders=int(valid.late.sum()),delivery_denominator=len(valid),late_rate=float(valid.late.mean()),delivery_median=float(valid.delivery_days.median()),delivery_p90=float(valid.delivery_days.quantile(.9)),review_mean=float(delivered.review_score.mean()),review_denominator=int(delivered.review_score.notna().sum()),repeat_rate=float((rec.frequency>=2).mean())),
        association=overall,adjusted_association=dict(mantel_haenszel_odds_ratio=mh_num/mh_den,strata=int(strata_used),orders=int(strata_orders),controls=['estado de destino','mes de compra','categoría del ítem de mayor precio']),review_sensitivity=robust,
        states=records(states.reset_index().sort_values('late_orders',ascending=False)),categories=records(categories.reset_index().sort_values('item_value',ascending=False)),monthly=records(monthly.reset_index()),segments=records(seg.reset_index()),rfm_validation=dict(training=['2017-01-01','2017-12-31'],test=['2018-01-01','2018-03-31'],groups=records(temporal.reset_index())),
        reference_regions=records(valid[valid.date.between('2018-07-01','2018-08-31')].groupby('customer_state').agg(orders=('order_id','size'),late_orders=('late','sum'),item_value=('item_value','sum')).reset_index().sort_values('late_orders',ascending=False)))
    (OUT/'analisis.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    print(json.dumps({k:report[k] for k in ['coverage','quality','kpis','association','adjusted_association','reference_regions','rfm_validation']},ensure_ascii=False,indent=2))

if __name__=='__main__':main()

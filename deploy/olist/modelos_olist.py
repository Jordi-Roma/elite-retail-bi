from pathlib import Path
import sys
import os
OUT=Path(os.getenv('OLIST_WORKDIR', str(Path(__file__).resolve().parent))).resolve()
sys.path.insert(0,str(OUT/'pythonlibs'))
import itertools,json,sqlite3,math
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency,spearmanr
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score,brier_score_loss,average_precision_score
from datetime import datetime,timezone

r=json.loads((OUT/'analisis.json').read_text(encoding='utf8'))
with sqlite3.connect(OUT/'olist_dw.sqlite') as db:d=pd.read_sql_query("SELECT * FROM fact_pedido_olist WHERE order_status='delivered' AND late IS NOT NULL",db)
for c in ['order_purchase_timestamp','order_approved_at','order_delivered_carrier_date','order_delivered_customer_date','order_estimated_delivery_date']:d[c]=pd.to_datetime(d[c],errors='coerce')
d['purchase_weekday']=d.order_purchase_timestamp.dt.dayofweek.astype(str)
d['log_value']=np.log1p(d.item_value);d['log_weight']=np.log1p(d.weight_g)
d['same_state']=np.where(d.seller_count==1,(d.customer_state==d.seller_state).astype(str),'multiple')
numeric=['promise_days','log_value','log_weight','freight_share','units','seller_count']
categorical=['customer_state','category','purchase_weekday','same_state']
def fit_check(train,test,label):
    prep=ColumnTransformer([('numeric',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),numeric),('category',OneHotEncoder(handle_unknown='ignore',min_frequency=50),categorical)])
    model=make_pipeline(prep,LogisticRegression(max_iter=500,C=1,random_state=171))
    model.fit(train[numeric+categorical],train.late.astype(int));p=model.predict_proba(test[numeric+categorical])[:,1];y=test.late.to_numpy()
    n=max(1,math.ceil(len(test)*.1));idx=np.argsort(-p,kind='stable')[:n]
    cal=pd.DataFrame({'p':p,'y':y});cal['quintile']=pd.qcut(cal.p.rank(method='first'),5,labels=False)
    calibration=cal.groupby('quintile').agg(orders=('y','size'),predicted=('p','mean'),observed=('y','mean'))
    return dict(name=label,training_start=train.date.min(),training_end=train.date.max(),test_start=test.date.min(),test_end=test.date.max(),train_orders=len(train),test_orders=len(test),test_late=int(y.sum()),
                auc=float(roc_auc_score(y,p)),average_precision=float(average_precision_score(y,p)),brier=float(brier_score_loss(y,p)),
                baseline_brier=float(brier_score_loss(y,np.repeat(train.late.mean(),len(y)))),baseline_rate=float(y.mean()),
                top_decile_orders=n,top_decile_late=int(y[idx].sum()),top_decile_precision=float(y[idx].mean()),top_decile_recall=float(y[idx].sum()/y.sum()),
                top_decile_lift=float(y[idx].mean()/y.mean()),calibration=json.loads(calibration.reset_index().to_json(orient='records')))
r['risk_model']=dict(method='Regresión logística regularizada; variables disponibles al comprar; codificación e imputación ajustadas solo con entrenamiento.',features=numeric+categorical,exclusions=['reseña','fecha de entrega real','días de retraso','estado final'],validations=[
    fit_check(d[d.date.between('2017-01-01','2017-12-31') & (d.order_delivered_customer_date<'2018-01-01')],d[d.date.between('2018-01-01','2018-06-30')],'Prueba temporal 1'),
    fit_check(d[d.date.between('2017-01-01','2018-06-30') & (d.order_delivered_customer_date<'2018-07-01')],d[d.date.between('2018-07-01','2018-08-29')],'Prueba temporal 2')])
paired=d[d.bad_review.notna()].copy()
ct=pd.crosstab(paired.late,paired.bad_review);chi,p,_,_=chi2_contingency(ct,correction=False)
r['association'].update(chi_square=float(chi),p_value=float(p),cramers_v=float(math.sqrt(chi/ct.to_numpy().sum())))
monthly=[]
for month,g in paired.groupby('month'):
    g1=g[g.late==1];g0=g[g.late==0]
    if len(g1)>=20 and len(g0)>=20:monthly.append(dict(month=month,late_reviewed=len(g1),punctual_reviewed=len(g0),bad_late=float(g1.bad_review.mean()),bad_punctual=float(g0.bad_review.mean())))
r['monthly_association']=monthly
pair2=paired.dropna(subset=['freight_share','item_value'])
pair2['freight_group']=pd.qcut(pair2.freight_share,4,labels=['Q1','Q2','Q3','Q4'])
f=pair2.groupby('freight_group',observed=True).agg(orders=('order_id','size'),freight_share=('freight_share','mean'),late_rate=('late','mean'),bad_rate=('bad_review','mean'))
r['freight_segments']=json.loads(f.reset_index().to_json(orient='records'))
rho,sp=spearmanr(pair2.freight_share,pair2.delivery_days)
r['freight_delivery_spearman']=dict(rho=float(rho),p_value=float(sp),n=len(pair2))
region_names={'SP':'São Paulo','RJ':'Rio de Janeiro','MS':'Mato Grosso do Sul'}
# Academic costing: setup + 50 BRL/hour + 0.20 BRL/contact. Not a vendor quote.
params=[('A1','SP',.5,60,1500),('A2','RJ',1.,40,1000),('A3','MS',1.,10,600)]
actions=[]
for code,state,coverage,hours,setup in params:
    x=next(s for s in r['reference_regions'] if s['customer_state']==state)
    orders=x['orders']/2;late=x['late_orders']/2;contacts=math.ceil(orders*coverage);cost=setup+hours*50+contacts*.2
    actions.append(dict(id=code,state=state,name=region_names[state],baseline_orders=orders,baseline_late=late,coverage=coverage,contacts=contacts,hours=hours,setup=setup,hourly_rate=50,message_cost=.2,cost=round(cost,2),
        avoided_late=round(late*coverage*.2,4),break_even_benefit=round(cost/(late*coverage*.2),2)))
def solve(eff,budget=7000,hours=80,value=None):
    rows=[]
    for bits in itertools.product([0,1],repeat=3):
        cost=sum(x*a['cost'] for x,a in zip(bits,actions));work=sum(x*a['hours'] for x,a in zip(bits,actions));benefit=sum(x*a['baseline_late']*a['coverage']*eff for x,a in zip(bits,actions))
        feasible=cost<=budget and work<=hours and sum(bits)<=2
        rows.append(dict(code='+'.join(a['id'] for x,a in zip(bits,actions) if x) or 'Sin piloto',selection=list(bits),cost=round(cost,2),hours=work,avoided_late=round(benefit,4),score=round(benefit*value-cost,2) if value is not None else round(benefit,4),feasible=feasible))
    best=max((x for x in rows if x['feasible']),key=lambda x:(x['score'],-x['cost']))
    return dict(effectiveness=eff,budget=budget,hours_available=hours,value_per_avoided_late=value,best=best,alternatives=rows)
base=solve(.2)
r['optimization']=dict(reference=['2018-07-01','2018-08-31'],period_note='Promedio por mes de julio y agosto, no pronóstico. Agosto termina sus compras entregadas el día 29.',duration='4 semanas propuestas, aproximadas por un mes de referencia',budget=7000,hours_available=80,max_actions=2,effectiveness=.2,actions=actions,
    base=base,scenarios=[solve(x) for x in [0,.1,.2,.3]],monetary_sensitivity=[solve(.2,value=x) for x in [0,150,300,1000]],
    sensitivity_budgets=[solve(.2,budget=x,hours=120) for x in [4000,5000,7000,8000,10000]],
    principle='Maximizar retrasos potencialmente evitados, no ventas ni ganancias. En ausencia de eficacia o beneficio económico validado, la autorización de ejecución queda condicionada.')
r['built_at']=datetime.now(timezone.utc).isoformat()
(OUT/'analisis.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
print(json.dumps({k:r[k] for k in ['risk_model','optimization']},ensure_ascii=False,indent=2))

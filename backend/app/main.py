import io
import csv
import os
import zipfile
from datetime import date, datetime, timezone
from typing import Literal

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, File, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from .data import load, persist, parse_elite, parse_olist, MAX_FILE
from .analytics import analyze
from . import publicado, sqlserver, olist
from .presentacion import enrich
from .promociones import evaluate

Case = Literal['elite', 'olist']
Mode = Literal['demo', 'real']
app = FastAPI(title='Nexo BI · Plataforma de decisiones', version='2.0.0', description='Datos publicados, estimaciones identificadas y escenarios promocionales verificables.',docs_url='/documentacion')
app.add_middleware(CORSMiddleware, allow_origins=[s.strip() for s in os.getenv('CORS_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',')],allow_methods=['GET','POST'],allow_headers=['Content-Type'])

@app.get('/api/salud')
def health():
    return dict(status='ok',sqlserver_configured=bool(os.getenv('SQLSERVER_CONNECTION_STRING')),analytics_source='sqlserver' if sqlserver.enabled() else 'sqlite',imports_enabled=os.getenv('ALLOW_DATA_IMPORT','true').lower()=='true')

@app.get('/api/dw/estado')
def warehouse_status():
    if not sqlserver.enabled():
        return dict(connected=False,loaded=False,reason='El DW no está activado como fuente de análisis.')
    try:
        return sqlserver.status()
    except Exception:
        raise HTTPException(503,'El DW no está disponible en este momento.')

def filtered(case, mode, start, end, category, region, store_type='', store='', top=0, product='', include_products=False):
    if start and end and start>end: raise HTTPException(422,'La fecha inicial debe ser anterior a la final.')
    if top not in (0,100,200): raise HTTPException(422,'El ranking debe ser todos, top 100 o top 200.')
    filters=dict(start=start.isoformat() if start else '',end=end.isoformat() if end else '',category=category,region=region,store_type=store_type,store=store,top=top,product=product)
    if case=='olist' and mode=='real' and olist.available():
        return olist.summary(filters,include_products=include_products)
    if case=='elite' and mode=='real' and sqlserver.enabled():
        try:
            return sqlserver.summary(filters)
        except Exception:
            raise HTTPException(503,'No se pudo consultar el DW de SQL Server. Reintentá en unos momentos.')
    if case=='elite' and mode=='real' and publicado.available():
        return publicado.summary(filters)
    payload=load(case,mode)
    rows=payload['rows']
    selection=[r for r in rows if (not filters['start'] or r['date']>=filters['start']) and (not filters['end'] or r['date']<=filters['end']) and (not category or r['category']==category) and (not region or r['region']==region) and (not store_type or r.get('store_type','Sin clasificar')==store_type) and (not store or r['store']==store) and (not product or r['product']==product)]
    if top:
        counts={}
        for r in selection: counts[r['product']]=counts.get(r['product'],0)+r['quantity']
        allowed=set(sorted(counts,key=lambda k:(-counts[k],k))[:top])
        selection=[r for r in selection if r['product'] in allowed]
    result=analyze(selection,payload['metadata'],case,dict(start='',end='',category='',region=''))
    result=enrich(selection,result,case,top)
    result['quality']['total_loaded']=len(rows)
    result['options']['categories']=sorted({r['category'] for r in rows})
    result['options']['regions']=sorted({r['region'] for r in rows})
    result['options']['start']=min((r['date'] for r in rows),default='')
    result['options']['end']=max((r['date'] for r in rows),default='')
    return result

@app.get('/api/casos/{case}/resumen')
def summary(case:Case, mode:Mode='demo', start:date|None=None, end:date|None=None, category:str=Query('',max_length=250),region:str=Query('',max_length=150),store_type:str=Query('',max_length=100),store:str=Query('',max_length=200),top:int=0):
    return filtered(case,mode,start,end,category,region,store_type,store,top)

@app.get('/api/casos/elite/validacion-clientes')
def client_validation():
    return publicado.validation()

@app.get('/api/casos/olist/investigacion')
def olist_investigation():
    if not olist.available(): raise HTTPException(404,'La fuente de Olist todavía no está cargada.')
    return olist.investigation()

@app.get('/api/casos/olist/optimizar')
def olist_optimization(budget:float=Query(7000,ge=0,le=100000),effectiveness:float=Query(.2,ge=0,le=1),hours:float=Query(80,ge=0,le=500)):
    if not olist.available(): raise HTTPException(404,'La fuente de Olist todavía no está cargada.')
    return olist.optimize(budget,effectiveness,hours=hours)

def can_import():
    if os.getenv('ALLOW_DATA_IMPORT','true').lower()!='true':raise HTTPException(403,'La carga está deshabilitada en este entorno.')

@app.post('/api/casos/{case}/importar')
async def import_file(case:Case,file:UploadFile=File(...)):
    can_import()
    raw=await file.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise HTTPException(413,'El archivo supera 30 MB. Excluí geolocalización de Olist si el ZIP completo excede este límite.')
    try:
        if case=='elite' and raw.startswith(b'PK'):
            meta=await run_in_threadpool(publicado.import_archive,raw)
            return dict(message='CSV originales validados y cargados en la base analítica',loaded=meta['loaded_rows'],metadata=meta)
        elif case=='elite':rows,meta=parse_elite(raw)
        else:rows,meta=parse_olist(raw)
    except (ValueError,UnicodeDecodeError,zipfile.BadZipFile,csv.Error) as exc:raise HTTPException(422,str(exc))
    meta.update(source='importado',label='CSV importado' if case=='elite' else 'Olist importado desde ZIP',currency='XXX' if case=='elite' else 'BRL',grain='transaccion' if case=='elite' else 'pedido',imported_at=datetime.now(timezone.utc).isoformat())
    persist(case,dict(rows=rows,metadata=meta))
    return dict(message='Fuente validada y cargada',loaded=len(rows),metadata=meta)

@app.post('/api/casos/elite/sincronizar-sqlserver')
def sync_sqlserver():
    can_import()
    connection=os.getenv('SQLSERVER_CONNECTION_STRING')
    if not connection:raise HTTPException(409,'Configurá SQLSERVER_CONNECTION_STRING en backend/.env. No hay conexión configurada.')
    try:
        import pyodbc
        with pyodbc.connect(connection,timeout=10) as conn:
            cursor=conn.cursor()
            cursor.execute('''SELECT f.sale_detail_id,f.sale_id,CONCAT(t.[año],'-',RIGHT('0'+CAST(t.mes AS VARCHAR(2)),2),'-01') AS date,
                c.customer_id,p.product_name,p.category_name,s.region,s.store_name,f.quantity,f.unit_price,f.unit_cost,m.payment_method_name
                FROM dbo.fact_ventas f JOIN dbo.dim_tiempo t ON f.tiempo_key=t.tiempo_key
                JOIN dbo.dim_cliente c ON f.cliente_key=c.cliente_key JOIN dbo.dim_producto p ON f.producto_key=p.producto_key
                JOIN dbo.dim_tienda s ON f.tienda_key=s.tienda_key JOIN dbo.dim_metodo_pago m ON f.metodo_pago_key=m.metodo_pago_key''')
            buf=io.StringIO();writer=csv.writer(buf);writer.writerow([c[0] for c in cursor.description])
            count=0
            while True:
                batch=cursor.fetchmany(10000)
                if not batch:break
                count+=len(batch)
                if count>500000:raise ValueError('La sincronización excede 500.000 líneas. Prepará una exportación filtrada.')
                writer.writerows(batch)
            rows,meta=parse_elite(buf.getvalue().encode('utf8'))
    except ImportError:raise HTTPException(503,'Instalá pyodbc y Microsoft ODBC Driver 18 para SQL Server.')
    except ValueError as exc:raise HTTPException(422,str(exc))
    except Exception:raise HTTPException(502,'No se pudo consultar el DW. Revisá servidor, driver, permisos de lectura y existencia de las tablas. Las credenciales no se exponen.')
    meta.update(source='sqlserver',label='DW Elite Retail · SQL Server',currency='XXX',grain='transaccion',imported_at=datetime.now(timezone.utc).isoformat())
    meta['notes'].append('El DW disponible almacena tiempo mensual. El día 01 es representativo del mes y no la fecha original de compra. La recencia es aproximada.')
    persist('elite',dict(rows=rows,metadata=meta))
    return dict(message='Sincronización completada',loaded=len(rows))

class Scenario(BaseModel):
    case:Case
    mode:Mode='demo'
    start:date|None=None
    end:date|None=None
    category:str=Field('',max_length=250)
    region:str=Field('',max_length=150)
    store_type:str=Field('',max_length=100)
    store:str=Field('',max_length=200)
    top:int=Field(0,ge=0,le=200)
    product:str=Field('',max_length=300)
    discount:float=Field(0,ge=0,le=90)
    volume_change:float=Field(0,ge=-100,le=200)
    campaign_cost:float=Field(0,ge=0,le=100000000)

@app.post('/api/escenarios')
def scenario(s:Scenario):
    base=filtered(s.case,s.mode,s.start,s.end,s.category,s.region,s.store_type,s.store,s.top,s.product)['kpis']
    if not base['orders']:raise HTTPException(422,'No hay registros para simular con esta selección.')
    return evaluate(base,s.discount,s.volume_change,s.campaign_cost)

class ManualScenario(BaseModel):
    price:float=Field(100,ge=0,le=10000000)
    cost:float=Field(60,ge=0,le=10000000)
    units:int=Field(100,ge=1,le=10000000)
    discount:float=Field(10,ge=0,le=90)
    volume_change:float=Field(50,ge=-100,le=200)
    campaign_cost:float=Field(500,ge=0,le=100000000)

@app.post('/api/escenarios/manual')
def manual_scenario(s:ManualScenario):
    result=evaluate(dict(revenue=s.price*s.units,units=s.units,gross_margin=(s.price-s.cost)*s.units),s.discount,s.volume_change,s.campaign_cost)
    result['note']='Ejemplo hipotético independiente del dataset. '+result['note']
    return result

@app.get('/api/casos/{case}/exportar')
def export(case:Case,mode:Mode='demo',start:date|None=None,end:date|None=None,category:str=Query('',max_length=250),region:str=Query('',max_length=150),store_type:str=Query('',max_length=100),store:str=Query('',max_length=200),top:int=0,kind:Literal['categorias','productos']='categorias'):
    result=filtered(case,mode,start,end,category,region,store_type,store,top,include_products=kind=='productos')
    buf=io.StringIO();writer=csv.writer(buf)
    def safe(value):
        return "'"+value if isinstance(value,str) and value.startswith(('=','+','-','@')) else value
    if kind=='productos':
        writer.writerow(['producto_id','nombre','categoria','unidades','valor_comercial_estimado' if case=='elite' else 'valor_productos','margen_estimado','moneda','fuente'])
        rows=[[r['id'],r['name'],r['category'],r['units'],r['revenue'],r['margin'],result['metadata']['currency'],result['metadata']['source']] for r in result['products']]
    else:
        writer.writerow(['categoria','valor_comercial_estimado' if case=='elite' else 'valor_productos','unidades','registros_transaccionales' if case=='elite' else 'pedidos_con_categoria','margen_estimado','moneda','fuente'])
        rows=[[r['name'],r['revenue'],r['units'],r['orders'],r['margin'],result['metadata']['currency'],result['metadata']['source']] for r in result['categories']]
    writer.writerows([[safe(v) for v in row] for row in rows])
    return StreamingResponse(iter([('\ufeff'+buf.getvalue()).encode('utf8')]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="{case}_{mode}_{kind}.csv"'})

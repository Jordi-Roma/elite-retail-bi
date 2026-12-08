import gzip
import os
import shutil
from pathlib import Path

root = Path(os.environ.get('DATA_DIR', '/app/datos'))
root.mkdir(parents=True, exist_ok=True)
database = root / 'elite_original.sqlite'
if not database.exists():
    with gzip.open('/app/seed/elite_original.sqlite.gz', 'rb') as src, database.open('wb') as dst:
        shutil.copyfileobj(src, dst)
    cache = root / f'elite_resumen_v3_{database.stat().st_mtime_ns}_0.json'
    shutil.copyfile('/app/seed/elite_resumen.json', cache)
olist_database = root / 'olist_dw.sqlite'
if not olist_database.exists():
    with gzip.open('/app/seed/olist_dw.sqlite.gz', 'rb') as src, olist_database.open('wb') as dst:
        shutil.copyfileobj(src, dst)
os.execvp('uvicorn', ['uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', os.environ.get('PORT', '10000'), '--workers', '1'])


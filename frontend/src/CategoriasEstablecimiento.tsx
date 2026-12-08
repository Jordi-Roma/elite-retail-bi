import { useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { Summary } from './types';
import { Empty, Panel } from './components';
import { label, money, num } from './lib';

type Sort = 'units' | 'margin' | 'margin_per_unit';
export default function CategoriasEstablecimiento({ rows, currency }: { rows: Summary['store_categories']; currency: string }) {
  const [store, setStore] = useState(''), [category, setCategory] = useState('');
  const [sort, setSort] = useState<Sort>('margin'), [direction, setDirection] = useState('desc'), [page, setPage] = useState(0);
  useEffect(() => { setStore(''); setCategory(''); setPage(0); }, [rows]);
  useEffect(() => setPage(0), [store, category, sort, direction]);
  const stores = [...new Map(rows.map(r => [r.store_id, r.store_name])).entries()].sort((a,b) => a[1].localeCompare(b[1]));
  const categories = [...new Set(rows.map(r => r.category))].sort((a,b) => label(a).localeCompare(label(b)));
  const filtered = rows.filter(r => (!store || r.store_id === store) && (!category || r.category === category)).sort((a,b) => {
    const av=a[sort], bv=b[sort];
    if (av == null && bv != null) return 1;
    if (bv == null && av != null) return -1;
    return ((av ?? 0)-(bv ?? 0)) * (direction === 'asc' ? 1 : -1) || a.store_name.localeCompare(b.store_name) || a.category.localeCompare(b.category);
  });
  const pages = Math.max(1, Math.ceil(filtered.length/20)), current = Math.min(page, pages-1);
  return <Panel title="Categorías por establecimiento" subtitle="Compará el volumen y la contribución estimada de cada categoría dentro de cada tienda">
    <div className="cross-controls">
      <label>Establecimiento<select aria-label="Establecimiento de la tabla" value={store} onChange={e => setStore(e.target.value)}><option value="">Todos los establecimientos</option>{stores.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Categoría<select aria-label="Categoría de la tabla" value={category} onChange={e => setCategory(e.target.value)}><option value="">Todas las categorías</option>{categories.map(c => <option key={c} value={c}>{label(c)}</option>)}</select></label>
      <label>Ordenar por<select aria-label="Ordenar cruce comercial" value={sort} onChange={e => setSort(e.target.value as Sort)}><option value="margin">Margen estimado total</option><option value="margin_per_unit">Margen estimado por unidad</option><option value="units">Unidades vendidas</option></select></label>
      <label>Orden<select aria-label="Dirección del orden" value={direction} onChange={e => setDirection(e.target.value)}><option value="desc">De mayor a menor</option><option value="asc">De menor a mayor</option></select></label>
    </div>
    {filtered.length ? <><div className="table-wrap"><table><thead><tr><th>Establecimiento</th><th>Categoría</th><th>Unidades vendidas</th><th>Margen bruto estimado</th><th>Margen estimado por unidad</th></tr></thead><tbody>{filtered.slice(current*20,(current+1)*20).map(r => <tr key={JSON.stringify([r.store_id,r.category])}><td>{r.store_name}</td><td>{label(r.category)}</td><td>{num(r.units)}</td><td className={(r.margin ?? 0)<0 ? 'negative' : ''}>{money(r.margin,currency)}</td><td className={(r.margin_per_unit ?? 0)<0 ? 'negative' : ''}>{money(r.margin_per_unit,currency)}</td></tr>)}</tbody></table></div>
    <div className="pagination"><span aria-live="polite">{num(filtered.length)} combinaciones · Página {current+1} de {pages}</span><div><button aria-label="Página anterior del cruce" disabled={!current} onClick={() => setPage(current-1)}><ChevronLeft size={18}/></button><button aria-label="Página siguiente del cruce" disabled={current+1>=pages} onClick={() => setPage(current+1)}><ChevronRight size={18}/></button></div></div></> : <Empty text="Ampliá el período o quitá filtros para comparar categorías por establecimiento."/>}
    <p className="cross-note">Se respetan los filtros superiores, incluido el top de productos. Margen por unidad = margen total ÷ unidades vendidas; no es un promedio simple de productos. Los costos ausentes se muestran como «No disponible». Este cruce describe el historial y no demuestra el efecto de cambiar el surtido.</p>
  </Panel>;
}

import { useEffect, useRef, useState } from 'react';
import { Search, TrendingUp } from 'lucide-react';
import type { Group, Summary } from './types';
import { label, money, short } from './lib';

export function Metric({ title, value, detail, accent = false, icon: Icon = TrendingUp }: { title: string; value: string; detail: string; accent?: boolean; icon?: typeof TrendingUp }) {
  return <article className={'metric ' + (accent ? 'metric-accent' : '')}><div className="metric-top"><span>{title}</span><span className="metric-icon"><Icon size={18} /></span></div><strong>{value}</strong><small>{detail}</small></article>;
}
export function Panel({ title, subtitle, children, extra, className = '' }: { title: string; subtitle?: string; children: React.ReactNode; extra?: React.ReactNode; className?: string }) {
  return <section className={'panel ' + className}><header className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{extra}</header>{children}</section>;
}
export function Empty({ text = 'Probá ampliar el período o quitar un filtro.' }: { text?: string }) {
  return <div className="empty"><Search size={28} /><h3>No hay registros para esta selección</h3><p>{text}</p></div>;
}
export function Bars({ rows, currency, field = 'margin', onSelect, limit = 10 }: { rows: Group[]; currency: string; field?: 'margin' | 'revenue' | 'units'; onSelect?: (name: string) => void; limit?: number }) {
  const sorted = [...rows].sort((a, b) => (b[field] ?? -Infinity) - (a[field] ?? -Infinity));
  const max = Math.max(...sorted.map(r => Math.abs(r[field] ?? 0)), 1);
  if (!rows.length) return <Empty />;
  return <div className="bars">{sorted.slice(0, limit).map((r, i) => <button key={r.name} className="bar-row" disabled={!onSelect} onClick={() => onSelect?.(r.name)} title={onSelect ? `Filtrar ${label(r.name)}` : label(r.name)}><div className="bar-info"><span><b>{String(i + 1).padStart(2, '0')}</b>{label(r.name)}</span><strong>{r[field] == null ? 'No disponible' : field === 'units' ? short(r.units) : money(r[field], currency, true)}</strong></div><div className="bar-track"><span className={(r[field] ?? 0) < 0 ? 'bar-negative' : ''} style={{ width: `${Math.max(1, Math.abs(r[field] ?? 0) / max * 100)}%` }} /></div></button>)}</div>;
}
export function Trend({ rows, currency, field }: { rows: Summary['trend']; currency: string; field: 'margin' | 'revenue' | 'units' }) {
  const ref = useRef<HTMLDivElement>(null); const [width, setWidth] = useState(620); const [hover, setHover] = useState<number | null>(null);
  useEffect(() => { if (!ref.current) return; const observer = new ResizeObserver(entries => setWidth(Math.max(260, entries[0].contentRect.width))); observer.observe(ref.current); return () => observer.disconnect(); }, []);
  useEffect(() => setHover(null), [rows, field]);
  const valid = rows.filter(r => r[field] != null);
  const h = 235, p = 30, values = valid.map(r => r[field] as number), low = Math.min(0, ...values), high = Math.max(1, ...values) * 1.12;
  const y = (n: number) => h - p - (n - low) / (high - low) * (h - 2 * p);
  const points = valid.map((r, i) => ({ x: valid.length === 1 ? width / 2 : p + i * (width - 2 * p) / (valid.length - 1), y: y(r[field] as number) }));
  const selected = Math.min(hover ?? valid.length - 1, valid.length - 1), path = points.map((v, i) => `${i ? 'L' : 'M'} ${v.x} ${v.y}`).join(' ');
  const format = (v: number) => field === 'units' ? short(v) : money(v, currency, true);
  return <div ref={ref} className="trend">{valid.length ? <><div className="trend-value"><strong>{format(valid[selected][field] as number)}</strong><span>{new Date(valid[selected].month + '-02T12:00:00').toLocaleDateString('es', { month: 'long', year: 'numeric' })}</span><span className="legend"><i />{field === 'margin' ? 'Margen estimado' : field === 'units' ? 'Unidades' : 'Valor comercial'}</span></div><svg viewBox={`0 0 ${width} ${h}`} role="img" aria-label="Evolución mensual de la selección"><defs><linearGradient id="trend-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#18b4e8" stopOpacity=".25" /><stop offset="1" stopColor="#18b4e8" stopOpacity=".01" /></linearGradient></defs>{[0, .33, .66, 1].map(v => <g key={v}><line x1={p} x2={width - p} y1={y(low + v * (high - low))} y2={y(low + v * (high - low))} stroke="#e5edf4" strokeDasharray="4 5" /><text x={p} y={y(low + v * (high - low)) - 7} fill="#71879a" fontSize="11">{short(low + v * (high - low))}</text></g>)}<path d={`${path} L ${points.at(-1)!.x} ${y(0)} L ${points[0].x} ${y(0)} Z`} fill="url(#trend-area)" /><path d={path} fill="none" stroke="#069edc" strokeWidth="3" strokeLinejoin="round" />{points.map((v, i) => <g key={valid[i].month}><circle cx={v.x} cy={v.y} r={selected === i ? 5 : 3} fill="white" stroke="#069edc" strokeWidth="2" /><rect x={v.x - 13} y="0" width="26" height={h - 20} fill="transparent" tabIndex={0} role="button" aria-label={`${valid[i].month}: ${format(values[i])}`} onFocus={() => setHover(i)} onMouseEnter={() => setHover(i)} onClick={() => setHover(i)} />{(i === 0 || i === valid.length - 1 || i % Math.ceil(valid.length / (width < 420 ? 4 : 6)) === 0) && <text x={v.x} y={h - 5} textAnchor="middle" fill="#71879a" fontSize="11">{new Date(valid[i].month + '-02T12:00:00').toLocaleDateString('es', { month: 'short' })}</text>}</g>)}</svg><p className="chart-foot">Totales mensuales. Compará la cobertura de días antes de interpretar una variación.</p></> : <Empty text="No hay valores disponibles para representar este indicador." />}</div>;
}

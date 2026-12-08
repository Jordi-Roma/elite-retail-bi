import type { Filters } from './types';
export const API = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
export const EMPTY: Filters = { start: '', end: '', category: '', region: '', store_type: '', store: '', top: 0 };
const translations: Record<string, string> = {
  health_beauty: 'Salud y belleza', watches_gifts: 'Relojes y regalos', bed_bath_table: 'Cama, baño y mesa', sports_leisure: 'Deportes y ocio', computers_accessories: 'Informática y accesorios', furniture_decor: 'Muebles y decoración', housewares: 'Artículos del hogar', cool_stuff: 'Artículos variados', auto: 'Automotriz', garden_tools: 'Jardinería', electronics: 'Electrónica', telephony: 'Telefonía', toys: 'Juguetes', baby: 'Bebés', perfumery: 'Perfumería', office_furniture: 'Muebles de oficina', pet_shop: 'Mascotas', stationery: 'Papelería', fashion_bags_accessories: 'Bolsos y accesorios', computers: 'Computadoras', musical_instruments: 'Instrumentos musicales', home_appliances: 'Electrodomésticos', small_appliances: 'Pequeños electrodomésticos', luggage_accessories: 'Equipaje y accesorios', books_general_interest: 'Libros', food: 'Alimentos', drinks: 'Bebidas',

  Electronics: 'Electrónica', 'Home Appliances': 'Electrodomésticos', Furniture: 'Muebles', Clothing: 'Ropa', Footwear: 'Calzado', Toys: 'Juguetes', Groceries: 'Alimentos y supermercado', Beauty: 'Belleza', Automotive: 'Productos automotrices', Sports: 'Deportes',
  Supermarket: 'Supermercado', Express: 'Tienda exprés', 'Online Warehouse': 'Almacén online', North: 'Norte', South: 'Sur', East: 'Este', West: 'Oeste', Central: 'Central',
};
export const label = (text: string) => translations[text] || text;
export const sentence = (text: string) => Object.entries(translations).sort((a,b)=>b[0].length-a[0].length).reduce((value,[from,to])=>value.split(from).join(to),text);
export function num(n: number | null | undefined, decimals = 0): string { return n == null ? 'No disponible' : new Intl.NumberFormat('es-BO', { maximumFractionDigits: decimals, minimumFractionDigits: decimals }).format(n); }
export function short(n: number): string { return new Intl.NumberFormat('es-BO', { notation: 'compact', maximumFractionDigits: 2 }).format(n); }
export function money(n: number | null | undefined, currency: string, compact = false): string {
  if (n == null) return 'No disponible';
  if (currency === 'XXX') return (compact ? short(n) : num(n, 2)) + ' u. m.';
  return new Intl.NumberFormat('es-BO', { style: 'currency', currency, currencyDisplay: 'narrowSymbol', maximumFractionDigits: compact ? 1 : 2, ...(compact ? { notation: 'compact' as const } : {}) }).format(n);
}
export function params(mode: string, filters: Filters): string {
  return new URLSearchParams(Object.fromEntries(Object.entries({ mode, ...filters }).filter(([, v]) => v !== '' && v !== 0).map(([k, v]) => [k, String(v)]))).toString();
}
export async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(API + path, options);
  if (!response.ok) {
    let message = 'No se pudo completar la solicitud.';
    try { const json = await response.json(); message = typeof json.detail === 'string' ? json.detail : 'Revisá las fechas y los valores ingresados.'; } catch { /* No se expone una respuesta HTML del servidor. */ }
    throw new Error(message);
  }
  return response.json();
}

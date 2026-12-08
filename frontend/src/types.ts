export type Case = 'elite' | 'olist';
export type Mode = 'demo' | 'real';
export type Page = 'resumen' | 'comercial' | 'clientes' | 'escenarios' | 'datos' | 'proyecto';
export type Filters = { start: string; end: string; category: string; region: string; store_type: string; store: string; top: number };
export type Group = { name: string; revenue: number; units: number; orders: number; margin: number | null; products?: number; margin_per_unit?: number | null; stores?: number; units_per_store?: number };
export type Product = { id: string; name: string; category: string; units: number; events: number; revenue: number; cost: number | null; margin: number | null; margin_per_unit: number | null; unit_price: number; unit_cost: number | null };
export type Summary = {
  metadata: { source: string; label: string; currency: string; currency_confirmed?: boolean; grain?: string; imported_at?: string | null; original_rows: number; rejected_rows: number; duplicates: number; notes: string[]; source_url?: string; snapshot_id?: string; source_files?: { name: string; rows: number }[]; quality?: Record<string, number>; exclusions?: { reason: string; count: number }[] };
  kpis: { revenue: number; cost?: number; orders: number; units: number; customers: number; product_count: number; average_order: number | null; gross_margin: number | null; margin_rate: number | null; margin_per_unit: number | null; repeat_rate: number | null; late_rate: number | null; review: number | null; delivery_days: number | null; delivery_denominator: number; review_denominator: number };
  trend: { month: string; revenue: number; margin: number | null; orders: number; units: number }[];
  categories: Group[]; regions: Group[]; payments: Group[]; store_types: Group[];
  stores: { id: string; name: string; type: string; region: string; orders: number; units: number; revenue: number; margin: number | null }[];
  store_categories: { store_id: string; store_name: string; store_type: string; region: string; category: string; units: number; margin: number | null; margin_per_unit: number | null }[];
  products: Product[]; segments: { name: string; customers: number; revenue: number }[];
  profiles: { id: string; frequency: number; recency: number; value: number; segment: string }[];
  reference_date: string | null; findings: { title: string; text: string; kind: string }[]; limitations: string[];
  quality: { total_loaded: number; selected_rows: number; missing_cost: number; missing_category: number };
  options: { categories: string[]; regions: string[]; store_types: string[]; stores: { id: string; name: string; type: string; region: string }[]; start: string; end: string };
  scope: { top: number; product_count: number; estimated: boolean };
};
export type Simulation = {
  base_revenue: number; base_margin: number | null; base_units: number; unit_price: number; unit_cost: number | null;
  scenario_revenue: number; scenario_cost: number | null; delta_revenue: number; scenario_units: number; investment: number;
  scenario_contribution: number | null; delta_contribution: number | null; contribution_per_unit: number | null;
  required_units: number | null; break_even_volume: number | null; max_discount: number | null; conserves_margin: boolean | null; note: string;
  sensitivity: { volume_change: number; units: number; contribution: number | null; delta: number | null }[];
};
export type Validation = {
  available: boolean; reason?: string; report?: { records: number; customers: number; design: string; rfm_rule: string; limitations: string[];
    validations: { name: string; training_cutoff: string; customers_with_history: number;
      groups: { segment: string; customers: number; train_events_mean: number; train_margin_mean: number; future_events_mean: number; future_margin_mean: number; future_active_rate: number }[];
      correlations: Record<string, number>; high_vs_low_future_margin: { ratio: number; difference: number; difference_ci95: number[] };
      category_targeting: { customers: number; predicted_category_match: number; fixed_category: string; fixed_category_match: number; difference_percentage_points: number; difference_pp_ci95: number[]; same_favorite_rate: number; same_favorite_chance: number };
    }[];
  };
};

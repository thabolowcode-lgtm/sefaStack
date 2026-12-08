export interface Issue {
  row: number | null;
  message: string;
  field: string | null;
}

export interface ValidationResult {
  ok: boolean;
  errors: Issue[];
  warnings: Issue[];
  symbol: string | null;
  n_trades: number;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  symbol: string;
  timeframe: string;
  production_run_id: string | null;
  created_at: string;
}

export interface Dataset {
  id: string;
  project_id: string;
  filename: string;
  description: string | null;
  status: string;
  symbol: string | null;
  n_trades: number | null;
  created_at: string;
}

export interface Metrics {
  trades: number;
  win_rate: number | null;
  net_profit: number;
  expectancy: number | null;
  profit_factor: number | null;
  max_drawdown: number;
  longest_losing_run: number;
}

export interface Verdict {
  label: "pass" | "no_edge" | "inconclusive";
  reason: string;
}

export interface Run {
  id: string;
  project_id: string;
  dataset_id: string;
  status: string;
  seed: number;
  groups: string[];
  threshold: number | null;
  verdict: string | null;
  expectancy: number | null;
  net_profit: number | null;
  n_kept: number | null;
  locked: boolean;
  contaminated: boolean;
  error: string | null;
  notes: string | null;
  parent_run_id: string | null;
  version: number;
  n_trades: number | null;
  created_at: string;
}

export interface PerTrade {
  time: string;
  direction: number;
  score: number;
  decision: "keep" | "skip";
  win: number;
  net_profit: number;
  top_drivers: { feature: string; shap: number }[];
}

export type SimStatus = "idle" | "running" | "paused" | "completed";

export type ComponentId = "generator" | "gas" | "diesel" | "lpg" | "factory" | null;

export type StageId = "configure" | "simulate" | "results";
export type PageId = StageId;

export interface SystemState {
  step_index: number;
  sim_time_hours: number;
  day: number;
  hour_of_day: number;
  demand_kw: number;
  gas_available_ratio: number;
  gas_flow_m3_hr: number;
  gas_switch_active: boolean;
  diesel_available: boolean;
  lpg_available: boolean;
  diesel_inventory_l: number | null;
  lpg_inventory_kg: number | null;
  generator_status: string;
  last_mode: string | null;
  mode_hold_steps: number;
  last_output_kw: number;
  last_unserved_kw: number;
  warnings: string[];
  active_events: string[];
}

export interface StepRecord {
  step_index: number;
  sim_time_hours: number;
  day: number;
  hour_of_day: number;
  demand_kw: number;
  generated_kw: number;
  unserved_kw: number;
  gas_available_ratio: number;
  gas_flow_m3_hr: number;
  gas_switch_active: boolean;
  diesel_available: boolean;
  lpg_available: boolean;
  diesel_inventory_l: number | null;
  lpg_inventory_kg: number | null;
  mode: string;
  diesel_l: number;
  ng_m3: number;
  lpg_kg: number;
  fuel_cost_bdt: number;
  om_cost_bdt: number;
  total_cost_bdt: number;
  co2_kg: number;
  generator_status: string;
  utilization_pct: number;
  warnings: string;
  active_events: string;
}

export interface SimMetrics {
  total_steps: number;
  duration_hours: number;
  required_electricity_kwh: number;
  generated_electricity_kwh: number;
  unserved_electricity_kwh: number;
  demand_satisfaction_pct: number;
  peak_demand_kw: number;
  average_demand_kw: number;
  diesel_consumed_l: number;
  ng_consumed_m3: number;
  lpg_consumed_kg: number;
  remaining_diesel_l: number | null;
  remaining_lpg_kg: number | null;
  total_fuel_cost_bdt: number;
  total_om_cost_bdt: number;
  total_operating_cost_bdt: number;
  cost_per_kwh_bdt: number;
  total_co2_kg: number;
  avg_generator_utilization_pct: number;
  gas_shortage_hours: number;
  unserved_hours: number;
  constraint_violation_steps: number;
  rated_power_kw?: number;
  mode_switches?: number;
}

export interface SimConfig {
  duration_hours: number;
  dt_minutes: number;
  seed: number;
  scenario_name: string;
  controller_mode: "diesel_only" | "baseline" | "optimizer" | "milp";
  demand_multiplier: number;
  demand_noise_amplitude: number;
  gas_base_ratio: number;
  max_factory_gas_flow_m3_hr: number;
  gas_hysteresis_enabled: boolean;
  gas_cutoff_m3_hr: number;
  gas_resume_m3_hr: number;
  diesel_available: boolean;
  lpg_available: boolean;
  diesel_initial_inventory_l: number | null;
  lpg_initial_inventory_kg: number | null;
  min_stable_load_ratio: number;
  allow_below_min_stable_load: boolean;
  switching_cost_bdt: number;
  min_mode_hold_steps: number;
  lookahead_horizon_steps: number;
  diesel_price_bdt: number | null;
  ng_price_bdt: number | null;
  lpg_price_bdt: number | null;
  max_gas_ratio_override?: number | null;
}

export interface EventLogEntry {
  step: number;
  sim_time_hours: number;
  source: string;
  action: string;
  detail: string;
}

export interface SimSnapshot {
  status: SimStatus;
  speed_sec: number;
  total_steps: number;
  started_at?: string | null;
  completed_at?: string | null;
  state: SystemState;
  latest_record: StepRecord | null;
  metrics: SimMetrics;
  config: SimConfig;
  specs: Record<string, any>;
  event_log: EventLogEntry[];
  history: StepRecord[];
}

export interface SavedRunItem {
  run_id: string;
  name: string;
  scenario_name: string;
  controller_mode: string;
  started_at: string | null;
  completed_at: string | null;
  saved_at: string;
  metrics: SimMetrics;
  config: SimConfig;
  history: StepRecord[];
}

export interface ScenarioItem {
  key: string;
  title: string;
  description: string;
  category: string;
  recommended_controller: string;
  config_overrides: Record<string, any>;
  events: Array<Record<string, any>>;
}

export interface ComparisonItem {
  key: string;
  label: string;
  description: string;
  metrics: SimMetrics;
  history: StepRecord[];
}

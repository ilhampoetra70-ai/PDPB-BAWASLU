export interface AppProfile {
  scope_id: string;
  level: string;
  region_name: string;
  institution_full: string;
  institution_short: string;
  institution_line2: string;
  partner_kpu: string;
  division_name: string;
  signing_city: string;
  office_address: string;
  letter_code: string;
  legal_basis_article: string;
  sub_unit_label: string;
  sub_unit_plural: string;
  sub_supervisor_label: string;
  expected_regions: string[];
  auto_detect_regions: boolean;
  configured: boolean;
  schema_version: number;
  is_provinsi: boolean;
  scope_title: string;
  scope_lower: string;
}

export interface PeriodRecord {
  id: string;
  period: string;
  period_label: string;
  revision: string;
  path: string;
  filename: string;
  added_at?: string | null;
  status: string;
  is_primary: boolean;
  is_active: boolean;
  is_final: boolean;
  is_reopened: boolean;
  final_revision: number | null;
  final_tot_kpu: number | null;
}

export interface RegionSummary {
  c3: number;
  tms_list: number[];
  tms_sum: number;
  baru_lk: number;
  baru_pr: number;
  ubah_lk: number;
  ubah_pr: number;
  total_baru: number;
  total_ubah: number;
  hasil_form_a: number;
  total_kpu: number;
  tps: number;
  lk: number;
  pr: number;
  diff: number;
  dis_list: number[];
  net_growth: number;
}

export interface SummaryStats {
  tot_c3: number;
  tot_kpu: number;
  tot_lk: number;
  tot_pr: number;
  tot_tps: number;
  tot_tms: number;
  tot_baru: number;
  tot_baru_lk: number;
  tot_baru_pr: number;
  tot_ubah_lk: number;
  tot_ubah_pr: number;
  tot_ubah: number;
  tot_hasil: number;
  tot_diff: number;
  tot_meninggal: number;
  tot_ganda: number;
  tot_pindah: number;
  tot_tms_cats: number[];
  tot_dis_cats: number[];
  discrepancies: Array<[string, number, number, number, number, number]>;
  per_kec: Record<string, RegionSummary>;
  kec_names: string[];
}

export interface VolatilityRow {
  aktif: number;
  aktif_prev: number;
  baru: number;
  tms: number;
  ubah: number;
  gross_mutasi: number;
  total_aktivitas?: number;
  churn_rate: number;
  activity_index?: number;
  turnover_ratio?: number;
  delta_aktif: number;
  net_growth_pct: number;
  net_rate?: number;
  tier: string;
  tier_code: string;
  quadrant: string;
  quadrant_desc?: string;
  q_code: string;
  color: string;
}

export interface FinalHistoryEntry {
  id: string;
  revision: number;
  finalized_at: string;
  tot_kpu: number;
  note: string;
  source_path: string;
  reopened_reason: string;
}

export interface QualityItem {
  status: string;
  region: string;
  check: string;
  detail: string;
}

export interface PriorityItem {
  region: string;
  status: string;
  order: number;
  gross: number;
  rate: number;
  contribution: number;
  why: string;
  action: string;
}

export interface TpsCapacityRow {
  region: string;
  tps: number;
  active: number;
  average: number | null;
  status: string;
  extra_tps: number;
  pemilu_extra_tps: number;
  pilkada_extra_tps: number;
}

export interface SamplingRow {
  region: string;
  status: string;
  order: number;
  weight_share: number;
  total_sample: number;
  sample_baru: number;
  sample_tms: number;
  sample_ubah: number;
  focus: string;
}

export interface SamplingPlan {
  total_samples: number;
  tot_sample_baru: number;
  tot_sample_tms: number;
  tot_sample_ubah: number;
  rows: SamplingRow[];
}

export interface AnalysisResult {
  quality: QualityItem[];
  priorities: PriorityItem[];
  reasons: Array<{ region: string; cause: string; count: number; share: number; total: number; action: string }>;
  services: Array<{
    region: string;
    tps: number;
    old_tps: number | null;
    average: number | null;
    old_average: number | null;
    disabled: number;
    disabled_change: number | null;
    types: string;
    explanation: string;
  }>;
  continuity: Array<{ region: string; status: string; diff: number; detail: string }>;
  unusual: Array<{ region: string; check: string; kind: string; detail: string }>;
  forecast_evaluation: Array<{
    period: string;
    origin: string;
    origin_revision: number;
    horizon: number;
    estimate: number;
    actual: number | null;
    absolute_error: number | null;
    mape: number | null;
  }>;
  demographics: {
    county_sex_ratio: number | null;
    county_female_share: number | null;
    per_region: Array<{
      region: string;
      sex_ratio: number | null;
      female_share: number | null;
      status: string;
      note: string;
    }>;
    alerts: Array<{ region: string; detail: string }>;
  };
  tps_capacity: {
    threshold: number;
    warning_threshold: number;
    exceeded_count: number;
    approaching_count: number;
    pemilu_exceeded_count: number;
    pilkada_exceeded_count: number;
    pemilu_total_extra_tps: number;
    pilkada_total_extra_tps: number;
    rows: TpsCapacityRow[];
  };
  tms_screening: {
    zero_mortality_count: number;
    zero_mortality_regions: string[];
    sensitive_flag_count: number;
  };
  sampling_plan: SamplingPlan;
  readiness: {
    status: string;
    level: 'ok' | 'warn' | 'danger';
    blockers: string[];
    cautions: string[];
  };
  drivers: {
    net: number;
    total_baru: number;
    total_tms: number;
    direction: string;
    headline: string;
    detail: string;
  };
}

export interface DistrictNote {
  status: string;
  note: string;
  ba_ref: string;
  updated_at: string | null;
}

export interface HistoryPoint {
  period: string;
  label: string;
  state: string;
  total_kpu: number;
  tot_baru: number;
  tot_tms: number;
  tot_ubah: number;
  tot_disabilitas: number;
  sort_key: number[];
  per_kec?: Record<string, {
    aktif: number;
    baru: number;
    tms: number;
    ubah: number;
    disabilitas: number;
    tps: number;
  }>;
}

export interface AnalysisSection {
  title: string;
  headers: string[];
  rows: Array<Array<string | number>>;
  notes: string[];
}

export interface RevisionDiffResult {
  sources: Array<{ id: string; label: string }>;
  source_a?: string;
  source_b?: string;
  label_a?: string;
  label_b?: string;
  headers: string[];
  rows: Array<Array<{ text: string; delta: number }>>;
  changed_count: number;
  total_regions: number;
}

export interface AppState {
  app_name: string;
  version: string;
  build_channel: string;
  update_repo: string;
  release_date: string;
  data_dir: string;
  profile: AppProfile;
  presets: {
    kabupaten: AppProfile[];
    provinsi: AppProfile[];
  };
  periods: PeriodRecord[];
  active_period: string;
  active_period_label: string;
  is_preview: boolean;
  is_final: boolean;
  is_reopened: boolean;
  can_finalize: boolean;
  current_file: string;
  parsed_metadata: Record<string, string>;
  baseline: Record<string, number>;
  baseline_source: { kind?: string; period?: string; revision?: number };
  previous_final_available: boolean;
  summary: SummaryStats | Record<string, never>;
  volatility: Record<string, VolatilityRow>;
  final_history: FinalHistoryEntry[];
  analysis: AnalysisResult | null;
  analysis_sections: AnalysisSection[];
  analysis_text: string;
  history: HistoryPoint[];
  district_notes: Record<string, DistrictNote>;
  followup_statuses: string[];
  report_designs: Array<{ key: string; label: string; description: string }>;
  report_sections: Array<{ key: string; label: string; default: boolean }>;
}

export interface ComparisonResult {
  ready: boolean;
  base_label?: string;
  target_label?: string;
  slice?: HistoryPoint[];
  d_aktif?: number;
  pct_growth?: number;
  cqgr?: number;
  d_baru?: number;
  d_tms?: number;
  d_dis?: number;
  projection?: {
    r2: number;
    lower_1: number;
    moderate_1: number;
    upper_1: number;
    lower_2: number;
    moderate_2: number;
    upper_2: number;
  };
  deltas?: Array<{
    region: string;
    aktif_base: number;
    aktif_target: number;
    delta_aktif: number;
    pct: number;
    baru_base: number;
    baru_target: number;
    tms_base: number;
    tms_target: number;
    dis_base: number;
    dis_target: number;
    tps: number;
    beban_target: number;
  }>;
  volatility: Record<string, VolatilityRow>;
}

export type NavKey =
  | 'ringkasan'
  | 'data'
  | 'arsip'
  | 'pemeriksaan'
  | 'ujipetik'
  | 'perbandingan'
  | 'laporan';

export interface UpdateInfo {
  version: string;
  tag: string;
  published_at: string;
  notes: string;
  mode: string;
  asset_name: string;
  download_url: string;
  local_path: string;
  sha256: string;
  size_bytes: number;
  source_kind: string;
  is_newer: boolean;
}

export interface UpdateCheckResult {
  current_version: string;
  mode: string;
  update_available: boolean;
  info: UpdateInfo | null;
  checked_at: string;
  source_label: string;
}

export interface UpdateReceipt {
  status: 'success' | 'failed';
  from_version?: string;
  to_version?: string;
  mode?: string;
  updated_at?: string;
  error?: string;
  log_path?: string;
}

export interface UpdaterInfo {
  current_version: string;
  release_date: string;
  build_channel: string;
  default_repo: string;
  install_mode: 'portable' | 'unpacked';
  install_dir: string;
  is_git_checkout: boolean;
  git_is_dirty: boolean;
  auto_check_disabled_by_env: boolean;
  config: {
    repo: string;
    manifest_url: string;
    auto_check: boolean;
    has_token: boolean;
  };
  last_result: UpdateReceipt | null;
}

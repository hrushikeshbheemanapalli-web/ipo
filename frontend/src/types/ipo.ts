export type IPOStatus =
  | "UPCOMING"
  | "OPEN"
  | "CLOSED_AWAITING_ALLOTMENT"
  | "LISTED"
  | "WITHDRAWN";

export type BoardType = "MAINBOARD" | "SME";

export interface SubscriptionSummary {
  retail_sub: number | null;
  nii_sub: number | null;
  qib_sub: number | null;
  total_sub: number | null;
  freshness_status: string;
  source_name: string;
  snapshot_at: string | null;
}

export interface ListingSummary {
  issue_price: number | null;
  listing_open_price: number | null;
  first_day_close_price: number | null;
  listing_gain_pct: number | null;
  freshness_status: string;
  source_name: string;
}

export interface IPOItem {
  id: number;
  stable_key: string;
  company_name: string;
  nse_symbol: string | null;
  bse_symbol: string | null;
  isin: string | null;
  exchange: string;
  board_type: BoardType;
  industry: string | null;
  opening_date: string | null;
  closing_date: string | null;
  allotment_date: string | null;
  listing_date: string | null;
  price_band_min: number | null;
  price_band_max: number | null;
  issue_price: number | null;
  lot_size: number | null;
  min_application_amount: number | null;
  issue_size_cr: number | null;
  fresh_issue_cr: number | null;
  ofs_amount_cr: number | null;
  registrar: string | null;
  drhp_url: string | null;
  rhp_url: string | null;
  status: IPOStatus;
  is_demo: boolean;
  data_source: string;
  source_freshness: string;
  retrieved_at: string;
  latest_subscription: SubscriptionSummary | null;
  listing_price: ListingSummary | null;
}

export interface IPODocumentItem {
  id: number;
  doc_type: string;
  title: string;
  url: string | null;
  source_name: string;
  retrieved_at: string;
}

export interface IPODetail extends IPOItem {
  financials_count: number;
  analysis_classification: string;
  analysis_score: number | null;
  analysis_confidence: number;
  documents: IPODocumentItem[];
}

export interface ProviderSyncItem {
  provider_name: string;
  status: string;
  http_status: number | null;
  from_cache: boolean;
  latency_ms: number | null;
  records_fetched: number;
  ipos_processed: number;
  subscriptions_saved: number;
  documents_linked: number;
  error_message: string | null;
}

export interface ProviderSyncResponse {
  synced_at_ist: string;
  total_ipos_processed: number;
  total_subscriptions_saved: number;
  total_documents_linked: number;
  providers: ProviderSyncItem[];
}

export interface ManualImportResponse {
  format: string;
  created_count: number;
  updated_count: number;
  error_count: number;
  errors: Array<{ row: number; error: string }>;
}

export interface FundamentalMetric {
  metric_key: string;
  metric_label: string;
  metric_value: number | null;
  text_value: string | null;
  unit: string | null;
  financial_year: string;
  source_document: string;
  formula: string;
  availability_status: "available" | "computed" | "manual" | "unavailable";
  category: string;
  is_text: boolean;
}

export interface IPOFinancialsResponse {
  ipo_id: number;
  company_name: string;
  is_demo: boolean;
  issue_price: number | null;
  price_band_max: number | null;
  available_count: number;
  total_metrics: number;
  metrics: FundamentalMetric[];
}

export interface ScoringWeights {
  financial_strength: number;
  valuation: number;
  growth: number;
  governance: number;
  market_demand: number;
}

export interface CategoryScore {
  earned: number | null;
  max: number;
}

export interface IPOAnalysisResponse {
  ipo_id: number;
  company_name: string;
  is_demo: boolean;
  total_score: number | null;
  confidence_score: number;
  classification: string;
  weights: ScoringWeights;
  category_scores: Record<keyof ScoringWeights, CategoryScore>;
  positive_factors: string[];
  negative_factors: string[];
  missing_data: string[];
  explanation: string;
  disclaimer: string;
  computed_at: string;
}

export interface PDFExtractResponse {
  total_pages: number;
  pages_scanned: number;
  sections: Record<string, Array<{ page: number; matched_keyword: string; excerpt: string }>>;
  note: string;
}

export interface SubscriptionSnapshotRow {
  id: number | null;
  retail_sub: number | null;
  nii_sub: number | null;
  qib_sub: number | null;
  employee_sub: number | null;
  total_sub: number | null;
  retail_delta: number | null;
  nii_delta: number | null;
  qib_delta: number | null;
  total_delta: number | null;
  freshness_status: string;
  source_name: string;
  snapshot_at: string | null;
}

export interface IPOSubscriptionHistoryResponse {
  ipo_id: number;
  company_name: string;
  nse_symbol: string | null;
  board_type: BoardType;
  status: IPOStatus;
  is_demo: boolean;
  latest: SubscriptionSnapshotRow;
  snapshot_count: number;
  history: SubscriptionSnapshotRow[];
}

export interface SubscriptionComparisonRow {
  ipo_id: number;
  company_name: string;
  nse_symbol: string | null;
  board_type: BoardType;
  status: IPOStatus;
  is_demo: boolean;
  retail_sub: number | null;
  nii_sub: number | null;
  qib_sub: number | null;
  employee_sub: number | null;
  total_sub: number | null;
  freshness_status: string;
  source_name: string;
  snapshot_at: string;
}

export interface PaperHolding {
  application_id: number;
  ipo_id: number;
  company_name: string;
  allotted_shares: number;
  buy_price: number;
  reference_price: number | null;
  invested_amount: number;
  current_value: number;
  unrealized_pnl: number;
  allotment_mode: string;
}

export interface PaperPortfolioResponse {
  paper_trading_only: boolean;
  initial_virtual_capital: number;
  available_capital: number;
  allocated_capital: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_simulated_pnl: number;
  portfolio_value: number;
  applications_count: number;
  open_holdings: PaperHolding[];
  cost_disclosure: string;
  updated_at: string;
}

export interface PaperApplicationRow {
  id: number;
  ipo_id: number;
  company_name: string;
  board_type: BoardType;
  is_demo: boolean;
  category: string;
  lots_applied: number;
  shares_applied: number;
  bid_price: number;
  amount_blocked: number;
  status: string;
  simulation_mode: string;
  application_date: string;
  notes: string | null;
  listing_open_price: number | null;
  hypothetical_listing_value: number | null;
  allotment: {
    mode: string;
    allotment_status: string;
    allotted_shares: number;
    allotted_amount: number;
    refund_amount: number;
    assumed_probability: number | null;
    disclosure_note: string | null;
    allotted_at: string;
  } | null;
  exit_summary: {
    exit_price: number | null;
    gross_pnl: number;
    estimated_net_pnl: number;
    cost_disclosure: string | null;
  } | null;
}

export interface PaperPerformanceResponse {
  paper_trading_only: boolean;
  simulation_disclaimer: string;
  cost_disclosure: string;
  virtual_capital: number;
  available_virtual_capital: number;
  total_amount_allocated: number;
  portfolio_value: number;
  total_gross_pnl: number;
  realized_net_pnl: number;
  unrealized_pnl: number;
  total_hypothetical_pnl: number;
  closed_trades_count: number;
  win_count: number;
  loss_count: number;
  win_rate_pct: number | null;
  win_loss_ratio: number | null;
  average_listing_gain_pct: number | null;
  worst_hypothetical_loss: number;
  max_drawdown_inr: number;
  max_drawdown_pct: number;
  ipo_wise_performance: Array<{
    ipo_id: number | null;
    company_name: string;
    is_demo: boolean;
    snapshot_date: string;
    buy_price: number | null;
    exit_price: number | null;
    listing_gain_pct: number | null;
    gross_pnl: number;
    estimated_net_pnl: number;
  }>;
  monthly_performance: Array<{
    month: string;
    gross_pnl: number;
    estimated_net_pnl: number;
    trades: number;
    ending_value: number;
  }>;
  equity_curve: Array<{
    label: string;
    portfolio_value: number;
  }>;
}

export interface ListingPerformanceRow {
  ipo_id: number;
  company_name: string;
  nse_symbol: string | null;
  board_type: BoardType;
  listing_date: string | null;
  is_demo: boolean;
  issue_price: number | null;
  listing_open_price: number | null;
  listing_gain_pct: number | null;
  first_day_close_price: number | null;
  first_day_close_pct: number | null;
  one_week_price: number | null;
  one_week_pct: number | null;
  one_month_price: number | null;
  one_month_pct: number | null;
  three_month_price: number | null;
  three_month_pct: number | null;
  source_name: string;
  freshness_status: string;
  retrieved_at: string;
}

export interface AIExplainResponse {
  mode: "gemini_api" | "deterministic_offline";
  gemini_used: boolean;
  task: string;
  company_name: string;
  source_facts: string[];
  interpretations: string[];
  citations: string[];
  missing_information: string[];
  ai_narrative?: string;
  note: string;
}

export interface IPOListResponse {
  total: number;
  items: IPOItem[];
  contains_demo_data: boolean;
}

export interface DataSourceStatus {
  name: string;
  category: string;
  url: string;
  status: string;
  last_checked_at: string | null;
  notes: string;
}

export interface PortfolioSnapshotSummary {
  initial_virtual_capital: number;
  available_capital: number;
  allocated_capital: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_simulated_pnl: number;
  portfolio_value: number;
}

export interface LatestSubscriptionRow {
  ipo_id: number;
  company_name: string;
  board_type: BoardType;
  is_demo: boolean;
  retail_sub: number | null;
  nii_sub: number | null;
  qib_sub: number | null;
  total_sub: number | null;
  freshness_status: string;
  source_name: string;
  snapshot_at: string;
}

export interface PaperHolding {
  application_id: number;
  ipo_id: number;
  company_name: string;
  allotted_shares: number;
  buy_price: number;
  reference_price: number | null;
  invested_amount: number;
  current_value: number;
  unrealized_pnl: number;
  allotment_mode: string;
}

export interface PaperPortfolioResponse {
  paper_trading_only: boolean;
  initial_virtual_capital: number;
  available_capital: number;
  allocated_capital: number;
  realized_pnl: number;
  unrealized_pnl: number;
  total_simulated_pnl: number;
  portfolio_value: number;
  applications_count: number;
  open_holdings: PaperHolding[];
  cost_disclosure: string;
  updated_at: string;
}

export interface PaperApplicationRow {
  id: number;
  ipo_id: number;
  company_name: string;
  board_type: BoardType;
  is_demo: boolean;
  category: string;
  lots_applied: number;
  shares_applied: number;
  bid_price: number;
  amount_blocked: number;
  status: string;
  simulation_mode: string;
  application_date: string;
  notes: string | null;
  listing_open_price: number | null;
  hypothetical_listing_value: number | null;
  allotment: {
    mode: string;
    allotment_status: string;
    allotted_shares: number;
    allotted_amount: number;
    refund_amount: number;
    assumed_probability: number | null;
    disclosure_note: string | null;
    allotted_at: string;
  } | null;
  exit_summary: {
    exit_price: number | null;
    gross_pnl: number;
    estimated_net_pnl: number;
    cost_disclosure: string | null;
  } | null;
}

export interface PaperPerformanceResponse {
  paper_trading_only: boolean;
  simulation_disclaimer: string;
  cost_disclosure: string;
  virtual_capital: number;
  available_virtual_capital: number;
  total_amount_allocated: number;
  portfolio_value: number;
  total_gross_pnl: number;
  realized_net_pnl: number;
  unrealized_pnl: number;
  total_hypothetical_pnl: number;
  closed_trades_count: number;
  win_count: number;
  loss_count: number;
  win_rate_pct: number | null;
  win_loss_ratio: number | null;
  average_listing_gain_pct: number | null;
  worst_hypothetical_loss: number;
  max_drawdown_inr: number;
  max_drawdown_pct: number;
  ipo_wise_performance: Array<{
    ipo_id: number | null;
    company_name: string;
    is_demo: boolean;
    snapshot_date: string;
    buy_price: number | null;
    exit_price: number | null;
    listing_gain_pct: number | null;
    gross_pnl: number;
    estimated_net_pnl: number;
  }>;
  monthly_performance: Array<{
    month: string;
    gross_pnl: number;
    estimated_net_pnl: number;
    trades: number;
    ending_value: number;
  }>;
  equity_curve: Array<{
    label: string;
    portfolio_value: number;
  }>;
}

export interface ListingPerformanceRow {
  ipo_id: number;
  company_name: string;
  nse_symbol: string | null;
  board_type: BoardType;
  listing_date: string | null;
  is_demo: boolean;
  issue_price: number | null;
  listing_open_price: number | null;
  listing_gain_pct: number | null;
  first_day_close_price: number | null;
  first_day_close_pct: number | null;
  one_week_price: number | null;
  one_week_pct: number | null;
  one_month_price: number | null;
  one_month_pct: number | null;
  three_month_price: number | null;
  three_month_pct: number | null;
  source_name: string;
  freshness_status: string;
  retrieved_at: string;
}

export interface AIExplainResponse {
  mode: "gemini_api" | "deterministic_offline";
  gemini_used: boolean;
  task: string;
  company_name: string;
  source_facts: string[];
  interpretations: string[];
  citations: string[];
  missing_information: string[];
  ai_narrative?: string;
  note: string;
}

export interface AnalysisHistoryRow {
  ipo_id: number;
  company_name: string;
  board_type: BoardType;
  total_score: number | null;
  confidence_score: number;
  classification: string;
  is_demo: boolean;
  computed_at: string;
}

export interface DashboardSummary {
  paper_trading_only: boolean;
  server_time_ist: string;
  total_ipos_tracked: number;
  upcoming_ipos: number;
  open_ipos: number;
  closed_awaiting_allotment: number;
  recently_listed_ipos: number;
  demo_records_count: number;
  live_records_count: number;
  portfolio: PortfolioSnapshotSummary;
  latest_subscriptions: LatestSubscriptionRow[];
  analysis_history: AnalysisHistoryRow[];
  data_sources: DataSourceStatus[];
}

export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  paper_trading_only: boolean;
  timezone: string;
  server_time_ist: string;
  database_connected: boolean;
  gemini_configured: boolean;
  telegram_configured: boolean;
}

export interface UserSettings {
  virtual_capital: number;
  weight_financial_strength: number;
  weight_valuation: number;
  weight_growth: number;
  weight_governance: number;
  weight_market_demand: number;
  theme: "dark" | "light";
  telegram_notifications_enabled: boolean;
  updated_at: string;
}

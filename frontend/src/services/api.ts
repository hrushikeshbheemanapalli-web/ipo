import axios from "axios";
import type {
  AIExplainResponse,
  DashboardSummary,
  HealthStatus,
  IPOAnalysisResponse,
  IPODetail,
  IPOFinancialsResponse,
  IPOListResponse,
  IPOSubscriptionHistoryResponse,
  ListingPerformanceRow,
  ManualImportResponse,
  PDFExtractResponse,
  PaperApplicationRow,
  PaperPerformanceResponse,
  PaperPortfolioResponse,
  ProviderSyncResponse,
  ScoringWeights,
  SubscriptionComparisonRow,
  UserSettings,
} from "../types/ipo";

const apiClient = axios.create({
  baseURL: "/api",
  timeout: 10000,
});

export interface IPOFilterParams {
  search?: string;
  status?: string;
  exchange?: string;
  board_type?: string;
  sort_order?: "asc" | "desc";
}

export async function fetchHealth(): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>("/system/health");
  return data;
}

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary");
  return data;
}

export async function fetchIPOs(params: IPOFilterParams = {}): Promise<IPOListResponse> {
  const { data } = await apiClient.get<IPOListResponse>("/ipos", { params });
  return data;
}

export async function fetchIPODetail(ipoId: number): Promise<IPODetail> {
  const { data } = await apiClient.get<IPODetail>(`/ipos/${ipoId}`);
  return data;
}

export async function fetchSettings(): Promise<UserSettings> {
  const { data } = await apiClient.get<UserSettings>("/settings");
  return data;
}

export async function updateSettings(
  payload: Partial<Omit<UserSettings, "updated_at">>
): Promise<UserSettings> {
  const { data } = await apiClient.patch<UserSettings>("/settings", payload);
  return data;
}

export async function syncProviders(forceRefresh = false): Promise<ProviderSyncResponse> {
  const { data } = await apiClient.post<ProviderSyncResponse>("/providers/sync", null, {
    params: { force_refresh: forceRefresh },
    timeout: 45000,
  });
  return data;
}

export async function importManualFile(file: File): Promise<ManualImportResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<ManualImportResponse>("/providers/import", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function importManualText(
  format: "csv" | "json",
  content: string
): Promise<ManualImportResponse> {
  const { data } = await apiClient.post<ManualImportResponse>("/providers/import-text", {
    format,
    content,
  });
  return data;
}

export async function fetchIPOFinancials(ipoId: number): Promise<IPOFinancialsResponse> {
  const { data } = await apiClient.get<IPOFinancialsResponse>(`/ipos/${ipoId}/financials`);
  return data;
}

export async function saveIPOFinancials(
  ipoId: number,
  payload: {
    default_fy: string;
    default_source: string;
    raw_inputs?: Record<string, number | null>;
    metrics?: Array<{
      metric_key: string;
      metric_value?: number | null;
      text_value?: string | null;
      financial_year?: string;
      source_document?: string;
    }>;
  }
) {
  const { data } = await apiClient.put(`/ipos/${ipoId}/financials`, payload);
  return data;
}

export async function fetchIPOAnalysis(ipoId: number): Promise<IPOAnalysisResponse> {
  const { data } = await apiClient.get<IPOAnalysisResponse>(`/ipos/${ipoId}/analysis`);
  return data;
}

export async function recomputeIPOAnalysis(
  ipoId: number,
  weights: ScoringWeights,
  saveWeightsAsDefault = false
): Promise<IPOAnalysisResponse> {
  const { data } = await apiClient.post<IPOAnalysisResponse>(`/ipos/${ipoId}/analysis/recompute`, {
    weights,
    save_weights_as_default: saveWeightsAsDefault,
  });
  return data;
}

export async function extractIPOPdf(ipoId: number, file: File): Promise<PDFExtractResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<PDFExtractResponse>(
    `/ipos/${ipoId}/documents/extract-pdf`,
    form,
    { headers: { "Content-Type": "multipart/form-data" }, timeout: 30000 }
  );
  return data;
}

export async function fetchIPOSubscription(
  ipoId: number
): Promise<IPOSubscriptionHistoryResponse> {
  const { data } = await apiClient.get<IPOSubscriptionHistoryResponse>(
    `/ipos/${ipoId}/subscription`
  );
  return data;
}

export async function addSubscriptionSnapshot(
  ipoId: number,
  payload: {
    retail_sub?: number | null;
    nii_sub?: number | null;
    qib_sub?: number | null;
    employee_sub?: number | null;
    total_sub?: number | null;
    freshness_status: "live" | "delayed" | "final" | "unavailable";
    source_name: string;
  }
) {
  const { data } = await apiClient.post(`/ipos/${ipoId}/subscription/snapshots`, payload);
  return data;
}

export async function fetchSubscriptionComparison(params: {
  status?: string;
  board_type?: string;
  limit?: number;
} = {}): Promise<SubscriptionComparisonRow[]> {
  const { data } = await apiClient.get<SubscriptionComparisonRow[]>(
    "/subscriptions/comparison",
    { params }
  );
  return data;
}

export async function syncSubscriptionFeed(): Promise<ProviderSyncResponse> {
  const { data } = await apiClient.post<ProviderSyncResponse>("/providers/sync", null, {
    params: { provider: "IPOs.Markets", force_refresh: true },
    timeout: 45000,
  });
  return data;
}

export async function fetchPaperPortfolio(): Promise<PaperPortfolioResponse> {
  const { data } = await apiClient.get<PaperPortfolioResponse>("/paper/portfolio");
  return data;
}

export async function initializePaperCapital(
  virtual_capital: number,
  reset_portfolio = false
): Promise<PaperPortfolioResponse> {
  const { data } = await apiClient.post<PaperPortfolioResponse>("/paper/portfolio/initialize", {
    virtual_capital,
    reset_portfolio,
  });
  return data;
}

export async function fetchPaperApplications(): Promise<PaperApplicationRow[]> {
  const { data } = await apiClient.get<PaperApplicationRow[]>("/paper/applications");
  return data;
}

export async function submitPaperApplication(payload: {
  ipo_id: number;
  category: string;
  lots_applied: number;
  bid_price?: number;
  simulation_mode: string;
  notes?: string;
}) {
  const { data } = await apiClient.post("/paper/applications", payload);
  return data;
}

export async function processPaperAllotment(payload: {
  application_id: number;
  mode: string;
  manual_status?: string;
  allotted_lots?: number;
  assumed_probability?: number;
}) {
  const { data } = await apiClient.post("/paper/allotments", payload);
  return data;
}

export async function exitPaperApplication(applicationId: number, exitPrice?: number) {
  const { data } = await apiClient.post(`/paper/applications/${applicationId}/exit`, {
    exit_price: exitPrice ?? null,
  });
  return data;
}

export async function cancelPaperApplication(applicationId: number) {
  const { data } = await apiClient.post(`/paper/applications/${applicationId}/cancel`);
  return data;
}

export async function fetchPaperPerformance(): Promise<PaperPerformanceResponse> {
  const { data } = await apiClient.get<PaperPerformanceResponse>("/paper/performance");
  return data;
}

export async function fetchListingPerformance(boardType = "ALL"): Promise<ListingPerformanceRow[]> {
  const { data } = await apiClient.get<ListingPerformanceRow[]>("/listing-performance", {
    params: { board_type: boardType },
  });
  return data;
}

export async function updateListingPrices(
  ipoId: number,
  payload: {
    issue_price?: number | null;
    listing_open_price?: number | null;
    first_day_close_price?: number | null;
    one_week_price?: number | null;
    one_month_price?: number | null;
    three_month_price?: number | null;
    source_name: string;
    freshness_status: string;
  }
) {
  const { data } = await apiClient.put(`/ipos/${ipoId}/listing-prices`, payload);
  return data;
}

export async function testTelegramAlert(eventType = "new_ipo", message?: string) {
  const { data } = await apiClient.post("/notifications/telegram/test", {
    event_type: eventType,
    message: message ?? "Test alert from IPO Intelligence (Paper Trading Only).",
  });
  return data as { configured: boolean; enabled: boolean; sent: boolean; reason: string };
}

export async function explainIPOWithAI(
  ipoId: number,
  task: "explain_ratios" | "summarize_documents" | "explain_risks" | "compare_valuations" | "explain_score",
  compareIpoId?: number
): Promise<AIExplainResponse> {
  const { data } = await apiClient.post<AIExplainResponse>("/ai/explain", {
    ipo_id: ipoId,
    task,
    compare_ipo_id: compareIpoId ?? null,
  });
  return data;
}

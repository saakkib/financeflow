export type PageKey =
  | 'overview'
  | 'live'
  | 'analytics'
  | 'risk'
  | 'customers'
  | 'merchants'
  | 'investigations'
  | 'health';

export interface OverviewResponse {
  kpis: {
    total_transactions: number;
    total_transaction_value: number;
    successful_transactions: number;
    failed_transactions: number;
    pending_transactions: number;
    success_rate_pct: number;
    average_transaction_value: number;
    average_processing_time_ms: number;
    open_high_risk_alerts: number;
    high_risk_transactions: number;
  };
  status_distribution: Array<{ status: string; count: number }>;
  daily_series: Array<{
    date: string;
    transactions: number;
    value: number;
    success: number;
    failed: number;
  }>;
  by_payment_method: Array<{
    payment_method: string;
    count: number;
    value: number;
    failure_rate_pct: number;
  }>;
  by_merchant_category: Array<{
    category: string;
    count: number;
    value: number;
  }>;
  by_region: Array<{
    city: string;
    count: number;
    value: number;
  }>;
  is_simulated_environment: boolean;
}

export interface BusinessInsight {
  insight_id: string;
  category: string;
  severity: 'INFO' | 'POSITIVE' | 'WARNING';
  title: string;
  summary: string;
  metric_label: string;
  metric_value: string;
  caveat: string;
}

export interface TransactionRow {
  transaction_id: string;
  tx_timestamp: string;
  customer_id: string;
  customer_name: string;
  account_id: string;
  merchant_id: string;
  merchant_name: string;
  merchant_category: string;
  amount: number;
  currency: string;
  payment_method: string;
  transaction_type: string;
  location_city: string;
  device_id: string;
  channel: string;
  transaction_status: 'SUCCESS' | 'FAILED' | 'PENDING';
  processing_time_ms: number;
  is_refund: boolean;
  is_simulated: boolean;
  risk_score: number;
  risk_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  triggered_rules?: string[];
  explanation?: string;
}

export interface SimulationState {
  status: 'RUNNING' | 'PAUSED' | 'STOPPED';
  interval_ms: number;
  batch_size: number;
  total_live_processed: number;
  total_live_alerts: number;
  last_batch_at: string | null;
  last_error: string | null;
  is_simulated: boolean;
}

export interface AlertItem {
  alert_id: string;
  investigation_id: string | null;
  transaction_id: string;
  customer_id: string;
  customer_name: string;
  risk_score: number;
  severity: 'HIGH' | 'CRITICAL';
  alert_reason: string;
  alert_status: string;
  triggered_at: string;
  amount: number;
  payment_method: string;
  location_city: string;
  merchant_name: string;
  merchant_category: string;
  triggered_rules: string[];
}

export interface InvestigationItem {
  investigation_id: string;
  alert_id: string;
  transaction_id: string;
  assigned_analyst: string;
  status: 'OPEN' | 'UNDER_REVIEW' | 'ESCALATED' | 'RESOLVED' | 'FALSE_POSITIVE';
  outcome: string | null;
  analyst_notes: string;
  opened_at: string;
  resolved_at: string | null;
  risk_score: number;
  severity: string;
  amount: number;
  payment_method: string;
  location_city: string;
  customer_id: string;
  customer_name: string;
  merchant_name: string;
  merchant_category: string;
}

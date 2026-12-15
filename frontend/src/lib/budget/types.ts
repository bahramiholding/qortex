/* شکل داده‌های میکروسرویس بودجه — همان پاسخ‌های services/budget/budget_svc/routers.py.
   مبالغ از سرور رشته‌اند (ریال، NUMERIC بدون float) و فقط در لبهٔ نمایش عدد می‌شوند. */

export type Money = string;           // ریال، رشتهٔ عدد صحیح
export type BudgetStatus = 'draft' | 'submitted' | 'in_review' | 'approved' | 'in_execution' | 'closing' | 'closed' | 'returned';
export type ProfileKind = 'municipality' | 'estate_service' | 'village' | 'state_company' | 'contractor';
export type BudgetRole = 'budget_expert' | 'finance_manager' | 'council_member' | 'unit_owner' | 'viewer';
export type Cap =
  | 'budget.edit_draft' | 'budget.submit' | 'budget.review' | 'budget.approve' | 'budget.change_request'
  | 'budget.record_actual' | 'budget.view' | 'budget.manage' | 'budget.approve_transfer';

export interface BudgetMe {
  user_id: string; org_id: string; full_name: string; org_name: string; core_role: string;
  budget_role: BudgetRole | null; unit_id: string | null;
  capabilities: Partial<Record<Cap, true | 'unit'>>;
  read_only_support: boolean;
  /** کورتکس پلاس — سهمیهٔ ماژول از لایسنس (null در max یعنی نامحدود) */
  quota?: {
    unlimited?: boolean;
    users?: { max: number | null };
    calcs?: { max: number | null; used?: number; left?: number | null };
    exports?: { max: number | null; used?: number; left?: number | null };
  };
}

export interface RuleDef {
  code: string; title: string; scope: 'budget' | 'execution' | 'change'; expr: string;
  severity: 'error' | 'warning' | 'off'; enabled: boolean; threshold?: string | null; legal_ref?: string | null;
}
export interface CalendarItem {
  label: string; month?: number | null; day?: number | null; year_offset?: number;
  days_after_approval?: number; legal_ref?: string; authority?: string;
}
export interface BudgetProfile {
  id: string; org_id: string; kind: ProfileKind; name: string; fiscal_year_start: number;
  calendar: Record<string, CalendarItem>; rules: RuleDef[]; assumptions: Record<string, unknown>;
  alert_thresholds: Record<string, unknown>; approval_body: string; settings: Record<string, unknown>;
}

export interface ChartNode {
  id: string; code: string; parent_code: string | null; title: string; tree: 'economic' | 'functional';
  kind: 'source' | 'use'; class: 'opex' | 'capex' | 'financial' | null;
  is_sustainable: boolean; is_cash: boolean; is_locked: boolean; level: number;
}

export interface DriverStep { label: string; formula: string; value: string | null }
export interface DriverResult {
  method: string; collectible: string | null; cash: string | null; collection_rate: string | null;
  steps: DriverStep[]; extra: Record<string, any>; warnings: string[];
}
export interface Driver { method: string; params: Record<string, any>; result: DriverResult | null; computed_at: string | null }

export interface BudgetLine {
  id: string; chart_code: string; title: string; kind: 'source' | 'use' | null; class: ChartNode['class'];
  is_sustainable: boolean; activity_id: string | null; region: string | null;
  amount_proposed: Money | null; amount_approved: Money | null; amount_current: Money | null;
  amount_collectible: Money | null; collection_rate: string | null; is_cash: boolean; is_carry_over: boolean;
  funding_line_id: string | null; seasonality: string[] | null; history: { year: number; approved: string; actual: string }[] | null;
  note: string | null; closing_note: string | null; driver: Driver | null; updated_at: string | null;
}

export interface ReviewLogItem { at: string; by: string; by_name: string; action: string; comment: string | null; [k: string]: unknown }

export interface Budget {
  id: string; org_id: string; fiscal_year: number; version_no: number; title: string; status: BudgetStatus;
  origin: string; is_locked: boolean; base_budget_id: string | null; assumptions: Record<string, any>;
  approved_at: string | null; approved_by_body: string | null; approval_ref: Record<string, string> | null;
  submitted_at: string | null; closed_at: string | null; row_version: number; review_log: ReviewLogItem[];
  /** خط نظارت (v1.4.0) — عکس مراحل در لحظهٔ تقدیم؛ null یعنی گردش کلاسیک شورا */
  review_flow?: ReviewFlow | null;
  last_validation: Validation | null; created_at: string | null;
}
export interface BudgetView extends Budget { lines: BudgetLine[]; totals: Record<string, string> }

export interface RuleResult {
  code: string; title: string; severity: 'error' | 'warning'; status: 'pass' | 'fail' | 'na' | 'error';
  expr: string; legal_ref?: string | null; sides?: { left?: string; right?: string };
  trace?: { term: string; value: string }[]; offenders?: { line_id?: string; project_id?: string; code?: string; title?: string; message: string }[];
  detail?: string;
}
export interface Validation {
  at: string; row_version: number; totals: Record<string, string>; results: RuleResult[];
  can_submit: boolean; blocking: string[]; balance_gap: string;
}

export interface Project {
  id: string; line_id: string; title: string; location: { text?: string; lat?: number; lng?: number } | null;
  pattern: string; inputs: Record<string, any>; start_year: number; start_month: number; duration_months: number;
  base_year: number; curve: 'linear' | 's'; contingency: string | null; design: string | null; site_cost: string;
  inflation: string | null; k0: Money; total_cost: Money; cost_by_year: Record<string, Money>;
  boq: { title: string; qty: string; unit: string; price: string; amount: string }[];
  progress_pct: string; is_continuing: boolean; priority: number; owner_unit_id: string | null;
}

export interface ChangeItem { id: string; line_id: string | null; new_chart_code: string | null; new_title: string | null; delta: Money }
export interface Change {
  id: string; budget_id: string; number: number; kind: 'amendment' | 'supplement' | 'transfer';
  status: 'pending' | 'approved' | 'rejected' | 'draft'; reason: string; approval_ref: Record<string, string> | null;
  needs_body_approval: boolean; created_by: string | null; decided_by: string | null; decided_at: string | null;
  created_at: string | null; checks: { code: string; title: string; status?: string; severity?: string; detail?: string }[];
  items: ChangeItem[];
}

export interface MonitorLine {
  line_id: string; chart_code: string; title: string; kind: 'source' | 'use'; class: ChartNode['class'];
  approved_current: Money; expected_to_date: Money; actual_to_date: Money; open_commitment: Money;
  available: Money; forecast: Money; realization: string | null; absorption: string | null; deviation: Money;
}
export interface MonitorProject {
  id: string; title: string; line_id: string; k_y: Money; location: Project['location'];
  pv: Money; ev: Money; ac: Money; spi: string | null; cpi: string | null; eac: Money | null;
}
export interface BudgetAlert {
  id?: string; code: string; severity: 'warning' | 'critical'; message: string; period?: string | null;
  line_id: string | null; project_id?: string | null; created_at?: string | null; notified?: boolean;
  change_prefill?: { line_ids: string[] } | null;
}
export interface Monitor {
  month: number; period: string | null;
  cards: { approved_current_uses: Money; sources_realization: string | null; uses_absorption: string | null; forecast_balance: Money };
  totals: Record<'source' | 'use', { B: Money; E: Money; A: Money; F: Money }>;
  lines: MonitorLine[]; top_deviations: MonitorLine[]; projects: MonitorProject[]; alerts: BudgetAlert[];
  /** سری ماهانه (نه تجمعی) — عملکرد ماه‌های آینده null است */
  series: { month: number; period: string; expected_source: Money; actual_source: Money | null; expected_use: Money; actual_use: Money | null }[];
}

export interface ClosingRow {
  line_id: string; chart_code: string; title: string; kind: 'source' | 'use' | null;
  approved_initial: Money; changes: Money; approved_final: Money; actual: Money; deviation: Money;
  realization_pct: string | null; open_commitment: Money; note: string | null; note_required: boolean; note_missing: boolean;
}
export interface ClosingReport {
  budget_id: string; fiscal_year: number; status: BudgetStatus; rows: ClosingRow[]; notes_missing: string[];
  deviation_limit: string;
  carry_over: { commitments: { chart_code: string; title: string; amount: Money }[];
                arrears: { chart_code: string; origin_year: number; amount_open: Money }[];
                cash_balance: Money; cash_balance_code: string | null };
}

export interface Member { id: string; user_id: string; role: BudgetRole; display_name: string; unit_id: string | null; capabilities: Cap[] }
export interface Activity { id: string; program: string; title: string; owner_unit_id: string | null; kpi_name: string | null; kpi_target: string | null }
export interface HistoryItem { at: string | null; entity: string; entity_id: string; action: string; field: string | null; old: string | null; new: string | null; actor_id: string | null; actor_name: string }
export interface Arrears { id: string; chart_code: string; origin_year: number; amount_open: Money; written_off: Money; expected_collection_pct: string | null; subscriber_ref: string | null; since_period: string | null }

/** GET /reports/compare — مقایسهٔ چندساله در سطح ۱ و ۲ کدینگ */
export interface CompareYear { year: number; budget_id: string | null; status: string | null; version_no?: number; has_actual?: boolean }
export interface CompareRow {
  code: string; level: number; title: string; kind: 'source' | 'use' | null;
  values: Record<string, { approved: string; actual: string }>;
  current: string | null;
}
/** کورتکس پلاس — سری ماهانهٔ برنامه/عملکرد یک بودجه (GET /reports/timeline) */
export interface TimelineItem {
  budget_id: string; fiscal_year: number; title: string; status: string; has_actual: boolean;
  series: { period: string; month: number; plan_source: Money; plan_use: Money; actual_source: Money; actual_use: Money }[];
}
export interface CompareData {
  years: CompareYear[];
  current: { budget_id: string; fiscal_year: number; status: string; title: string; version_no: number } | null;
  rows: CompareRow[];
}

/* ── خطوط نظارت بودجه (v1.4.0) — شکل همان budget_svc/engine/review_flow.py ── */
export type StageRole = Exclude<BudgetRole, 'viewer'>;
export interface PipelineStage {
  id: string; name: string; role: StageRole | null; reviewerUserIds: string[]; mode: 'any' | 'all';
  canApprove: boolean; canReject: boolean; canRequestRevision: boolean; slaDays: number | null;
}
export interface PipelineFilter { fiscalYears: number[]; creatorUserIds: string[]; minAmount: number | null; maxAmount: number | null }
export interface BudgetPipeline {
  id: string; name: string; description: string; isActive: boolean; isDefault: boolean; priority: number;
  filter: PipelineFilter; stages: PipelineStage[]; rowVersion: number; createdAt: string | null; updatedAt: string | null;
}
export type FlowStepStatus = 'pending' | 'idle' | 'approved' | 'rejected' | 'revise';
export interface FlowStep extends PipelineStage {
  status: FlowStepStatus; approvals: string[]; decidedBy: string | null; decidedAtISO: string | null; note: string | null;
}
export type FlowState = 'in_progress' | 'approved' | 'rejected' | 'revision';
export interface ReviewFlow { pipelineId: string; pipelineName: string; state: FlowState; startedAtISO: string; steps: FlowStep[] }
export interface FlowInfo { flow: ReviewFlow | null; can_act: boolean; matched: { id: string; name: string; stages: number } | null }
export interface FlowInboxItem extends Budget { stage: string | null; stage_index: number | null; stages: number; pipeline: string | null }

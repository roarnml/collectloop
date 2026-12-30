/**
 * Frontend DTOs for the PayTrain API.
 *
 * PROVISIONAL: these follow the "minimum response fields" in the PayTrain
 * Frontend & Open Payments Foundational Guide (section 6). The Django
 * serializers, status enums and route paths are not published yet. When the
 * backend OpenAPI schema lands, regenerate or align these types with it.
 */

/**
 * Money in Open Payments form: `value` is an integer string in minor units
 * (e.g. "150000" with assetScale 2 = 1,500.00). Never use floats for money.
 */
export interface Money {
  value: string;
  assetCode: string;
  assetScale: number;
}

/** Status of a payment request (the thing the business is collecting). */
export type PaymentRequestStatus =
  | "open"
  | "partially_paid"
  | "paid"
  | "overdue"
  | "cancelled"
  | "expired";

/** Status of a single payment attempt against a request. */
export type PaymentStatus =
  | "awaiting_authorization"
  | "processing"
  | "succeeded"
  | "failed"
  | "cancelled";

export const TERMINAL_PAYMENT_STATUSES: readonly PaymentStatus[] = ["succeeded", "failed", "cancelled"];

// ---------- auth & business ----------

export type BusinessRole = "owner" | "manager" | "accountant" | "collector";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_platform_admin?: boolean;
  email_verified?: boolean;
  two_factor_enabled?: boolean;
}

export interface RegisterResult {
  requires_verification: boolean;
  email: string;
  message: string;
}

export interface LoginResult {
  requires_2fa: boolean;
  challenge_token?: string;
  email?: string;
  message?: string;
}

/** Simple JWT pair. PROVISIONAL: confirm field names with the backend. */
export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput extends LoginInput {
  full_name: string;
}

export type BusinessPlan = "starter" | "growth" | "scale";

export interface BusinessPlanOption {
  id: BusinessPlan;
  name: string;
  price_ngn: number;
  fee_bps: number;
  max_members: number | null;
  api_sync: boolean;
}

export interface BusinessBilling {
  plan: BusinessPlan;
  plan_expires_at: string | null;
  platform_fee_bps: number;
  max_team_members: number | null;
  active_members: number;
  paystack_subaccount_code: string;
  settlement_bank_name: string;
  settlement_account_number: string;
  settlement_account_name: string;
  plans: BusinessPlanOption[];
}

export interface Business {
  id: string;
  name: string;
  description: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  is_active?: boolean;
  plan?: BusinessPlan;
  platform_fee_bps?: number;
  my_role?: BusinessRole | null;
}

export interface BusinessMember {
  id: string;
  user: string;
  email: string;
  full_name: string;
  role: BusinessRole;
  is_active: boolean;
  created_at: string;
}

export interface BusinessIntegrations {
  integration_key: string;
  webhook_secret: string;
  webhook_url: string;
  callback_url: string;
}

export interface PlatformBusinessSummary {
  id: string;
  name: string;
  owner_email: string;
  is_active: boolean;
  request_count: number;
  collected_total: string;
  created_at: string;
}

export interface CreateBusinessInput {
  name: string;
  description?: string;
  email?: string;
  phone?: string;
  address?: string;
}

// ---------- customers & requests ----------

export interface CustomerRef {
  id: string;
  name: string;
}

export interface Customer extends CustomerRef {
  email: string | null;
  phone: string | null;
}

export type InstallmentPlan =
  | "one_off"
  | "deposit_balance"
  | "3_months"
  | "6_months"
  | "12_months";

export interface PaymentTransactionSummary {
  id: string;
  provider: "paystack" | "manual" | "demo" | string;
  provider_reference: string | null;
  amount: Money;
  status: "pending" | "succeeded" | "failed" | "cancelled";
  provider_status: string;
  failure_reason: string;
  channel: string;
  notes: string;
  fees: Money | null;
  created_at: string;
  verified_at: string | null;
}

/** Owner-scoped payment request, as seen on the business dashboard. */
export interface PaymentRequest {
  id: string;
  public_uuid: string;
  reference: string;
  business_name: string;
  customer: CustomerRef;
  description: string;
  amount: Money;
  amount_paid: Money;
  outstanding_amount: Money;
  installment_plan: InstallmentPlan;
  suggested_installment_amount: Money;
  /** Local calendar date, "YYYY-MM-DD". */
  due_date: string | null;
  status: PaymentRequestStatus;
  transactions?: PaymentTransactionSummary[];
  created_at: string;
}

/** Safe public subset shown to a customer without a PayTrain account. */
export interface PublicPaymentRequest {
  public_uuid: string;
  reference: string;
  business_name: string;
  description: string;
  amount: Money;
  amount_paid: Money;
  outstanding_amount: Money;
  installment_plan: InstallmentPlan;
  suggested_installment_amount: Money;
  /** Local calendar date, "YYYY-MM-DD". */
  due_date: string | null;
  status: PaymentRequestStatus;
}

export interface CreateCustomerInput {
  name: string;
  email?: string;
  phone?: string;
}

export interface CreatePaymentRequestInput {
  /** Use an existing customer, or create one inline via `new_customer`. */
  customer_id?: string;
  new_customer?: { name: string; email?: string; phone?: string };
  description: string;
  amount: Money;
  /** Local calendar date, "YYYY-MM-DD". */
  due_date: string | null;
  installment_plan?: InstallmentPlan;
}

export interface StartPaymentInput {
  /** Omit to pay the full outstanding amount. */
  amount?: Money;
  /** Generated once per checkout attempt so double clicks do not create two payments. */
  idempotency_key: string;
  /** URL Paystack redirects back to after checkout. */
  callback_url?: string;
  /** Optional explicit provider override (e.g. "demo" for sandbox). */
  provider?: "paystack" | "demo";
}

export interface StartPaymentResponse {
  payment_id: string;
  provider: "paystack" | "demo" | "manual";
  status: PaymentStatus;
  next_action_type: "redirect_to_checkout" | "demo_authorization" | "none";
  payment_url: string | null;
  expires_at: string | null;
}

export interface RecordManualPaymentInput {
  amount: Money;
  channel: "bank_transfer" | "cash" | "pos" | "other";
  reference?: string;
  notes?: string;
}

/** Backend-verified status. The frontend never decides success on its own. */
export interface PaymentStatusResponse {
  payment_id: string;
  request_public_uuid: string;
  request_reference: string;
  business_name: string;
  status: PaymentStatus;
  amount: Money;
  verified_at: string | null;
  failure_message: string | null;
  /** Extra provider detail for non-final states, e.g. partly received. */
  status_message: string | null;
}


export interface DashboardSummary {
  collected_total: Money;
  outstanding_total: Money;
  overdue_total: Money;
  paid_request_count: number;
  /** Null when the backend can't report it. */
  pending_count: number | null;
  recent_requests: PaymentRequest[];
}

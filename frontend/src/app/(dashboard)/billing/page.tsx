"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useAuth } from "@/components/auth/AuthProvider";
import {
  Button,
  Card,
  ErrorAlert,
  ErrorState,
  Field,
  PageHeader,
  inputClass,
} from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/format/date";
import { useQuery } from "@/lib/hooks/useQuery";
import type { BusinessPlan } from "@/lib/types";

function BillingContent() {
  const { business } = useAuth();
  const isOwner = business?.my_role === "owner";
  const params = useSearchParams();
  const verifyRef = params.get("reference") || params.get("trxref");

  const q = useQuery(
    () => (business && isOwner ? api.getBusinessBilling(business.id) : Promise.resolve(null)),
    [business?.id, isOwner],
  );
  const banksQuery = useQuery(() => api.listBanks(), []);

  const [bankCode, setBankCode] = useState("");
  const [bankName, setBankName] = useState("");
  const [accountNumber, setAccountNumber] = useState("");
  const [accountName, setAccountName] = useState("");
  const [saving, setSaving] = useState(false);
  const [upgrading, setUpgrading] = useState<BusinessPlan | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (q.status === "success" && q.data) {
      setBankName(q.data.settlement_bank_name || "");
      setAccountNumber(q.data.settlement_account_number || "");
      setAccountName(q.data.settlement_account_name || "");
    }
  }, [q.status, q.data]);

  useEffect(() => {
    if (!business || !isOwner || !verifyRef) return;
    api
      .verifyBusinessPlanUpgrade(business.id, verifyRef)
      .then((res) => {
        setMessage(`Plan upgraded to ${res.plan.toUpperCase()}.`);
        q.reload();
      })
      .catch((err) => setError(errorMessage(err)));
  }, [business, isOwner, verifyRef, q]);

  async function onSavePayout(e: FormEvent) {
    e.preventDefault();
    if (!business || saving) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api.updateBusinessPayout(business.id, {
        settlement_bank_code: bankCode || undefined,
        settlement_bank_name: bankName.trim(),
        settlement_account_number: accountNumber.trim(),
        settlement_account_name: accountName.trim(),
      });
      setMessage(
        updated.paystack_subaccount_code
          ? "Bank account saved and connected for automatic payouts."
          : "Bank account saved.",
      );
      q.reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function onSelectPlan(plan: BusinessPlan) {
    if (!business || upgrading) return;
    setUpgrading(plan);
    setMessage(null);
    setError(null);
    try {
      const callbackUrl = `${window.location.origin}/billing`;
      const res = await api.upgradeBusinessPlan(business.id, plan, callbackUrl);
      if (res.mode === "paystack" && res.authorization_url) {
        window.location.assign(res.authorization_url);
        return;
      }
      setMessage(`Workspace plan updated to ${plan.toUpperCase()}.`);
      q.reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUpgrading(null);
    }
  }

  if (business && !isOwner) {
    return (
      <Card className="p-6 text-center">
        <h1 className="text-lg font-semibold text-ink">Owner access required</h1>
        <p className="mt-2 text-sm text-muted">
          Only workspace owners can manage subscription plans and payout settings.
        </p>
      </Card>
    );
  }

  return (
    <>
      <PageHeader
        title="Plans & payouts"
        subtitle="Manage your PayTrain subscription tier, online collection fee rate, and Paystack settlement subaccount."
      />

      {error && (
        <div className="mb-4">
          <ErrorAlert>{error}</ErrorAlert>
        </div>
      )}
      {message && (
        <p role="status" className="mb-4 rounded-lg border border-ok/20 bg-ok-soft px-4 py-2.5 text-sm text-ok">
          {message}
        </p>
      )}

      {q.status === "error" && <ErrorState error={q.error} onRetry={q.reload} />}

      {q.status === "success" && q.data && (
        <div className="flex flex-col gap-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <Card className="p-5">
              <p className="text-xs text-muted">Current plan</p>
              <p className="mt-1 text-xl font-semibold capitalize text-ink">{q.data.plan}</p>
              <p className="mt-1 text-xs text-muted">
                {q.data.plan_expires_at ? `Renews ${formatDate(q.data.plan_expires_at)}` : "Free tier"}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted">Online platform fee</p>
              <p className="mt-1 text-xl font-semibold text-ink">
                {(q.data.platform_fee_bps / 100).toFixed(2)}%
              </p>
              <p className="mt-1 text-xs text-muted">Manual bank transfers are always 0%</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-muted">Team seats used</p>
              <p className="mt-1 text-xl font-semibold text-ink">
                {q.data.active_members} / {q.data.max_team_members ?? "∞"}
              </p>
              <p className="mt-1 text-xs text-muted">Owner, Manager, Accountant, Collector</p>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            {q.data.plans.map((p) => {
              const current = q.data?.plan === p.id;
              return (
                <Card key={p.id} className={`flex flex-col p-5 ${current ? "border-brand" : ""}`}>
                  <div className="flex items-center justify-between">
                    <h2 className="font-semibold text-ink">{p.name}</h2>
                    {current && (
                      <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-xs font-medium text-navy">
                        Current
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-2xl font-semibold text-ink">
                    {p.price_ngn === 0 ? "₦0" : `₦${p.price_ngn.toLocaleString()}`}
                    <span className="text-xs font-normal text-muted">/month</span>
                  </p>
                  <ul className="mt-4 flex flex-1 flex-col gap-2 text-xs text-muted">
                    <li>• {(p.fee_bps / 100).toFixed(2)}% platform fee on Paystack collections</li>
                    <li>• {p.max_members ? `Up to ${p.max_members} team member(s)` : "Unlimited team members"}</li>
                    <li>• {p.api_sync ? "Full Sync API & signed webhooks" : "Standard dashboard & links"}</li>
                  </ul>
                  <Button
                    variant={current ? "secondary" : "primary"}
                    disabled={current}
                    loading={upgrading === p.id}
                    onClick={() => onSelectPlan(p.id)}
                    className="mt-5 w-full"
                  >
                    {current ? "Active plan" : p.price_ngn === 0 ? "Switch to Starter" : `Upgrade to ${p.name}`}
                  </Button>
                </Card>
              );
            })}
          </div>

          <Card className="p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-ink">Where should your payments be sent?</h2>
                <p className="mt-1 text-xs text-muted">
                  Enter your business bank account. When customers pay online, PayTrain sends your money here
                  automatically minus the {(q.data.platform_fee_bps / 100).toFixed(2)}% service fee.
                </p>
              </div>
              {q.data.paystack_subaccount_code && (
                <span className="rounded-full bg-ok-soft px-3 py-1 text-xs font-medium text-ok">
                  Auto-payout active
                </span>
              )}
            </div>
            <form onSubmit={onSavePayout} className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label="Bank" htmlFor="bank-select">
                <select
                  id="bank-select"
                  value={bankCode || (banksQuery.data?.find((b) => b.name === bankName)?.code ?? "")}
                  onChange={(e) => {
                    const code = e.target.value;
                    const match = banksQuery.data?.find((b) => b.code === code);
                    setBankCode(code);
                    setBankName(match?.name ?? "");
                  }}
                  className={inputClass}
                >
                  <option value="">{bankName || "Select your bank"}</option>
                  {(banksQuery.data ?? []).map((b) => (
                    <option key={b.code} value={b.code}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Account Number" htmlFor="account-number">
                <input
                  id="account-number"
                  inputMode="numeric"
                  maxLength={10}
                  value={accountNumber}
                  onChange={(e) => setAccountNumber(e.target.value)}
                  placeholder="0123456789"
                  className={inputClass}
                />
              </Field>
              <Field label="Account Name" htmlFor="account-name">
                <input
                  id="account-name"
                  value={accountName}
                  onChange={(e) => setAccountName(e.target.value)}
                  placeholder="Your Business Ltd"
                  className={inputClass}
                />
              </Field>
              <div className="sm:col-span-2 flex justify-end">
                <Button type="submit" loading={saving}>
                  Save bank account
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </>
  );
}

export default function BillingPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted">Loading plans &amp; payouts…</p>}>
      <BillingContent />
    </Suspense>
  );
}

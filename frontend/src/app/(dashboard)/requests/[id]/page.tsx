"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import {
  Amount,
  Button,
  Card,
  DetailSkeleton,
  EmptyState,
  ErrorAlert,
  ErrorState,
  Field,
  PageHeader,
  PaidProgress,
  RequestStatusBadge,
  inputClass,
} from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format/date";
import { parseAmount, toDecimalString, toMinor } from "@/lib/format/money";
import { useQuery } from "@/lib/hooks/useQuery";
import type { Money, PaymentTransactionSummary } from "@/lib/types";

function CopyLink({ url }: { url: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex flex-col gap-2 sm:flex-row">
      <input
        readOnly
        value={url}
        aria-label="Customer payment link"
        onFocus={(e) => e.currentTarget.select()}
        className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-2.5 font-mono text-xs text-ink"
      />
      <div className="flex gap-2">
        <Button
          variant="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(url);
              setCopied(true);
              setTimeout(() => setCopied(false), 2000);
            } catch {
              // Clipboard blocked; the input stays selectable for manual copy.
            }
          }}
        >
          {copied ? "Copied" : "Copy link"}
        </Button>
        <a
          href={url}
          target="_blank"
          rel="noopener"
          className="inline-flex items-center rounded-lg px-3 text-sm font-medium text-brand hover:bg-brand-soft"
        >
          Open
        </a>
      </div>
    </div>
  );
}

function RecordManualPaymentCard({
  requestId,
  outstanding,
  onRecorded,
}: {
  requestId: string;
  outstanding: Money;
  onRecorded: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [amountInput, setAmountInput] = useState(() => toDecimalString(outstanding));
  const [channel, setChannel] = useState<"bank_transfer" | "cash" | "pos" | "other">("bank_transfer");
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (saving) return;
    setError(null);

    const minor = parseAmount(amountInput, outstanding.assetScale);
    if (minor === null || minor <= 0n) {
      setError("Enter a valid amount greater than zero.");
      return;
    }
    if (minor > toMinor(outstanding)) {
      setError("Amount exceeds the remaining balance.");
      return;
    }

    setSaving(true);
    try {
      await api.recordManualPayment(requestId, {
        amount: { ...outstanding, value: minor.toString() },
        channel,
        reference: reference.trim() || undefined,
        notes: notes.trim() || undefined,
      });
      setOpen(false);
      setReference("");
      setNotes("");
      onRecorded();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  if (!open) {
    return (
      <Button variant="secondary" onClick={() => setOpen(true)} className="w-full">
        Record manual / bank transfer
      </Button>
    );
  }

  return (
    <form onSubmit={onSubmit} className="mt-2 flex flex-col gap-3 border-t border-line pt-3">
      <Field label={`Amount (${outstanding.assetCode})`} htmlFor="manual-amount">
        <input
          id="manual-amount"
          inputMode="decimal"
          value={amountInput}
          onChange={(e) => setAmountInput(e.target.value)}
          className={`${inputClass} tabular-nums`}
        />
      </Field>
      <Field label="Channel" htmlFor="manual-channel">
        <select
          id="manual-channel"
          value={channel}
          onChange={(e) => setChannel(e.target.value as "bank_transfer" | "cash" | "pos" | "other")}
          className={inputClass}
        >
          <option value="bank_transfer">Bank transfer</option>
          <option value="cash">Cash</option>
          <option value="pos">POS terminal</option>
          <option value="other">Other</option>
        </select>
      </Field>
      <Field label="Bank / receipt reference (optional)" htmlFor="manual-ref">
        <input
          id="manual-ref"
          value={reference}
          onChange={(e) => setReference(e.target.value)}
          placeholder="e.g. GTB-849201"
          className={inputClass}
        />
      </Field>
      <Field label="Notes (optional)" htmlFor="manual-notes">
        <input
          id="manual-notes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Confirmed via bank alert"
          className={inputClass}
        />
      </Field>
      {error && <ErrorAlert>{error}</ErrorAlert>}
      <div className="flex gap-2">
        <Button type="submit" loading={saving} className="flex-1">
          Save payment
        </Button>
        <Button type="button" variant="ghost" onClick={() => setOpen(false)} disabled={saving}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function RequestDetail() {
  const { id } = useParams<{ id: string }>();
  const justCreated = useSearchParams().get("created") === "1";
  const req = useQuery(() => api.getPaymentRequest(id), [id]);

  if (req.status === "loading") return <DetailSkeleton label="Loading payment request…" />;
  if (req.status === "error") return <ErrorState error={req.error} onRetry={req.reload} />;

  const r = req.data;
  const publicUrl = `${window.location.origin}/pay/${r.public_uuid}`;

  return (
    <>
      <Link href="/requests" className="text-sm text-muted hover:text-ink">
        ← Payment requests
      </Link>
      <div className="mt-3">
        <PageHeader
          title={r.description}
          subtitle={
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="font-mono">{r.reference}</span>
              <span>{r.customer.name}</span>
              <span>{r.due_date ? `Due ${formatDate(r.due_date)}` : "No due date"}</span>
            </span>
          }
          actions={<RequestStatusBadge status={r.status} />}
        />
      </div>

      {justCreated && (
        <p role="status" className="mb-4 rounded-card border border-ok/20 bg-ok-soft px-5 py-3 text-sm text-ok">
          Request created. Share the link below with {r.customer.name}.
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-2">
          <div className="grid grid-cols-3 gap-4">
            <div>
              <p className="text-xs text-muted">Total</p>
              <p className="mt-1 text-lg font-semibold"><Amount value={r.amount} /></p>
            </div>
            <div>
              <p className="text-xs text-muted">Paid (verified)</p>
              <p className="mt-1 text-lg font-semibold text-ok"><Amount value={r.amount_paid} /></p>
            </div>
            <div>
              <p className="text-xs text-muted">Outstanding</p>
              <p className="mt-1 text-lg font-semibold"><Amount value={r.outstanding_amount} /></p>
            </div>
          </div>
          <div className="mt-4">
            <PaidProgress paid={r.amount_paid} total={r.amount} />
          </div>
          <p className="mt-3 text-xs text-muted">
            Customers can pay in parts. Only verified payments count toward the
            amount paid.
          </p>
        </Card>

        <Card className="flex flex-col gap-3 p-5">
          <h2 className="font-semibold text-ink">Share with customer</h2>
          <p className="text-sm text-muted">Anyone with this link can view the request and pay. They don&apos;t need an account.</p>
          <CopyLink url={publicUrl} />
          {toMinor(r.outstanding_amount) > 0n && r.status !== "cancelled" && r.status !== "expired" && (
            <RecordManualPaymentCard
              requestId={r.id}
              outstanding={r.outstanding_amount}
              onRecorded={req.reload}
            />
          )}
        </Card>
      </div>

      <Card className="mt-4">
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <h2 className="font-semibold text-ink">Payments</h2>
          <div className="flex gap-2">
            {r.transactions && r.transactions.some((t) => t.status === "succeeded") && (
              <Button variant="secondary" className="px-3 py-1 text-xs print:hidden" onClick={() => window.print()}>
                Print statement / receipt
              </Button>
            )}
            <Button variant="ghost" className="px-2 py-1 print:hidden" onClick={req.reload}>
              Refresh
            </Button>
          </div>
        </div>
        {!r.transactions || r.transactions.length === 0 ? (
          <EmptyState
            title="No payment attempts yet"
            body="Payments will appear here as soon as the customer starts checkout or you record a manual payment."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-xs uppercase text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Date</th>
                  <th className="px-5 py-3 font-medium">Method / Provider</th>
                  <th className="px-5 py-3 font-medium">Reference</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 text-right font-medium">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {r.transactions.map((t: PaymentTransactionSummary) => (
                  <tr key={t.id}>
                    <td className="whitespace-nowrap px-5 py-3 text-muted">
                      {formatDateTime(t.verified_at || t.created_at)}
                    </td>
                    <td className="px-5 py-3">
                      <span className="capitalize text-ink">{t.provider}</span>
                      {t.channel && <span className="ml-1.5 text-xs text-muted">({t.channel.replace("_", " ")})</span>}
                      {t.notes && <p className="text-xs text-muted">{t.notes}</p>}
                      {t.failure_reason && t.status === "failed" && (
                        <p className="text-xs text-bad">{t.failure_reason}</p>
                      )}
                    </td>
                    <td className="px-5 py-3 font-mono text-xs text-muted">
                      {t.provider_reference || t.id.slice(0, 8)}
                    </td>
                    <td className="px-5 py-3 capitalize">
                      <span
                        className={
                          t.status === "succeeded"
                            ? "font-medium text-ok"
                            : t.status === "failed"
                              ? "font-medium text-bad"
                              : "text-muted"
                        }
                      >
                        {t.status}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-5 py-3 text-right font-medium tabular-nums">
                      <Amount value={t.amount} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}

export default function RequestDetailPage() {
  return (
    <Suspense fallback={<DetailSkeleton label="Loading payment request…" />}>
      <RequestDetail />
    </Suspense>
  );
}

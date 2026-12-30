"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { Amount, Button, Card, PaymentStatusBadge, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format/date";
import { parseHandoff, readHandoffRaw } from "@/lib/payments/handoff";
import { TERMINAL_PAYMENT_STATUSES, type PaymentStatusResponse } from "@/lib/types";

/** Waiting on the provider after the customer approved: check often, briefly. */
const PROCESSING = { everyMs: 2000, maxChecks: 10 };
/** Waiting for the customer to send funds from their wallet: check gently, longer. */
const AWAITING = { everyMs: 5000, maxChecks: 60 };

/**
 * Payment status page. Arriving here proves nothing: the page only shows
 * what the backend reports after it checks the payment with the provider.
 *
 * Live flow: the backend creates an Open Payments incoming payment and the
 * customer pays that URL from their own wallet; this page shows the URL and
 * keeps asking the backend to verify until funds are confirmed.
 */
const noopSubscribe = () => () => {};

function StatusView() {
  const params = useSearchParams();
  const paymentId = params.get("payment") || params.get("reference")?.replace(/^PT-/, "") || params.get("trxref")?.replace(/^PT-/, "") || null;
  const requestId = params.get("request");
  const isDemoMode = params.get("mode") === "demo";
  // Browser-only data: null during the server render, read from sessionStorage on the client.
  const handoffRaw = useSyncExternalStore(
    noopSubscribe,
    () => (paymentId ? readHandoffRaw(paymentId) : null),
    () => null,
  );
  const handoff = useMemo(() => parseHandoff(handoffRaw), [handoffRaw]);

  const [data, setData] = useState<PaymentStatusResponse | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [checks, setChecks] = useState(0);
  const [checking, setChecking] = useState(false);
  const [demoSubmitting, setDemoSubmitting] = useState(false);

  const check = useCallback(async () => {
    if (!paymentId) return;
    setChecking(true);
    try {
      setData(await api.getPaymentStatus(paymentId, requestId));
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setChecking(false);
      setChecks((n) => n + 1);
    }
  }, [paymentId, requestId]);

  const runDemoOutcome = async (outcome: "succeeded" | "failed") => {
    if (!paymentId || demoSubmitting) return;
    setDemoSubmitting(true);
    setError(null);
    try {
      setData(await api.completeDemoPayment(paymentId, requestId, outcome));
    } catch (err) {
      setError(err);
    } finally {
      setDemoSubmitting(false);
    }
  };

  const terminal = !!data && TERMINAL_PAYMENT_STATUSES.includes(data.status);
  const demoAwaiting = (isDemoMode || handoff?.provider === "demo") && !terminal && (!data || data.status === "awaiting_authorization");
  const awaitingFunds = data ? data.status === "awaiting_authorization" : !!handoff;
  const plan = awaitingFunds ? AWAITING : PROCESSING;
  const gaveUp = !terminal && checks >= plan.maxChecks;

  useEffect(() => {
    if (!paymentId || terminal || gaveUp || demoAwaiting) return;
    const t = setTimeout(check, checks === 0 ? 0 : plan.everyMs);
    return () => clearTimeout(t);
  }, [paymentId, checks, terminal, gaveUp, demoAwaiting, check, plan.everyMs]);

  const recheck = () => {
    setChecks(0); // Restart automatic checking too.
  };

  if (!paymentId) {
    return (
      <Card className="p-6 text-center">
        <h1 className="font-semibold text-ink">Missing payment details</h1>
        <p className="mt-2 text-sm text-muted">Open the payment link you were sent and try again.</p>
      </Card>
    );
  }

  const requestHref = data?.request_public_uuid || requestId ? `/pay/${data?.request_public_uuid || requestId}` : null;
  const backLink = requestHref && (
    <Link href={requestHref} className="text-sm font-medium text-brand hover:underline">
      Back to payment request
    </Link>
  );

  // First answer not back yet, and nothing to show the customer meanwhile.
  if (!data && !handoff) {
    return (
      <Card className="flex flex-col items-center gap-4 p-8 text-center" aria-live="polite">
        {error ? (
          <>
            <h1 className="text-lg font-semibold text-ink">We couldn&apos;t check this payment</h1>
            <p className="text-sm text-bad">{errorMessage(error)}</p>
            <Button variant="secondary" onClick={recheck} loading={checking}>
              Try again
            </Button>
          </>
        ) : (
          <>
            <Spinner className="size-8 text-brand" />
            <h1 className="text-lg font-semibold text-ink">Checking payment status</h1>
          </>
        )}
        {backLink}
      </Card>
    );
  }

  // Interactive demo sandbox confirmation.
  if (demoAwaiting && handoff) {
    const amount = data?.amount ?? handoff.amount;
    const business = data?.business_name || handoff.businessName;
    const reference = data && data.request_reference !== "—" ? data.request_reference : handoff.reference;
    return (
      <Card className="flex flex-col gap-4 p-6" aria-live="polite">
        <div className="rounded-lg bg-brand-soft px-3 py-2 text-xs font-medium text-navy">
          INTERACTIVE DEMO SANDBOX — No real money is charged
        </div>
        <div>
          <p className="text-sm text-muted">Pay {business || "the business"}</p>
          <p className="text-3xl font-semibold tracking-tight">
            <Amount value={amount} />
          </p>
          <p className="font-mono text-xs text-muted">Ref {reference}</p>
        </div>
        <p className="text-sm text-muted">
          Simulate how PayTrain verifies a customer payment and reconciles the invoice balance in real time.
        </p>
        {!!error && <p className="text-sm text-bad">{errorMessage(error)}</p>}
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button onClick={() => runDemoOutcome("succeeded")} loading={demoSubmitting} className="flex-1">
            Confirm demo payment
          </Button>
          <Button
            variant="secondary"
            onClick={() => runDemoOutcome("failed")}
            disabled={demoSubmitting}
            className="flex-1"
          >
            Simulate declined payment
          </Button>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-4">
          <Button variant="secondary" onClick={() => window.print()} className="print:hidden">
            Print receipt
          </Button>
          {backLink}
        </div>
      </Card>
    );
  }

  // Paystack checkout link available if customer hasn't completed checkout yet.
  if (awaitingFunds && handoff && handoff.url) {
    const amount = data?.amount ?? handoff.amount;
    const business = data?.business_name || handoff.businessName;
    const reference = data && data.request_reference !== "—" ? data.request_reference : handoff.reference;
    return (
      <Card className="flex flex-col gap-4 p-6" aria-live="polite">
        <div>
          <p className="text-sm text-muted">Pay {business || "the business"}</p>
          <p className="text-3xl font-semibold tracking-tight">
            <Amount value={amount} />
          </p>
          <p className="font-mono text-xs text-muted">Ref {reference}</p>
        </div>
        <p className="text-sm text-ink">
          Complete your payment on Paystack checkout. This page verifies and updates automatically once paid.
        </p>
        <a
          href={handoff.url}
          className="inline-flex w-full items-center justify-center rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-strong"
        >
          Open Paystack checkout
        </a>
        <div className="flex flex-col items-center gap-2 border-t border-line pt-4 text-center">
          <p className="flex items-center gap-2 text-sm text-muted">
            {!gaveUp && <Spinner className="size-4 text-brand" />}
            {gaveUp ? "We stopped checking automatically." : "Waiting for payment confirmation…"}
          </p>
          <Button variant={gaveUp ? "primary" : "ghost"} onClick={recheck} loading={checking && gaveUp}>
            I&apos;ve paid — verify now
          </Button>
          {!!error && <p className="text-sm text-bad">{errorMessage(error)}</p>}
          {backLink}
        </div>
      </Card>
    );
  }

  if (!data) return null; // Unreachable: covered by the two branches above.

  // Waiting on the provider.
  if (!terminal) {
    return (
      <Card className="flex flex-col items-center gap-4 p-8 text-center" aria-live="polite">
        {gaveUp ? (
          <>
            <h1 className="text-lg font-semibold text-ink">Still checking your payment</h1>
            <p className="text-sm text-muted">
              {data.status_message ??
                (awaitingFunds
                  ? "We haven't received your approval from the wallet provider yet."
                  : "Your wallet provider hasn't confirmed this payment yet. This can take a few minutes. Don't pay again.")}
            </p>
            <Button variant="secondary" onClick={recheck} loading={checking}>
              Check again
            </Button>
          </>
        ) : (
          <>
            <Spinner className="size-8 text-brand" />
            <h1 className="text-lg font-semibold text-ink">Checking payment status</h1>
            <p className="text-sm text-muted">
              {data.status_message ?? "We're confirming the payment with your wallet provider. Please keep this page open."}
            </p>
          </>
        )}
        {!!error && <p className="text-sm text-bad">{errorMessage(error)}</p>}
        <PaymentStatusBadge status={data.status} />
        {backLink}
      </Card>
    );
  }

  if (data.status === "succeeded") {
    return (
      <Card
        className="flex flex-col gap-4 border-ok/30 p-6"
        aria-live="polite"
      >
        <div className="flex flex-col items-center gap-2 text-center">
          <span className="grid size-12 place-items-center rounded-full bg-ok-soft text-ok" aria-hidden="true">
            <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M5 12.5l4.5 4.5L19 7.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <h1 className="text-lg font-semibold text-ink">
            Payment confirmed
          </h1>
        </div>
        <dl className="divide-y divide-line border-y border-line text-sm">
          {data.business_name && (
            <div className="flex justify-between py-2.5"><dt className="text-muted">Paid to</dt><dd>{data.business_name}</dd></div>
          )}
          <div className="flex justify-between py-2.5"><dt className="text-muted">Amount</dt><dd className="font-semibold"><Amount value={data.amount} /></dd></div>
          <div className="flex justify-between py-2.5"><dt className="text-muted">Reference</dt><dd className="font-mono text-xs">{data.request_reference}</dd></div>
          {data.verified_at && (
            <div className="flex justify-between py-2.5"><dt className="text-muted">Verified</dt><dd>{formatDateTime(data.verified_at)}</dd></div>
          )}
        </dl>
        <div className="flex flex-wrap items-center justify-center gap-4">
          <Button variant="secondary" onClick={() => window.print()} className="print:hidden">
            Print receipt
          </Button>
          {backLink}
        </div>
      </Card>
    );
  }

  const copy: Record<string, { title: string; body: string }> = {
    failed: { title: "Payment failed", body: "Your payment didn't go through. You haven't been charged for this attempt." },
    cancelled: { title: "Payment cancelled", body: "The payment was not approved. Nothing was charged." },
  };
  const c = copy[data.status];

  return (
    <Card className="flex flex-col items-center gap-3 p-8 text-center" aria-live="polite">
      <PaymentStatusBadge status={data.status} />
      <h1 className="text-lg font-semibold text-ink">{c.title}</h1>
      <p className="text-sm text-muted">{data.failure_message ?? c.body}</p>
      {requestHref && (
        <Link
          href={requestHref}
          className="mt-2 inline-flex items-center rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-strong"
        >
          Try again
        </Link>
      )}
    </Card>
  );
}

export default function PayReturnPage() {
  return (
    <Suspense fallback={null}>
      <StatusView />
    </Suspense>
  );
}

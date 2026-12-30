"use client";

import { useEffect, useState, type FormEvent } from "react";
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
import { useQuery } from "@/lib/hooks/useQuery";

function SecretField({
  label,
  value,
  hint,
  onRotate,
  rotating,
}: {
  label: string;
  value: string;
  hint: string;
  onRotate: () => void;
  rotating: boolean;
}) {
  const [revealed, setRevealed] = useState(false);
  const [copied, setCopied] = useState(false);

  const masked = value ? "•".repeat(Math.min(36, Math.max(16, value.length))) : "";

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium text-ink">{label}</span>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="ghost"
            className="px-2 py-1 text-xs"
            onClick={() => setRevealed((v) => !v)}
          >
            {revealed ? "Hide" : "Show"}
          </Button>
          <Button
            type="button"
            variant="secondary"
            className="px-2.5 py-1 text-xs"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(value);
                setCopied(true);
                setTimeout(() => setCopied(false), 2000);
              } catch {
                // Clipboard blocked; user can reveal and copy manually.
              }
            }}
          >
            {copied ? "Copied" : "Copy"}
          </Button>
          <Button
            type="button"
            variant="ghost"
            className="px-2 py-1 text-xs text-muted"
            onClick={onRotate}
            loading={rotating}
          >
            Rotate
          </Button>
        </div>
      </div>
      <input
        readOnly
        type={revealed ? "text" : "password"}
        value={revealed ? value : masked}
        aria-label={label}
        onFocus={(e) => {
          if (revealed) e.currentTarget.select();
        }}
        className={`${inputClass} font-mono text-xs`}
      />
      <p className="text-xs text-muted">{hint}</p>
    </div>
  );
}

export default function IntegrationsPage() {
  const { business } = useAuth();
  const isOwner = business?.my_role === "owner";

  const q = useQuery(
    () => (business && isOwner ? api.getBusinessIntegrations(business.id) : Promise.resolve(null)),
    [business?.id, isOwner],
  );

  const [webhookUrl, setWebhookUrl] = useState("");
  const [callbackUrl, setCallbackUrl] = useState("");
  const [saving, setSaving] = useState(false);
  const [rotating, setRotating] = useState<"integration_key" | "webhook_secret" | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (q.status === "success" && q.data) {
      setWebhookUrl(q.data.webhook_url || "");
      setCallbackUrl(q.data.callback_url || "");
    }
  }, [q.status, q.data]);

  async function onSaveUrls(e: FormEvent) {
    e.preventDefault();
    if (!business || saving) return;
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await api.updateBusinessIntegrations(business.id, {
        webhook_url: webhookUrl.trim(),
        callback_url: callbackUrl.trim(),
      });
      setSavedMsg("Webhook and callback URLs saved.");
      q.reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function onRotate(target: "integration_key" | "webhook_secret") {
    if (!business || rotating) return;
    setRotating(target);
    setSavedMsg(null);
    setError(null);
    try {
      await api.rotateBusinessIntegrationKeys(business.id, target);
      setSavedMsg(
        target === "integration_key"
          ? "Integration key rotated. Update it in your external app."
          : "Webhook secret rotated. Update it in your webhook receiver.",
      );
      q.reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setRotating(null);
    }
  }

  if (business && !isOwner) {
    return (
      <Card className="p-6 text-center">
        <h1 className="text-lg font-semibold text-ink">Owner access required</h1>
        <p className="mt-2 text-sm text-muted">
          Only workspace owners can view or manage API integration keys and webhook URLs.
        </p>
      </Card>
    );
  }

  return (
    <>
      <PageHeader
        title="Integrations & API"
        subtitle="Connect your website or app to PayTrain using your workspace keys, webhook URL, and callback URL."
      />

      {q.status === "error" && <ErrorState error={q.error} onRetry={q.reload} />}

      {q.status === "success" && q.data && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="flex flex-col gap-6 lg:col-span-2">
            <Card className="flex flex-col gap-5 p-5 sm:p-6">
              <div>
                <h2 className="font-semibold text-ink">Workspace API credentials</h2>
                <p className="mt-1 text-xs text-muted">
                  Keys are masked for safety. Toggle Show to reveal or Copy to paste into your app&apos;s environment.
                </p>
              </div>

              {error && <ErrorAlert>{error}</ErrorAlert>}
              {savedMsg && (
                <p role="status" className="rounded-lg border border-ok/20 bg-ok-soft px-4 py-2.5 text-sm text-ok">
                  {savedMsg}
                </p>
              )}

              <SecretField
                label="Integration Key (X-PayTrain-Integration-Key)"
                value={q.data.integration_key}
                hint="Sent by your app when syncing invoices or payment requests to POST /api/v1/integrations/sync-request/."
                onRotate={() => onRotate("integration_key")}
                rotating={rotating === "integration_key"}
              />

              <SecretField
                label="Webhook Secret (X-PayTrain-Signature)"
                value={q.data.webhook_secret}
                hint="Used by your app to verify HMAC-SHA256 signatures on incoming PayTrain payment.succeeded webhooks."
                onRotate={() => onRotate("webhook_secret")}
                rotating={rotating === "webhook_secret"}
              />
            </Card>

            <Card className="p-5 sm:p-6">
              <h2 className="font-semibold text-ink">Webhook &amp; callback URLs</h2>
              <p className="mt-1 text-xs text-muted">
                Tell PayTrain where to send verified payment notifications and where to redirect customers after checkout.
              </p>
              <form onSubmit={onSaveUrls} className="mt-4 flex flex-col gap-4">
                <Field
                  label="Webhook URL"
                  htmlFor="webhook-url"
                  hint="PayTrain POSTs signed payment.succeeded events here whenever a payment is verified."
                >
                  <input
                    id="webhook-url"
                    type="url"
                    value={webhookUrl}
                    onChange={(e) => setWebhookUrl(e.target.value)}
                    placeholder="https://yourapp.com/api/v1/commerce/webhooks/paytrain"
                    className={inputClass}
                  />
                </Field>
                <Field
                  label="Default Callback URL (optional)"
                  htmlFor="callback-url"
                  hint="Where Paystack redirects customers after checkout if your app doesn't pass a per-request callback."
                >
                  <input
                    id="callback-url"
                    type="url"
                    value={callbackUrl}
                    onChange={(e) => setCallbackUrl(e.target.value)}
                    placeholder="https://yourapp.com/checkout/return"
                    className={inputClass}
                  />
                </Field>
                <div className="flex justify-end">
                  <Button type="submit" loading={saving}>
                    Save URLs
                  </Button>
                </div>
              </form>
            </Card>
          </div>

          <Card className="h-fit p-5">
            <h2 className="font-semibold text-ink">Quick setup in your app</h2>
            <p className="mt-2 text-xs text-muted">
              Set these in your external application&apos;s environment (using the copied keys on the left):
            </p>
            <pre className="mt-3 overflow-x-auto rounded-lg border border-line bg-surface p-3 font-mono text-[11px] text-ink">
{`PAYTRAIN_API_URL=https://paytrain.onrender.com/api/v1
PAYTRAIN_APP_URL=https://paytrain-hazel.vercel.app
PAYTRAIN_INTEGRATION_KEY=<copy from left>
PAYTRAIN_WEBHOOK_SECRET=<copy from left>`}
            </pre>
          </Card>
        </div>
      )}
    </>
  );
}

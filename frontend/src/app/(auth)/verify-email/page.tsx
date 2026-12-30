"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { Button, Card, ErrorAlert, Field, inputClass } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";

function VerifyEmailForm() {
  const router = useRouter();
  const params = useSearchParams();
  const tokenParam = params.get("token") ?? "";
  const emailParam = params.get("email") ?? "";

  const [email, setEmail] = useState(emailParam);
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!tokenParam) return;
    setSubmitting(true);
    api
      .verifyEmail({ token: tokenParam })
      .then(() => router.replace("/setup"))
      .catch((err) => {
        setError(errorMessage(err));
        setSubmitting(false);
      });
  }, [tokenParam, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (submitting) return;
    setError(null);
    setMessage(null);
    if (!email.trim() || !code.trim()) {
      setError("Enter your email and the 6-digit verification code.");
      return;
    }
    setSubmitting(true);
    try {
      await api.verifyEmail({ email: email.trim(), code: code.trim() });
      router.replace("/setup");
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  async function onResend() {
    if (!email.trim() || resending) return;
    setResending(true);
    setError(null);
    setMessage(null);
    try {
      await api.resendVerification(email.trim());
      setMessage("A new verification code has been sent to your email.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setResending(false);
    }
  }

  return (
    <Card className="p-6">
      <h1 className="text-xl font-semibold text-ink">Verify your email</h1>
      <p className="mt-1 text-sm text-muted">
        Enter the 6-digit code sent to your inbox to activate your PayTrain account.
      </p>

      {error && (
        <div className="mt-4">
          <ErrorAlert>{error}</ErrorAlert>
        </div>
      )}
      {message && (
        <p role="status" className="mt-4 rounded-lg bg-ok-soft px-3 py-2.5 text-sm text-ok">
          {message}
        </p>
      )}

      <form onSubmit={onSubmit} noValidate className="mt-6 flex flex-col gap-4">
        <Field label="Email" htmlFor="verify-email">
          <input
            id="verify-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={inputClass}
          />
        </Field>
        <Field label="6-digit verification code" htmlFor="verify-code">
          <input
            id="verify-code"
            inputMode="numeric"
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="123456"
            className={`${inputClass} font-mono tracking-widest`}
          />
        </Field>
        <Button type="submit" loading={submitting} className="w-full">
          Verify &amp; continue
        </Button>
      </form>

      <div className="mt-4 flex items-center justify-between text-sm">
        <button
          type="button"
          onClick={onResend}
          disabled={resending || !email.trim()}
          className="font-medium text-brand hover:underline disabled:opacity-50"
        >
          {resending ? "Sending…" : "Resend code"}
        </button>
        <Link href="/login" className="text-muted hover:text-ink">
          Back to sign in
        </Link>
      </div>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<Card className="p-6 text-sm text-muted">Loading…</Card>}>
      <VerifyEmailForm />
    </Suspense>
  );
}

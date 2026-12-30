"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { Button, Card, ErrorAlert, Field, inputClass } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { clearSession, getTokens, safeNextPath } from "@/lib/auth/session";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNextPath(params.get("next"));
  const reason = params.get("reason");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Skip the form only if the stored session still works.
  useEffect(() => {
    if (!getTokens()) return;
    let active = true;
    api.getCurrentUser().then(
      () => active && router.replace(next),
      (err: unknown) => {
        if (err instanceof ApiError && err.status === 401) clearSession();
      },
    );
    return () => {
      active = false;
    };
  }, [router, next]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (submitting) return;
    setFormError(null);
    setNeedsVerification(false);

    if (challengeToken) {
      if (!otpCode.trim()) {
        setErrors({ otp: "Enter the 6-digit code sent to your email." });
        return;
      }
      setSubmitting(true);
      try {
        await api.verify2FALogin({ challenge_token: challengeToken, code: otpCode.trim() });
        setOtpCode("");
        setSubmitting(false);
        router.replace(next);
      } catch (err) {
        setFormError(errorMessage(err));
        setSubmitting(false);
      }
      return;
    }

    const v: Record<string, string> = {};
    if (!email.trim()) v.email = "Enter your email address.";
    if (!password) v.password = "Enter your password.";
    setErrors(v);
    if (Object.keys(v).length) return;

    setSubmitting(true);
    try {
      const res = await api.login({ email: email.trim(), password });
      setPassword("");
      setSubmitting(false);
      if (res.requires_2fa && res.challenge_token) {
        setChallengeToken(res.challenge_token);
        return;
      }
      router.replace(next);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fieldErrors);
        if (err.code === "email_not_verified") setNeedsVerification(true);
      }
      setFormError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <Card className="p-6">
      <h1 className="text-xl font-semibold text-ink">
        {challengeToken ? "Two-factor verification" : "Sign in"}
      </h1>
      <p className="mt-1 text-sm text-muted">
        {challengeToken
          ? `Enter the 6-digit code sent to ${email}.`
          : "Manage your payment requests and balances."}
      </p>

      {!formError && reason === "expired" && (
        <p role="status" className="mt-4 rounded-lg bg-info-soft px-3 py-2.5 text-sm text-info">
          Your session has ended. Sign in again to continue.
        </p>
      )}
      {!formError && reason === "reset" && (
        <p role="status" className="mt-4 rounded-lg bg-ok-soft px-3 py-2.5 text-sm text-ok">
          Your password was updated. Sign in with your new password.
        </p>
      )}
      {!formError && reason === "unreachable" && (
        <div className="mt-4">
          <ErrorAlert error={new TypeError("fetch failed")} />
        </div>
      )}

      <form onSubmit={onSubmit} noValidate className="mt-6 flex flex-col gap-4">
        {formError && <ErrorAlert>{formError}</ErrorAlert>}
        {needsVerification && (
          <Link
            href={`/verify-email?email=${encodeURIComponent(email.trim())}`}
            className="text-sm font-medium text-brand hover:underline"
          >
            Enter verification code →
          </Link>
        )}

        {challengeToken ? (
          <Field label="6-digit 2FA code" htmlFor="otp-code" error={errors.otp}>
            <input
              id="otp-code"
              inputMode="numeric"
              maxLength={6}
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="123456"
              className={`${inputClass} font-mono tracking-widest`}
            />
          </Field>
        ) : (
          <>
            <Field label="Email" htmlFor="email" error={errors.email}>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={!!errors.email}
                className={inputClass}
              />
            </Field>
            <Field label="Password" htmlFor="password" error={errors.password}>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={!!errors.password}
                className={inputClass}
              />
            </Field>
            <div className="flex justify-end">
              <Link href="/forgot-password" className="text-xs font-medium text-brand hover:underline">
                Forgot password?
              </Link>
            </div>
          </>
        )}

        <Button type="submit" loading={submitting} className="mt-2 w-full">
          {challengeToken ? "Verify & sign in" : "Sign in"}
        </Button>

        {challengeToken && (
          <button
            type="button"
            onClick={() => {
              setChallengeToken(null);
              setOtpCode("");
              setFormError(null);
            }}
            className="text-center text-xs text-muted hover:text-ink"
          >
            Use a different account
          </button>
        )}
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        New to PayTrain?{" "}
        <Link href="/register" className="font-medium text-brand hover:underline">
          Create an account
        </Link>
      </p>
    </Card>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}

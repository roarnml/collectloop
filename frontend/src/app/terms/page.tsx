import Link from "next/link";
import { Logo } from "@/components/shell/Logo";

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-4 py-4 sm:px-6">
          <Link href="/" aria-label="PayTrain home">
            <Logo tone="dark" />
          </Link>
          <div className="flex items-center gap-3 text-sm">
            <Link href="/login" className="text-muted hover:text-ink">
              Sign in
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-brand px-3.5 py-2 font-medium text-white hover:bg-brand-strong"
            >
              Create account
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight text-ink">PayTrain Terms &amp; Conditions</h1>
        <p className="mt-2 text-sm text-muted">Effective date: December 30, 2026</p>

        <div className="mt-8 flex flex-col gap-6 rounded-card border border-line bg-white p-6 text-sm leading-relaxed text-ink sm:p-8">
          <section>
            <h2 className="text-base font-semibold">1. Scope of Service</h2>
            <p className="mt-2 text-muted">
              PayTrain provides invoicing, payment request links, manual payment recording, team role management,
              reconciliation exports, and API/webhook integrations for businesses. Online card and bank-transfer
              collections are processed by licensed third-party payment gateways (such as Paystack).
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold">2. Account &amp; Workspace Responsibility</h2>
            <p className="mt-2 text-muted">
              Business owners are responsible for all activity within their workspace, including team members invited
              under Manager, Accountant, or Collector roles, and for safeguarding API integration keys and webhook
              secrets.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold">3. Verification, Fees &amp; Settlement</h2>
            <p className="mt-2 text-muted">
              PayTrain updates invoice balances only after server-side provider verification or explicit manual payment
              recording by an authorized workspace member. Applicable subscription fees and platform transaction fees
              depend on your selected PayTrain plan.
            </p>
          </section>

          <section>
            <h2 className="text-base font-semibold">4. Acceptable Use</h2>
            <p className="mt-2 text-muted">
              You agree not to use PayTrain for fraudulent billing, unauthorized charges, or prohibited goods and
              services. PayTrain platform administrators may suspend workspaces that violate these terms or pose
              security or compliance risks.
            </p>
          </section>
        </div>

        <div className="mt-8 flex items-center gap-4 text-sm">
          <Link href="/register" className="font-medium text-brand hover:underline">
            ← Back to sign up
          </Link>
          <Link href="/" className="text-muted hover:text-ink">
            Home
          </Link>
        </div>
      </main>
    </div>
  );
}

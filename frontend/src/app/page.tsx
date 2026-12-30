import Link from "next/link";
import { Logo } from "@/components/shell/Logo";

const BENEFITS = [
  {
    title: "Collect deposits, installments & full balances",
    body: "Issue one shareable link for a 50% deposit, 3/6/12-month payment plans, or full payment—with automatic balance tracking.",
  },
  {
    title: "Every naira verified before it counts",
    body: "Accept cards, bank transfers, USSD, and OPay via Paystack—or record manual bank transfers and cash—without losing ledger accuracy.",
  },
  {
    title: "Instant reconciliation & audit-ready exports",
    body: "See collected, outstanding, and overdue totals at a glance, print customer receipts, and export full transaction CSVs in one click.",
  },
  {
    title: "Built for teams & connected apps",
    body: "Invite managers, accountants, and collectors with role-based access, and connect your website or store using self-service API keys and signed webhooks.",
  },
];

const PLANS = [
  {
    name: "Starter",
    price: "₦0",
    period: "/month",
    badge: "Free to start",
    description: "For solo freelancers and microbusinesses getting paid faster.",
    features: [
      "Unlimited payment requests & links",
      "Paystack checkout + manual bank transfer recording",
      "Printable receipts & CSV reconciliation",
      "1.5% platform fee on online Paystack collections",
    ],
    cta: "Start free",
  },
  {
    name: "Growth",
    price: "₦15,000",
    period: "/month",
    badge: "Most popular",
    description: "For growing service businesses with a finance & operations team.",
    features: [
      "Everything in Starter",
      "Up to 10 team members (Manager, Accountant, Collector)",
      "3 / 6 / 12-month installment schedules",
      "Reduced 0.75% platform fee on online collections",
    ],
    cta: "Get started",
    featured: true,
  },
  {
    name: "Scale & API",
    price: "₦45,000",
    period: "/month",
    badge: "For platforms",
    description: "For digital platforms and multi-branch teams syncing invoices via API.",
    features: [
      "Unlimited team seats & multi-business workspaces",
      "Self-service Sync API & signed HMAC webhooks",
      "0.5% platform fee + priority onboarding",
      "Dedicated reconciliation support",
    ],
    cta: "Create workspace",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="border-b border-line bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Link href="/" aria-label="PayTrain home">
            <Logo tone="dark" />
          </Link>
          <nav aria-label="Public navigation" className="flex items-center gap-3 sm:gap-5">
            <a href="#benefits" className="hidden text-sm text-muted hover:text-ink sm:inline">
              Benefits
            </a>
            <a href="#pricing" className="hidden text-sm text-muted hover:text-ink sm:inline">
              Pricing
            </a>
            <Link href="/terms" className="hidden text-sm text-muted hover:text-ink sm:inline">
              Terms
            </Link>
            <Link
              href="/login"
              className="rounded-lg px-3 py-2 text-sm font-medium text-ink hover:bg-surface"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white hover:bg-brand-strong"
            >
              Create account
            </Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
          <div className="max-w-3xl">
            <span className="inline-flex items-center rounded-full bg-brand-soft px-3 py-1 text-xs font-semibold text-navy">
              Invoicing, collection &amp; reconciliation for modern businesses
            </span>
            <h1 className="mt-5 text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
              Stop chasing bank alerts.
              <br />
              Collect and reconcile every payment in one place.
            </h1>
            <p className="mt-5 text-lg text-muted">
              PayTrain gives your business a single workspace to send payment links, accept Paystack or manual bank
              transfers, track partial deposits and installments, and keep your books reconciled automatically.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/register"
                className="rounded-lg bg-brand px-5 py-3 text-sm font-semibold text-white hover:bg-brand-strong"
              >
                Create your free account
              </Link>
              <Link
                href="/login"
                className="rounded-lg border border-line bg-white px-5 py-3 text-sm font-semibold text-ink hover:bg-surface"
              >
                Sign in to workspace
              </Link>
            </div>
            <p className="mt-3 text-xs text-muted">
              By creating an account, you agree to the{" "}
              <Link href="/terms" className="font-medium text-brand underline">
                PayTrain Terms &amp; Conditions
              </Link>
              .
            </p>
          </div>
        </section>

        <section id="benefits" className="border-y border-line bg-white py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-wide text-brand">Why PayTrain</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
                Built around how microbusinesses actually get paid.
              </h2>
            </div>
            <div className="mt-10 grid gap-6 sm:grid-cols-2">
              {BENEFITS.map((b) => (
                <div key={b.title} className="rounded-card border border-line bg-paper p-6">
                  <h3 className="text-base font-semibold text-ink">{b.title}</h3>
                  <p className="mt-2 text-sm text-muted">{b.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="pricing" className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wide text-brand">Transparent pricing</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              Start free, scale as your collections grow.
            </h2>
            <p className="mt-2 text-sm text-muted">
              Manual bank transfer recording is always free. Online Paystack collections carry a small platform fee
              depending on your plan.
            </p>
          </div>

          <div className="mt-10 grid gap-6 lg:grid-cols-3">
            {PLANS.map((plan) => (
              <div
                key={plan.name}
                className={`flex flex-col rounded-card border p-6 ${
                  plan.featured ? "border-brand bg-white shadow-sm" : "border-line bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-lg font-semibold text-ink">{plan.name}</h3>
                  <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-xs font-medium text-navy">
                    {plan.badge}
                  </span>
                </div>
                <p className="mt-4 flex items-baseline gap-1">
                  <span className="text-3xl font-semibold tracking-tight text-ink">{plan.price}</span>
                  <span className="text-sm text-muted">{plan.period}</span>
                </p>
                <p className="mt-2 text-sm text-muted">{plan.description}</p>
                <ul className="mt-5 flex flex-1 flex-col gap-2.5 border-t border-line pt-5 text-sm text-ink">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2">
                      <span className="mt-0.5 text-ok" aria-hidden="true">✓</span>
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
                <Link
                  href="/register"
                  className={`mt-6 inline-flex w-full items-center justify-center rounded-lg px-4 py-2.5 text-sm font-semibold ${
                    plan.featured
                      ? "bg-brand text-white hover:bg-brand-strong"
                      : "border border-line bg-surface text-ink hover:border-brand"
                  }`}
                >
                  {plan.cta}
                </Link>
              </div>
            ))}
          </div>
        </section>

        <section className="border-t border-line bg-navy py-14 text-white">
          <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 px-4 sm:flex-row sm:items-center sm:px-6">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">Ready to streamline your collections?</h2>
              <p className="mt-1 text-sm text-white/75">
                Set up your business workspace in under two minutes and send your first payment link today.
              </p>
            </div>
            <Link
              href="/register"
              className="rounded-lg bg-white px-5 py-3 text-sm font-semibold text-navy hover:bg-white/90"
            >
              Sign up &amp; agree to Terms
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-line bg-white py-8 text-xs text-muted">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
          <span>© 2026 PayTrain · Payment collection &amp; reconciliation</span>
          <div className="flex gap-4">
            <Link href="/terms" className="hover:text-ink">
              Terms &amp; Conditions
            </Link>
            <Link href="/login" className="hover:text-ink">
              Sign in
            </Link>
            <Link href="/register" className="hover:text-ink">
              Create account
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}

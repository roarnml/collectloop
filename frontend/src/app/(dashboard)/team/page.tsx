"use client";

import { useState, type FormEvent } from "react";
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
import type { BusinessMember, BusinessRole } from "@/lib/types";

const ROLE_DESCRIPTIONS: Record<BusinessRole, string> = {
  owner: "Full control: team management, settings, customers, requests, and reconciliation.",
  manager: "Create/edit customers & payment requests, record manual payments, export CSVs.",
  accountant: "Read-only access to requests, payment history, receipts, and CSV exports.",
  collector: "Create payment requests and record manual bank transfer / cash payments.",
};

export default function TeamPage() {
  const { user, business } = useAuth();
  const isOwner = business?.my_role === "owner";

  const [twoFactorEnabled, setTwoFactorEnabled] = useState<boolean | null>(null);
  const [toggling2fa, setToggling2fa] = useState(false);

  const effective2fa = twoFactorEnabled ?? Boolean(user?.two_factor_enabled);

  async function onToggle2fa() {
    if (toggling2fa) return;
    setToggling2fa(true);
    setActionError(null);
    try {
      const res = await api.toggle2FA(!effective2fa);
      setTwoFactorEnabled(res.two_factor_enabled);
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setToggling2fa(false);
    }
  }

  const membersQuery = useQuery(
    () => (business ? api.listBusinessMembers(business.id) : Promise.resolve([])),
    [business?.id],
  );

  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<BusinessRole>("manager");
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function onAddMember(e: FormEvent) {
    e.preventDefault();
    if (!business || submitting) return;
    setActionError(null);
    if (!email.trim()) {
      setActionError("Enter the team member's email address.");
      return;
    }

    setSubmitting(true);
    try {
      await api.addBusinessMember(business.id, {
        email: email.trim(),
        full_name: fullName.trim() || undefined,
        role,
      });
      setEmail("");
      setFullName("");
      setRole("manager");
      membersQuery.reload();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function onChangeRole(member: BusinessMember, nextRole: BusinessRole) {
    if (!business) return;
    setActionError(null);
    try {
      await api.updateBusinessMember(business.id, member.id, { role: nextRole });
      membersQuery.reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  async function onRemove(member: BusinessMember) {
    if (!business) return;
    setActionError(null);
    try {
      await api.removeBusinessMember(business.id, member.id);
      membersQuery.reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  }

  return (
    <>
      <PageHeader
        title="Team & roles"
        subtitle={
          business
            ? `Manage who can access ${business.name} and what actions they can perform.`
            : "Workspace access and role management."
        }
      />

      {actionError && (
        <div className="mb-4">
          <ErrorAlert>{actionError}</ErrorAlert>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex flex-col gap-4 lg:col-span-2">
          {membersQuery.status === "error" && (
            <ErrorState error={membersQuery.error} onRetry={membersQuery.reload} />
          )}
          <Card>
            <div className="flex items-center justify-between border-b border-line px-5 py-4">
              <h2 className="font-semibold text-ink">Workspace members</h2>
              <span className="text-xs capitalize text-muted">
                Your role: {business?.my_role ?? "owner"}
              </span>
            </div>

            {membersQuery.status === "loading" ? (
              <p className="p-5 text-sm text-muted">Loading team…</p>
            ) : (
              <div className="divide-y divide-line">
                {(membersQuery.data ?? []).map((m) => (
                  <div key={m.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                    <div>
                      <p className="font-medium text-ink">{m.full_name || m.email}</p>
                      <p className="text-xs text-muted">
                        {m.email} · Added {formatDate(m.created_at)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {isOwner ? (
                        <>
                          <select
                            aria-label={`Role for ${m.email}`}
                            value={m.role}
                            onChange={(e) => onChangeRole(m, e.target.value as BusinessRole)}
                            className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-sm text-ink"
                          >
                            <option value="owner">Owner</option>
                            <option value="manager">Manager</option>
                            <option value="accountant">Accountant</option>
                            <option value="collector">Collector</option>
                          </select>
                          <Button
                            variant="ghost"
                            className="px-2.5 py-1 text-xs text-bad"
                            onClick={() => onRemove(m)}
                          >
                            Remove
                          </Button>
                        </>
                      ) : (
                        <span className="rounded-full bg-surface px-2.5 py-1 text-xs font-medium capitalize text-ink">
                          {m.role}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h3 className="text-sm font-semibold text-ink">Account Two-Factor Authentication (2FA)</h3>
                <p className="mt-1 text-xs text-muted">
                  Require a 6-digit email verification code whenever you sign in to PayTrain.
                </p>
              </div>
              <Button variant={effective2fa ? "secondary" : "primary"} loading={toggling2fa} onClick={onToggle2fa}>
                {effective2fa ? "Disable 2FA" : "Enable Email 2FA"}
              </Button>
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="text-sm font-semibold text-ink">Role permissions</h3>
            <dl className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-2">
              {(Object.keys(ROLE_DESCRIPTIONS) as BusinessRole[]).map((r) => (
                <div key={r} className="rounded-lg border border-line p-3">
                  <dt className="font-semibold capitalize text-ink">{r}</dt>
                  <dd className="mt-1">{ROLE_DESCRIPTIONS[r]}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>

        <Card className="h-fit p-5">
          <h2 className="font-semibold text-ink">Add team member</h2>
          <p className="mt-1 text-xs text-muted">
            {isOwner
              ? "Grant an existing or new user access to this workspace."
              : "Only workspace owners can invite or change team roles."}
          </p>
          <form onSubmit={onAddMember} className="mt-4 flex flex-col gap-4">
            <Field label="Email" htmlFor="member-email">
              <input
                id="member-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={!isOwner || submitting}
                placeholder="teammate@company.com"
                className={inputClass}
              />
            </Field>
            <Field label="Full name (optional)" htmlFor="member-name">
              <input
                id="member-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                disabled={!isOwner || submitting}
                placeholder="Ada Okafor"
                className={inputClass}
              />
            </Field>
            <Field label="Role" htmlFor="member-role">
              <select
                id="member-role"
                value={role}
                onChange={(e) => setRole(e.target.value as BusinessRole)}
                disabled={!isOwner || submitting}
                className={inputClass}
              >
                <option value="manager">Manager</option>
                <option value="accountant">Accountant</option>
                <option value="collector">Collector</option>
                <option value="owner">Owner</option>
              </select>
            </Field>
            <Button type="submit" loading={submitting} disabled={!isOwner}>
              Add to workspace
            </Button>
          </form>
        </Card>
      </div>
    </>
  );
}

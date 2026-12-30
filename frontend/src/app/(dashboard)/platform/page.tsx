"use client";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button, Card, ErrorState, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format/date";
import { useQuery } from "@/lib/hooks/useQuery";

export default function PlatformAdminPage() {
  const { user } = useAuth();
  const q = useQuery(() => api.listPlatformBusinesses(), []);

  if (user && !user.is_platform_admin) {
    return (
      <Card className="p-6 text-center">
        <h1 className="text-lg font-semibold text-ink">Platform admin access required</h1>
        <p className="mt-2 text-sm text-muted">
          This area is restricted to PayTrain platform administrators.
        </p>
      </Card>
    );
  }

  return (
    <>
      <PageHeader
        title="Platform admin"
        subtitle="Manage all tenant businesses, request volume, and workspace status across PayTrain."
        actions={
          <Button variant="secondary" onClick={q.reload}>
            Refresh
          </Button>
        }
      />

      {q.status === "error" && <ErrorState error={q.error} onRetry={q.reload} />}

      {q.status !== "error" && (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line text-xs uppercase text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Business</th>
                  <th className="px-5 py-3 font-medium">Owner</th>
                  <th className="px-5 py-3 text-right font-medium">Requests</th>
                  <th className="px-5 py-3 text-right font-medium">Collected</th>
                  <th className="px-5 py-3 font-medium">Created</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {q.status === "loading" ? (
                  <tr>
                    <td colSpan={7} className="px-5 py-6 text-center text-muted">
                      Loading tenant businesses…
                    </td>
                  </tr>
                ) : (
                  q.data.map((b) => (
                    <tr key={b.id}>
                      <td className="px-5 py-3 font-medium text-ink">{b.name}</td>
                      <td className="px-5 py-3 text-muted">{b.owner_email}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{b.request_count}</td>
                      <td className="px-5 py-3 text-right font-medium tabular-nums">
                        {b.collected_total}
                      </td>
                      <td className="px-5 py-3 text-muted">{formatDate(b.created_at)}</td>
                      <td className="px-5 py-3">
                        <span className={b.is_active ? "font-medium text-ok" : "font-medium text-bad"}>
                          {b.is_active ? "Active" : "Suspended"}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <Button
                          variant="secondary"
                          className="px-3 py-1 text-xs"
                          onClick={async () => {
                            await api.togglePlatformBusiness(b.id, !b.is_active);
                            q.reload();
                          }}
                        >
                          {b.is_active ? "Suspend" : "Activate"}
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}

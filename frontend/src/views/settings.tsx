"use client";

import { Badge, Card, ErrorState, Loading, PageHeader } from "@/components/ui";
import { API_BASE, type Integration } from "@/lib/api";
import { useApi } from "@/lib/hooks";

type Health = { status: string; version: string; database: string; database_ok: boolean };

export function SettingsView() {
  const health = useApi<Health>("/health");
  const ints = useApi<Integration[]>("/integrations");
  return (
    <>
      <PageHeader title="Settings & integrations" subtitle="Read-only status. Integrations are configured with environment variables on the API server (see .env.example); secrets are never shown or sent to the browser." />
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Card title="Integrations">
          {ints.loading && <Loading />}
          {ints.error && <ErrorState error={ints.error} onRetry={ints.reload} />}
          <ul className="divide-y divide-border">
            {ints.data?.map((i) => (
              <li key={i.name} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <p className="text-sm font-medium">{i.name}</p>
                  <p className="text-xs text-ink-2">{i.detail}</p>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Badge>{i.kind}</Badge>
                  {i.external && <Badge tone="warn">external</Badge>}
                  {i.enabled ? <Badge tone="good">✓ enabled</Badge> : <Badge>○ not configured</Badge>}
                </div>
              </li>
            ))}
          </ul>
        </Card>
        <div className="flex flex-col gap-6">
          <Card title="API">
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              <dt className="text-muted">Base URL</dt><dd className="break-all font-mono text-xs">{API_BASE || "same origin as this page"}</dd>
              <dt className="text-muted">Status</dt><dd>{health.data ? <Badge tone={health.data.status === "ok" ? "good" : "bad"}>{health.data.status}</Badge> : health.error ? <Badge tone="bad">unreachable</Badge> : "…"}</dd>
              <dt className="text-muted">Version</dt><dd>{health.data?.version ?? "—"}</dd>
              <dt className="text-muted">Database</dt><dd>{health.data?.database ?? "—"}</dd>
            </dl>
            <p className="mt-3 text-xs text-muted">OpenAPI docs: <a className="text-accent underline" href={`${API_BASE}/docs`}>{API_BASE}/docs</a></p>
          </Card>
          <Card title="Enabling a real LLM">
            <ol className="list-decimal space-y-1 pl-4 text-xs text-ink-2">
              <li>Set <code>KENSA_LLM_PROVIDER</code> (<code>openai_compatible</code> or <code>anthropic</code>), <code>KENSA_LLM_MODEL</code> and <code>KENSA_LLM_API_KEY</code> on the API server; restart it.</li>
              <li>Optionally set <code>KENSA_LLM_INPUT_PRICE_PER_MTOK</code> / <code>..._OUTPUT_...</code> so cost can be computed from reported token usage.</li>
              <li>Create a run with a pipeline whose <code>generation.provider</code> is <code>&quot;llm&quot;</code> and tick the external-provider opt-in.</li>
            </ol>
          </Card>
        </div>
      </div>
    </>
  );
}

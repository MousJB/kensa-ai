import Link from "next/link";
import type { ReactNode } from "react";
import type { ApiError } from "@/lib/api";

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-ink-2">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Card({ title, actions, children, className = "", id }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; id?: string }) {
  return (
    <section id={id} className={`min-w-0 rounded-lg border border-border bg-surface ${className}`}>
      {(title || actions) && (
        <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {actions}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="rounded-lg border border-border bg-surface px-4 py-3">
      <div className="text-xs font-medium text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums text-ink">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
    </div>
  );
}

type Tone = "neutral" | "good" | "bad" | "warn" | "accent";
const TONES: Record<Tone, string> = {
  neutral: "bg-surface-2 text-ink-2 border-border",
  good: "bg-good-soft text-good border-transparent",
  bad: "bg-bad-soft text-bad border-transparent",
  warn: "bg-warn-soft text-warn border-transparent",
  accent: "bg-accent-soft text-accent border-transparent",
};

export function Badge({ children, tone = "neutral", title }: { children: ReactNode; tone?: Tone; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center gap-1 whitespace-nowrap rounded border px-1.5 py-0.5 text-[11px] font-medium ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const tone: Tone = status === "completed" ? "good" : status === "failed" ? "bad" : "warn";
  const icon = status === "completed" ? "✓" : status === "failed" ? "✕" : "◷";
  return <Badge tone={tone}><span aria-hidden>{icon}</span>{status}</Badge>;
}

export function Verdict({ ok, okText = "correct", badText = "incorrect" }: { ok: boolean; okText?: string; badText?: string }) {
  return ok ? <Badge tone="good"><span aria-hidden>✓</span>{okText}</Badge> : <Badge tone="bad"><span aria-hidden>✕</span>{badText}</Badge>;
}

export function MockBadge() {
  return (
    <Badge tone="warn" title="Answers come from the deterministic extractive demo generator, not from an LLM.">
      DEMO · not an LLM
    </Badge>
  );
}

export function SyntheticBadge({ synthetic }: { synthetic: boolean }) {
  return synthetic ? <Badge tone="accent" title="Documents and questions were written for this project; organizations are fictional.">Synthetic data</Badge> : <Badge>Real data</Badge>;
}

const BTN = "inline-flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50";
export const btnPrimary = `${BTN} bg-accent text-white hover:opacity-90 dark:text-black`;
export const btnSecondary = `${BTN} border border-border bg-surface text-ink hover:bg-surface-2`;

export function LinkButton({ href, children, primary = false }: { href: string; children: ReactNode; primary?: boolean }) {
  return <Link href={href} className={primary ? btnPrimary : btnSecondary}>{children}</Link>;
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-border bg-surface px-6 py-10 text-center">
      <p className="text-sm font-semibold text-ink">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-lg text-sm text-ink-2">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: ApiError | Error; onRetry?: () => void }) {
  const details = "details" in error ? (error as ApiError).details : [];
  return (
    <div role="alert" className="rounded-lg border border-bad/30 bg-bad-soft px-4 py-3 text-sm text-bad">
      <p className="font-semibold">Something went wrong</p>
      <p className="mt-1">{error.message}</p>
      {details.length > 0 && <ul className="mt-2 list-disc pl-5">{details.slice(0, 10).map((d) => <li key={d}>{d}</li>)}</ul>}
      {onRetry && <button className={`${btnSecondary} mt-3`} onClick={onRetry}>Retry</button>}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-8 text-sm text-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-border border-t-accent" aria-hidden />
      {label}
    </div>
  );
}

export function Swatch({ color }: { color: string }) {
  return <span aria-hidden className="inline-block h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: color }} />;
}

export function Th({ children, className = "" }: { children?: ReactNode; className?: string }) {
  return <th scope="col" className={`whitespace-nowrap border-b border-border px-3 py-2 text-left text-xs font-medium text-muted ${className}`}>{children}</th>;
}

export function Td({ children, className = "" }: { children?: ReactNode; className?: string }) {
  return <td className={`border-b border-border px-3 py-2 align-top text-sm ${className}`}>{children}</td>;
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/runs", label: "Evaluation runs" },
  { href: "/runs/new", label: "New evaluation" },
  { href: "/compare", label: "Pipeline comparison" },
  { href: "/errors", label: "Error analysis" },
  { href: "/dataset", label: "Dataset explorer" },
  { href: "/methodology", label: "Methodology" },
  { href: "/settings", label: "Settings & integrations" },
];

function isActive(path: string, href: string) {
  if (href === "/") return path === "/";
  if (href === "/runs") return path === "/runs";
  return path.startsWith(href);
}

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const nav = (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV.map((n) => (
        <Link
          key={n.href}
          href={n.href}
          onClick={() => setOpen(false)}
          aria-current={isActive(path, n.href) ? "page" : undefined}
          className={`rounded-md px-3 py-1.5 text-sm ${isActive(path, n.href) ? "bg-accent-soft font-medium text-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink"}`}
        >
          {n.label}
        </Link>
      ))}
    </nav>
  );
  const brand = (
    <Link href="/" className="flex items-center gap-2">
      <span aria-hidden className="grid h-7 w-7 place-items-center rounded-md bg-accent text-sm font-bold text-white dark:text-black">検</span>
      <span className="leading-tight">
        <span className="block text-sm font-semibold text-ink">Kensa AI</span>
        <span className="block text-[11px] text-muted">Japanese LLM Reliability Benchmark</span>
      </span>
    </Link>
  );
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[232px_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">Skip to content</a>
      <aside className="hidden border-r border-border bg-surface lg:block">
        <div className="sticky top-0 flex h-screen flex-col gap-6 p-4">
          {brand}
          {nav}
          <p className="mt-auto text-[11px] leading-relaxed text-muted">Evaluate. Compare. Explain. Improve.</p>
        </div>
      </aside>
      <div className="flex items-center justify-between border-b border-border bg-surface px-4 py-3 lg:hidden">
        {brand}
        <button className="rounded-md border border-border px-2.5 py-1 text-sm" aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen((o) => !o)}>
          Menu
        </button>
      </div>
      {open && <div id="mobile-nav" className="border-b border-border bg-surface p-3 lg:hidden">{nav}</div>}
      <main id="main" className="min-w-0 px-4 py-6 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">{children}</div>
      </main>
    </div>
  );
}

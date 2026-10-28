"use client";

import { useRouter, useSearchParams } from "next/navigation";
import type { Run } from "@/lib/api";
import { dateTime } from "@/lib/format";

export function RunPicker({ runs, current, base }: { runs: Run[]; current: string; base: string }) {
  const router = useRouter();
  const sp = useSearchParams();
  return (
    <label className="text-xs text-muted">
      Evaluation run<br />
      <select
        className="mt-0.5 max-w-xs rounded-md border border-border bg-surface px-2 py-1 text-sm text-ink"
        value={current}
        onChange={(e) => {
          const p = new URLSearchParams(sp.toString());
          p.set("run", e.target.value);
          p.delete("q");
          router.push(`${base}?${p}`);
        }}
      >
        {runs.map((r) => (
          <option key={r.id} value={r.id}>{r.id} · {r.label ?? "unlabelled"} · {dateTime(r.created_at)}</option>
        ))}
      </select>
    </label>
  );
}

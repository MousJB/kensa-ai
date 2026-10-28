"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError, type Run } from "@/lib/api";
import { btnPrimary } from "./ui";

export function RunSampleButton({ label = "Run sample evaluation", center = false }: { label?: string; center?: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const start = async () => {
    setBusy(true);
    setErr(null);
    try {
      const run = await api<Run>("/evaluations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset_id: "demo-ja-v1", pipelines: ["baseline", "improved"], label: "Sample: A vs B" }),
      });
      router.push(`/runs?id=${run.id}`);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : String(e));
      setBusy(false);
    }
  };
  return (
    <div className={`flex flex-col gap-1 ${center ? "items-center" : "items-start"}`}>
      <button className={btnPrimary} onClick={start} disabled={busy}>
        {busy ? "Starting…" : label}
      </button>
      {err && <p role="alert" className="text-xs text-bad">{err}</p>}
    </div>
  );
}

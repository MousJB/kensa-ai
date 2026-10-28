import type { ReactNode } from "react";

// Minimal Markdown renderer for the generated benchmark report (headings, lists,
// tables, blockquotes, **bold**, `code`). Text is rendered as React text nodes, never as HTML.
function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith("**")) out.push(<strong key={i++}>{t.slice(2, -2)}</strong>);
    else if (t.startsWith("`")) out.push(<code key={i++} className="rounded bg-surface-2 px-1 font-mono text-[0.85em]">{t.slice(1, -1)}</code>);
    else out.push(<em key={i++}>{t.slice(1, -1)}</em>);
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function Markdown({ source }: { source: string }) {
  const lines = source.split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  let k = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    if (h) {
      const lvl = h[1].length;
      const cls = lvl === 1 ? "text-lg font-semibold mt-2" : lvl === 2 ? "text-base font-semibold mt-6 border-b border-border pb-1" : "text-sm font-semibold mt-4";
      blocks.push(<p key={k++} role="heading" aria-level={lvl + 1} className={cls}>{inline(h[2])}</p>);
      i++;
      continue;
    }
    if (line.startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        if (!/^\|[\s\-:|]+\|$/.test(lines[i])) rows.push(lines[i].slice(1, -1).split("|").map((c) => c.trim()));
        i++;
      }
      const [head, ...body] = rows;
      blocks.push(
        <div key={k++} className="relative my-3 overflow-x-auto">
          <table className="w-full border-collapse text-xs">
            <thead><tr>{head.map((c, j) => <th key={j} className="border-b border-border px-2 py-1 text-left font-medium text-muted">{inline(c)}</th>)}</tr></thead>
            <tbody>{body.map((r, ri) => <tr key={ri}>{r.map((c, j) => <td key={j} className="border-b border-border px-2 py-1 tabular-nums">{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (i < lines.length && lines[i].startsWith("- ")) items.push(lines[i++].slice(2));
      blocks.push(<ul key={k++} className="my-2 list-disc space-y-1 pl-5 text-sm">{items.map((t, j) => <li key={j}>{inline(t)}</li>)}</ul>);
      continue;
    }
    if (line.startsWith("> ")) {
      const parts: string[] = [];
      while (i < lines.length && lines[i].startsWith("> ")) parts.push(lines[i++].slice(2));
      blocks.push(<blockquote key={k++} className="my-3 border-l-4 border-warn bg-warn-soft px-3 py-2 text-sm">{inline(parts.join(" "))}</blockquote>);
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^(#|\||- |> )/.test(lines[i])) para.push(lines[i++]);
    blocks.push(<p key={k++} className="my-2 text-sm leading-relaxed">{inline(para.join(" "))}</p>);
  }
  return <div className="ja max-w-none text-ink">{blocks}</div>;
}

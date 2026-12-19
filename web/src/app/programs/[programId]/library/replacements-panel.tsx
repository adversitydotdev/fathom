"use client";

import { ArrowRight, Replace } from "lucide-react";
import { useState, useTransition } from "react";

import { LoadingButton } from "@/components/spectrumui/loading-button-dependencies";
import { Eyebrow } from "@/components/typography";
import { applyLibraryReplacements } from "@/lib/actions";
import type { ReplacementReferences, ReplacementResult } from "@/lib/api/types";

/** One line per renamed id: old → new, and how many of the organization's objects use it. */
export function ReplacementList({ items }: { items: ReplacementReferences[] }) {
  return (
    <ul className="flex flex-col divide-y rounded-lg border">
      {items.map((r) => {
        const types = [...new Set(r.references.map((ref) => ref.type))].sort().join(", ");
        return (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
            <span className="flex min-w-0 flex-wrap items-center gap-1.5 font-mono text-xs">
              <span className="text-muted-foreground line-through decoration-muted-foreground/50">{r.id}</span>
              <ArrowRight className="size-3 text-muted-foreground" aria-hidden />
              <span>{r.replaced_by}</span>
            </span>
            <span className="text-xs text-muted-foreground">
              {r.references.length} object{r.references.length === 1 ? "" : "s"} · {types}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/**
 * Renamed library ids the organization still references after a pull (RFC 0002 section 5).
 * Re-pointing writes a new revision of each object through the API; a pull never does.
 */
export function ReplacementsPanel({ items }: { items: ReplacementReferences[] }) {
  const [pending, start] = useTransition();
  const [result, setResult] = useState<ReplacementResult>();
  const [error, setError] = useState<string>();
  const objects = new Set(items.flatMap((r) => r.references.map((ref) => ref.object_id))).size;

  if (result) {
    return (
      <section aria-label="Renamed library IDs" className="flex flex-col gap-2 rounded-xl border bg-card p-6">
        <Eyebrow>Renamed library IDs</Eyebrow>
        <p className="text-sm text-met-ink">
          Re-pointed {result.updated.length} object{result.updated.length === 1 ? "" : "s"}.
        </p>
        {result.skipped.length > 0 && (
          <ul role="alert" className="flex flex-col gap-1 text-sm text-gap-ink">
            {result.skipped.map((s) => (
              <li key={s.object_id}>
                <span className="font-mono text-xs">{s.object_id}</span>: {s.detail}
              </li>
            ))}
          </ul>
        )}
      </section>
    );
  }
  if (items.length === 0) return null;
  return (
    <section
      aria-label="Renamed library IDs"
      className="flex flex-col gap-3 rounded-xl border border-waived/50 bg-card p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <Eyebrow>Renamed library IDs</Eyebrow>
          <p className="max-w-prose text-sm text-muted-foreground">
            The library renamed {items.length} ID{items.length === 1 ? "" : "s"} that {objects} of your object
            {objects === 1 ? "" : "s"} still use. Until they are re-pointed, they refer to retired library content.
          </p>
        </div>
        <LoadingButton
          size="sm"
          className="h-8 gap-1.5 px-3 text-xs"
          loading={pending}
          disabled={pending}
          onClick={() =>
            start(async () => {
              const r = await applyLibraryReplacements();
              setError(r.error);
              setResult(r.result);
            })
          }
        >
          {!pending && <Replace className="size-3.5" aria-hidden />}
          Re-point {objects} object{objects === 1 ? "" : "s"}
        </LoadingButton>
      </div>
      <ReplacementList items={items} />
      {error && <p className="text-xs text-gap-ink">{error}</p>}
    </section>
  );
}

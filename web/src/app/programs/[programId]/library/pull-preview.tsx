import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { ControlStateBadge, RequirementStateBadge } from "@/components/status";
import { Eyebrow } from "@/components/typography";
import type { Control, Job, LibraryPullReport, Program } from "@/lib/api/types";

import { ConfirmPull, PreviewAutoRefresh } from "./pull-preview-actions";
import { ReplacementList } from "./replacements-panel";

type ControlState = Parameters<typeof ControlStateBadge>[0]["state"];
type RequirementState = Parameters<typeof RequirementStateBadge>[0]["state"];

/**
 * A dry-run library pull's report (RFC 0002 section 5): what the chosen revision would
 * change, computed by the API at one evaluation date. Pulling is a separate, explicit step.
 */
export function PullPreview({
  job,
  pathname,
  programs,
  controls,
}: {
  job: Job;
  pathname: string;
  programs: Program[];
  controls: Control[];
}) {
  const version = String(job.request?.version ?? "");
  const running = job.status === "queued" || job.status === "running";

  return (
    <section
      aria-label="Pull preview"
      className="flex flex-col gap-4 rounded-xl border border-contribution/40 bg-card p-6"
    >
      <PreviewAutoRefresh active={running} />
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <Eyebrow>Preview</Eyebrow>
          <h2 className="text-lg font-semibold tracking-tight">
            {job.report?.from_version ? `v${job.report.from_version}` : "Unpinned"}
            <ArrowRight className="mx-2 inline size-4 text-muted-foreground" aria-hidden />v{version}
          </h2>
        </div>
        <Link href={pathname} className="text-xs text-muted-foreground hover:text-foreground">
          Dismiss
        </Link>
      </div>
      {running && <p className="text-sm text-muted-foreground">Comparing every program against v{version}…</p>}
      {job.status === "failed" && (
        <p role="alert" className="text-sm text-gap-ink">
          {job.error?.detail ?? job.error?.title ?? "The preview failed."}
        </p>
      )}
      {job.status === "succeeded" && job.report && (
        <Report
          report={job.report as unknown as LibraryPullReport}
          version={version}
          programs={programs}
          controls={controls}
        />
      )}
    </section>
  );
}

function Report({
  report,
  version,
  programs,
  controls,
}: {
  report: LibraryPullReport;
  version: string;
  programs: Program[];
  controls: Control[];
}) {
  const programName = new Map(programs.map((p) => [p.id, p.name]));
  const control = new Map(controls.map((c) => [c.id, c]));
  const moved = report.programs.filter((p) => p.controls.length || p.requirements.length);

  return (
    <div className="flex flex-col gap-4">
      <dl className="grid grid-cols-2 gap-3 border-t pt-4 md:grid-cols-4">
        <Stat label="Objects" value={report.objects} />
        <Stat label="Added" value={report.added} />
        <Stat label="Changed" value={report.changed ?? report.replaced} />
        <Stat label="Removed" value={report.revoked.length} />
      </dl>

      <div className="flex flex-col gap-2">
        <Eyebrow>Status changes</Eyebrow>
        {moved.length === 0 ? (
          <p className="text-sm text-muted-foreground">No control or requirement changes status in any program.</p>
        ) : (
          moved.map((p) => (
            <div key={p.program_id} className="flex flex-col gap-1.5">
              <h3 className="text-sm font-medium">{programName.get(p.program_id) ?? p.program_id}</h3>
              <ul className="flex flex-col divide-y rounded-lg border">
                {p.controls.map((m) => {
                  const c = control.get(m.control_id ?? "");
                  return (
                    <li key={m.control_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span className="min-w-0 truncate text-sm">
                        <span className="font-mono text-xs text-muted-foreground">{c?.display_id ?? m.control_id}</span>{" "}
                        {c?.name}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <ControlStateBadge state={m.before as ControlState} />
                        <ArrowRight className="size-3 text-muted-foreground" aria-hidden />
                        <ControlStateBadge state={m.after as ControlState} />
                      </span>
                    </li>
                  );
                })}
                {p.requirements.map((m) => (
                  <li key={m.requirement_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                    <span className="font-mono text-xs">{m.requirement_id}</span>
                    <span className="flex items-center gap-1.5">
                      <RequirementStateBadge state={m.before as RequirementState} />
                      <ArrowRight className="size-3 text-muted-foreground" aria-hidden />
                      <RequirementStateBadge state={m.after as RequirementState} />
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ))
        )}
      </div>

      {(report.integrations?.length ?? 0) > 0 && (
        <div className="flex flex-col gap-2">
          <Eyebrow>Integration templates</Eyebrow>
          <ul className="flex flex-col divide-y rounded-lg border">
            {report.integrations!.map((t) => (
              <li key={`${t.integration}/${t.template}`} className="flex flex-col gap-1 px-3 py-2 text-sm">
                <span>
                  <span className="font-medium">{t.name ?? t.integration}</span>{" "}
                  <span className="font-mono text-xs text-muted-foreground">v{t.version}</span> · template{" "}
                  <span className="font-mono text-xs">{t.template}</span>{" "}
                  {t.after ? (
                    <span className="text-met-ink">starts working</span>
                  ) : (
                    <span className="text-gap-ink">{t.before ? "stops working" : "still won't work"}</span>
                  )}
                </span>
                {t.unresolved.map((u) => (
                  <span key={u.field} className="text-xs text-muted-foreground">
                    <span className="font-mono">{u.field}</span> {u.id}{" "}
                    {u.replaced_by
                      ? `was renamed ${u.replaced_by}; update ${t.name ?? t.integration} to a release that uses it.`
                      : `is not in v${version}.`}
                  </span>
                ))}
              </li>
            ))}
          </ul>
        </div>
      )}

      {(report.replacements?.length ?? 0) > 0 && (
        <div className="flex flex-col gap-2">
          <Eyebrow>Renamed IDs your objects use</Eyebrow>
          <ReplacementList items={report.replacements!} />
          <p className="text-xs text-muted-foreground">
            The pull keeps these objects as they are. After pulling, re-point them from this page.
          </p>
        </div>
      )}

      {(report.withdrawn?.length ?? 0) > 0 && (
        <p className="text-sm">
          {report.withdrawn!.length} baseline requirement(s) withdrawn by the publisher leave coverage.
        </p>
      )}
      {(report.stale_reviews?.length ?? 0) > 0 && (
        <p className="text-sm">{report.stale_reviews!.length} mapping review(s) will need another look.</p>
      )}
      {report.revoked.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted-foreground">
            {report.revoked.length} library object(s) removed in v{version}
          </summary>
          <ul className="mt-2 grid gap-1 font-mono text-xs md:grid-cols-2">
            {report.revoked.map((id) => (
              <li key={id}>{id}</li>
            ))}
          </ul>
        </details>
      )}

      <div className="flex justify-end border-t pt-4">
        <ConfirmPull version={version} />
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="font-mono text-sm tabular-nums">{value}</dd>
    </div>
  );
}

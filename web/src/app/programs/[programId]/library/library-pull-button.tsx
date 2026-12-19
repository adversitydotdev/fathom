"use client";

import { Eye } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useState, useTransition } from "react";

import { Select } from "@/components/crud";
import { LoadingButton } from "@/components/spectrumui/loading-button-dependencies";
import { triggerLibraryPull } from "@/lib/actions";
import type { LibraryRelease } from "@/lib/api/types";

function label(r: LibraryRelease): string {
  if (r.current) return `v${r.version} (current)`;
  if (r.newer) return `v${r.version} (newer)`;
  return `v${r.version}`;
}

/**
 * Choose a published version and preview what pulling it changes. The preview is a
 * dry-run pull job (RFC 0002 section 5); the page shows its report and the Pull button.
 */
export function LibraryPullButton({ releases: all }: { releases: LibraryRelease[] }) {
  // Offer the pinned release and newer ones. Older releases predate rules this deployment
  // enforces and moving the library backwards is rarely intended; the API still lists them.
  const releases = all.some((r) => r.current) ? all.filter((r) => r.current || r.newer) : all;
  const router = useRouter();
  const pathname = usePathname();
  // Default to the newest release newer than the pin, else the pin itself.
  const initial = releases.find((r) => r.newer) ?? releases.find((r) => r.current) ?? releases[0];
  const [version, setVersion] = useState(initial?.version ?? "");
  const [pending, start] = useTransition();
  const [error, setError] = useState<string>();

  if (releases.length === 0) {
    return <span className="text-xs text-muted-foreground">No published releases found.</span>;
  }

  return (
    <div className="flex flex-col items-end gap-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="library-version">
          Library version
        </label>
        <Select
          id="library-version"
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          className="h-8 w-44 font-mono text-xs"
        >
          {releases.map((r) => (
            <option key={r.version} value={r.version}>
              {label(r)}
            </option>
          ))}
        </Select>
        <LoadingButton
          variant="outline"
          size="sm"
          className="h-8 gap-1.5 px-3 text-xs"
          loading={pending}
          disabled={pending || !version}
          onClick={() =>
            start(async () => {
              setError(undefined);
              const state = await triggerLibraryPull(version, true);
              if (state.jobId) router.push(`${pathname}?preview=${encodeURIComponent(state.jobId)}`);
              else setError(state.error);
            })
          }
        >
          {!pending && <Eye className="size-3.5" aria-hidden />}
          Preview changes
        </LoadingButton>
      </div>
      {error && <p className="text-xs text-gap-ink">{error}</p>}
    </div>
  );
}

"use client";

import Link from "next/link";
import { Download } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";

import { LoadingButton } from "@/components/spectrumui/loading-button-dependencies";
import { triggerLibraryPull, type ActionState } from "@/lib/actions";

/** Re-reads the preview job until it finishes. */
export function PreviewAutoRefresh({ active }: { active: boolean }) {
  const router = useRouter();
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => router.refresh(), 1200);
    return () => clearInterval(id);
  }, [active, router]);
  return null;
}

export function ConfirmPull({ version }: { version: string }) {
  const { programId } = useParams<{ programId: string }>();
  const [pending, start] = useTransition();
  const [state, setState] = useState<ActionState>({});

  if (state.jobId) {
    return (
      <p className="text-sm text-met-ink">
        Pull of v{version} queued.{" "}
        <Link className="underline" href={`/programs/${programId}/jobs`}>
          Follow it in Jobs
        </Link>
      </p>
    );
  }
  return (
    <div className="flex items-center gap-3">
      {state.error && <span className="text-xs text-gap-ink">{state.error}</span>}
      <LoadingButton
        size="sm"
        className="h-8 gap-1.5 px-3 text-xs"
        loading={pending}
        disabled={pending}
        onClick={() => start(async () => setState(await triggerLibraryPull(version)))}
      >
        {!pending && <Download className="size-3.5" aria-hidden />}
        Pull v{version}
      </LoadingButton>
    </div>
  );
}

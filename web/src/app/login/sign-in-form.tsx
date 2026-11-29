"use client";

import Link from "next/link";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";

type Props = {
  notice: string;
  provider: string;
  redirectTo: string;
};

export function SignInForm({ notice, provider, redirectTo }: Props) {
  const ackId = useId();
  const [acknowledged, setAcknowledged] = useState(false);
  const needsAck = notice.length > 0;
  const params = new URLSearchParams({ redirect_to: redirectTo });
  if (needsAck) {
    params.set("notice_acknowledged", "true");
  }
  const beginHref = `/v1/auth/oidc/${encodeURIComponent(provider)}/begin?${params}`;

  return (
    <div className="space-y-6">
      {needsAck ? (
        <div
          className="rounded-lg border border-border bg-muted/40 px-4 py-3 text-sm whitespace-pre-wrap"
          data-testid="login-notice"
        >
          {notice}
        </div>
      ) : null}
      {needsAck ? (
        <label className="flex cursor-pointer items-start gap-3 text-sm" htmlFor={ackId}>
          <input
            id={ackId}
            type="checkbox"
            className="mt-0.5 size-4 rounded border border-input"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
          />
          <span>I have read and acknowledge this notice</span>
        </label>
      ) : null}
      {needsAck && !acknowledged ? (
        <Button type="button" disabled>
          Continue to sign in
        </Button>
      ) : (
        <Button asChild>
          <Link href={beginHref} prefetch={false}>
            Continue to sign in
          </Link>
        </Button>
      )}
    </div>
  );
}
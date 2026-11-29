"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { SignInForm } from "@/app/login/sign-in-form";

type LoginOptions = {
  notice: string;
  providers: string[];
};

function safeRedirect(target: string | null): string {
  if (!target || !target.startsWith("/") || target.startsWith("//")) {
    return "/";
  }
  return target;
}

export function LoginPanel() {
  const searchParams = useSearchParams();
  const [options, setOptions] = useState<LoginOptions | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const res = await fetch("/v1/auth/login");
        if (!res.ok) {
          throw new Error(String(res.status));
        }
        const data = (await res.json()) as LoginOptions;
        if (!cancelled) {
          setOptions(data);
        }
      } catch {
        if (!cancelled) {
          setError(true);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const redirectTo = safeRedirect(searchParams.get("redirect_to"));
  const provider = searchParams.get("provider")?.trim() || options?.providers[0];

  return (
    <main className="mx-auto flex min-h-full max-w-md flex-col justify-center px-4 py-16">
      <h1 className="text-lg font-medium">Sign in to Fathom</h1>
      {error ? (
        <p className="mt-4 text-sm text-muted-foreground">Could not load sign-in options.</p>
      ) : options === null ? (
        <p className="mt-4 text-sm text-muted-foreground">Loading sign-in options…</p>
      ) : options.providers.length === 0 ? (
        <p className="mt-4 text-sm text-muted-foreground">
          OIDC sign-in is not configured on this server. Contact your administrator.
        </p>
      ) : provider && options.providers.includes(provider) ? (
        <div className="mt-6">
          <SignInForm notice={options.notice} provider={provider} redirectTo={redirectTo} />
        </div>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">
          Unknown or missing identity provider.{" "}
          <Link className="text-primary underline-offset-4 hover:underline" href="/login">
            Start again
          </Link>
          .
        </p>
      )}
    </main>
  );
}
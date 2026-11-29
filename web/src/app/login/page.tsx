import type { Metadata } from "next";
import { Suspense } from "react";

import { LoginPanel } from "@/app/login/login-panel";

export const metadata: Metadata = {
  title: "Sign in",
};

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto flex min-h-full max-w-md flex-col justify-center px-4 py-16">
          <h1 className="text-lg font-medium">Sign in to Fathom</h1>
        </main>
      }
    >
      <LoginPanel />
    </Suspense>
  );
}
"use client";
/*
 * app/auth/callback/page.tsx — completes the OIDC round-trip.
 * Owner: SHIVAM ITCS · In a REAL Entra flow, Microsoft redirects the browser
 * back to /v1/auth/callback?code=…&state=… on the BACKEND; the backend exchanges
 * the code, mints the session cookie, and issues a 302 — so a prod browser
 * never actually renders this page. In SIMULATE, the mock IdP authorizes and we
 * drive the same code/state exchange through the API for an honest end-to-end
 * demo, then land the user in the Copilot workspace.
 */
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";

function CallbackContent() {
  const router = useRouter();
  const params = useSearchParams();
  const code = params.get("code") || "demo";
  const state = params.get("state") || undefined;

  const [status, setStatus] = React.useState<"exchanging" | "ok" | "error">("exchanging");
  const [message, setMessage] = React.useState<string | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const cb = await api.callback(code, state);
        if (cancelled) return;
        try { window.localStorage.setItem("nexus_demo_cookie", cb.session_cookie || ""); }
        catch { /* ignore */ }
        setStatus("ok");
        setMessage(`Signed in as ${cb.user.email}`);
        // A short delay lets the confirmation render before the redirect.
        window.setTimeout(() => router.push("/copilot"), 900);
      } catch (e) {
        if (!cancelled) {
          setStatus("error");
          setMessage(e instanceof ApiError ? e.message : "Sign-in could not be completed.");
        }
      }
    })();
    return () => { cancelled = true; };
  }, [code, state, router]);

  return (
    <Card className="w-full max-w-sm">
      <CardHeader>
        <CardTitle>
          {status === "exchanging" ? "Completing SSO…" :
           status === "ok" ? "You're in" : "Sign-in issue"}
        </CardTitle>
        <CardDescription>
          {status === "exchanging" && (
            <>
              Exchange the authorization code <span className="font-mono text-fg-muted text-xs">{code}</span>{" "}
              for an id-token session — same path Microsoft Entra takes in production.
            </>
          )}
          {message && <span className={status === "error" ? "text-danger" : ""}>{message}</span>}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {status === "exchanging" ? (
          <div className="flex items-center gap-2 text-fg-muted"><Spinner size={16} /> Exchanging…</div>
        ) : status === "ok" ? (
          <p className="text-xs text-fg-muted">Redirecting you to the Copilot workspace…</p>
        ) : (
          <Button variant="outline" className="w-full" onClick={() => router.push("/auth/login")}>
            Back to sign-in
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export default function CallbackPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-b from-surface2/60 to-surface p-4">
      <div className="flex w-full flex-col items-center gap-6">
        <Logo />
        <React.Suspense fallback={
          <Card className="w-full max-w-sm p-6 flex items-center justify-center gap-2 text-fg-muted">
            <Spinner size={16} /> Loading authentication...
          </Card>
        }>
          <CallbackContent />
        </React.Suspense>
      </div>
    </main>
  );
}

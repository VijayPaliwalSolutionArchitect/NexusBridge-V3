"use client";
/*
 * app/auth/login/page.tsx — dev-mode SSO login form.
 * Owner: SHIVAM ITCS · F1 SSO. Calls the backend /v1/auth/login which:
 *   - SIMULATE: returns a LoginDescriptor telling us it's demo mode (+ a code to
 *     retire at /v1/auth/callback) so the full OIDC round-trip runs locally,
 *     **initiated by the browser, exercising the real code path**.
 *   - prod: returns an authorize_url → we redirect the browser to Entra.
 * This keeps the frontend honest: it never fabricates a token client-side — it
 * always goes through the OIDC flow the backend owns.
 */
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { api, ApiError, DEMO_HEADERS } from "@/lib/api-client";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";

type Mode = "loading" | "ready" | "redirecting" | "error";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next") || "/copilot";

  const [mode, setMode] = React.useState<Mode>("loading");
  const [error, setError] = React.useState<string | null>(null);
  const [email, setEmail] = React.useState(DEMO_HEADERS["X-Nexus-User"] + "@shivam.local");

  // On mount, fetch the login descriptor to know which flow to run.
  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const d = await api.login();
        if (cancelled) return;
        if (d.mode === "entra" && d.authorize_url) {
          // Real Entra: hand off to Microsoft. `window.location` assignment
          // navigates the browser to the IdP with the OIDC authorize params.
          setMode("redirecting");
          window.location.assign(d.authorize_url);
          return;
        }
        setMode("ready");
      } catch (e) {
        if (!cancelled) {
          setMode("error");
          setError(
            e instanceof ApiError ? e.message : "Could not reach the NexusBridge API.",
          );
        }
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const handleDemoLogin = React.useCallback(async () => {
    setMode("redirecting");
    setError(null);
    try {
      const cb = await api.callback();
      // Persist the demo session handle so a refresh keeps the SSO claim; the
      // API still auto-auths a principal either way in SIMULATE.
      try { window.localStorage.setItem("nexus_demo_cookie", cb.session_cookie || ""); }
      catch { /* private mode — ignore */ }
      router.push(next);
    } catch (e) {
      setMode("ready");
      setError(e instanceof ApiError ? e.message : "Login failed.");
    }
  }, [next, router]);

  if (mode === "loading" || mode === "redirecting") {
    return (
      <div className="flex flex-col items-center gap-3 py-10 text-fg-muted">
        <Spinner size={22} />
        <p className="text-sm">
          {mode === "redirecting" ? "Completing sign-in…" : "Checking sign-in options…"}
        </p>
      </div>
    );
  }

  return (
    <Card className="w-full max-w-sm">
      <CardHeader>
        <CardTitle>Sign in to NexusBridge</CardTitle>
        <CardDescription>
          Demo runs in simulate mode — sign in as the tenant admin without any
          credentials. Production connects to Microsoft Entra ID (SSO).
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <label className="flex flex-col gap-1 text-xs text-fg-muted">
          Work or school email
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@shivam.local"
          />
        </label>
        {error && <p className="text-xs text-danger">{error}</p>}
        <Button onClick={handleDemoLogin} className="w-full">
          Continue with single sign-on
        </Button>
        <p className="text-center text-[11px] text-fg-muted">
          SSO via Microsoft Entra ID · SHA-256 · tenant-aware
        </p>
      </CardContent>
    </Card>
  );
}

export default function LoginPage() {
  return (
    <AuthShell>
      <React.Suspense fallback={
        <div className="flex flex-col items-center gap-3 py-10 text-fg-muted">
          <Spinner size={22} />
          <p className="text-sm">Loading sign-in options…</p>
        </div>
      }>
        <LoginForm />
      </React.Suspense>
    </AuthShell>
  );
}

/** Simple centered shell shared by login/callback so both have the same chrome. */
function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-b from-surface2/60 to-surface p-4">
      <div className="flex w-full flex-col items-center gap-6">
        <Logo />
        {children}
      </div>
    </main>
  );
}

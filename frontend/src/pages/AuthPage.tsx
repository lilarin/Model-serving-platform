import { SiteFooter } from "../shared/components/SiteFooter";
import { useState } from "react";
import { login, register } from "../features/auth/api";
import type { Auth, AuthMode } from "../shared/types/auth";
import { SiteHeader } from "../shared/components/SiteHeader";
import { useArrowNavigation } from "../shared/hooks/useArrowNavigation";

export type AuthPageProps = { mode: AuthMode; setMode: (mode: AuthMode) => void; done: (auth: Auth) => void; home: () => void; openDocs: () => void; authenticated?: boolean; logout?: () => void };

export function AuthPage({ mode, setMode, done, home, openDocs, authenticated = false, logout }: AuthPageProps) {
  useArrowNavigation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const submit = () => {
    setError("");
    void (mode === "login" ? login(email, password) : register(email, password)).then(done).catch((reason: unknown) => setError(String(reason)));
  };
  return <div className="auth-page"><SiteHeader home={home} openDocs={openDocs} showAuthAction={false} authenticated={authenticated} {...(logout ? { logout } : {})} /><main className="auth-shell"><div className="auth-side"><p className="eyebrow">Secure access / tenant control</p><h1>Bring your<br /><em>runtime.</em></h1><p>One account for deployments, usage and the OpenAI-compatible platform API.</p></div><section className="auth-card"><div className="auth-card-head"><p className="eyebrow">{mode === "login" ? "Welcome back" : "Create a tenant"}</p><h2>{mode === "login" ? "Sign in" : "Start serving"}</h2><p>{mode === "login" ? "Access your role-based workspace." : "A client workspace starts with its own isolated balance."}</p></div><label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" /></label><label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>{error && <p className="error">{error}</p>}<button className="lime-button full" onClick={submit}>{mode === "login" ? "Sign in" : "Create account"} <span>↗</span></button><button className="text-button" onClick={() => setMode(mode === "login" ? "register" : "login")}>{mode === "login" ? "Need an account? Create one" : "Already have an account? Sign in"}</button></section></main><SiteFooter /></div>;
}

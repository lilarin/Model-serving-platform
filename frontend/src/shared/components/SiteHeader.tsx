import { PUBLIC_PATHS, WORKSPACE_PATHS } from "../lib/route-paths";

export function SiteHeader({ authenticated, showAuthAction = true, logout }: { home?: () => void; openDocs?: () => void; enter?: () => void; workspace?: (() => void) | undefined; docs?: boolean; authenticated?: boolean; showAuthAction?: boolean; logout?: () => void }) {
  const path = window.location.pathname;
  const landingPath = PUBLIC_PATHS.landing;
  const docsPath = PUBLIC_PATHS.docs;
  const pricingPath = PUBLIC_PATHS.pricing;
  const loginPath = PUBLIC_PATHS.auth;
  const workspaceOverviewPath = WORKSPACE_PATHS.overview;
  const isAuthenticated = authenticated === true && logout !== undefined;
  const showWorkspaceNav = showAuthAction && !Object.values(WORKSPACE_PATHS).includes(path as (typeof WORKSPACE_PATHS)[keyof typeof WORKSPACE_PATHS]);
  return <header className="landing-nav site-header"><a className="mark mark-button" href={landingPath}>A<span>/</span>IAAS</a><nav className="landing-links" aria-label="Site navigation">{path !== landingPath && <a className="site-nav-link" href={landingPath}>Home</a>}{path !== docsPath && <a className="site-nav-link" href={docsPath}>Docs</a>}{path !== pricingPath && <a className="site-nav-link" href={pricingPath}>Pricing</a>}{showWorkspaceNav && (isAuthenticated ? <a className="site-nav-link" href={workspaceOverviewPath}>Workspace ↗</a> : <a className="site-nav-link" href={loginPath}>Sign in ↗</a>)}{isAuthenticated && <button className="site-nav-link" onClick={logout}>Sign out ↗</button>}</nav></header>;
}

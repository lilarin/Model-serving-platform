import type { ReactNode } from "react";

import { SiteFooter } from "../../shared/components/SiteFooter";
import { SiteHeader } from "../../shared/components/SiteHeader";
import type { WorkspacePage } from "./types";

type WorkspaceShellProps = {
  page: WorkspacePage;
  onNavigate: (page: WorkspacePage) => void;
  logout: () => void;
  children: ReactNode;
  admin?: boolean;
};

export function WorkspaceShell({
  page,
  onNavigate,
  logout,
  children,
  admin = false,
}: WorkspaceShellProps) {
  const links: WorkspacePage[] = admin
    ? ["overview", "model-runtimes", "pricing"]
    : ["overview", "deployments", "usage", "billing", "api-keys"];
  const labels: Record<WorkspacePage, string> = {
    overview: admin ? "Tenant balances" : "Overview",
    deployments: "Deployments",
    usage: "Usage",
    billing: "Billing",
    "api-keys": "API keys",
    pricing: "Pricing",
    "model-runtimes": "Model runtimes",
  };

  return (
    <div className="workspace-page">
      <SiteHeader authenticated logout={logout} />
      <main className="shell">
        <aside className="rail">
          <nav
            className="docs-nav-group workspace-nav"
            aria-label="Workspace navigation"
          >
            {links.map((item) => (
              <button
                className={page === item ? "active" : ""}
                aria-current={page === item ? "page" : undefined}
                key={item}
                onClick={() => onNavigate(item)}
              >
                {labels[item]}
              </button>
            ))}
          </nav>
        </aside>
        <section className="workspace">
          <div className="workspace-view" key={page}>
            {children}
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}

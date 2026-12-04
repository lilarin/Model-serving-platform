import type { ReactNode } from "react";

import type { Auth } from "../shared/types/auth";
import { ApiKeysPage } from "../features/api-keys/ApiKeysPage";
import { AdminCreditsPage } from "../features/admin/credits/AdminCreditsPage";
import { PricingAdminPage } from "../features/admin/pricing/PricingAdminPage";
import { ModelRuntimesPage } from "../features/admin/runtimes/ModelRuntimesPage";
import { BillingPage } from "../features/billing/BillingPage";
import { UsagePage } from "../features/usage/UsagePage";
import { WorkspaceShell } from "./workspace/WorkspaceShell";
import type {
  AdminWorkspacePage,
  UserWorkspacePage,
  WorkspacePage,
} from "./workspace/types";
import { useArrowNavigation } from "../shared/hooks/useArrowNavigation";
import { DeploymentsPage } from "./DeploymentsPage";
import { OverviewPage } from "./OverviewPage";

type WorkspaceNavigation = (page: WorkspacePage) => void;

type UserWorkspaceProps = {
  auth: Auth;
  page: UserWorkspacePage;
  onNavigate: WorkspaceNavigation;
  logout: () => void;
};

type AdminWorkspaceProps = {
  auth: Auth;
  page: AdminWorkspacePage;
  onNavigate: WorkspaceNavigation;
  logout: () => void;
};

export function UserWorkspace({
  auth,
  page,
  onNavigate,
  logout,
}: UserWorkspaceProps) {
  useArrowNavigation();

  return (
    <WorkspaceShell page={page} onNavigate={onNavigate} logout={logout}>
      {page === "overview" && (
        <OverviewPage apiKey={auth.access_token} onNavigate={onNavigate} />
      )}
      {page === "deployments" && (
        <DeploymentsPage apiKey={auth.access_token} />
      )}
      {page === "api-keys" && <ApiKeysPage apiKey={auth.access_token} />}
      {page === "usage" && <UsagePage apiKey={auth.access_token} />}
      {page === "billing" && <BillingPage apiKey={auth.access_token} />}
    </WorkspaceShell>
  );
}

export function AdminWorkspace({
  auth,
  logout,
  page,
  onNavigate,
}: AdminWorkspaceProps) {
  useArrowNavigation();

  let content: ReactNode;
  if (page === "pricing") {
    content = <PricingAdminPage apiKey={auth.access_token} />;
  } else if (page === "model-runtimes") {
    content = <ModelRuntimesPage apiKey={auth.access_token} />;
  } else {
    content = <AdminCreditsPage apiKey={auth.access_token} />;
  }

  return (
    <WorkspaceShell
      page={page}
      onNavigate={onNavigate}
      logout={logout}
      admin
    >
      {content}
    </WorkspaceShell>
  );
}

import { BalanceSummary } from "../features/billing/BalanceSummary";
import { useBalance } from "../features/billing/useBalance";
import { Intro, PanelTitle } from "../shared/components/PagePrimitives";
import type { WorkspacePage } from "./workspace/types";

export function OverviewPage({ apiKey, onNavigate }: { apiKey: string; onNavigate: (page: WorkspacePage) => void }) {
  const { balance, error } = useBalance(apiKey);
  return <>
    <Intro eyebrow="Workspace overview" copy="Manage model access, application keys and your euro balance in one place." />
    <div className="dashboard-grid overview-grid">
      <BalanceSummary balance={balance} />
      <section className="panel overview-action"><PanelTitle title="Model access" /><p className="muted">Review available deployments and try a model with the workspace trial allowance.</p><button className="outline-button" onClick={() => onNavigate("deployments")}>View deployments <span>↗</span></button></section>
      <section className="panel overview-action"><PanelTitle title="Developer access" /><p className="muted">Create private application keys, set their lifetime and revoke access.</p><button className="outline-button" onClick={() => onNavigate("api-keys")}>Manage API keys <span>↗</span></button></section>
      <section className="panel overview-action"><PanelTitle title="Usage" /><p className="muted">Review token usage and inference costs by model and date.</p><button className="outline-button" onClick={() => onNavigate("usage")}>View usage <span>↗</span></button></section>
      <section className="panel overview-action"><PanelTitle title="Billing" /><p className="muted">Review your balance and recent billing activity.</p><button className="outline-button" onClick={() => onNavigate("billing")}>View billing <span>↗</span></button></section>
    </div>
    {error && <p className="error">{error}</p>}
  </>;
}

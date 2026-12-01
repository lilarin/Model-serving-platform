import type { Deployment } from "./types";
import { PanelTitle } from "../../shared/components/PagePrimitives";

export function DeploymentCatalog({ deployments, selectedId, onSelect }: {
  deployments: Deployment[];
  selectedId: string;
  onSelect: (deploymentId: string) => void;
}) {
  return <section className="panel deployments-page-panel"><PanelTitle title="Available deployments" />{deployments.length ? <div className="deployment-list">{deployments.map((deployment) => <button type="button" className={`deployment ${selectedId === deployment.deployment_id ? "selected" : ""}`} aria-pressed={selectedId === deployment.deployment_id} key={deployment.deployment_id} onClick={() => onSelect(deployment.deployment_id)}><span><strong>{deployment.name}</strong><small>model revision {deployment.model_version_id.slice(0, 8)}</small></span><span className="deployment-meta"><span>up to {deployment.generation_limits.max_output_tokens.toLocaleString()} output tokens</span><span>{deployment.capabilities.temperature ? `temperature up to ${deployment.generation_limits.max_temperature}` : "fixed sampling"}</span></span></button>)}</div> : <div className="empty-state"><strong>No models are ready</strong><p>Models appear here when an administrator enables a deployment and its runtime is ready. Published prices alone do not make a model available.</p></div>}</section>;
}

import { DeploymentCatalog } from "../features/deployments/DeploymentCatalog";
import { useDeploymentSelection } from "../features/deployments/useDeploymentSelection";
import { TrialPlayground } from "../features/inference/TrialPlayground";
import { Intro } from "../shared/components/PagePrimitives";

export function DeploymentsPage({ apiKey }: { apiKey: string }) {
  const { deployments, selected, selectedId, setSelectedId, error } = useDeploymentSelection(apiKey);

  return <>
    <Intro eyebrow="Model access" copy="Choose a model deployment and try it with a non-billable workspace trial request." />
    <DeploymentCatalog deployments={deployments} selectedId={selectedId} onSelect={setSelectedId} />
    {selected && <TrialPlayground
      key={selected.deployment_id}
      apiKey={apiKey}
      deploymentId={selected.deployment_id}
      deploymentName={selected.name}
      maxInputCharacters={selected.generation_limits.max_input_characters}
      defaultOutputTokens={selected.generation_defaults.max_output_tokens}
      maxOutputTokens={selected.generation_limits.max_output_tokens}
      defaultTemperature={selected.generation_defaults.temperature}
      supportsTemperature={selected.capabilities.temperature}
      maxTemperature={selected.generation_limits.max_temperature}
    />}
    {error && <p className="error">{error}</p>}
  </>;
}

import { apiClient, authHeaders } from "../../../shared/api/client";
import type { AdminDeploymentPrice, DeploymentRate } from "./types";

export async function getDeploymentPrices(apiKey: string): Promise<AdminDeploymentPrice[]> {
  const [deploymentResult, ratesResult] = await Promise.all([
    apiClient.GET("/api/v1/admin/deployments", { headers: authHeaders(apiKey) }),
    apiClient.GET("/api/v1/admin/rates", { headers: authHeaders(apiKey) }),
  ]);
  if (deploymentResult.error || ratesResult.error) {
    throw new Error("Failed to load deployment prices");
  }
  const ratesByDeployment = new Map(
    ratesResult.data.map((rate) => [rate.deployment_id, rate]),
  );
  return deploymentResult.data.map((deployment) => {
    const rate = ratesByDeployment.get(deployment.deployment_id);
    return {
      deployment_id: deployment.deployment_id,
      deployment_name: deployment.name,
      is_public: deployment.is_public,
      is_configured: rate !== undefined,
      input_eur_per_million: rate?.input_eur_per_million ?? "0",
      output_eur_per_million: rate?.output_eur_per_million ?? "0",
    };
  });
}

export async function setDeploymentPrice(apiKey: string, deploymentId: string, inputRate: string, outputRate: string): Promise<DeploymentRate> {
  const result = await apiClient.PUT("/api/v1/admin/deployments/{deployment_id}/rate", {
    params: { path: { deployment_id: deploymentId } }, headers: authHeaders(apiKey),
    body: { input_eur_per_million: inputRate, output_eur_per_million: outputRate },
  });
  if (result.error) throw new Error("Failed to save deployment prices");
  return {
    deployment_id: result.data.deployment_id,
    input_eur_per_million: result.data.input_eur_per_million,
    output_eur_per_million: result.data.output_eur_per_million,
    updated_at: result.data.updated_at,
  };
}


import { apiClient, authHeaders } from "../../../shared/api/client";
import type { AdminModelRuntime, AdminModelRuntimes } from "./types";

export async function getModelRuntimes(apiKey: string): Promise<AdminModelRuntimes> {
  const result = await apiClient.GET("/api/v1/admin/model-runtimes", { headers: authHeaders(apiKey) });
  if (result.error) throw new Error("Failed to load model runtimes");
  return result.data;
}

export async function configureModelRuntime(apiKey: string, deploymentId: string, enabled: boolean, replicas: number, gpuMemoryGib: number): Promise<AdminModelRuntime> {
  const result = await apiClient.PUT("/api/v1/admin/deployments/{deployment_id}/runtime", {
    params: { path: { deployment_id: deploymentId } },
    headers: authHeaders(apiKey),
    body: { enabled, replicas, gpu_memory_gib: gpuMemoryGib },
  });
  if (result.error) {
    const detail = "detail" in result.error ? result.error.detail : undefined;
    throw new Error(typeof detail === "string" ? detail : "Failed to configure model runtime");
  }
  return result.data;
}


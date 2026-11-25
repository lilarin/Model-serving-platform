import { apiClient, authHeaders } from "../../shared/api/client";
import type { Page } from "../../shared/api/types";
import type { Deployment, OpenAIModel } from "./types";

export async function getDeployments(apiKey: string): Promise<Page<Deployment>> {
  const result = await apiClient.GET("/api/v1/deployments", {
    params: { query: { page: 1, limit: 20 } }, headers: authHeaders(apiKey),
  });
  if (result.error) throw new Error("Failed to load deployments");
  return result.data;
}

export async function getOpenAIModels(apiKey: string): Promise<OpenAIModel[]> {
  const result = await apiClient.GET("/v1/models", {
    params: { header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load provider models");
  return result.data.data;
}


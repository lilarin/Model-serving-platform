import { apiClient, authHeaders } from "../../shared/api/client";
import type { ApiKeyCreated, ApiKeyView } from "./types";

export async function getApiKeys(apiKey: string): Promise<ApiKeyView[]> {
  const result = await apiClient.GET("/api/v1/api-keys", { headers: authHeaders(apiKey) });
  if (result.error) throw new Error("Failed to load API keys");
  return result.data;
}

export async function createApiKey(apiKey: string, expiresInDays = 365): Promise<ApiKeyCreated> {
  const result = await apiClient.POST("/api/v1/api-keys", {
    headers: authHeaders(apiKey), body: { expires_in_days: expiresInDays },
  });
  if (result.error) throw new Error("Failed to create API key");
  return result.data;
}

export async function revokeApiKey(apiKey: string, keyId: string): Promise<void> {
  const result = await apiClient.DELETE("/api/v1/api-keys/{key_id}", {
    params: { path: { key_id: keyId } }, headers: authHeaders(apiKey),
  });
  if (result.error) throw new Error("Failed to revoke API key");
}


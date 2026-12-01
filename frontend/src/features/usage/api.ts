import { apiClient, authHeaders } from "../../shared/api/client";
import type { Page } from "../../shared/api/types";
import type { DailyUsage, UsageCostReport, UsageDeployment, UsageRequest } from "./types";

export async function getUsageDaily(apiKey: string, days: number): Promise<DailyUsage[]> {
  const result = await apiClient.GET("/api/v1/usage/daily", { params: { query: { days }, header: authHeaders(apiKey) } });
  if (result.error) throw new Error("Failed to load daily usage");
  return result.data;
}

export async function getUsageModels(apiKey: string): Promise<UsageDeployment[]> {
  const result = await apiClient.GET("/api/v1/usage/models", { params: { header: authHeaders(apiKey) } });
  if (result.error) throw new Error("Failed to load usage models");
  return result.data;
}

export async function getUsageCosts(apiKey: string, startDate: string, endDate: string, deploymentIds: string[]): Promise<UsageCostReport> {
  const result = await apiClient.GET("/api/v1/usage/costs", {
    params: { query: { start_date: startDate, end_date: endDate, deployment_id: deploymentIds }, header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load usage costs");
  return result.data;
}

export async function getUsageRequests(
  apiKey: string,
  page: number,
  limit: number,
  startDate: string,
  endDate: string,
  deploymentIds: string[],
): Promise<Page<UsageRequest>> {
  const result = await apiClient.GET("/api/v1/usage/requests", {
    params: { query: { page, limit, start_date: startDate, end_date: endDate, deployment_id: deploymentIds }, header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load requests");
  return result.data;
}

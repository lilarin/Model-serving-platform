import { apiFetch, authHeaders } from "../../shared/api/client";
import type { Page } from "../../shared/api/types";
import type { DailyUsage, UsageCostReport, UsageDeployment, UsageRequest } from "./types";

export async function getUsageDaily(apiKey: string, days: number): Promise<DailyUsage[]> {
  return billingUsage<DailyUsage[]>(apiKey, "/daily", { days: String(days) });
}

export async function getUsageModels(apiKey: string): Promise<UsageDeployment[]> {
  return billingUsage<UsageDeployment[]>(apiKey, "/models");
}

export async function getUsageCosts(apiKey: string, startDate: string, endDate: string, deploymentIds: string[]): Promise<UsageCostReport> {
  return billingUsage<UsageCostReport>(apiKey, "/costs", { start_date: startDate, end_date: endDate, deployment_id: deploymentIds });
}

export async function getUsageRequests(
  apiKey: string,
  page: number,
  limit: number,
  startDate: string,
  endDate: string,
  deploymentIds: string[],
): Promise<Page<UsageRequest>> {
  return billingUsage<Page<UsageRequest>>(apiKey, "/requests", {
    page: String(page), limit: String(limit), start_date: startDate, end_date: endDate, deployment_id: deploymentIds,
  });
}

async function billingUsage<T>(apiKey: string, resource: string, parameters: Record<string, string | string[]> = {}): Promise<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(parameters)) {
    for (const entry of Array.isArray(value) ? value : [value]) query.append(key, entry);
  }
  const suffix = query.size ? `?${query}` : "";
  const response = await apiFetch(`/api/v1/billing/usage${resource}${suffix}`, { headers: authHeaders(apiKey) });
  if (!response.ok) throw new Error(`Failed to load billing usage${resource}`);
  return response.json();
}

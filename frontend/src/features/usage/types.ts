import type { components } from "../../generated/api";
export type UsageRequest = {
  task_id: string;
  deployment_id: string;
  deployment_name: string | null;
  accepted_at: string;
  status: string;
  input_tokens: number;
  output_tokens: number;
  charged_eur: string;
};
export type UsageDeployment = components["schemas"]["UsageDeployment"];
export type UsageCostReport = components["schemas"]["UsageCostReport"];
export type DailyUsage = components["schemas"]["DailyUsage"];

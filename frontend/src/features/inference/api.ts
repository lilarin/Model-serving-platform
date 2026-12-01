import { apiClient, authHeaders } from "../../shared/api/client";
import type { components } from "../../generated/api";
import type { Page } from "../../shared/api/types";
import type { Task, TaskView, UsageRequest } from "./types";

export async function createTrialTask(apiKey: string, deploymentId: string, text: string, maxOutputTokens: number, temperature: number): Promise<components["schemas"]["TaskAccepted"]> {
  const result = await apiClient.POST("/api/v1/tasks/try", {
    params: { header: authHeaders(apiKey) },
    body: { deployment_id: deploymentId, input: { kind: "text", text }, generation: { max_output_tokens: maxOutputTokens, temperature }, adapter: { kind: "none" } },
  });
  if (result.error) {
    const detail = (result.error as { detail?: unknown }).detail;
    throw new Error(typeof detail === "string" ? detail : "Trial request could not be started");
  }
  return result.data;
}

export async function createTask(
  apiKey: string,
  deploymentId: string,
  text: string,
  maxOutputTokens: number,
  temperature: number,
): Promise<components["schemas"]["TaskAccepted"]> {
  const result = await apiClient.POST("/api/v1/tasks", {
    params: { header: authHeaders(apiKey) },
    body: {
      deployment_id: deploymentId,
      input: { kind: "text", text },
      generation: { max_output_tokens: maxOutputTokens, temperature },
      adapter: { kind: "none" },
    },
  });
  if (result.error) throw new Error("Failed to create task");
  return result.data;
}

export async function getTaskHistory(apiKey: string): Promise<Page<TaskView>> {
  const result = await apiClient.GET("/api/v1/tasks", {
    params: { query: { page: 1, limit: 20 }, header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load request history");
  return result.data;
}

export async function getTask(apiKey: string, taskId: string): Promise<Task> {
  const result = await apiClient.GET("/api/v1/tasks/{task_id}", {
    params: { path: { task_id: taskId }, header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load task");
  return result.data;
}

export async function getTaskResult(apiKey: string, taskId: string): Promise<components["schemas"]["TaskResultResponse"]> {
  const result = await apiClient.GET("/api/v1/tasks/{task_id}/result", {
    params: { path: { task_id: taskId }, header: authHeaders(apiKey) },
  });
  if (result.error) throw new Error("Failed to load request result");
  return result.data;
}

export async function getUsageRequest(apiKey: string, taskId: string): Promise<UsageRequest> {
  const result = await apiClient.GET("/api/v1/usage/requests/{task_id}", { params: { path: { task_id: taskId }, header: authHeaders(apiKey) } });
  if (result.error) throw new Error("Failed to load request details");
  return result.data;
}

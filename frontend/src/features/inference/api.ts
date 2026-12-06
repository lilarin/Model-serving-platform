import { apiFetch, authHeaders } from "../../shared/api/client";

export type TrialInferenceResult = {
  task_id: string;
  output: string;
  input_tokens: number;
  output_tokens: number;
  completed_at: string;
};

export async function createTrialTask(apiKey: string, deploymentId: string, text: string, maxOutputTokens: number, temperature: number): Promise<TrialInferenceResult> {
  const response = await apiFetch("/api/v1/tasks/try", {
    method: "POST",
    headers: { ...authHeaders(apiKey), "content-type": "application/json" },
    body: JSON.stringify({
      deployment_id: deploymentId,
      input: { kind: "text", text },
      generation: { max_output_tokens: maxOutputTokens, temperature },
      adapter: { kind: "none" },
    }),
  });
  if (!response.ok) {
    const body = (await response.json()) as { detail?: unknown; error?: unknown };
    const message = body.detail ?? body.error;
    throw new Error(typeof message === "string" ? message : "Trial request could not be started");
  }
  return response.json();
}

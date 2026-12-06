import createClient from "openapi-fetch";
import type { paths } from "../../generated/api";

export const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "";
export const apiClient = createClient<paths>({ baseUrl: apiBaseUrl });
apiClient.use({
  onResponse({ request, response }) {
    if (response.status === 401 && request.headers.has("authorization")) {
      window.dispatchEvent(new Event("platform:unauthorized"));
    }
  },
});

export async function apiFetch(path: string, init: RequestInit): Promise<Response> {
  const response = await fetch(`${apiBaseUrl}${path}`, init);
  if (response.status === 401 && new Headers(init.headers).has("authorization")) {
    window.dispatchEvent(new Event("platform:unauthorized"));
  }
  return response;
}

export function authHeaders(apiKey: string): { authorization: string } {
  return { authorization: `Bearer ${apiKey}` };
}

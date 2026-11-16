import createClient from "openapi-fetch";
import type { paths } from "../../generated/api";

export const apiClient = createClient<paths>({ baseUrl: import.meta.env.VITE_API_BASE_URL });
apiClient.use({
  onResponse({ request, response }) {
    if (response.status === 401 && request.headers.has("authorization")) {
      window.dispatchEvent(new Event("platform:unauthorized"));
    }
  },
});

export function authHeaders(apiKey: string): { authorization: string } {
  return { authorization: `Bearer ${apiKey}` };
}

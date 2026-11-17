export const PUBLIC_PATHS = {
  landing: "/",
  docs: "/docs",
  pricing: "/pricing",
  auth: "/login",
} as const;

export const WORKSPACE_PATHS = {
  overview: "/workspace",
  deployments: "/workspace/deployments",
  "api-keys": "/workspace/api-keys",
  usage: "/workspace/usage",
  billing: "/workspace/billing",
  pricing: "/workspace/pricing",
  "model-runtimes": "/workspace/model-runtimes",
} as const;

export type WorkspacePage = "overview" | "deployments" | "api-keys" | "usage" | "billing" | "pricing" | "model-runtimes";

export type UserWorkspacePage = Exclude<WorkspacePage, "pricing" | "model-runtimes">;

export type AdminWorkspacePage = Exclude<
  WorkspacePage,
  "deployments" | "api-keys" | "usage" | "billing"
>;

import type { WorkspacePage } from "../pages/workspace/types";
import { PUBLIC_PATHS, WORKSPACE_PATHS } from "../shared/lib/route-paths";

export type View = "landing" | "docs" | "pricing" | "auth" | "workspace";

export type Route = { pathname: string; view: View; workspacePage?: WorkspacePage };

const routes: Route[] = [
  { pathname: PUBLIC_PATHS.landing, view: "landing" },
  { pathname: PUBLIC_PATHS.docs, view: "docs" },
  { pathname: PUBLIC_PATHS.pricing, view: "pricing" },
  { pathname: PUBLIC_PATHS.auth, view: "auth" },
  ...Object.entries(WORKSPACE_PATHS).map(([workspacePage, pathname]) => ({
    pathname,
    view: "workspace" as const,
    workspacePage: workspacePage as WorkspacePage,
  })),
];

const landingRoute = routes[0]!;

export function resolveRoute(pathname: string): Route {
  return routes.find((route) => route.pathname === pathname) ?? landingRoute;
}

export function routePathForView(view: Exclude<View, "workspace">): string {
  return PUBLIC_PATHS[view];
}

export function isKnownRoute(pathname: string): boolean {
  return routes.some((route) => route.pathname === pathname);
}

export function workspacePath(page: WorkspacePage): string {
  return WORKSPACE_PATHS[page];
}

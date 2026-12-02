import { useCallback, useEffect, useState } from "react";
import { loadDocsPage } from "../pages/DocsPage";
import type { WorkspacePage } from "../pages/workspace/types";
import { isKnownRoute, resolveRoute, routePathForView, workspacePath, type View } from "./routes";

export function useAppNavigation() {
  const [route, setRoute] = useState(() => resolveRoute(window.location.pathname));

  const showView = useCallback((next: View) => {
    const commit = () => {
      if (resolveRoute(window.location.pathname).view !== next) return;
      window.scrollTo({ top: 0, behavior: "instant" });
      setRoute(resolveRoute(window.location.pathname));
    };

    if (next === "docs") void loadDocsPage().then(commit, commit);
    else commit();
  }, []);

  const handlePopState = useCallback(() => {
    window.scrollTo({ top: 0, behavior: "auto" });
    showView(resolveRoute(window.location.pathname).view);
  }, [showView]);

  const navigate = useCallback((next: Exclude<View, "workspace">, replace = false) => {
    const path = routePathForView(next);
    if (replace) window.history.replaceState({}, "", path);
    else window.history.pushState({}, "", path);
    window.scrollTo({ top: 0, behavior: "auto" });
    showView(next);
  }, [showView]);

  const navigateWorkspace = useCallback((page: WorkspacePage, replace = false) => {
    const path = workspacePath(page);
    if (replace) window.history.replaceState({}, "", path);
    else window.history.pushState({}, "", path);
    window.scrollTo({ top: 0, behavior: "auto" });
    setRoute(resolveRoute(path));
  }, []);

  const showLogin = useCallback(() => {
    const path = routePathForView("auth");
    window.history.replaceState({}, "", path);
    setRoute(resolveRoute(path));
  }, []);

  useEffect(() => {
    const onLinkClick = (event: MouseEvent) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element ? event.target.closest("a") : null;
      if (!link || link.target || link.hasAttribute("download")) return;
      const url = new URL(link.href);
      if (url.origin !== window.location.origin || url.hash) return;
      if (!isKnownRoute(url.pathname)) return;
      event.preventDefault();
      window.history.pushState({}, "", url.pathname);
      handlePopState();
    };

    window.addEventListener("popstate", handlePopState);
    document.addEventListener("click", onLinkClick);
    return () => {
      window.removeEventListener("popstate", handlePopState);
      document.removeEventListener("click", onLinkClick);
    };
  }, [handlePopState]);

  return { route, navigate, navigateWorkspace, showLogin };
}

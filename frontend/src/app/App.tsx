import type { Auth } from "../shared/types/auth";
import { AuthPage } from "../pages/AuthPage";
import { DocsPage } from "../pages/DocsPage";
import { LandingPage } from "../pages/LandingPage";
import { PricingPage } from "../pages/PricingPage";
import { AdminWorkspace, UserWorkspace } from "../pages/WorkspacePage";
import { useAuthSession } from "./useAuthSession";
import { useAppNavigation } from "./useAppNavigation";

export function App() {
  const navigation = useAppNavigation();
  const session = useAuthSession(navigation.showLogin);
  const { route } = navigation;
  const workspace = route.workspacePage ?? "overview";

  const done = (next: Auth) => {
    session.completeLogin(next);
    navigation.navigateWorkspace("overview", true);
  };
  const logout = () => {
    session.logout();
    navigation.navigate("landing");
  };

  if (route.view === "workspace") {
    if (!session.auth) {
      return (
        <AuthPage
          mode="login"
          setMode={session.setMode}
          done={done}
          home={() => navigation.navigate("landing")}
          openDocs={() => navigation.navigate("docs")}
        />
      );
    }

    if (session.auth.role === "admin") {
      const adminPage =
        workspace === "pricing" || workspace === "model-runtimes"
          ? workspace
          : "overview";
      return (
        <AdminWorkspace
          auth={session.auth}
          page={adminPage}
          onNavigate={navigation.navigateWorkspace}
          logout={logout}
        />
      );
    }

    if (workspace === "pricing") {
      return <PricingPage authenticated logout={logout} />;
    }

    return (
      <UserWorkspace
        auth={session.auth}
        page={workspace === "model-runtimes" ? "overview" : workspace}
        onNavigate={navigation.navigateWorkspace}
        logout={logout}
      />
    );
  }

  if (route.view === "auth") {
    return (
      <AuthPage
        mode={session.mode}
        setMode={session.setMode}
        done={done}
        home={() => navigation.navigate("landing")}
        openDocs={() => navigation.navigate("docs")}
        authenticated={Boolean(session.auth)}
        {...(session.auth ? { logout } : {})}
      />
    );
  }

  if (route.view === "docs") {
    return (
      <DocsPage
        home={() => navigation.navigate("landing")}
        workspace={() => navigation.navigateWorkspace("overview")}
        authenticated={Boolean(session.auth)}
        {...(session.auth ? { logout } : {})}
      />
    );
  }

  if (route.view === "pricing") {
    return (
      <PricingPage
        authenticated={Boolean(session.auth)}
        {...(session.auth ? { logout } : {})}
      />
    );
  }

  return (
    <LandingPage
      enter={() => navigation.navigate("auth")}
      openDocs={() => navigation.navigate("docs")}
      workspace={session.auth ? () => navigation.navigateWorkspace("overview") : undefined}
      authenticated={Boolean(session.auth)}
      {...(session.auth ? { logout } : {})}
    />
  );
}

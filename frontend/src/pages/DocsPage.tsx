import { useEffect, useState } from "react";
import { SiteFooter } from "../shared/components/SiteFooter";
import { SiteHeader } from "../shared/components/SiteHeader";
import { Spinner } from "../shared/components/Spinner";
import { useScrollReveal } from "../shared/hooks/useScrollReveal";
import { cachedDocs, loadDocs, type DocsData } from "../features/docs/docsData";
import { DocsContent } from "../features/docs/components/DocsContent";
import { DocsNavigation } from "../features/docs/components/DocsNavigation";
import { useDocsArrowNavigation } from "../features/docs/useDocsArrowNavigation";
import { docsAnchorTop } from "../features/docs/scroll";

export const loadDocsPage = loadDocs;

export type DocsPageProps = {
  home: () => void;
  workspace: () => void;
  authenticated: boolean;
  logout?: () => void;
};

export function DocsPage({
  home,
  workspace,
  authenticated,
  logout,
}: DocsPageProps) {
  useDocsArrowNavigation();

  const [docsData, setDocsData] = useState<DocsData | undefined>(() => cachedDocs());
  const [error, setError] = useState("");
  const docs = docsData?.[0];
  const openApi = docsData?.[1];

  useScrollReveal(".docs-card, .api-operation, .docs-stack", Boolean(docsData));

  useEffect(() => {
    void loadDocs()
      .then(setDocsData)
      .catch((reason: unknown) => setError(String(reason)));
  }, []);

  const scrollTo = (id: string) => {
    const section = document.getElementById(id);
    if (!section) return;

    section.classList.add("is-visible");
    window.scrollTo({ top: docsAnchorTop(section), behavior: "smooth" });
  };

  return (
    <div className="docs-page">
      <SiteHeader
        home={home}
        docs
        workspace={workspace}
        authenticated={authenticated}
        {...(authenticated && logout ? { logout } : {})}
      />
      {error ? (
        <p className="error docs-error">{error}</p>
      ) : !docs || !openApi ? (
        <div className="docs-layout docs-pending" aria-busy="true">
          <aside aria-hidden="true" />
          <main className="docs-content">
            <div className="shared-loading">
              <Spinner label="Loading documentation" size="large" />
            </div>
          </main>
        </div>
      ) : (
        <div className="docs-layout">
          <aside className="docs-sidebar">
            <DocsNavigation docs={docs} scrollTo={scrollTo} />
          </aside>
          <main className="docs-content">
            <DocsContent docs={docs} openApi={openApi} />
          </main>
        </div>
      )}
      <SiteFooter />
    </div>
  );
}

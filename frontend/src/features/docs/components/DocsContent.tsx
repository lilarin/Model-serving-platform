import { ApiReference } from "./ApiReference";
import { DocsCodeBlockView, DocsSectionView } from "./DocsSectionView";
import type { DocsDocument, OpenApiDocument } from "../types";

type DocsContentProps = {
  docs: DocsDocument;
  openApi: OpenApiDocument;
};

export function DocsContent({ docs, openApi }: DocsContentProps) {
  const integrationSection = docs.sections.find(
    (section) => section.id === "integrate",
  );

  return (
    <>
      <section id="overview" className="docs-hero">
        <p className="eyebrow">{docs.eyebrow}</p>
        <h1>{docs.title}</h1>
        <p>{docs.intro}</p>
      </section>

      <section id="capabilities" className="docs-capabilities">
        <p className="eyebrow">01 / Platform capabilities</p>
        <h2>What the platform gives you</h2>
        <div className="docs-card-grid">
          {docs.capabilities.map((card) => (
            <article className="docs-card" key={card.title}>
              <strong>{card.title}</strong>
              <p>{card.body}</p>
            </article>
          ))}
        </div>
      </section>

      {docs.sections
        .filter((section) => section.id !== "integrate")
        .map((section) => (
          <DocsSectionView key={section.id} section={section} />
        ))}

      <ApiReference spec={openApi} />

      {integrationSection && (
        <section id="integrate" className="docs-section">
          <div className="docs-section-copy">
            <p className="eyebrow">{integrationSection.eyebrow}</p>
            <h2>{integrationSection.title}</h2>
            <p>{integrationSection.body}</p>
          </div>
          {docs.quickstart.code && (
            <DocsCodeBlockView code={docs.quickstart.code} />
          )}
          {integrationSection.code && (
            <DocsCodeBlockView code={integrationSection.code} />
          )}
        </section>
      )}

      <section className="docs-stack">
        <div>
          <p className="eyebrow">Supported languages</p>
          <div className="stack-list">
            {docs.languages.map((language) => (
              <span key={language}>{language}</span>
            ))}
          </div>
        </div>
        <div>
          <p className="eyebrow">Frameworks and libraries</p>
          <div className="stack-list">
            {docs.frameworks.map((framework) => (
              <span key={framework}>{framework}</span>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}

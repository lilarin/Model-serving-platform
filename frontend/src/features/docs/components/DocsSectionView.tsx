import { CopyButton } from "../../../shared/components/CopyButton";
import type { DocsDocument } from "../types";

export function DocsCodeBlockView({
  code,
}: {
  code: NonNullable<DocsDocument["quickstart"]["code"]>;
}) {
  return (
    <pre className="docs-code">
      <div>
        <span>{code.language}</span>
        <CopyButton value={code.content} label="Copy code" />
      </div>
      <code>{code.content}</code>
    </pre>
  );
}

export function DocsSectionView({
  section,
}: {
  section: DocsDocument["quickstart"];
}) {
  return (
    <section id={section.id} className="docs-section">
      <div className="docs-section-copy">
        <p className="eyebrow">{section.eyebrow}</p>
        <h2>{section.title}</h2>
        <p>{section.body}</p>
      </div>
      {section.code && <DocsCodeBlockView code={section.code} />}
      {section.cards.length > 0 && (
        <div className="docs-card-grid">
          {section.cards.map((card) => (
            <article className="docs-card" key={card.title}>
              <strong>{card.title}</strong>
              <p>{card.body}</p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

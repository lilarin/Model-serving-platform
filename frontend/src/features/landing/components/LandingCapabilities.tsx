import type { LandingContent } from "../types";

type LandingCapabilitiesProps = {
  docs: LandingContent | null;
};

export function LandingCapabilities({ docs }: LandingCapabilitiesProps) {
  return (
    <section id="platform" className="feature-grid">
      <div className="feature-intro">
        <p className="eyebrow">One platform / many paths</p>
        <h2>Select and serve models without stitching the runtime yourself.</h2>
        <p>
          Give provider teams one control plane for published models, managed
          inference and euro-based usage tracking.
        </p>
      </div>
      {docs?.capabilities.map((capability, index) => (
        <article className="feature-card" key={capability.title}>
          <span>{String(index + 1).padStart(2, "0")}</span>
          <strong>{capability.title}</strong>
          <p>{capability.body}</p>
        </article>
      ))}
      <div className="feature-stack">
        <p className="eyebrow">Bring your stack</p>
        <div className="feature-stack-list">
          {docs?.languages.map((language) => (
            <span key={language}>{language}</span>
          ))}
          {docs?.frameworks.map((framework) => (
            <span key={framework}>{framework}</span>
          ))}
        </div>
      </div>
    </section>
  );
}

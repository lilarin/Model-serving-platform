import type { LandingContent } from "../types";

type LandingStoryProps = {
  docs: LandingContent | null;
};

export function LandingStory({ docs }: LandingStoryProps) {
  return (
    <section id="story" className="home-story">
      <div className="home-story-intro">
        <p className="eyebrow">From artifact to API</p>
        <h2>Everything your model needs before it meets production.</h2>
        <p>
          Keep the model lifecycle visible: choose a version, publish a repeatable
          revision and let applications call the same stable interface.
        </p>
      </div>
      <div className="home-story-list">
        {docs?.sections.slice(0, 3).map((section, index) => (
          <article key={section.id}>
            <span>{String(index + 1).padStart(2, "0")}</span>
            <div>
              <strong>{section.title}</strong>
              <p>{section.body}</p>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

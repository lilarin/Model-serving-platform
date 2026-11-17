type LandingHeroProps = {
  enter: () => void;
  workspace?: (() => void) | undefined;
};

export function LandingHero({ enter, workspace }: LandingHeroProps) {
  return (
    <section className="hero">
      <div className="hero-copy">
        <p className="eyebrow">The model serving control plane</p>
        <h1>
          Your models.
          <br />
          <em>One runtime.</em>
        </h1>
        <p className="hero-lede">
          Move from an approved model to dependable production inference without
          rebuilding your stack. Govern versions, data, access and token spend
          behind one OpenAI-compatible endpoint.
        </p>
        <button className="lime-button" onClick={workspace ?? enter}>
          Enter the platform <span>↗</span>
        </button>
      </div>
      <div className="hero-console">
        <div className="console-top">
          <span>BUILT FOR MODEL TEAMS</span>
          <i>●</i>
        </div>
        <div className="console-line">
          <small>MODEL CONTROL</small>
          <strong>Versions you can trust</strong>
          <span className="tag">VERSIONED</span>
        </div>
        <div className="console-line">
          <small>REQUEST FLOW</small>
          <strong>One endpoint, balanced traffic</strong>
          <span className="trace-mini">
            <b />
            <b />
            <b />
            <b />
            <b />
          </span>
        </div>
        <div className="console-line">
          <small>SPEND CONTROL</small>
          <strong>Track every token in EUR</strong>
          <span className="tag">VISIBLE</span>
        </div>
        <div className="console-foot">
          publish once → route requests → track usage
        </div>
      </div>
    </section>
  );
}

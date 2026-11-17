export function Intro({ eyebrow, copy }: { eyebrow: string; copy?: string }) {
  return <section className="intro"><div><p className="eyebrow">{eyebrow}</p>{copy && <p className="intro-copy">{copy}</p>}</div></section>;
}

export function PanelTitle({ title }: { title: string }) {
  return <div className="panel-heading"><h2>{title}</h2></div>;
}

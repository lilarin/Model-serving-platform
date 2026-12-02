import { useEffect, useState } from "react";
import { loadDocsDocument } from "../features/docs/docsData";
import { LandingExperience, type LandingExperienceProps } from "./LandingExperience";
import type { LandingContent } from "../features/landing/types";

type LandingPageProps = Omit<LandingExperienceProps, "docs">;

export function LandingPage(props: LandingPageProps) {
  const [docs, setDocs] = useState<LandingContent | null>(null);
  useEffect(() => {
    void loadDocsDocument().then(({ capabilities, languages, frameworks, sections }) => {
      setDocs({ capabilities, languages, frameworks, sections: sections.map(({ id, title, body }) => ({ id, title, body })) });
    }).catch(() => setDocs(null));
  }, []);
  return <LandingExperience {...props} docs={docs} />;
}

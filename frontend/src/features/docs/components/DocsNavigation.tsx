import { useEffect, useState } from "react";
import { docsNavigationMarkerTop, docsSectionContentTop } from "../scroll";
import type { DocsDocument } from "../types";

type DocsNavigationProps = {
  docs: DocsDocument;
  scrollTo: (id: string) => void;
};

export function DocsNavigation({ docs, scrollTo }: DocsNavigationProps) {
  const [activeId, setActiveId] = useState("overview");

  useEffect(() => {
    const onScroll = () => {
      const sections = Array.from(
        document.querySelectorAll<HTMLElement>(
          ".docs-content > section:not(.docs-stack)",
        ),
      );
      const marker = docsNavigationMarkerTop();
      const currentId = sections.reduce(
        (selected, section) =>
          docsSectionContentTop(section) <= marker ? section.id : selected,
        "overview",
      );

      setActiveId(currentId);
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const groups = Array.from(new Set(docs.navigation.map((item) => item.group)));

  return (
    <>
      {groups.map((group) => (
        <div className="docs-nav-group" key={group}>
          <strong>{group}</strong>
          {docs.navigation
            .filter((item) => item.group === group)
            .map((item) => (
              <button
                className={item.id === activeId ? "active" : ""}
                key={item.id}
                onClick={(event) => {
                  event.currentTarget.blur();
                  scrollTo(item.id);
                }}
              >
                {item.label}
              </button>
            ))}
        </div>
      ))}
    </>
  );
}

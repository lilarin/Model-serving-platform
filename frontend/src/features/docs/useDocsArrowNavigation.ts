import { useEffect } from "react";
import { uniqueSortedPositions } from "../../shared/lib/scroll";
import { docsAnchorTop } from "./scroll";

export function useDocsArrowNavigation() {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!(event.key === "ArrowUp" || event.key === "ArrowDown")) return;
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement || event.target instanceof HTMLSelectElement) return;
      const sections = Array.from(document.querySelectorAll<HTMLElement>(".docs-content > section:not(.docs-stack)"));
      sections.forEach((section) => section.classList.add("is-visible"));
      const positions = uniqueSortedPositions([0, ...sections.map(docsAnchorTop)]);
      const current = window.scrollY;
      const target = event.key === "ArrowUp"
        ? [...positions].reverse().find((position) => position < current - 8) ?? 0
        : positions.find((position) => position > current + 8) ?? positions.at(-1) ?? 0;
      event.preventDefault();
      event.stopPropagation();
      window.scrollTo({ top: target, behavior: "smooth" });
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, []);
}

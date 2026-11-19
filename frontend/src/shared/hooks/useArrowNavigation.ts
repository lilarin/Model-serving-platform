import { useEffect } from "react";
import { sectionScrollTop, uniqueSortedPositions } from "../lib/scroll";

export function useArrowNavigation(selector = "section, .panel, footer", center = true) {
  useEffect(() => {
    const scrollToSection = (direction: 1 | -1) => {
      const positions = uniqueSortedPositions([0, ...Array.from(document.querySelectorAll<HTMLElement>(selector)).map((section) => sectionScrollTop(section, center))]);
      const current = window.scrollY;
      const target = direction === 1
        ? positions.find((position) => position > current + 24) ?? positions.at(-1) ?? 0
        : [...positions].reverse().find((position) => position < current - 24) ?? 0;
      window.scrollTo({ top: target, behavior: "smooth" });
    };
    const cycleObjects = (direction: 1 | -1) => {
      const objects = Array.from(document.querySelectorAll<HTMLElement>("a, button, input, select, [tabindex='0']"));
      if (!objects.length) return;
      const currentIndex = objects.indexOf(document.activeElement as HTMLElement);
      const nextIndex = currentIndex === -1 ? (direction === 1 ? 0 : objects.length - 1) : (currentIndex + direction + objects.length) % objects.length;
      objects[nextIndex]?.focus({ preventScroll: true });
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLElement && ["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName)) return;
      if (event.target instanceof HTMLElement && event.target.closest('[aria-haspopup="listbox"], [role="listbox"]')) return;
      if (event.key === "ArrowUp") { event.preventDefault(); event.stopPropagation(); scrollToSection(-1); }
      if (event.key === "ArrowDown") { event.preventDefault(); event.stopPropagation(); scrollToSection(1); }
      if (event.key === "ArrowLeft") { event.preventDefault(); event.stopPropagation(); cycleObjects(-1); }
      if (event.key === "ArrowRight") { event.preventDefault(); event.stopPropagation(); cycleObjects(1); }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, [center, selector]);
}

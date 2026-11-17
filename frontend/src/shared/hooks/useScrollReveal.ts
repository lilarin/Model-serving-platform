import { useEffect } from "react";

export function useScrollReveal(selector: string, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    const elements = Array.from(document.querySelectorAll<HTMLElement>(selector));
    if (!elements.length) return;
    elements.forEach((element) => element.classList.add("reveal-item"));
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -12%" });
    elements.forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, [enabled, selector]);
}

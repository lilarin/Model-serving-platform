import { useEffect } from "react";

import { SiteFooter } from "../shared/components/SiteFooter";
import { SiteHeader } from "../shared/components/SiteHeader";
import { useScrollReveal } from "../shared/hooks/useScrollReveal";
import { sectionScrollTop } from "../shared/lib/scroll";
import { LandingCapabilities } from "../features/landing/components/LandingCapabilities";
import { LandingHero } from "../features/landing/components/LandingHero";
import { LandingStory } from "../features/landing/components/LandingStory";
import type { LandingContent } from "../features/landing/types";

export type LandingExperienceProps = {
  docs: LandingContent | null;
  enter: () => void;
  openDocs: () => void;
  workspace?: (() => void) | undefined;
  authenticated: boolean;
  logout?: () => void;
};

export function LandingExperience({
  docs,
  enter,
  openDocs,
  workspace,
  authenticated,
  logout,
}: LandingExperienceProps) {
  useScrollReveal(
    ".landing .hero-copy, .landing .hero-console, .landing .feature-intro, .landing .feature-card, .landing .feature-stack, .landing .home-story-intro, .landing .home-story-list article",
    Boolean(docs),
  );

  useEffect(() => {
    const sectionIds = ["platform", "story", "footer"];
    const scrollToSection = (direction: 1 | -1) => {
      const positions = [
        0,
        ...sectionIds.map((id) => {
          const section = document.getElementById(id);
          return section ? sectionScrollTop(section) : 0;
        }),
      ];
      const current = window.scrollY;
      const target =
        direction === 1
          ? positions.find((position) => position > current + 24) ??
            positions.at(-1) ??
            0
          : [...positions]
              .reverse()
              .find((position) => position < current - 24) ?? 0;
      window.scrollTo({ top: target, behavior: "smooth" });
    };

    const cycleObjects = (direction: 1 | -1) => {
      const objects = Array.from(
        document.querySelectorAll<HTMLElement>("a, button, [tabindex='0']"),
      );
      if (!objects.length) return;
      const currentIndex = objects.indexOf(document.activeElement as HTMLElement);
      const nextIndex =
        currentIndex === -1
          ? direction === 1
            ? 0
            : objects.length - 1
          : (currentIndex + direction + objects.length) % objects.length;
      objects[nextIndex]?.focus({ preventScroll: true });
    };

    const onKeyDown = (event: KeyboardEvent) => {
      const tagName =
        event.target instanceof HTMLElement ? event.target.tagName : "";
      if (["INPUT", "TEXTAREA", "SELECT"].includes(tagName)) return;

      const key = event.key.toLowerCase();
      if (event.key === "Enter" && !["BUTTON", "A"].includes(tagName)) enter();
      if (key === "l" || key === "д") enter();
      if (key === "p" || key === "р" || event.key === "ArrowDown") {
        event.preventDefault();
        if (event.key === "ArrowDown") {
          scrollToSection(1);
        } else {
          document
            .getElementById("platform")
            ?.scrollIntoView({ behavior: "smooth" });
        }
      }
      if (event.key === "ArrowUp") {
        event.preventDefault();
        scrollToSection(-1);
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        cycleObjects(-1);
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        cycleObjects(1);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [enter]);

  return (
    <div className="landing">
      <SiteHeader
        openDocs={openDocs}
        enter={enter}
        workspace={workspace}
        authenticated={authenticated}
        {...(authenticated && logout ? { logout } : {})}
      />
      <LandingHero enter={enter} workspace={workspace} />
      <LandingCapabilities docs={docs} />
      <LandingStory docs={docs} />
      <SiteFooter />
    </div>
  );
}

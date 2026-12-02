export function docsAnchorTop(section: HTMLElement) {
  if (section.id === "overview") return 0;
  const sectionRect = section.getBoundingClientRect();
  const eyebrow = section.querySelector<HTMLElement>(".eyebrow");
  const eyebrowOffset = eyebrow ? eyebrow.getBoundingClientRect().top - sectionRect.top : 0;
  return Math.max(0, sectionRect.top + window.scrollY + eyebrowOffset - docsNavigationMarkerTop());
}

export function docsSectionContentTop(section: HTMLElement) {
  return section.querySelector<HTMLElement>(".eyebrow")?.getBoundingClientRect().top ?? section.getBoundingClientRect().top;
}

export function docsNavigationMarkerTop() {
  return document.querySelector<HTMLElement>(".docs-sidebar .docs-nav-group:first-child strong")?.getBoundingClientRect().top ?? 0;
}


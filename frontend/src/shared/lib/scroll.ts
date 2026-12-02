export function sectionScrollTop(section: HTMLElement, center = true) {
  const headerHeight = document.querySelector<HTMLElement>(".site-header")?.offsetHeight ?? 0;
  const sectionTop = section.getBoundingClientRect().top + window.scrollY;
  if (!center) return Math.max(0, sectionTop - headerHeight - 24);
  const availableHeight = Math.max(0, window.innerHeight - headerHeight);
  const centeringOffset = Math.max(0, (availableHeight - section.offsetHeight) / 2);
  return Math.max(0, sectionTop - headerHeight - centeringOffset);
}

export function uniqueSortedPositions(positions: number[]) {
  return positions.filter((position, index, all) => all.indexOf(position) === index).sort((left, right) => left - right);
}

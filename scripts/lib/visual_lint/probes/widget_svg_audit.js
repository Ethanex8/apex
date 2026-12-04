(widget, opts) => {
  const { overflowTolPx, clipTolPx, overlapTolPx, snippetChars } = opts;
  const isSvgHidden = (svg) =>
    Boolean(svg.closest('details:not([open])')) ||
    (typeof svg.checkVisibility === 'function' && !svg.checkVisibility({ visibilityProperty: true }));
  const issues = [];
  const diff = widget.scrollWidth - widget.clientWidth;
  if (diff > overflowTolPx) issues.push(`Widget overflows horizontally by ${diff}px`);

  widget.querySelectorAll('svg').forEach((svg, sIdx) => {
    if (isSvgHidden(svg)) return;
    const sr = svg.getBoundingClientRect();
    if (sr.width <= 0 || sr.height <= 0) {
      issues.push(`SVG[${sIdx}] collapsed to ${sr.width.toFixed(0)}x${sr.height.toFixed(0)}px`);
      return;
    }
    const boxes = [];
    svg.querySelectorAll('text').forEach((node) => {
      const txt = (node.textContent || '').trim();
      if (!txt) return;
      // Check CSS visibility and ancestor group opacity (`<g opacity="0">`) before measuring bounds.
      if (
        typeof node.checkVisibility === 'function' &&
        !node.checkVisibility({ opacityProperty: true, visibilityProperty: true })
      ) {
        return;
      }
      const cs = getComputedStyle(node);
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number.parseFloat(cs.opacity) === 0) return;
      const r = node.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) return;
      const preview = txt.slice(0, snippetChars);
      if (
        r.left < sr.left - clipTolPx ||
        r.top < sr.top - clipTolPx ||
        r.right > sr.right + clipTolPx ||
        r.bottom > sr.bottom + clipTolPx
      ) {
        issues.push(`SVG[${sIdx}] text ('${preview}') clips SVG bounds`);
      }
      boxes.push({ preview, r });
    });
    for (let i = 0; i < boxes.length; i += 1) {
      for (let j = i + 1; j < boxes.length; j += 1) {
        const a = boxes[i].r;
        const b = boxes[j].r;
        const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > overlapTolPx && oy > overlapTolPx) {
          issues.push(`SVG[${sIdx}] text ('${boxes[i].preview}') overlaps ('${boxes[j].preview}')`);
        }
      }
    }
  });
  return issues;
}

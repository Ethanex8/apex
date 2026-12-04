(opts) => {
  const { minDesktopScale, minMobileScale, desktopMinWidth, overflowTolPx, snippetChars } = opts;
  const isSvgHidden = (svg) =>
    Boolean(svg.closest('details:not([open])')) ||
    (typeof svg.checkVisibility === 'function' && !svg.checkVisibility({ visibilityProperty: true }));
  const issues = [];
  const docOverflow = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (docOverflow > overflowTolPx) issues.push(`Document horizontal overflow by ${docOverflow}px`);

  document.querySelectorAll('.hw-widget, .mermaid-book-figure').forEach((el, idx) => {
    const diff = el.scrollWidth - el.clientWidth;
    if (diff > overflowTolPx) issues.push(`Container[${idx}] (${el.className}) overflows by ${diff}px`);
  });

  document.querySelectorAll('.mermaid-error').forEach((el, idx) => {
    issues.push(`Mermaid render error[${idx}]: ${el.textContent?.trim()}`);
  });

  document.querySelectorAll('.mermaid-book-figure svg').forEach((svg, idx) => {
    if (isSvgHidden(svg)) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      issues.push(`Mermaid[${idx}] collapsed to ${rect.width.toFixed(0)}x${rect.height.toFixed(0)}px`);
      return;
    }
    const vb = (svg.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
    if (vb.length === 4 && Number.isFinite(vb[2]) && vb[2] > 0) {
      const minScale = window.innerWidth >= desktopMinWidth ? minDesktopScale : minMobileScale;
      const scale = rect.width / vb[2];
      if (scale < minScale) {
        issues.push(`Mermaid[${idx}] scaled down to ${(scale * 100).toFixed(0)}% (< ${(minScale * 100).toFixed(0)}%)`);
      }
    }
    svg.querySelectorAll('foreignObject').forEach((fo, fIdx) => {
      const fr = fo.getBoundingClientRect();
      if (fr.width <= 0 || fr.height <= 0) {
        const preview = (fo.textContent || '').trim().slice(0, snippetChars);
        const hidden = typeof fo.checkVisibility === 'function' && !fo.checkVisibility({ visibilityProperty: true });
        if (preview && !hidden) {
          issues.push(`Mermaid[${idx}] label[${fIdx}] ('${preview}') collapsed to 0x0px`);
        }
        return;
      }
      fo.querySelectorAll('div, p, span').forEach((node) => {
        const nr = node.getBoundingClientRect();
        if (nr.width <= 0 || nr.height <= 0) return;
        const clippedBox =
          nr.left < fr.left - overflowTolPx ||
          nr.top < fr.top - overflowTolPx ||
          nr.right > fr.right + overflowTolPx ||
          nr.bottom > fr.bottom + overflowTolPx;
        const clippedScroll =
          (node.clientWidth > 0 && node.scrollWidth > node.clientWidth + overflowTolPx) ||
          (node.clientHeight > 0 && node.scrollHeight > node.clientHeight + overflowTolPx);
        if (clippedBox || clippedScroll) {
          const preview = node.textContent?.trim().slice(0, snippetChars) ?? '';
          issues.push(`Mermaid[${idx}] label[${fIdx}] ('${preview}') clips foreignObject box`);
        }
      });
    });
  });

  const normPath = (p) => p.replace(/\/index\.html$/, '/').replace(/\/+$/, '') || '/';
  const curPath = normPath(window.location.pathname);
  document.querySelectorAll('a[href*="#"]').forEach((a) => {
    // Use `getAttribute('href')` rather than `a.href` so `<svg><a>` (`SVGAnimatedString`) is also validated.
    const rawHref = a.getAttribute('href') ?? '';
    try {
      const u = new URL(rawHref, window.location.href);
      if (u.origin === window.location.origin && normPath(u.pathname) === curPath && u.hash.length > 1) {
        const id = decodeURIComponent(u.hash.slice(1));
        if (!document.getElementById(id)) issues.push(`Broken hash anchor '${u.hash}'`);
      }
    } catch (err) {
      issues.push(`Malformed hash anchor link '${rawHref}': ${String(err)}`);
    }
  });
  return issues;
}

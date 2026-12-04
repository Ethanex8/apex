(opts) => {
  const { desktopMinWidth, overflowTolPx, clipTolPx } = opts;
  const issues = [];
  const isDesktop = window.innerWidth >= desktopMinWidth;
  const badInline = [];
  document.querySelectorAll('mjx-container:not([display="true"])').forEach((el, idx) => {
    const cs = getComputedStyle(el);
    if (cs.display !== 'inline' || cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
      badInline.push(`[${idx}]: display='${cs.display}', overflow='${cs.overflowX}/${cs.overflowY}'`);
    }
  });
  if (badInline.length > 0) {
    issues.push(`Inline math breaks baseline/overflow (${badInline.length} spans, first ${badInline[0]})`);
  }

  const badDispClip = [];
  const badDispClipX = [];
  const badDispWide = [];
  document.querySelectorAll('mjx-container[display="true"]').forEach((el, idx) => {
    const cs = getComputedStyle(el);
    if ((cs.overflowY === 'hidden' || cs.overflowY === 'clip') && el.scrollHeight > el.clientHeight + clipTolPx) {
      badDispClip.push(`[${idx}] (${el.scrollHeight}px > ${el.clientHeight}px)`);
    }
    if ((cs.overflowX === 'hidden' || cs.overflowX === 'clip') && el.scrollWidth > el.clientWidth + clipTolPx) {
      badDispClipX.push(`[${idx}] (${el.scrollWidth}px > ${el.clientWidth}px)`);
    }
    if (isDesktop && el.scrollWidth > el.clientWidth + overflowTolPx) {
      badDispWide.push(`[${idx}] (${el.scrollWidth}px > ${el.clientWidth}px)`);
    }
  });
  if (badDispClip.length > 0) {
    issues.push(`Display math clips vertically (${badDispClip.length} blocks, first ${badDispClip[0]})`);
  }
  if (badDispClipX.length > 0) {
    issues.push(`Display math clips horizontally (${badDispClipX.length} blocks, first ${badDispClipX[0]})`);
  }
  if (badDispWide.length > 0) {
    issues.push(`Display math overflows desktop column (${badDispWide.length} blocks, first ${badDispWide[0]})`);
  }
  return issues;
}

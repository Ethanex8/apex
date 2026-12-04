(btn, opts) => {
  const INVALID = [Number.NaN, Number.NaN, Number.NaN, Number.NaN];
  const parseRgba = (s) => {
    if (s === 'transparent') return [0, 0, 0, 0];
    const m = s.match(/rgba?\(([^)]+)\)/);
    if (!m) return INVALID.slice();
    const tokens = m[1].trim().split(/[\s,/]+/).filter(Boolean);
    if (tokens.length < 3 || tokens.length > 4) return INVALID.slice();
    // CSS Color 4 allows percentage channels (0-100% -> 0-255 for RGB, 0-1 for alpha).
    const parts = tokens.map((v, i) =>
      v.endsWith('%') ? Number.parseFloat(v) * (i < 3 ? 2.55 : 0.01) : Number.parseFloat(v)
    );
    if (parts.some((v) => !Number.isFinite(v))) return INVALID.slice();
    return [parts[0], parts[1], parts[2], parts.length === 4 ? parts[3] : 1];
  };
  const parseOpacity = (s) => {
    const op = Number.parseFloat(s);
    return Number.isFinite(op) && op >= 0 && op <= 1 ? op : Number.NaN;
  };
  const scaleAlpha = (c, op) => [c[0], c[1], c[2], c[3] * op];
  // Porter-Duff source-over alpha compositing (`fg` over `bg`); returns transparent when combined alpha is 0.
  const blend = (fg, bg) => {
    const a = fg[3] + bg[3] * (1 - fg[3]);
    if (a <= 0) return [0, 0, 0, 0];
    return [
      (fg[0] * fg[3] + bg[0] * bg[3] * (1 - fg[3])) / a,
      (fg[1] * fg[3] + bg[1] * bg[3] * (1 - fg[3])) / a,
      (fg[2] * fg[3] + bg[2] * bg[3] * (1 - fg[3])) / a,
      a,
    ];
  };
  const btnStyle = getComputedStyle(btn);
  const btnBg = parseRgba(btnStyle.backgroundColor);
  const btnOp = parseOpacity(btnStyle.opacity);
  let bg = scaleAlpha(btnBg, btnOp);
  let fg = scaleAlpha(blend(parseRgba(btnStyle.color), btnBg), btnOp);
  for (let cur = btn.parentElement; cur; cur = cur.parentElement) {
    const cs = getComputedStyle(cur);
    const ancBg = parseRgba(cs.backgroundColor);
    const ancOp = parseOpacity(cs.opacity);
    bg = scaleAlpha(blend(bg, ancBg), ancOp);
    fg = scaleAlpha(blend(fg, ancBg), ancOp);
  }
  const rootBg = document.documentElement.classList.contains('dark') ? opts.darkRootBg : opts.lightRootBg;
  const effBg = blend(bg, rootBg);
  const effFg = blend(fg, rootBg);
  // WCAG 2.1 sRGB linearization (threshold 0.04045) and relative luminance coefficients.
  const lum = (rgb) => {
    const ch = rgb.slice(0, 3).map((v) => {
      const s = v / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  };
  const l1 = lum(effFg);
  const l2 = lum(effBg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

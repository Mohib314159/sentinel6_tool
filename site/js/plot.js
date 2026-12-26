// Scales, axes and marks for the hand-written SVG charts.

import { isNumber, num } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";

export function s(tag, attrs = {}, ...kids) {
  const node = document.createElementNS(NS, tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  node.append(...kids.flat().filter((k) => k !== null && k !== undefined));
  return node;
}

export const label = (x, y, text, attrs = {}) => s("text", { x, y, ...attrs }, text);

/** Redraw at the real pixel width, so that text and lines keep their size on every screen. */
export function responsive(host, draw) {
  let width = 0;
  const render = () => {
    width = Math.floor(host.clientWidth);
    if (width > 0) host.replaceChildren(draw(width));
  };
  new ResizeObserver(() => Math.floor(host.clientWidth) !== width && render()).observe(host);
  return render;
}

export function linear(d0, d1, r0, r1) {
  const k = (r1 - r0) / (d1 - d0 || 1);
  const f = (v) => r0 + (v - d0) * k;
  f.invert = (p) => d0 + (p - r0) / k;
  f.domain = [d0, d1];
  return f;
}

export function log(d0, d1, r0, r1) {
  const inner = linear(Math.log(d0), Math.log(d1), r0, r1);
  const f = (v) => inner(Math.log(v));
  f.invert = (p) => Math.exp(inner.invert(p));
  f.domain = [d0, d1];
  return f;
}

/** Smallest and largest of the numbers present, or null when there is none. */
export function extent(values) {
  const have = values.filter(isNumber);
  return have.length ? [Math.min(...have), Math.max(...have)] : null;
}

/** Round axis values between lo and hi, about n of them. */
export function ticks(lo, hi, n = 5) {
  const raw = (hi - lo) / n;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((v) => v >= raw * 0.999);
  const out = [];
  for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) out.push(i * step);
  const digits = Math.max(0, -Math.floor(Math.log10(step) + 1e-9) + (step / power === 2.5 ? 1 : 0));
  return { values: out, digits, step };
}

/** Domain widened to whole axis steps. */
export function niceDomain(lo, hi, n = 5) {
  if (lo === hi) [lo, hi] = [lo - 1, hi + 1];
  const { step } = ticks(lo, hi, n);
  return [Math.floor(lo / step + 1e-9) * step, Math.ceil(hi / step - 1e-9) * step];
}

const LOG_STEPS = [0.1, 0.2, 0.3, 0.5, 1, 2, 3, 5, 10, 20, 30, 50, 100, 200, 300, 500];
export const logTicks = (lo, hi) => LOG_STEPS.filter((v) => v >= lo * 0.999 && v <= hi * 1.001);
export const plain = (v) => num(v, v < 1 ? 1 : 0);

/** Horizontal grid lines with their numbers on the left. */
export function yAxis(y, values, digits, x0, x1, { numbers = true, format } = {}) {
  return s("g", { class: "axis" }, values.map((v) => [
    s("path", { d: `M${x0} ${y(v)}H${x1}`, class: "grid" }),
    numbers
      ? label(x0 - 8, y(v) + 4, format ? format(v) : num(v, digits), { "text-anchor": "end" })
      : null,
  ]).flat());
}

export function xAxis(x, values, digits, y0, { format } = {}) {
  return s("g", { class: "axis" }, values.map((v) => [
    s("path", { d: `M${x(v)} ${y0}v5`, class: "tick" }),
    label(x(v), y0 + 18, format ? format(v) : num(v, digits), { "text-anchor": "middle" }),
  ]).flat());
}

/** Line through the points; a missing value breaks it. */
export function path(points) {
  let d = "";
  let pen = false;
  for (const [x, y] of points) {
    if (isNumber(x) && isNumber(y)) {
      d += `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
      pen = true;
    } else pen = false;
  }
  return d;
}

/** A is always a circle and B a square, so the two can be told apart without colour. */
export function mark(side, x, y, r = 4, className = "") {
  const common = { class: `mark ${side} ${className}` };
  if (side === "b") {
    const w = r * 0.9;
    return s("rect", { x: x - w, y: y - w, width: 2 * w, height: 2 * w, ...common });
  }
  return s("circle", { cx: x, cy: y, r, ...common });
}

let serial = 0;
/** Neutral diagonal lines: "weak or no data" everywhere on the page. */
export function hatch() {
  const id = `hatch-${++serial}`;
  const pattern = s("pattern", {
    id, width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)",
  }, s("path", { d: "M0 0V7", class: "hatch" }));
  return { defs: s("defs", {}, pattern), fill: `url(#${id})` };
}

/** Which position along the chart the pointer is nearest to. */
export function nearest(event, svg, positions) {
  const box = svg.getBoundingClientRect();
  const px = ((event.clientX - box.left) / box.width) * svg.viewBox.baseVal.width;
  let best = 0;
  positions.forEach((p, i) => {
    if (Math.abs(p - px) < Math.abs(positions[best] - px)) best = i;
  });
  return best;
}

export const canvas = (width, height, title) =>
  s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": title });

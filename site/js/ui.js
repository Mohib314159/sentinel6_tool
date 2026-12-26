// Page elements, number formatting and the small controls used by every section.
// Numbers come from the data files. Nothing here derives a new one.

export const $ = (id) => document.getElementById(id);

/** Element with attributes and children. Text is always set as text, never parsed as HTML. */
export function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...kids.flat().filter((k) => k !== null && k !== undefined));
  return node;
}

// --------------------------------------------------------------------------- numbers

export const isNumber = (v) => typeof v === "number" && Number.isFinite(v);

/** A number with a fixed count of decimals and a real minus sign, or words if there is none. */
export function num(v, digits = 1, { sign = false, none = "no data" } = {}) {
  if (!isNumber(v)) return none;
  const size = Math.abs(v).toLocaleString("en-GB", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  if (!/[1-9]/.test(size)) return size;
  return (v < 0 ? "\u2212" : sign ? "+" : "") + size;
}

export const count = (v) => num(v, 0);

/** As many decimals as a small number needs to show `digits` significant ones. */
export function short(v, digits = 3) {
  if (!isNumber(v)) return "no data";
  if (v === 0) return "0";
  const places = Math.max(0, digits - 1 - Math.floor(Math.log10(Math.abs(v))));
  return num(v, Math.min(places, 8));
}

export function interval(t, digits = 1, sign = false) {
  if (!isNumber(t?.low) || !isNumber(t?.high)) return "no interval";
  return `${num(t.low, digits, { sign })} to ${num(t.high, digits, { sign })}`;
}

export const plural = (n, one, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;
export const minusSigns = (text) => text.replace(/(^|[\s(])-(?=\d)/g, "$1\u2212");
export const utc = (text) => `${text.replace("T", " ")} UTC`;

// -------------------------------------------------------------------------- controls

/**
 * One choice out of a few, as native radio buttons: arrow keys and screen readers just work.
 * options: { value, label, key?: "a" | "b", before?: caption, title? }
 */
export function choice(name, legend, options, value, onChange, { showLegend = true } = {}) {
  const set = h("fieldset", { class: "choice" });
  set.append(h("legend", { class: showLegend ? null : "sr" }, legend));
  let group = h("span", { class: "group" });
  set.append(group);
  for (const o of options) {
    if (o.before) {
      group = h("span", { class: "group" });
      set.append(h("span", { class: "before" }, o.before), group);
    }
    const input = h("input", {
      type: "radio",
      name,
      value: String(o.value),
      "aria-label": o.title ?? null,
      onchange: () => onChange(o.value),
    });
    input.checked = o.value === value;
    group.append(h("label", {}, input, h("span", {}, o.key ? swatch(o.key) : null, o.label)));
  }
  return set;
}

export function selectChoice(set, value) {
  for (const input of set.querySelectorAll("input")) input.checked = input.value === String(value);
}

/** The mark of A or B: a line with a circle, or a line with a square. */
export function swatch(side) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  for (const [k, v] of Object.entries({ width: 20, height: 10, "aria-hidden": "true", class: "swatch" }))
    svg.setAttribute(k, v);
  const line = document.createElementNS(ns, "path");
  line.setAttribute("d", "M0 5H20");
  line.setAttribute("class", `line ${side}`);
  const mark = document.createElementNS(ns, side === "a" ? "circle" : "rect");
  const shape = side === "a" ? { cx: 10, cy: 5, r: 4 } : { x: 6.5, y: 1.5, width: 7, height: 7 };
  for (const [k, v] of Object.entries(shape)) mark.setAttribute(k, v);
  mark.setAttribute("class", `mark ${side}`);
  svg.append(line, mark);
  return svg;
}

// ---------------------------------------------------------------------------- tables

/** Table from plain rows. The first cell of a row is its header. Cells may be strings or nodes. */
export function table(head, rows, { caption, className = "" } = {}) {
  const numeric = /^[\u2212+]?[\d.,]+( |%|$)|^no (data|interval|answer)|^\(/;
  // A column is numeric as a whole, so that its head and every cell line up.
  const side = head.map((_, i) => (i && rows.some((r) => typeof r[i] === "string" && numeric.test(r[i])) ? "n" : null));
  return h(
    "table",
    { class: className },
    caption ? h("caption", {}, caption) : null,
    h("thead", {}, h("tr", {}, head.map((t, i) => h("th", { scope: "col", class: side[i] }, t)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((v, i) =>
      i ? h("td", { class: side[i] }, v ?? "no data") : h("th", { scope: "row" }, v))))),
  );
}

export const scroller = (label, ...kids) =>
  h("div", { class: "scroll", tabindex: 0, role: "region", "aria-label": label }, ...kids);

/** "Show numbers" under a chart. The table is built when it is opened, and kept up to date. */
export function numbers(host, label, build) {
  const body = h("div");
  const box = h("details", { class: "numbers" }, h("summary", {}, "Show numbers"), body);
  const fill = () => box.open && body.replaceChildren(scroller(label, build()));
  box.addEventListener("toggle", fill);
  host.replaceChildren(box);
  return fill;
}

// --------------------------------------------------------------------------- tooltip

/** rows: [value, name, "a" | "b" | undefined]. Everything in it is also in "Show numbers". */
export function showTip(x, y, title, rows) {
  const tip = $("tip");
  tip.replaceChildren(
    h("p", {}, title),
    ...rows.map(([value, name, key]) =>
      h("p", { class: "row" }, key ? swatch(key) : null, h("strong", {}, value), ` ${name}`)),
  );
  tip.hidden = false;
  const { width, height } = tip.getBoundingClientRect();
  const left = x + 14 + width > innerWidth ? x - 14 - width : x + 14;
  tip.style.left = `${Math.max(6, left)}px`;
  tip.style.top = `${Math.max(6, Math.min(y - height / 2, innerHeight - height - 6))}px`;
}

export const hideTip = () => ($("tip").hidden = true);

// --------------------------------------------------------------------------- exports

export function save(name, type, text) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

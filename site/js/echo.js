// One real echo: the rising edge with both crossings, the neighbours along the track, the facts.

import {
  $, choice, count, h, hideTip, isNumber, num, numbers, save, selectChoice, showTip, swatch,
  table, utc,
} from "./ui.js";
import {
  canvas, extent, label, linear, mark, nearest, niceDomain, path, responsive, s, ticks,
  xAxis, yAxis,
} from "./plot.js";

const NAMES = {
  typical_calm: "Calm sea",
  typical_rough: "Rough sea",
  no_answer: "No answer",
};
const LISTS = {
  worst_used: "Worst among echoes used",
  worst_any: "Worst among all echoes",
};
const FLAGS = {
  missing_samples: "samples are missing inside the echo",
  invalid_power: "negative, infinite or all-zero power",
  noise_undefined: "the noise gates are unusable",
  low_snr: "the peak is not clearly above the noise",
  no_peak: "no peak passes the rule",
  no_crossing: "half power is not crossed inside the search window",
  edge_of_window: "the peak or crossing touches the edge of the search window",
  multi_peak: "another peak rivals the chosen one",
  wide_edge: "the rising edge is unusually wide",
  non_monotonic_edge: "power dips before the peak",
  noisy_floor: "the noise gates scatter more than expected",
};
const WARNINGS = ["multi_peak", "wide_edge", "non_monotonic_edge", "noisy_floor"];
const SIDES = ["a", "b"];

const words = (flags) => flags.map((f) => FLAGS[f] ?? f.replaceAll("_", " "));
const view = { show: "both", zoom: "edge", example: null, bundle: null, name: null, folder: "" };
let redraw = null;

/** Buttons for the examples this comparison has. */
export function exampleButtons(bundle, name, onPick) {
  const options = [];
  const have = new Map(bundle.examples.map((e) => [e.name, e]));
  for (const [key, text] of Object.entries(NAMES))
    if (have.has(key)) options.push({ value: key, label: text });
  for (const [prefix, text] of Object.entries(LISTS)) {
    bundle.examples.filter((e) => e.name.startsWith(prefix)).forEach((e, i) => {
      const rank = e.name.slice(prefix.length + 1);
      options.push({
        value: e.name, label: rank, title: `${text}, ${rank}`, before: i ? null : text,
      });
    });
  }
  const set = choice("example", "Example echo", options, name, onPick, { showLegend: false });
  $("echo-pick").replaceChildren(set);
}

export const markExample = (name) => selectChoice($("echo-pick"), name);

export function showEcho(bundle, folder, name, example) {
  Object.assign(view, { bundle, folder, name, example });
  const { labels } = bundle;
  $("echo-controls").replaceChildren(
    choice("echo-show", "Lines shown", [
      { value: "both", label: "Both" },
      { value: "a", label: labels.a, key: "a" },
      { value: "b", label: labels.b, key: "b" },
    ], view.show, (v) => { view.show = v; redraw.all(); }, { showLegend: false }),
    choice("echo-zoom", "Part of the echo", [
      { value: "edge", label: "Rising edge" },
      { value: "whole", label: "Whole echo" },
    ], view.zoom, (v) => { view.zoom = v; redraw.all(); }, { showLegend: false }),
  );
  if (!redraw) {
    const echo = responsive($("echo-plot"), drawEcho);
    const track = responsive($("track-plot"), drawTrack);
    const fillEcho = numbers($("echo-numbers"), "Power at each gate", echoTable);
    const fillTrack = numbers($("track-numbers"), "Sea level at each record", trackTable);
    redraw = {
      all() { echo(); track(); fillEcho(); fillTrack(); },
    };
  }
  $("track-caption").replaceChildren(
    "Neighbours along the track: ", swatch("a"), " A, ", swatch("b"), " B. Hollow marks were not kept.");
  redraw.all();
  facts();
}

// ----------------------------------------------------------------------- the echo itself

const shown = () => SIDES.filter((k) => view.show === "both" || view.show === k);

/** First and last gate drawn. The edge view runs from below the crossings to past the peak. */
function gateRange() {
  const { example: e } = view;
  const filled = (e.a.processed_power).map((v, i) => (isNumber(v) ? i : null));
  const all = extent(filled) ?? [0, e.power.length - 1];
  if (view.zoom === "whole") return all;
  const gates = extent(SIDES.map((k) => e[k].gate));
  const peaks = extent(SIDES.map((k) => e[k].peak_gate));
  if (!gates) {
    const top = e.power.indexOf(Math.max(...e.power));
    return [Math.max(all[0], top - 14), Math.min(all[1], top + 14)];
  }
  const lo = Math.floor(gates[0]) - 9;
  const hi = Math.max(Math.ceil(Math.max(gates[1], peaks?.[1] ?? 0)) + 5, lo + 26);
  return [Math.max(all[0], lo), Math.min(all[1], hi)];
}

function drawEcho(width) {
  const { example: e, bundle } = view;
  const height = width < 480 ? 280 : 306;
  const box = { left: 54, right: width - 10, top: 42, bottom: height - 40 };
  const [g0, g1] = gateRange();
  const inside = (v, i) => (i >= g0 && i <= g1 ? v : null);
  const top = extent(SIDES.flatMap((k) => [...e[k].processed_power, e[k].threshold_power].filter(isNumber)));
  const x = linear(g0, g1, box.left, box.right);
  const yt = ticks(0, top[1], 4);
  const y = linear(0, top[1] * 1.03, box.bottom, box.top);
  const svg = canvas(width, height,
    `Power against gate for ${bundle.labels.a} and ${bundle.labels.b}, gates ${g0} to ${g1}`);

  const [n0, n1] = bundle.config.retracker.noise_gates;
  if (n1 > g0 && n0 >= g0) {
    svg.append(
      s("rect", { x: x(n0), y: box.top, width: x(n1) - x(n0), height: box.bottom - box.top, class: "shade" }),
      label((x(n0) + x(n1)) / 2, box.top + 14, "noise", { class: "quiet", "text-anchor": "middle" }));
  }
  svg.append(
    yAxis(y, yt.values, 0, box.left, box.right),
    label(0, 12, "Power, counts as stored in the product", { class: "axis-title" }),
    label(box.right, height - 4, "Gate, counted from 0", { class: "axis-title", "text-anchor": "end" }),
  );
  const xt = ticks(g0, g1, width < 480 ? 5 : 9);
  svg.append(xAxis(x, xt.values, xt.digits, box.bottom));

  // Without a filter both sides read the same samples: draw A wider so that both stay visible.
  const same = e.a.processed_power.every((v, i) => v === e.b.processed_power[i]);
  const perGate = x(1) - x(0);
  for (const k of shown()) {
    const points = e[k].processed_power.map((v, i) => [x(i), inside(v, i) === null ? null : y(v)]);
    svg.append(s("path", { d: path(points), class: `line ${k}${same && k === "a" ? " wide" : ""}` }));
    if (perGate > 9)
      svg.append(...points.filter((p) => isNumber(p[1])).map(([px, py]) => mark(k, px, py, 2.4, "sample")));
  }

  // Half power, the crossing on it, and the peak that defined it.
  const answered = shown().filter((k) => isNumber(e[k].gate));
  const order = [...answered].sort((p, q) => e[p].gate - e[q].gate);
  const close = order.length === 2 && x(e[order[1]].gate) - x(e[order[0]].gate) < 120;
  order.forEach((k, i) => {
    const side = e[k];
    const cx = x(side.gate);
    const cy = y(side.threshold_power);
    svg.append(
      s("path", { d: `M${box.left} ${cy}H${cx}`, class: `half ${k}` }),
      s("path", { d: `M${cx} ${box.top - 8}V${box.bottom}`, class: `drop ${k}` }),
    );
    if (isNumber(side.peak_gate) && side.peak_gate >= g0 && side.peak_gate <= g1) {
      const peak = side.processed_power[side.peak_gate];
      if (isNumber(peak)) svg.append(mark(k, x(side.peak_gate), y(peak), 5, "hollow"));
    }
    svg.append(mark(k, cx, cy, 5));
    const anchor = close ? (i ? "start" : "end") : cx > box.right - 50 ? "end" : cx < box.left + 50 ? "start" : "middle";
    const shift = close ? (i ? 5 : -5) : 0;
    svg.append(label(cx + shift, box.top - 14, `${k.toUpperCase()} ${num(side.gate, 3)}`,
      { "text-anchor": anchor, class: "strong" }));
  });
  if (answered.length) {
    const highest = Math.min(...answered.map((k) => y(e[k].threshold_power)));
    svg.append(label(box.left + 5, highest - 6, "half power", { class: "quiet" }));
  }
  const silent = shown().filter((k) => !isNumber(e[k].gate));
  if (silent.length) {
    const who = silent.map((k) => k.toUpperCase()).join(" and ");
    svg.append(label(box.right, 12, `${who}: no answer`, { class: "warn", "text-anchor": "end" }));
  }

  const cross = s("path", { class: "cross" });
  svg.append(cross);
  const gates = e.power.map((_, i) => i).filter((i) => i >= g0 && i <= g1);
  svg.addEventListener("pointermove", (event) => {
    const gate = gates[nearest(event, svg, gates.map(x))];
    cross.setAttribute("d", `M${x(gate)} ${box.top}V${box.bottom}`);
    showTip(event.clientX, event.clientY, `Gate ${gate}`,
      shown().map((k) => [num(e[k].processed_power[gate], 0), k.toUpperCase(), k]));
  });
  svg.addEventListener("pointerleave", () => { cross.removeAttribute("d"); hideTip(); });
  return svg;
}

function echoTable() {
  const { example: e, bundle } = view;
  const [g0, g1] = gateRange();
  const rows = [];
  for (let g = g0; g <= g1; g++)
    rows.push([String(g), ...SIDES.map((k) => num(e[k].processed_power[g], 1))]);
  return table(["Gate", bundle.labels.a, bundle.labels.b], rows);
}

// ------------------------------------------------------------------- along the track

const levels = (k) => view.example.track[`level_${k}_cm`];
const kept = (k) => view.example.track[`kept_${k}`];
const records = () => levels("a").map((_, i) => view.example.track.records_from_echo[0] + i);

function drawTrack(width) {
  const height = width < 480 ? 280 : 306;
  const box = { left: 54, right: width - 10, top: 42, bottom: height - 40 };
  const at = records();
  const here = at.indexOf(0);
  // Scaled to the records kept and to this echo. Others may lie outside and are marked there.
  const wanted = SIDES.flatMap((k) => levels(k).filter((_, i) => kept(k)[i] || i === here));
  const [lo, hi] = extent(wanted) ?? extent(SIDES.flatMap(levels)) ?? [-1, 1];
  const [d0, d1] = niceDomain(lo, hi, 5);
  const yt = ticks(d0, d1, 5);
  const x = linear(at[0], at.at(-1), box.left + 6, box.right - 6);
  const y = linear(d0, d1, box.bottom, box.top);
  const svg = canvas(width, height, "Sea level from A and B at the records before and after this echo");
  const xt = ticks(at[0], at.at(-1), width < 480 ? 4 : 6);
  svg.append(
    yAxis(y, yt.values, yt.digits, box.left, box.right),
    xAxis(x, xt.values, xt.digits, box.bottom),
    label(0, 12, "Sea level, cm above the median of A here", { class: "axis-title" }),
    label(box.right, height - 4, "Records from this echo", { class: "axis-title", "text-anchor": "end" }),
    s("path", { d: `M${x(0)} ${box.top - 6}V${box.bottom}`, class: "here" }),
    label(x(0), box.top - 12, "this echo", { "text-anchor": "middle", class: "strong" }),
  );
  let outside = false;
  for (const k of shown()) {
    const v = levels(k);
    const ok = kept(k);
    svg.append(s("path", {
      d: path(v.map((value, i) => [x(at[i]), ok[i] && isNumber(value) ? y(value) : null])),
      class: `line thin ${k}`,
    }));
    v.forEach((value, i) => {
      if (!isNumber(value) || i === here) return;
      if (value < d0 || value > d1) {
        outside = true;
        const up = value > d1;
        const py = up ? box.top + 2 : box.bottom - 2;
        svg.append(s("path", {
          d: `M${x(at[i]) - 4} ${py + (up ? 7 : -7)}h8L${x(at[i])} ${py}Z`, class: `mark ${k} hollow`,
        }));
      } else svg.append(mark(k, x(at[i]), y(value), 2.4, ok[i] ? "sample" : "hollow"));
    });
  }
  for (const k of shown()) {
    const value = levels(k)[here];
    if (isNumber(value)) svg.append(mark(k, x(0), y(value), 6, kept(k)[here] ? "" : "hollow"));
  }
  if (outside)
    svg.append(label(box.left, height - 4, "triangles: off the scale", { class: "quiet" }));

  const cross = s("path", { class: "cross" });
  svg.append(cross);
  svg.addEventListener("pointermove", (event) => {
    const i = nearest(event, svg, at.map(x));
    cross.setAttribute("d", `M${x(at[i])} ${box.top}V${box.bottom}`);
    showTip(event.clientX, event.clientY, `Record ${num(at[i], 0, { sign: true })}`,
      shown().map((k) => [
        isNumber(levels(k)[i]) ? `${num(levels(k)[i], 1)} cm` : "no answer",
        k.toUpperCase() + (kept(k)[i] ? "" : ", not kept"), k]));
  });
  svg.addEventListener("pointerleave", () => { cross.removeAttribute("d"); hideTip(); });
  return svg;
}

function trackTable() {
  const cells = (k, i) => [
    isNumber(levels(k)[i]) ? num(levels(k)[i], 2) : "no answer", kept(k)[i] ? "yes" : "no",
  ];
  return table(["Records from this echo", "A, cm", "A kept", "B, cm", "B kept"],
    records().map((r, i) => [num(r, 0, { sign: true }), ...cells("a", i), ...cells("b", i)]));
}

// -------------------------------------------------------------------------- the facts

/** Why this side is in or out of the comparison, in plain words. */
function standing(k) {
  const { example: e } = view;
  const side = e[k];
  if (side.kept) return "Used";
  const why = [];
  if (!e.place.study_area) why.push("outside the study area");
  if (!side.valid) why.push(`no answer, ${words(side.flags.filter((f) => !WARNINGS.includes(f))).join(", ")}`);
  if (!e.place.l2_calls_it_usable) why.push("the published range is marked unusable here");
  else if (!e.place.steady_scene) why.push("the published sea level is not steady here");
  if (!why.length) why.push("its sea level is an outlier among its neighbours");
  return h("span", { class: "warn" }, `Not used: ${why.join("; ")}`);
}

function facts() {
  const { example: e, bundle, folder, name } = view;
  const { conventions: c, labels } = bundle;
  const answer = (k, text) => (isNumber(e[k].gate) ? text(e[k]) : "no answer");
  const ns = e.latitude < 0 ? "S" : "N";
  const about = [
    ["Satellite", "Sentinel-6A, Poseidon-4 Ku band"],
    ["Pass", `${e.pass} (cycle, pass)`],
    ["Time", utc(e.utc)],
    ["Position", `${num(Math.abs(e.latitude), 3)}\u00b0 ${ns}, ${num(e.longitude, 3)}\u00b0 E`],
    ["Wave height", `${num(e.swh_m, 2)} m, running median`],
    ["Coast", `${num(e.place.coast_km, 0)} km away${e.place.rain_flag ? ", rain flag set" : ""}`],
  ];
  const warnings = (k) => {
    const list = words(e[k].flags.filter((f) => WARNINGS.includes(f)));
    return list.length ? list.join("; ") : "none";
  };
  const sum = (k) => h("p", { class: "sum" }, swatch(k), ` ${k.toUpperCase()}: `, answer(k, (r) =>
    `${num(r.gates_from_reference, 4)} \u00d7 ${num(c.metres_per_gate_one_way, 7)} m + ` +
    `${num(e.tracker_range_m, 2)} m = ${num(r.range_m, 2)} m`));
  const command = `uv run s6retrack replay site/${folder}/examples/${name}.json`;
  const copied = h("button", {
    type: "button",
    onclick: async () => {
      try {
        await navigator.clipboard.writeText(command);
        copied.textContent = "Copied";
      } catch {
        getSelection().selectAllChildren($("replay"));
        copied.textContent = "Selected";
      }
      setTimeout(() => (copied.textContent = "Copy"), 1500);
    },
  }, "Copy");

  $("echo-facts").replaceChildren(
    h("div", {},
      h("h3", {}, "This echo"),
      h("dl", {}, about.map(([t, d]) => [h("dt", {}, t), h("dd", {}, d)]).flat())),
    h("div", {},
      h("h3", {}, "From gate to range"),
      table(["", labels.a, labels.b], [
        ["Crossing at gate", ...SIDES.map((k) => answer(k, (r) => num(r.gate, 4)))],
        ["Comparison", ...SIDES.map(standing)],
        ["Warnings", ...SIDES.map(warnings)],
      ], { className: "sides" }),
      h("p", { class: "note" },
        `Gates from reference gate ${count(c.reference_gate)}, times metres per gate, plus tracker range, gives the range:`),
      sum("a"), sum("b"),
      h("p", {}, "Shift of this echo, range from B minus range from A: ",
        h("strong", {}, isNumber(e.shift_cm) ? `${num(e.shift_cm, 2, { sign: true })} cm` : "no answer"))),
    h("div", {},
      h("h3", {}, "Downloads"),
      h("p", { class: "exports" },
        h("button", { type: "button", onclick: () => save(`${bundle.name}_${name}.csv`, "text/csv", echoCsv()) }, "Echo as CSV"),
        h("button", {
          type: "button",
          onclick: () => save(`${bundle.name}_config.json`, "application/json", `${JSON.stringify(bundle.config, null, 2)}\n`),
        }, "Exact configuration"),
        h("a", { class: "button", href: `${folder}/worst.csv`, download: `${bundle.name}_worst.csv` }, "Worst list CSV")),
      h("p", { class: "note" }, "Run this echo again from a copy of the code:"),
      h("div", { class: "command" }, h("code", { id: "replay" }, command), copied)),
  );
}

function echoCsv() {
  const { example: e } = view;
  const rows = e.power.map((p, i) =>
    [i, p, ...SIDES.map((k) => e[k].processed_power[i] ?? "")].join(","));
  return `gate,power_counts,power_read_by_a,power_read_by_b\n${rows.join("\n")}\n`;
}

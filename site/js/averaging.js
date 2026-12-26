// What averaging along the track buys: two predictions, and what the averages really do.

import {
  $, choice, count, h, hideTip, interval, isNumber, num, numbers, showTip, swatch, table,
} from "./ui.js";
import {
  canvas, extent, hatch, label, log, logTicks, mark, nearest, path, plain, responsive, s, yAxis,
} from "./plot.js";
import { setTag } from "./results.js";

const SIDES = ["a", "b"];
const KINDS = [
  ["independent", "If unrelated"],
  ["correlated", "With correlation"],
  ["measured", "Measured"],
];
const PLOT = { left: 54, right: 14 };
const state = { source: "observed", band: null, track: "correlated", stop: null, bundle: null };
let render = null;
let fill = null;

const rows = () => state.bundle.observed.decision.by_length;
const band = () => state.bundle.observed.bands[state.band];
const beyond = () => state.stop >= rows().length;
const at = (list) => (beyond() ? null : list?.[state.stop]);
const kmText = (r) => `${num(r.km, 1)} km`;
const lengthText = (r) => `${count(r.records)} ${r.records === 1 ? "record" : "records"}, ${kmText(r)}`;

export function showAveraging(bundle) {
  state.bundle = bundle;
  const { config, observed } = bundle;
  if (state.band === null || !observed.bands[state.band]) state.band = config.bands.calm;
  if (state.stop === null || state.stop > rows().length)
    state.stop = rows().findIndex((r) => r.records === observed.decision.reference_records);
  $("averaging-source").replaceChildren(choice("source", "Evidence", [
    { value: "observed", label: "Real passes" },
    { value: "simulated", label: "Simulated tracks" },
  ], state.source, (v) => { state.source = v; update(); }, { showLegend: false }));
  slider();
  if (!render) {
    render = responsive($("averaging-plot"), draw);
    fill = numbers($("averaging-numbers"), "Numbers behind this chart", numbersTable);
  }
  update();
}

function update() {
  const real = state.source === "observed";
  setTag($("averaging-tag"), state.source);
  $("averaging-caption").replaceChildren(...real
    ? ["Scatter of averages of ", swatch("a"), ` ${state.bundle.labels.a} and `, swatch("b"), ` ${state.bundle.labels.b}. Lower is better.`]
    : ["The same calculation on made-up tracks whose scatter is known exactly. It shows that the formula works."]);
  const { bands } = state.bundle.observed;
  const { tracks } = state.bundle.simulated;
  $("averaging-controls").replaceChildren(real
    ? choice("averaging-band", "Wave height, m", bands.map((b, i) => ({
      value: i, label: b.label.replace(" m", ""), title: b.curves ? b.label : `${b.label}, no data`,
    })), state.band, (v) => { state.band = v; refresh(); })
    : choice("averaging-track", "Track", Object.entries(tracks).map(([value, t]) => ({ value, label: t.label })),
      state.track, (v) => { state.track = v; refresh(); }));
  refresh();
}

function refresh() {
  render();
  fill();
  side();
}

// --------------------------------------------------------------------------- slider

let input = null;
function slider() {
  const stops = rows().length;
  input = h("input", {
    type: "range", min: 0, max: stops, step: 1, id: "length",
    "aria-labelledby": "length-label",
    oninput: () => { state.stop = Number(input.value); describe(); refresh(); },
  });
  input.value = state.stop;
  $("averaging-slider").style.setProperty("--steps", stops); // style.css puts the stops under the points
  $("averaging-slider").replaceChildren(
    input,
    h("p", {}, h("span", { id: "length-label" }, "Averaging length: "), h("strong", { id: "length-now" })),
  );
  describe();
}

function describe() {
  const longest = rows().at(-1);
  const text = beyond()
    ? `longer than ${lengthText(longest)}: no data`
    : `${lengthText(rows()[state.stop])}, ${rows()[state.stop].decides ? "decides" : "exploratory"}`;
  $("length-now").textContent = text;
  input.setAttribute("aria-valuetext", text);
}

// ---------------------------------------------------------------------------- chart

function series() {
  if (state.source === "observed") return band().curves ?? null;
  return { track: state.bundle.simulated.tracks[state.track] };
}

function draw(width) {
  const small = width < 560;
  const height = small ? 340 : 440;
  const list = rows();
  const real = state.source === "observed";
  const box = { left: PLOT.left, right: width - PLOT.right, top: 34, bottom: height - (real ? 44 : 26) };
  // Equal steps on a log axis, with one more step that stands for "longer".
  const step = (box.right - box.left) / (list.length + 0.5);
  const x = log(list[0].km, list.at(-1).km, box.left, box.left + step * (list.length - 1));
  const px = list.map((r) => x(r.km));
  const longer = box.left + step * list.length;
  const curves = series();
  const lines = hatch();
  const svg = canvas(width, height, real
    ? `Scatter against averaging distance for A and B, waves ${band().label}`
    : `Scatter against averaging length on a simulated track: ${state.bundle.simulated.tracks[state.track].label}`);
  const edge = longer - step / 2;
  svg.append(
    lines.defs,
    s("rect", { x: edge, y: box.top, width: box.right - edge, height: box.bottom - box.top, fill: lines.fill }),
    label(longer, box.top + 16, "no data", { "text-anchor": "middle", class: "quiet halo" }),
    label(0, 12, "Scatter of the average, cm", { class: "axis-title" }),
    label(0, height - 5, "records", { class: "quiet" }),
    ...[...px, longer].map((p, i) => label(p, height - 5, i < px.length ? count(list[i].records) : "longer", {
      "text-anchor": "middle", class: i === state.stop ? "strong" : "quiet",
    })),
  );
  if (!curves) {
    svg.append(
      s("path", { d: `M${box.left} ${box.bottom}H${box.right}`, class: "grid" }),
      label((box.left + box.right) / 2, (box.top + box.bottom) / 2, `No data for waves of ${band().label}`,
        { "text-anchor": "middle", class: "warn" }));
    return svg;
  }
  const keys = real ? SIDES : ["track"];
  const kinds = real ? KINDS.map(([k]) => k) : [...KINDS.map(([k]) => k), "exact"];
  const [lo, hi] = extent(keys.flatMap((k) => kinds.flatMap((q) => curves[k][q])).filter((v) => v > 0)) ?? [0.1, 10];
  const y = log(lo / 1.12, hi * 1.12, box.bottom, box.top);
  svg.append(yAxis(y, logTicks(...y.domain), 0, box.left, box.right, { format: plain }));
  if (real) {
    const km = logTicks(list[0].km * 0.95, list.at(-1).km * 1.05).filter((v) => !small || ![0.5, 2].includes(v));
    svg.append(
      label(0, box.bottom + 18, "km", { class: "quiet" }),
      s("g", { class: "axis" }, km.map((v) => [
        s("path", { d: `M${x(v)} ${box.bottom}v5`, class: "tick" }),
        label(x(v), box.bottom + 18, plain(v), { "text-anchor": "middle" }),
      ]).flat()));
  }

  const chosen = beyond() ? longer : px[state.stop];
  svg.append(s("path", { d: `M${chosen} ${box.top}V${box.bottom}`, class: "here" }));
  const line = (values, className) => s("path", {
    d: path(values.map((v, i) => [px[i], v > 0 ? y(v) : null])), class: className,
  });
  for (const k of keys) {
    const c = curves[k];
    const side = real ? k : "neutral";
    if (!real) svg.append(line(c.exact, "line exact"));
    svg.append(line(c.independent, `line dotted ${side}`), line(c.correlated, `line ${side}`));
    c.measured.forEach((v, i) => v > 0 && svg.append(mark(side, px[i], y(v), i === state.stop ? 6 : 4.2)));
  }
  if (!small) {
    const { independent, correlated } = curves[keys[0]];
    const apart = Math.abs(y(independent.at(-1)) - y(correlated.at(-1))) > 16;
    const note = (v, text) => v > 0 && svg.append(label(px.at(-1) + 11, y(v) + 4, text, { class: "halo" }));
    note(correlated.at(-1), apart ? "with correlation" : "all agree");
    if (apart) note(independent.at(-1), "if unrelated");
  }
  const area = s("rect", { x: box.left, y: box.top, width: box.right - box.left, height: box.bottom - box.top + 24, class: "hit pick" });
  const stops = [...px, longer];
  area.addEventListener("pointermove", (event) => {
    const i = nearest(event, svg, stops);
    if (i >= list.length) return showTip(event.clientX, event.clientY, "Longer averages", [["no data", "a window holds too few blocks"]]);
    showTip(event.clientX, event.clientY, lengthText(list[i]), keys.flatMap((k) => kinds.map((q) =>
      [`${num(curves[k][q][i], 2)} cm`, `${real ? `${k.toUpperCase()}, ` : ""}${SHORT[q]}`, real ? k : undefined])));
  });
  area.addEventListener("pointerleave", hideTip);
  area.addEventListener("click", (event) => {
    state.stop = nearest(event, svg, stops);
    input.value = state.stop;
    describe();
    refresh();
  });
  svg.append(area);
  return svg;
}

const SHORT = { independent: "if unrelated", correlated: "with correlation", measured: "measured", exact: "exact" };

// ----------------------------------------------------------------------------- side

/** How each of the three numbers is drawn. */
function sample(kind) {
  const svg = s("svg", { width: 26, height: 10, "aria-hidden": "true", class: "swatch" });
  if (kind === "measured") svg.append(mark("neutral", 13, 5, 4));
  else svg.append(s("path", { d: "M0 5H26", class: `line neutral ${kind === "independent" ? "dotted" : kind === "exact" ? "exact" : ""}` }));
  return svg;
}
const named = (kind, text) => h("span", {}, sample(kind), ` ${text}`);
const stacked = (t, digits = 1, unit = "%") => (isNumber(t?.mean)
  ? h("span", {}, h("strong", {}, `${num(t.mean, digits)}${unit}`), h("br"), h("small", {}, interval(t, digits)))
  : "no data");

function side() {
  $("averaging-remarks").replaceChildren(...remarks());
  $("averaging-side").replaceChildren(...(state.source === "observed" ? observedSide() : simulatedSide()));
}

const CORRELATION = {
  same: "the same",
  changes: "different, correlation changes it",
  undecided: "clear in one and not in the other",
  "not enough passes": "not known, too few passes",
};

function observedSide() {
  const { config, observed } = state.bundle;
  const { decision, bands } = observed;
  const b = band();
  const a = config.averaging;
  const last = rows().at(-1);
  const row = at(rows());
  const length = row ? lengthText(row) : `longer than ${count(last.records)} records`;
  const primary = config.bands.primary;
  const range = `${num(bands[primary[0]].low_m, 0)} to ${num(bands[primary.at(-1)].high_m, 0)} m`;
  const out = [];
  if (!row) {
    out.push(h("p", { class: "warn" },
      `No data for averages longer than ${count(last.records)} records. A window is ${count(a.window)} records long, so it would hold too few blocks to measure their scatter.`));
  }
  out.push(h("h3", {}, `Scatter in waves of ${b.label}, ${length}`));
  if (!b.curves) {
    out.push(h("p", { class: "warn" },
      `No data for waves of ${b.label}. No pass has ${count(a.min_windows)} complete windows of ${count(a.window)} records in this band.`));
  } else {
    const near = b.curves.a.correlation?.[1];
    out.push(
      table(["", "A, cm", "B, cm", "Gain"], KINDS.map(([q, text]) => [
        named(q, text), num(at(b.curves.a[q]), 2), num(at(b.curves.b[q]), 2), stacked(at(b.gain_percent[q])),
      ]), { className: "three" }),
      h("p", { class: "note" }, "Gain: how much less scatter B has than A, with its 95% interval over passes. ",
        b.n_passes_averaging < config.bands.min_passes
          ? h("span", { class: "warn" }, `Weak: ${count(b.n_passes_averaging)} passes, ${count(config.bands.min_passes)} needed for an interval.`)
          : `${count(b.n_passes_averaging)} passes, ${count(b.windows)} windows.`,
        isNumber(near) ? ` Correlation of direct neighbours: ${num(near, 2)} in A, ${num(b.curves.b.correlation[1], 2)} in B.` : null),
    );
  }
  out.push(
    h("h3", {}, `Choice over the primary bands, ${range}`, row && !row.decides ? " (exploratory)" : null),
    table(["", "Gain", "Score, B minus A", "Choice"], KINDS.map(([q, text]) => [
      named(q, text), stacked(row?.[q].gain_percent), stacked(row?.[q].score_b_minus_a_cm, 3, " cm"),
      row ? h("strong", {}, row[q].choice) : "no data",
    ]), { className: "three" }),
    row ? h("p", {}, `Choice without and with correlation: ${CORRELATION[row.correlation] ?? row.correlation}. `,
      row.decides ? "This length decides." : `Exploratory. Only ${count(decision.reference_records)} records (${num(decision.km_at_reference, 1)} km) decides.`) : null,
    h("p", { class: "note" },
      `The gains with and without correlation differ mostly because of the sea that A and B share, not because of correlated noise. All gains depend on the window that a straight line is taken out of, here ${num(decision.window_km, 0)} km.`),
    h("p", { class: "note" },
      `Score of A: its scatter. Score of B: its scatter combined with the part of the shift that changes with the sea, after a constant ${num(decision.constant_shift_removed_cm, 2)} cm is taken out. That part is the cost of switching from A to B without refitting the sea-state correction. B is chosen when the whole interval is below zero, A when it is above.`),
  );
  return out.filter(Boolean);
}

/** What the chart does and does not show, under the slider. */
function remarks() {
  if (state.source !== "observed") return [];
  const { config, observed } = state.bundle;
  const { formula_check: check, decision } = observed;
  return [
    h("p", {}, "The scatter includes real sea-level structure, the same in A and B. It is not pure instrument noise."),
    h("p", { class: "note" }, `Scatter is the standard deviation of the average, inside windows of ${count(config.averaging.window)} records (${num(decision.window_km, 0)} km) with a straight line taken out of each.`,
      isNumber(check?.relative) && check.band
        ? ` In the primary bands the prediction with correlation and the measured blocks differ by at most ${num(check.relative * 100, 1)}%.` : ""),
  ];
}

function simulatedSide() {
  const t = state.bundle.simulated.tracks[state.track];
  const length = beyond() ? `longer than ${count(rows().at(-1).records)} records` : lengthText(rows()[state.stop]).split(",")[0];
  return [
    h("p", {}, "Errors with a known correlation, put through the same code as the real passes. The exact scatter comes from the known covariance, without random numbers and without the code under test."),
    h("h3", {}, `${t.label}, ${length}`),
    table(["", "Scatter, cm"], [["exact", "Exact"], ...KINDS].map(([q, text]) => [named(q, text), num(at(t[q]), 3)]), { className: "three" }),
    h("p", { class: "note" }, `Largest gap between measured and exact at any length: ${isNumber(t.largest_relative_error) ? `${num(t.largest_relative_error * 100, 1)}%` : "no data"}.`),
    h("p", { class: "note" }, "Built from ", t.parts.map((p) =>
      `errors of ${num(p.sigma_cm, 0)} cm with a correlation of ${num(p.phi, 2)} between neighbours`).join(", plus "), "."),
    beyond() ? h("p", { class: "warn" }, "No data for longer averages: a window holds too few blocks.") : null,
  ].filter(Boolean);
}

function numbersTable() {
  const list = rows();
  if (state.source === "simulated") {
    const t = state.bundle.simulated.tracks[state.track];
    return table(["Records", "Exact, cm", "Measured, cm", "Correlated, cm", "Independent, cm"],
      list.map((r, i) => [count(r.records), ...["exact", "measured", "correlated", "independent"].map((q) => num(t[q][i], 4))]));
  }
  const { curves, gain_percent: gains, label: name } = band();
  const pair = (v, digits) => (isNumber(v?.mean) ? `${num(v.mean, digits)} (${interval(v, digits)})` : "no data");
  const parts = [
    curves
      ? table(["Records", "km", ...SIDES.flatMap((k) => KINDS.map(([q]) => `${k.toUpperCase()} ${SHORT[q]}, cm`)), "Measured gain, %"],
        list.map((r, i) => [count(r.records), num(r.km, 2), ...SIDES.flatMap((k) => KINDS.map(([q]) => num(curves[k][q][i], 3))),
          pair(gains.measured[i], 1)]), { caption: `Waves of ${name}` })
      : h("p", {}, `No data for waves of ${name}.`),
    table(["Records", "km", ...KINDS.flatMap(([q]) => [
      `Gain ${SHORT[q]}, %`, `Score, B minus A ${SHORT[q]}, cm`, `Scatter only, B minus A ${SHORT[q]}, cm`, "Choice",
    ]), "Variance removed by B, cm\u00b2", "Without and with correlation"],
    list.map((r) => [`${count(r.records)}${r.decides ? ", decides" : ", exploratory"}`, num(r.km, 2), ...KINDS.flatMap(([q]) => [
      pair(r[q].gain_percent, 1), pair(r[q].score_b_minus_a_cm, 3), pair(r[q].scatter_b_minus_a_cm, 3), r[q].choice,
    ]), pair(r.variance_removed_cm2, 3), r.correlation]), {
      caption: "All primary bands. The gains with and without correlation differ mostly because of the sea that A and B share.",
    }),
  ];
  return h("div", {}, ...parts);
}

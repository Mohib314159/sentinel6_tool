// The main chart in three views, each with its own kind of evidence.

import {
  $, choice, count, h, hideTip, interval, isNumber, num, numbers, plural, short, showTip, swatch,
  table,
} from "./ui.js";
import {
  canvas, extent, hatch, label, linear, mark, nearest, niceDomain, path, responsive, s, ticks,
  xAxis, yAxis,
} from "./plot.js";

const SIDES = ["a", "b"];
export const TAGS = {
  observed: "Observed",
  injected: "Injected delay",
  simulated: "Simulated",
};
const TITLES = {
  observed: "Real echoes",
  injected: "Known delay added",
  simulated: "Simulated echoes",
};
const state = { view: "observed", band: null, looks: null, snr: null, decay: null, measure: "bias_cm", bundle: null };
let render = null;
let fill = null;
let openWorst = null;
let renderLeft = null;

export function setTag(node, kind) {
  node.className = `tag ${kind}`;
  node.textContent = TAGS[kind];
}

export function showResults(bundle, onWorst) {
  const { looks, snr, decay_gates: decays } = bundle.simulated.echoes.settings;
  openWorst = onWorst;
  state.bundle = bundle;
  const bands = bundle.observed.bands;
  if (state.band === null || !bands[state.band]) state.band = bundle.config.bands.rough;
  if (!looks.includes(state.looks)) state.looks = looks.at(-1);
  if (!snr.includes(state.snr)) state.snr = snr[Math.floor(snr.length / 2)];
  if (!decays.includes(state.decay)) state.decay = decays[0];
  $("results-view").replaceChildren(choice("view", "Evidence",
    Object.entries(TITLES).map(([value, text]) => ({ value, label: text })), state.view, (v) => {
      state.view = v;
      update();
    }, { showLegend: false }));
  if (!render) {
    render = responsive($("results-plot"), (width) => DRAW[state.view](width));
    renderLeft = responsive($("left-plot"), drawLeft);
    fill = numbers($("results-numbers"), "Numbers behind this chart", () => TABLE[state.view]());
  }
  update();
}

function update() {
  setTag($("results-tag"), state.view);
  $("results-caption").replaceChildren(...CAPTION[state.view]());
  $("results-controls").replaceChildren(...(state.view === "simulated" ? simulatedControls() : []));
  render();
  fill();
  side();
  $("left").hidden = state.view !== "observed";
  if (state.view === "observed") {
    const { echoes } = state.bundle.config.stacking;
    $("left-note").textContent = `Mean shift of single echoes, and of averages of ${count(echoes)} aligned neighbours from the same places. What stays comes from the shape of the echo, the rest came from speckle. Approximate.`;
    renderLeft();
  }
}

const side = () => $("results-side").replaceChildren(...SIDE[state.view]());
const dl = (rows) => h("dl", {}, rows.map(([t, d]) => [h("dt", {}, t), h("dd", {}, d)]).flat());
const legend = () => h("p", { class: "legend" },
  ...SIDES.flatMap((k) => [swatch(k), ` ${state.bundle.labels[k]} `]));

// -------------------------------------------------------------- observed: shift by sea state

/** The band that holds the worst echo used, from that echo's own wave height. */
function worstBand() {
  const { examples, observed } = state.bundle;
  const worst = examples.find((e) => e.name === "worst_used_1");
  return worst ? observed.bands.findIndex((b) => worst.swh_m >= b.low_m && worst.swh_m < b.high_m) : -1;
}

function drawObserved(width) {
  const { bands } = state.bundle.observed;
  const small = width < 560;
  const height = small ? 340 : 380;
  const box = { left: 54, right: width - 6, top: 42, bottom: height - 82 };
  const values = bands.flatMap((b) => [...Object.values(b.shift_cm.per_pass), b.shift_cm.mean, b.shift_cm.low, b.shift_cm.high]);
  const [d0, d1] = niceDomain(...(extent([0, ...values]) ?? [-1, 1]), 5);
  const yt = ticks(d0, d1, 5);
  const y = linear(d0, d1, box.bottom, box.top);
  const step = (box.right - box.left) / bands.length;
  const centre = (i) => box.left + step * (i + 0.5);
  const lines = hatch();
  const worst = worstBand();
  const svg = canvas(width, height, "Shift of B against A in each sea-state band");
  svg.setAttribute("role", "group");
  svg.append(
    lines.defs,
    label(0, 12, "Range from B minus range from A, cm", { class: "axis-title" }),
    label(box.right, 12, small ? "above 0: B is longer" : "above zero, B gives the longer range",
      { class: "quiet", "text-anchor": "end" }),
  );
  bands.forEach((b, i) => {
    if (b.weak) svg.append(s("rect", { x: box.left + step * i + 1, y: box.top, width: step - 2, height: box.bottom - box.top, fill: lines.fill }));
  });
  svg.append(
    yAxis(y, yt.values, yt.digits, box.left, box.right, { format: (v) => num(v, yt.digits, { sign: true }) }),
    s("path", { d: `M${box.left} ${y(0)}H${box.right}`, class: "zero" }),
  );
  bands.forEach((b, i) => {
    const t = b.shift_cm;
    const cx = centre(i);
    const dot = cx - step * 0.17;
    const passes = Object.entries(t.per_pass);
    const gap = Math.min(9, (step * 0.5) / Math.max(passes.length, 1));
    const g = s("g", {
      class: "band", tabindex: 0, role: "button", "data-band": i, "aria-pressed": String(i === state.band),
      "aria-label": `${b.label}: shift ${num(t.mean, 1)} cm, ${interval(t)}, ${plural(b.n_passes, "pass", "passes")}`,
      onclick: () => pick(i),
      onkeydown: (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); pick(i); }
      },
      onfocus: () => tip(g.getBoundingClientRect().right, g.getBoundingClientRect().top + 60),
      onblur: hideTip,
      onpointermove: (event) => tip(event.clientX, event.clientY, near(event)),
      onpointerleave: hideTip,
    });
    const passX = (j) => cx - step * 0.02 + j * gap;
    const near = (event) => {
      const boxOf = svg.getBoundingClientRect();
      const px = event.clientX - boxOf.left;
      const py = event.clientY - boxOf.top;
      return passes.findIndex(([, v], j) => Math.hypot(passX(j) - px, y(v) - py) < 9);
    };
    const tip = (px, py, j = -1) => showTip(px, py, `${b.label}${b.weak ? ", too few passes" : ""}`, [
      ...(j >= 0 ? [[`${num(passes[j][1], 2)} cm`, `pass ${passes[j][0]}`]] : []),
      [isNumber(t.mean) ? `${num(t.mean, 2)} cm` : "no data", "mean of the passes"],
      [interval(t, 2), "95% interval"],
      [count(b.echoes.common), "echoes used"],
    ]);
    g.append(
      s("rect", { x: box.left + step * i + 1, y: box.top - 18, width: step - 2, height: box.bottom - box.top + 80, class: "hit" }));
    if (!isNumber(t.mean)) {
      g.append(label(cx, (box.top + box.bottom) / 2, "no data", { "text-anchor": "middle", class: "warn" }));
    } else {
      passes.forEach(([, v], j) => g.append(s("circle", { cx: passX(j), cy: y(v), r: 3.5, class: "pass" })));
      if (isNumber(t.low)) {
        g.append(s("path", {
          d: `M${dot} ${y(t.low)}V${y(t.high)}M${dot - 5} ${y(t.low)}h10M${dot - 5} ${y(t.high)}h10`, class: "bar",
        }));
      }
      g.append(s("circle", { cx: dot, cy: y(t.mean), r: 5.5, class: b.weak ? "mean weak" : "mean" }));
    }
    if (i === worst && !small)
      g.append(label(cx, box.top - 4, "worst echo is here", { "text-anchor": "middle", class: "quiet" }));
    if (b.weak)
      g.append(label(cx, box.top + 15, small ? "weak" : "weak: few passes", { "text-anchor": "middle", class: "warn" }));
    const middle = { "text-anchor": "middle" };
    g.append(
      label(cx, box.bottom + 20, small ? b.label.replace(" m", "") : b.label, { ...middle, class: "strong" }),
      label(cx, box.bottom + 38, count(b.n_passes), middle),
      label(cx, box.bottom + 55, count(b.echoes.common), middle),
    );
    svg.append(g);
  });
  svg.append(
    label(0, box.bottom + 38, "passes", { class: "quiet" }),
    label(0, box.bottom + 55, "echoes", { class: "quiet" }),
    label(box.right, height - 4, "Significant wave height, m", { class: "axis-title", "text-anchor": "end" }),
  );
  return svg;

  function pick(i) {
    state.band = i;
    for (const g of svg.querySelectorAll(".band"))
      g.setAttribute("aria-pressed", String(Number(g.dataset.band) === i));
    side();
  }
}

function observedSide() {
  const { observed, config } = state.bundle;
  const b = observed.bands[state.band];
  const t = b.shift_cm;
  const share = (v) => (isNumber(v) ? `${num(v * 100, 2)}%` : "no data");
  const cm = (v, sign = false) => (isNumber(v) ? `${num(v, 2, { sign })} cm` : "no data");
  const worst = worstBand();
  return [
    h("p", {}, "Shift is the range from B minus the range from A for the same echo. It says how far apart the two options are, not which one is right."),
    h("p", { class: "note" }, "Black dot and bar: mean of the passes and its 95% Student interval. Faint dots: single passes. Each pass counts once."),
    h("h3", {}, `Sea state ${b.label}`),
    dl([
      ["Mean shift", h("strong", {}, cm(t.mean, true))],
      ["95% interval", b.weak
        ? h("span", { class: "warn" }, `none: ${plural(b.n_passes, "pass", "passes")}, ${config.bands.min_passes} needed`)
        : `${interval(t, 2, true)} cm`],
      ["Median echo", cm(b.shift_median_cm.mean, true)],
      ["95% of echoes", isNumber(b.shift_p95_abs_cm) ? `within ${cm(b.shift_p95_abs_cm)}` : "no data"],
      ["Echoes", `${count(b.echoes.common)} used of ${count(b.echoes.attempted)} attempted`],
      ["Jumped", `${share(b.all_valid.share_jumped)} of answered pairs sit on different parts of the echo`],
    ]),
    h("p", {},
      h("button", { type: "button", id: "show-worst", onclick: openWorst }, "Show the worst echo"),
      worst >= 0 ? h("span", { class: "note" }, ` It is in the ${observed.bands[worst].label} band.`) : null),
  ];
}

/** Under the shift chart, on the same columns: single echoes against averaged ones. */
function drawLeft(width) {
  const { bands } = state.bundle.observed;
  const small = width < 560;
  const height = 214;
  const box = { left: 54, right: width - 6, top: 26, bottom: height - 62 };
  const all = bands.flatMap((b) => [b.averaged_echoes.single_cm, b.averaged_echoes.averaged_cm]);
  const [d0, d1] = niceDomain(...(extent([0, ...all]) ?? [-1, 1]), 3);
  const yt = ticks(d0, d1, 3);
  const y = linear(d0, d1, box.bottom, box.top);
  const step = (box.right - box.left) / bands.length;
  const svg = canvas(width, height, "Shift of single echoes and of averaged echoes in each sea-state band");
  svg.append(
    label(0, 12, "Shift, cm", { class: "axis-title" }),
    yAxis(y, yt.values, yt.digits, box.left, box.right, { format: (v) => num(v, yt.digits, { sign: true }) }),
    s("path", { d: `M${box.left} ${y(0)}H${box.right}`, class: "zero" }),
    label(0, box.bottom + 38, "groups", { class: "quiet" }),
  );
  const middle = { "text-anchor": "middle" };
  bands.forEach((b, i) => {
    const { groups, single_cm: single, averaged_cm: averaged } = b.averaged_echoes;
    const cx = box.left + step * (i + 0.5);
    svg.append(
      label(cx, box.bottom + 20, small ? b.label.replace(" m", "") : b.label, { ...middle, class: "strong" }),
      label(cx, box.bottom + 38, count(groups), middle));
    if (!isNumber(single) || !isNumber(averaged)) {
      svg.append(label(cx, (box.top + box.bottom) / 2, "no data", { ...middle, class: "warn" }));
      return;
    }
    const [p, q] = [cx - step * 0.17, cx + step * 0.12];
    svg.append(
      s("path", { d: `M${p} ${y(single)}L${q} ${y(averaged)}`, class: "link" }),
      s("circle", { cx: p, cy: y(single), r: 5, class: "mean" }),
      s("circle", { cx: q, cy: y(averaged), r: 5, class: "mean weak" }));
    const area = s("rect", { x: box.left + step * i, y: box.top, width: step, height: box.bottom - box.top + 44, class: "hit" });
    area.addEventListener("pointermove", (event) => showTip(event.clientX, event.clientY, b.label, [
      [`${num(single, 2)} cm`, "single echoes"], [`${num(averaged, 2)} cm`, "averaged echoes"], [count(groups), "groups"]]));
    area.addEventListener("pointerleave", hideTip);
    svg.append(area);
  });
  svg.append(
    label(box.right, 12, "filled: single echoes, hollow: averaged", { "text-anchor": "end", class: "quiet" }),
    label(box.right, height - 4, "Significant wave height, m", { class: "axis-title", "text-anchor": "end" }));
  return svg;
}

function observedTable() {
  return table(
    ["Wave height", "Passes", "Echoes used", "Mean, cm", "95% interval, cm", "Median echo, cm", "Spread, cm", "95% within, cm", "Single echoes in groups, cm", "Averaged echoes, cm", "Groups", "Per pass, cm"],
    state.bundle.observed.bands.map((b) => [
      b.label + (b.weak ? " (weak)" : ""), count(b.n_passes), count(b.echoes.common),
      num(b.shift_cm.mean, 2), interval(b.shift_cm, 2), num(b.shift_median_cm.mean, 2),
      num(b.shift_spread_cm, 2), num(b.shift_p95_abs_cm, 2),
      num(b.averaged_echoes.single_cm, 2), num(b.averaged_echoes.averaged_cm, 2), count(b.averaged_echoes.groups),
      Object.entries(b.shift_cm.per_pass).map(([p, v]) => `${p}: ${num(v, 2)}`).join(", ") || "no data",
    ]), { className: "last-wide" });
}

// -------------------------------------------------------- injected: error of a known delay

const delayBands = () => {
  const groups = new Map();
  for (const r of state.bundle.injected_delay) {
    if (!groups.has(r.swh_low_m)) groups.set(r.swh_low_m, []);
    groups.get(r.swh_low_m).push(r);
  }
  return [...groups.values()];
};
const bandName = (r) => `${num(r.swh_low_m, 0)} to ${num(r.swh_high_m, 0)} m`;

function drawInjected(width) {
  const panels = delayBands();
  const columns = width > 760 ? Math.min(4, panels.length) : width > 520 ? 2 : 1;
  const gap = 14;
  const left = 46;
  const size = { width: (width - left - gap * (columns - 1)) / columns, height: columns === 1 ? 190 : columns === 2 ? 210 : 330 };
  const rowsOf = Math.ceil(panels.length / columns);
  const top = 18;
  const height = top + rowsOf * size.height;
  const all = state.bundle.injected_delay;
  const [lo, hi] = extent(all.flatMap((r) => [r.p95_abs_error_cm, isNumber(r.p95_abs_error_cm) ? -r.p95_abs_error_cm : null])) ?? [-1, 1];
  const yt = ticks(...niceDomain(lo, hi, 5), 5);
  const span = extent(all.map((r) => r.delta_cm));
  const svg = canvas(width, height, "Error of the recovered displacement against the injected delay, per sea-state band");
  svg.append(label(0, 12, "Recovered minus injected displacement, cm", { class: "axis-title" }));
  panels.forEach((rows, i) => {
    const column = i % columns;
    const x0 = left + column * (size.width + gap);
    const y0 = top + Math.floor(i / columns) * size.height;
    const box = { left: x0, right: x0 + size.width, top: y0 + 28, bottom: y0 + size.height - 40 };
    const x = linear(span[0], span[1], box.left + 14, box.right - 14);
    const y = linear(yt.values[0], yt.values.at(-1), box.bottom, box.top);
    const deltas = [...new Set(rows.map((r) => r.delta_gates))];
    const at = deltas.map((d) => x(rows.find((r) => r.delta_gates === d).delta_cm));
    svg.append(
      label(box.left, y0 + 18, `Waves ${bandName(rows[0])}`, { class: "strong" }),
      yAxis(y, yt.values, yt.digits, box.left, box.right, { numbers: column === 0 }),
      s("path", { d: `M${box.left} ${y(0)}H${box.right}`, class: "zero" }),
      xAxis(x, ticks(span[0], span[1], 4).values, 0, box.bottom),
    );
    for (const r of rows) {
      const px = x(r.delta_cm) + (r.side === "a" ? -4.5 : 4.5);
      if (!isNumber(r.median_error_cm)) {
        svg.append(label(px, y(0) - 6, "\u00d7", { class: "warn", "text-anchor": "middle" }));
        continue;
      }
      const p = r.p95_abs_error_cm;
      svg.append(
        s("path", { d: `M${px} ${y(p)}V${y(-p)}M${px - 3} ${y(p)}h6M${px - 3} ${y(-p)}h6`, class: `line thin ${r.side}` }),
        s("path", { d: `M${px} ${y(r.median_error_cm + r.spread_cm)}V${y(r.median_error_cm - r.spread_cm)}`, class: `line thick ${r.side}` }),
        mark(r.side, px, y(r.median_error_cm), 3.6),
      );
    }
    const panel = s("rect", { x: box.left, y: box.top, width: size.width, height: box.bottom - box.top + 24, class: "hit" });
    panel.addEventListener("pointermove", (event) => {
      const d = deltas[nearest(event, svg, at)];
      const pair = SIDES.map((k) => rows.find((r) => r.delta_gates === d && r.side === k)).filter(Boolean);
      showTip(event.clientX, event.clientY, `${num(pair[0].delta_cm, 2, { sign: true })} cm (${num(d, 2, { sign: true })} gate), waves ${bandName(pair[0])}`,
        pair.flatMap((r) => [
          [`${num(r.median_error_cm, 3)} cm`, `${r.side.toUpperCase()}, median error`, r.side],
          [`${num(r.spread_cm, 2)} cm`, "spread"],
          [`${num(r.p95_abs_error_cm, 2)} cm`, "95% within"],
          [`${count(r.n_failed)} of ${count(r.n_attempted)}`, "failed"],
        ]));
    });
    panel.addEventListener("pointerleave", hideTip);
    svg.append(panel);
  });
  svg.append(label(width - 2, height - 4, "Injected delay as range, cm", { class: "axis-title", "text-anchor": "end" }));
  return svg;
}

function injectedSide() {
  const rows = state.bundle.injected_delay;
  const failed = rows.filter((r) => r.n_failed > 0);
  const passes = extent(rows.map((r) => r.n_passes));
  const attempted = extent(rows.map((r) => r.n_attempted));
  const same = ([p, q]) => (p === q ? count(p) : `${count(p)} to ${count(q)}`);
  return [
    h("p", {}, "Real echoes moved by a known amount, then timed again. A good method returns the amount that was put in."),
    legend(),
    h("p", { class: "note" }, "Mark: median error. Thick bar: robust spread either side of it. Thin bar: 95% of the errors lie inside it. One scale for all bands."),
    dl([
      ["Echoes", passes ? `${same(attempted)} per band and delay, from ${same(passes)} passes` : "no data"],
      ["Failed", failed.length
        ? h("span", { class: "warn" }, failed.map((r) =>
          `${r.side.toUpperCase()} ${count(r.n_failed)} of ${count(r.n_attempted)} at ${num(r.delta_cm, 1, { sign: true })} cm, waves ${bandName(r)}`).join("; "))
        : "none, at any delay"],
    ]),
    h("p", { class: "note" }, "At zero and at one whole gate the samples are the same ones, only moved. Those points check the code. Half a gate either way is one experiment, because the two differ by a whole gate."),
  ];
}

function injectedTable() {
  return table(
    ["Wave height", "Side", "Delay, gates", "Delay, cm", "Median error, cm", "Spread, cm", "95% within, cm", "Failed", "Attempted", "Jumped, %"],
    state.bundle.injected_delay.map((r) => [
      bandName(r), r.side.toUpperCase(), num(r.delta_gates, 2), num(r.delta_cm, 2), short(r.median_error_cm, 3),
      short(r.spread_cm, 3), short(r.p95_abs_error_cm, 3), count(r.n_failed), count(r.n_attempted),
      isNumber(r.share_jumped) ? num(r.share_jumped * 100, 2) : "no data",
    ]));
}

// ------------------------------------------------------------ simulated: known epoch

const MEASURES = {
  bias_cm: ["Bias", "Mean error against the true position, cm"],
  precision_cm: ["Precision", "Spread, wild answers included, cm"],
  rmse_cm: ["RMSE", "Spread and noise bias together, cm"],
};
const simulatedRows = () => state.bundle.simulated.echoes.rows
  .filter((r) => r.looks === state.looks && r.snr === state.snr && r.decay_gates === state.decay);

function simulatedControls() {
  const { looks, snr, decay_gates: decays } = state.bundle.simulated.echoes.settings;
  const broad = Math.max(...decays);
  const set = (key) => (v) => { state[key] = v; $("results-caption").replaceChildren(...CAPTION.simulated()); render(); fill(); };
  const plainOptions = (values) => values.map((v) => ({ value: v, label: count(v) }));
  return [
    choice("measure", "Error", Object.entries(MEASURES).map(([value, [text]]) => ({ value, label: text })), state.measure, set("measure"), { showLegend: false }),
    choice("looks", "Looks", plainOptions(looks), state.looks, set("looks")),
    choice("snr", "Peak over noise", plainOptions(snr), state.snr, set("snr")),
    choice("decay", "Peak shape", decays.map((v) => ({ value: v, label: v === broad ? "Broad" : "Sharp" })), state.decay, set("decay")),
  ];
}

function drawSimulated(width) {
  const rows = simulatedRows();
  const small = width < 560;
  const height = small ? 390 : 400;
  const box = { left: small ? 62 : 76, right: width - 26, top: 34, bottom: height - 126 };
  const key = state.measure;
  const bias = key === "bias_cm";
  const values = rows.flatMap((r) => SIDES.flatMap((k) => [r[k][key], bias ? r[k].noise_free_bias_cm : null]));
  const [d0, d1] = niceDomain(...(extent([0, ...values]) ?? [0, 1]), 5);
  const yt = ticks(d0, d1, 5);
  const edges = rows.map((r) => r.edge_gates);
  const x = linear(edges[0], edges.at(-1), box.left + 16, box.right - 16);
  const y = linear(d0, d1, box.bottom, box.top);
  const svg = canvas(width, height, `${MEASURES[key][0]} of A and B against edge width`);
  svg.append(
    label(0, 12, MEASURES[key][1], { class: "axis-title" }),
    yAxis(y, yt.values, yt.digits, box.left, box.right),
    s("path", { d: `M${box.left} ${y(0)}H${box.right}`, class: "zero" }),
    s("g", { class: "axis" }, edges.map((v) => label(x(v), box.bottom + 20, num(v, 1), { "text-anchor": "middle", class: "strong" }))),
    label(0, box.bottom + 20, small ? "edge" : "edge width", { class: "quiet" }),
  );
  if (bias) {
    for (const k of SIDES)
      svg.append(s("path", { d: path(rows.map((r) => [x(r.edge_gates), isNumber(r[k].noise_free_bias_cm) ? y(r[k].noise_free_bias_cm) : null])), class: `line thin faint ${k}` }));
    const last = rows.at(-1);
    if (isNumber(last.a.noise_free_bias_cm))
      svg.append(label(x(last.edge_gates) - 34, y(last.a.noise_free_bias_cm) + 12, "without speckle", { class: "quiet halo", "text-anchor": "end" }));
  }
  for (const k of SIDES) {
    const points = rows.map((r) => [x(r.edge_gates), isNumber(r[k][key]) ? y(r[k][key]) : null]);
    svg.append(s("path", { d: path(points), class: `line ${k}` }),
      ...points.filter((p) => isNumber(p[1])).map(([px, py]) => mark(k, px, py, 4.5)));
    const end = points.findLast((p) => isNumber(p[1]));
    if (end) svg.append(label(end[0] + 10, end[1] + 4, k.toUpperCase(), { class: "strong" }));
  }
  const total = rows[0]?.a.n;
  [["failed", "a"], ["failed", "b"], ["wild", "a"], ["wild", "b"]].forEach(([name, k], i) => {
    const py = box.bottom + 42 + i * 17;
    svg.append(label(0, py, `${name} ${k.toUpperCase()}`, { class: "quiet" }));
    rows.forEach((r) => svg.append(label(x(r.edge_gates), py, count(r[k][name]), {
      "text-anchor": "middle", class: r[k][name] > 0 ? "warn" : null,
    })));
  });
  svg.append(label(box.right, height - 4, `Edge width in gates. Counts out of ${count(total)} echoes`, { class: "axis-title", "text-anchor": "end" }));
  const cross = s("path", { class: "cross" });
  const area = s("rect", { x: box.left, y: box.top, width: box.right - box.left, height: height - box.top - 20, class: "hit" });
  area.addEventListener("pointermove", (event) => {
    const r = rows[nearest(event, svg, edges.map(x))];
    cross.setAttribute("d", `M${x(r.edge_gates)} ${box.top}V${box.bottom}`);
    showTip(event.clientX, event.clientY, `Edge ${num(r.edge_gates, 1)} gates`, SIDES.flatMap((k) => [
      [isNumber(r[k][key]) ? `${num(r[k][key], 2)} cm` : "no answer", `${k.toUpperCase()}, ${MEASURES[key][0]}`, k],
      [count(r[k].wild), "wild"],
      [count(r[k].failed), "failed"],
    ]));
  });
  area.addEventListener("pointerleave", () => { cross.removeAttribute("d"); hideTip(); });
  svg.append(cross, area);
  return svg;
}

function simulatedSide() {
  const { settings } = state.bundle.simulated.echoes;
  return [
    h("p", {}, "A step blurred by a known width, with random speckle. The true position is known, so the error is known."),
    h("p", {}, h("strong", {}, "The edge width is not a wave height, and the echo is not a Sentinel-6 model.")),
    legend(),
    dl([
      ["Bias", "mean error. The dashed line is the part without speckle: half power is not the true position, so this part is a matter of definition."],
      ["Precision", "spread of the error, wild answers included"],
      ["RMSE", "that spread and the bias caused by noise together, without the definition part"],
      ["Wild", "an answer that followed another feature"],
      ["Failed", "no answer"],
      ["Looks", "independent samples averaged into one echo. More looks, less speckle."],
      ["Peak shape", `how fast the echo falls after its peak: over ${count(Math.max(...settings.decay_gates))} gates (broad) or ${count(Math.min(...settings.decay_gates))} (sharp, as in calm seas)`],
      ["Echoes", `${count(settings.echoes)} per point, the same ones for A and B`],
    ]),
  ];
}

function simulatedTable() {
  const cells = (r, k) => [
    ...["bias_cm", "bias_se_cm", "noise_free_bias_cm", "noise_bias_cm", "precision_cm", "rmse_cm"].map((key) => num(r[k][key], 2)),
    count(r[k].wild), count(r[k].failed),
  ];
  return table(
    ["Edge width, gates", "Side", "Bias, cm", "Its standard error, cm", "Bias without speckle, cm", "Bias caused by noise, cm", "Precision, cm", "RMSE, cm", "Wild", "Failed"],
    simulatedRows().flatMap((r) => SIDES.map((k) => [num(r.edge_gates, 1), k.toUpperCase(), ...cells(r, k)])));
}

const DRAW = { observed: drawObserved, injected: drawInjected, simulated: drawSimulated };
const TABLE = { observed: observedTable, injected: injectedTable, simulated: simulatedTable };
const SIDE = { observed: observedSide, injected: injectedSide, simulated: simulatedSide };
const CAPTION = {
  observed: () => ["How far B moves the range, by sea state. Pick a band for its numbers."],
  injected: () => ["How well A and B return a displacement that was put in, by sea state."],
  simulated: () => [`Error of A and B when the truth is known, at ${count(state.looks)} looks and a peak ${count(state.snr)} times the noise. The peak falls over ${count(state.decay)} gates.`],
};

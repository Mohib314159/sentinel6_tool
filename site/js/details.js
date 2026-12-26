// Collapsed tables: each pass, the input files, retention and failures, processing time.

import { $, count, h, interval, isNumber, num, scroller, table } from "./ui.js";
import { setTag } from "./results.js";

const PRIMARY = {
  gain_percent: ["Gain, %", "how much less scatter B has than A at the length that decides, from measured blocks, mean over the primary bands."],
  scaling_excess_cm2: ["Scaling excess, cm\u00b2", "the variance B removes from those averages, minus what it would be if it averaged down like unrelated noise. Zero means the same."],
  shift_growth_cm: ["Shift growth, cm", "shift in rough seas minus shift in calm seas."],
};
const FUNNEL = {
  l1b_records: "Records in the file",
  matched: "Matched with L2",
  open_ocean: "Open ocean",
  away_from_coast: "Away from the coast",
  no_sea_ice: "No sea ice",
  wave_height_known: "Wave height known",
  of_these_l2_usable: "L2 calls it usable",
};
const SENSITIVITY = {
  frozen_offset: "Offset fixed on development passes. This one decides",
  refitted_offset: "Offset refitted on these passes, the friendly case for B",
  echo_bands: "Fixed offset, shift over single echoes of each band",
  no_shift_cost: "Scatter only, the shift costs nothing",
};
const SCALING = {
  removed: "Variance that B removes",
  difference: "Variance of B minus A, echo by echo",
};
const VERDICT = { "-1": "yes, negative", 0: "no", 1: "yes, positive" };
const pValue = (p) => (isNumber(p) ? (p < 0.0001 ? "below 0.0001" : num(p, 4)) : "no data");
const reasons = (counts) => Object.entries(counts)
  .map(([name, n]) => `${name.replaceAll("_", " ")} ${count(n)}`).join(", ") || "none";

/** One collapsed block. Its content is built the first time it is opened. */
function block(title, build) {
  const body = h("div", { class: "block" });
  const box = h("details", {}, h("summary", {}, title), body);
  box.addEventListener("toggle", () => {
    if (box.open && !body.childNodes.length) body.append(...build(body).filter(Boolean));
  });
  return box;
}

export function showDetails(bundle, folder) {
  $("details-body").replaceChildren(
    block("The three tests, and each pass on its own", () => perPass(bundle, folder)),
    block("The choice under other assumptions about the shift", () => sensitivity(bundle)),
    block("Does the removed noise average down like unrelated noise?", () => scaling(bundle)),
    block("Echoes kept and lost, by sea state and side", () => retention(bundle)),
    block("Input files", () => inputs(bundle)),
    block("Processing time", (body) => runtime(bundle, folder, body)),
  );
  $("attribution").textContent = bundle.attribution;
  $("fingerprint").replaceChildren(
    `Commit ${bundle.made_with_commit}`, h("br"),
    `Result fingerprint ${bundle.content_sha256}`, h("br"),
    `Settings fingerprint ${bundle.config_sha256}`);
}

function perPass(bundle, folder) {
  const { decision, bands } = bundle.observed;
  const names = Object.keys(decision.primary);
  const t = Object.values(decision.primary);
  const title = (key) => PRIMARY[key]?.[0] ?? key.replaceAll("_", " ");
  const tested = bundle.config.inference.confirmatory;
  const file = (name, text) => h("a", { href: `${folder}/${name}`, download: `${bundle.name}_${name}` }, text);
  return [
    h("p", { class: "note" }, names.map((key) => (PRIMARY[key] ? `${title(key).split(",")[0]}: ${PRIMARY[key][1]}` : "")).join(" "),
      ` The gain depends on the window that a straight line is taken out of, here ${num(decision.window_km, 0)} km.`),
    h("p", { class: "note" }, tested
      ? "Confirmed: the p-value of Student's t over passes is below 0.05 after Holm's correction for the three tests. Each interval stands on its own and is not corrected, so it can leave out zero without a confirmation. The sign flips are a check that assumes less."
      : "This is a supporting comparison. It is described and not tested, so it confirms nothing."),
    scroller("Three primary numbers for each pass", table(
      ["Pass", ...names.map(title)],
      [
        ...bundle.coverage.map((c) => [c.pass, ...t.map((v) => num(v.per_pass[c.pass], 2))]),
        ["Mean", ...t.map((v) => num(v.mean, 2))],
        ["95% interval", ...t.map((v) => interval(v, 2))],
        ...(tested ? [
          ["Confirmed", ...t.map((v) => VERDICT[v.confirmed] ?? "no data")],
          ["p, Student t, corrected for three tests", ...t.map((v) => pValue(v.p_holm))],
          ["p, sign flips, corrected for three tests", ...t.map((v) => pValue(v.p_sign_flip_holm))],
        ] : []),
      ], { caption: "Primary numbers", className: tested ? "foot" : "foot untested" })),
    decision.passes_left_out.length ? h("p", { class: "warn" }, "Left out of the three numbers and of the choice: ",
      decision.passes_left_out.map((p) => `${p.pass} (${p.why.join("; ")})`).join(", "), ".") : null,
    scroller("Coverage of each pass", table(
      ["Pass", ...Object.values(FUNNEL)],
      bundle.coverage.map((c) => [c.pass, ...Object.keys(FUNNEL).map((k) => count(c.funnel[k]))]),
      { caption: "Records left after each step" })),
    scroller("Echoes and windows per sea-state band", table(
      ["Pass", ...bands.map((b) => b.label)],
      bundle.coverage.map((c) => [c.pass, ...bands.map((_, i) =>
        `${count(c.echoes_per_band[i])} (${count(c.windows_per_band[i])})`)]),
      { caption: "Echoes attempted per wave height, and complete windows in brackets" })),
    h("p", {}, "Files: ", file("per_pass.csv", "per_pass.csv"), ", ", file("per_pass.json", "per_pass.json"), ", ", file("bundle.json", "bundle.json")),
  ];
}

const withInterval = (v, digits) => (isNumber(v?.mean) ? `${num(v.mean, digits)} (${interval(v, digits)})` : "no data");

function sensitivity(bundle) {
  const { sensitivity: rows, offset } = bundle.observed.decision;
  return [
    h("p", { class: "note" }, `B is charged for the part of its shift that is left after one fixed offset, ${num(offset.frozen_cm, 2)} cm, is taken out. That offset comes from development passes, as it would in practice. Refitting it on the passes that are being scored makes the squared charge as small as one constant can, so that row is the friendly case for B. On these passes the shift differs from the fixed offset by ${withInterval(offset.refitted_minus_frozen_cm, 2)} cm.`),
    scroller("The choice under other assumptions", table(
      ["Charge for the shift", "Offset, cm", "Score, B minus A, cm", "Choice", "Choice if neighbours were unrelated", "Choice with correlation"],
      rows.map((r) => [SENSITIVITY[r.name] ?? r.name, isNumber(r.offset_cm) ? num(r.offset_cm, 2) : "none",
        withInterval(r.measured?.score_b_minus_a_cm, 3),
        ...["measured", "independent", "correlated"].map((q) => r[q]?.choice ?? "no data")]),
      { className: "wordy" })),
    h("p", { class: "note" }, "This is a rule for picking one option, not a significance test. A choice is made when the whole 95% interval over passes is on one side of zero. ",
      `Windows are sorted by their median wave height: ${num(100 * offset.share_of_echoes_in_band.mean, 0)}% of the common echoes in the windows lie in the band of their window. All rows but the third average the shift over every common echo in the windows, also those in blocks too empty to count in the measured scatter.`),
  ];
}

function scaling(bundle) {
  const { decision } = bundle.observed;
  const { cases } = bundle.simulated.scaling;
  const tag = (kind, text) => {
    const node = h("span", {});
    setTag(node, kind);
    if (text) node.textContent = text;
    return node;
  };
  const ratio = (r) => (r.defined ? `${num(r.ratio, 2)} (${interval(r, 2)})` : "not defined");
  return [
    h("p", {}, tag("observed"), ` Averages of ${count(decision.reference_records)} records, mean over the primary bands and passes. The averaged blocks were ${num(100 * decision.blocks_filled.mean, 1)}% full, and the values that are missing are allowed for.`),
    scroller("Scaling of the variance on real passes", table(
      ["", "Measured, cm\u00b2", "If neighbours were unrelated, cm\u00b2", "Ratio of the means"],
      Object.entries(decision.scaling).map(([name, r]) =>
        [SCALING[name] ?? name, withInterval(r.measured_cm2, 3), withInterval(r.if_unrelated_cm2, 3), ratio(r)]))),
    h("p", { class: "note" }, "A ratio away from 1 does not tell why. Related noise would do it, but so would a B that follows the real sea slightly more or less than A does, because the sea cancels only if B minus A is unrelated to it. A ratio of 1 proves nothing either, because the two can cancel. In B minus A, only the part of the sea that B follows differently is left, and it enters squared, so that row hardly reacts to it. A ratio is shown only if the number below the line is clearly above zero, and no pass is left out to get one."),
    h("p", {}, tag("simulated", "Simulated errors"), " Made-up errors, where the reason is known. The same ratio, for the same length."),
    scroller("Scaling of the variance on made-up errors", table(
      ["", "Ratio for the variance removed, exact", "Same, from random tracks", "Ratio for B minus A, exact", "Same, from random tracks"],
      Object.values(cases).map((c) => [c.label, num(c.exact, 2), num(c.measured, 2), num(c.difference_exact, 2), num(c.difference_measured, 2)]),
      { className: "wordy" })),
  ];
}

function retention(bundle) {
  const rows = bundle.observed.bands.flatMap((b) => ["a", "b"].map((k) => {
    const c = b.configurations[k];
    return [`${b.label}, ${k.toUpperCase()}`, count(b.echoes.attempted), count(c.valid), count(b.echoes.steady),
      count(c.kept), count(b.echoes.common), reasons(c.fatal), reasons(c.warnings)];
  }));
  return [
    h("p", { class: "note" }, `Attempted: every echo in the study area, chosen by place and never by the look of the echo. Answered: the method returned a gate. Steady scene: the published range is usable here, is not an outlier among its neighbours, and those neighbours scatter by less than ${num(bundle.config.averaging.steady_max_spread_cm, 0)} cm. Kept: steady, answered, and not an outlier in this side's own sea level. Kept by both: used in the comparison. One echo can carry several reasons.`),
    scroller("Retention and failures", table(
      ["Wave height, side", "Attempted", "Answered", "Steady scene", "Kept", "Kept by both", "Why no answer", "Warnings"],
      rows, { className: "wordy" })),
  ];
}

function inputs(bundle) {
  const names = { l1b: "L1B, echoes", l2: "L2, published range" };
  return [
    h("p", { class: "note" }, "The mission files are not part of this site. Each can be found by its name, and its SHA-256 shows that it is the same file."),
    scroller("Input files", table(["Pass", "Product", "File", "SHA-256", "DOI"],
      bundle.inputs.flatMap((i) => ["l1b", "l2"].map((k) => [
        i.pass, names[k], h("code", {}, i[k].file), h("code", {}, i[k].sha256),
        h("a", { href: `https://doi.org/${i.doi[k]}` }, i.doi[k]),
      ])), { className: "files" })),
  ];
}

function runtime(bundle, folder, body) {
  fetch(`${folder}/timing.json`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
    .then((t) => body.replaceChildren(
      h("p", { class: "note" }, `${t.note} Machine: ${t.machine}.`),
      scroller("Processor time per echo", table(
        ["Pass", `${bundle.labels.a}, microseconds per echo`, `${bundle.labels.b}, microseconds per echo`],
        Object.keys(t.cpu_us_per_echo.a).map((p) => [p, num(t.cpu_us_per_echo.a[p], 1), num(t.cpu_us_per_echo.b[p], 1)])))))
    .catch(() => body.replaceChildren(h("p", { class: "warn" }, "The timing file could not be loaded.")));
  return [h("p", {}, "Loading")];
}

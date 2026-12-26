// Collapsed tables: each pass, the input files, retention and failures, processing time.

import { $, count, h, interval, isNumber, num, scroller, table } from "./ui.js";

const PRIMARY = {
  gain_percent: ["Gain, %", "how much less scatter B has than A at the length that decides, from measured blocks, mean over the primary bands."],
  noise_removed_ratio: ["Noise removed, ratio", "the variance B removes, divided by what unrelated noise would predict."],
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
const pValue = (p) => (isNumber(p) ? (p < 0.0001 ? "below 0.0001" : num(p, 4)) : "no data");
const reasons = (counts) => Object.entries(counts)
  .map(([name, n]) => `${name.replaceAll("_", " ")} ${count(n)}`).join(", ") || "none";

/** One collapsed block. Its content is built the first time it is opened. */
function block(title, build) {
  const body = h("div", { class: "block" });
  const box = h("details", {}, h("summary", {}, title), body);
  box.addEventListener("toggle", () => {
    if (box.open && !body.childNodes.length) body.append(...build(body));
  });
  return box;
}

export function showDetails(bundle, folder) {
  $("details-body").replaceChildren(
    block("Each pass on its own", () => perPass(bundle, folder)),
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
  const file = (name, text) => h("a", { href: `${folder}/${name}`, download: `${bundle.name}_${name}` }, text);
  return [
    h("p", { class: "note" }, names.map((key) => (PRIMARY[key] ? `${title(key).split(",")[0]}: ${PRIMARY[key][1]}` : "")).join(" "),
      ` The gain depends on the window that a straight line is taken out of, here ${num(decision.window_km, 0)} km.`),
    scroller("Three primary numbers for each pass", table(
      ["Pass", ...names.map(title)],
      [
        ...bundle.coverage.map((c) => [c.pass, ...t.map((v) => num(v.per_pass[c.pass], 2))]),
        ["Mean", ...t.map((v) => num(v.mean, 2))],
        ["95% interval", ...t.map((v) => interval(v, 2))],
        ["Tested against", ...t.map((v) => num(v.expected, 0))],
        ["p, Student t with Holm correction", ...t.map((v) => pValue(v.p_holm))],
        ["p, sign flips", ...t.map((v) => pValue(v.p_sign_flip))],
      ], { caption: "Primary numbers", className: "foot" })),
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

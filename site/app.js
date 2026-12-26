// Loads the result files and hands them to the sections. The page shows numbers from
// data/<comparison>/*.json and computes none: the code only scales, formats and selects.

import { $, h, minusSigns, num, swatch } from "./js/ui.js";
import { exampleButtons, markExample, showEcho } from "./js/echo.js";
import { showResults } from "./js/results.js";
import { showAveraging } from "./js/averaging.js";
import { showDetails } from "./js/details.js";

const ROLES = {
  test: "Held-out passes",
  development: "Development passes, used for tuning",
};
const cache = new Map();
let current = null; // { bundle, folder, example }
let request = 0;

function load(path) {
  if (!cache.has(path)) {
    const file = fetch(path).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
    file.catch(() => cache.delete(path));
    cache.set(path, file);
  }
  return cache.get(path);
}

function problem(text) {
  $("problem").textContent = text;
  $("problem").hidden = !text;
}

/** Run one load. A newer request makes an older one stop, so slow files never overwrite new ones. */
async function run(job) {
  const mine = ++request;
  document.body.classList.add("busy");
  try {
    await job(() => mine === request);
    if (mine === request) problem("");
  } catch (error) {
    if (mine === request) problem(`A result file could not be loaded (${error.message}). Try again, or reload the page.`);
    console.warn(error);
  } finally {
    if (mine === request) document.body.classList.remove("busy");
  }
}

// --------------------------------------------------------------------------- finding

function showFinding(entry) {
  $("finding").textContent = minusSigns(entry.finding);
  $("role").textContent = ROLES[entry.role] ?? entry.role;
  $("role").className = `role ${entry.role}`;
}

/** What is compared, in one line, for someone who has never seen the page. */
function showQuestion({ labels }) {
  const side = (k) => [swatch(k), ` ${labels[k]}`];
  $("question").replaceChildren(
    "Averaged over the same distance along the track, is B steadier than A without a shift that changes with the waves? ",
    ...side("a"), ", ", ...side("b"), ".");
}

function showChoice(bundle) {
  const { decision } = bundle.observed;
  const row = decision.by_length.find((r) => r.records === decision.reference_records);
  $("choice").replaceChildren(
    `Choice at ${num(decision.km_at_reference, 1)} km (${num(row.records, 0)} records): `,
    h("strong", {}, row.measured.choice), `. ${decision.correlation_answer} ${decision.sensitivity_answer} `,
    `The percentages are for windows of ${num(decision.window_km, 0)} km with a straight line taken out. `,
    decision.passes_left_out.length
      ? `Left out, ${num(decision.passes_left_out.length, 0)} of ${num(bundle.coverage.length, 0)} passes: ${
        decision.passes_left_out.map((p) => `${p.pass} (${p.why.join(" and ")})`).join("; ")}.`
      : "No pass is left out.");
}

/** Averaging lengths at which the measured blocks would pick something else. Exploratory. */
function showLengths(bundle) {
  const { decision } = bundle.observed;
  const mine = choiceOf(bundle);
  const other = decision.by_length.filter((r) => r.measured.choice !== mine);
  $("lengths").textContent = other.length
    ? `It depends on the averaging length. ${other.map((r) => `At ${num(r.km, 1)} km: ${r.measured.choice}`).join(". ")}. Lengths other than ${num(decision.km_at_reference, 1)} km are exploratory.`
    : "Every other averaging length gives the same choice (exploratory).";
}

const choiceOf = (bundle) => bundle.observed.decision.by_length.find((r) => r.decides).measured.choice;

/**
 * Do the other comparisons choose differently? index.json may carry the choice of each one.
 * If it does not, their bundles are read, but only once the page is up and idle.
 */
async function showOthers(name) {
  const index = await load("data/index.json");
  const all = await Promise.all(index.map(async (e) =>
    ({ ...e, choice: e.choice ?? choiceOf(await load(`data/${e.name}/bundle.json`)) })));
  if (current?.bundle.name !== name) return;
  const mine = all.find((e) => e.name === name).choice;
  const others = all.filter((e) => e.name !== name);
  const clear = ["A", "B"];
  const opposite = others.filter((e) => e.choice !== mine && clear.includes(e.choice) && clear.includes(mine));
  const different = opposite.length ? opposite : others.filter((e) => e.choice !== mine);
  const links = different.flatMap((e, i) => [
    i ? "; " : "",
    h("button", { type: "button", class: "link", onclick: () => pickComparison(e.name) }, e.title),
    ` (${e.choice})`,
  ]);
  $("others").replaceChildren(...(different.length
    ? [h("strong", { class: "warn" }, opposite.length ? "The choice reverses in: " : "The choice differs in: "), ...links, "."]
    : ["The other comparisons give the same choice."]));
}

const whenIdle = () => new Promise((done) =>
  ("requestIdleCallback" in window ? requestIdleCallback(done, { timeout: 2000 }) : setTimeout(done, 300)));

// -------------------------------------------------------------------------- switching

const openExample = (name) => run(async (isCurrent) => {
  const { bundle, folder } = current;
  markExample(name);
  const example = await load(`${folder}/examples/${name}.json`);
  if (!isCurrent()) return;
  current.example = name;
  showEcho(bundle, folder, name, example);
});

async function openWorst() {
  const name = ["worst_used_1", "worst_any_1"].find((n) => current.bundle.examples.some((e) => e.name === n));
  if (!name) return;
  await openExample(name);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("echo").scrollIntoView({ behavior: calm ? "auto" : "smooth" });
  $("echo-title").focus({ preventScroll: true });
}

function pickComparison(name) {
  $("comparison").value = name;
  openComparison(name);
}

const openComparison = (name) => run(async (isCurrent) => {
  const folder = `data/${name}`;
  const bundle = await load(`${folder}/bundle.json`);
  if (!isCurrent()) return;
  const names = bundle.examples.map((e) => e.name);
  const example = [current?.example, "typical_rough", "typical_calm", ...names].find((n) => names.includes(n));
  current = { bundle, folder, example };
  showQuestion(bundle);
  showFinding(bundle);
  showChoice(bundle);
  showLengths(bundle);
  if (example) exampleButtons(bundle, example, openExample);
  showResults(bundle, openWorst);
  showAveraging(bundle);
  showDetails(bundle, folder);
  if (!example) return;
  const echo = await load(`${folder}/examples/${example}.json`);
  if (!isCurrent()) return;
  showEcho(bundle, folder, example, echo);
  whenIdle().then(() => showOthers(name)).catch((error) => console.warn(error));
});

// ------------------------------------------------------------------------------ start

const methods = $("methods");
$("open-methods").addEventListener("click", () => methods.showModal());
$("close-methods").addEventListener("click", () => methods.close());
methods.addEventListener("click", (event) => event.target === methods && methods.close());
$("comparison").addEventListener("change", (event) => openComparison(event.target.value));

load("data/index.json").then((index) => {
  if (!index.length) {
    document.body.classList.add("empty");
    $("finding").textContent = "No results yet. The held-out passes have not been opened.";
    return null;
  }
  $("comparison").replaceChildren(...index.map((e) => h("option", { value: e.name }, e.title)));
  showFinding(index[0]);
  return openComparison(index[0].name);
}).catch((error) => problem(`The list of results could not be loaded (${error.message}). Reload the page.`));

#!/usr/bin/env node
// Opens the built site in a real browser and uses every control on it.
//
//   node scripts/check_site.mjs <folder for screenshots>
//
// Serves site/ on a free local port with the headers of render.yaml. Fails on console output,
// a Content-Security-Policy violation, a failed request, sideways page scroll, or the words
// NaN, undefined, null or Infinity in the visible text. Needs Playwright with Chromium.

import { createServer } from "node:http";
import { createRequire } from "node:module";
import { mkdir, readFile } from "node:fs/promises";
import { extname, join, normalize, resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));
const site = join(root, "site");
const out = process.argv[2];
if (!out) {
  console.error("usage: node scripts/check_site.mjs <folder for screenshots>");
  process.exit(2);
}
await mkdir(out, { recursive: true });

function playwright() {
  for (const base of [import.meta.url, "/opt/node-tools/node_modules/"]) {
    try {
      return createRequire(base)("playwright");
    } catch { /* try the next place */ }
  }
  throw new Error("Playwright is not installed");
}

// ---------------------------------------------------------------------------- server

/** Header names and values from render.yaml, so that the test meets the real policy. */
async function headers() {
  const text = await readFile(join(root, "render.yaml"), "utf8");
  const found = [...text.matchAll(/name:\s*([A-Z][\w-]+)\s*\n\s*value:\s*"?([^"\n]+)"?/g)];
  const all = Object.fromEntries(found.map(([, name, value]) => [name, value]));
  if (!all["Content-Security-Policy"]) throw new Error("no Content-Security-Policy in render.yaml");
  return all;
}

const TYPES = {
  ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
  ".json": "application/json", ".csv": "text/csv", ".png": "image/png",
};
const fixed = await headers();
const server = createServer(async (request, response) => {
  const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
  const file = join(site, path.endsWith("/") ? `${path}index.html` : path);
  try {
    if (!file.startsWith(site)) throw new Error("outside");
    const body = await readFile(file);
    const type = { "Content-Type": TYPES[extname(file)] ?? "application/octet-stream" };
    response.writeHead(200, { ...fixed, ...type, "Content-Encoding": "gzip" });
    response.end(gzipSync(body));
  } catch {
    response.writeHead(404, fixed).end();
  }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const url = `http://127.0.0.1:${server.address().port}/`;

// ---------------------------------------------------------------------------- checks

const faults = [];
let steps = 0;
const { chromium } = playwright();
const browser = await chromium.launch();

async function open(name, options, prepare) {
  const context = await browser.newContext({ acceptDownloads: true, ...options });
  const page = await context.newPage();
  const fault = (text) => faults.push(`${name}: ${text}`);
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && fault(`console: ${m.text()}`));
  page.on("pageerror", (e) => fault(`page error: ${e.message}`));
  page.on("requestfailed", (r) => fault(`request failed: ${r.url()}`));
  page.on("response", (r) => r.status() >= 400 && fault(`${r.status()}: ${r.url()}`));
  // What the first view needs, before the page is idle: bytes on the wire and unpacked.
  const files = [];
  page.on("requestfinished", (r) => files.push(r.sizes().then(async (size) =>
    [new URL(r.url()).pathname, size.responseBodySize, (await (await r.response()).body()).length])));
  await page.addInitScript(() => addEventListener("securitypolicyviolation",
    (e) => console.error(`policy violation: ${e.violatedDirective} ${e.blockedURI}`)));
  if (prepare) await prepare(page);
  await page.goto(url, { waitUntil: "networkidle" });

  const look = async (what) => {
    steps++;
    const seen = await page.evaluate(() => {
      const text = document.body.innerText;
      const hidden = [...document.querySelectorAll("[aria-label], [aria-valuetext]")]
        .map((n) => `${n.getAttribute("aria-label")}|${n.getAttribute("aria-valuetext") ?? ""}`).join("\n")
        .replaceAll("null|", "|");
      const drawn = [...document.querySelectorAll("svg *")].flatMap((n) =>
        [...n.attributes].filter((a) => /NaN|undefined|Infinity/.test(a.value)).map((a) => `${n.tagName} ${a.name}`));
      const word = /.{0,30}(\bNaN\b|\bundefined\b|\bnull\b|\bInfinity\b).{0,30}/;
      return {
        bad: (text.match(word) ?? hidden.match(word))?.[0],
        drawn: drawn[0],
        wide: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        problem: document.getElementById("problem").hidden ? "" : document.getElementById("problem").innerText,
        busy: document.body.classList.contains("busy"),
      };
    });
    if (seen.bad) fault(`${what}: shows "${seen.bad}"`);
    if (seen.drawn) fault(`${what}: broken drawing in ${seen.drawn}`);
    if (seen.wide > 0) fault(`${what}: page is ${seen.wide} px too wide`);
    if (seen.problem) fault(`${what}: ${seen.problem}`);
  };
  const settle = () => page.waitForFunction(() => !document.body.classList.contains("busy"));
  /** Choose every option of one radio group in turn. */
  const each = async (group, after) => {
    const values = await page.$$eval(`input[name="${group}"]`, (all) => all.map((i) => i.value));
    if (!values.length) fault(`no control called ${group}`);
    for (const value of values) {
      await page.locator(`input[name="${group}"][value="${value}"]`).check();
      await settle();
      await look(`${group} ${value}`);
      if (after) await after(value);
    }
  };
  const shot = (what, selector) => {
    const path = join(out, `${name}_${what}.png`);
    return selector ? page.locator(selector).screenshot({ path }) : page.screenshot({ path });
  };
  const slide = async () => {
    const last = Number(await page.locator("#length").getAttribute("max"));
    for (let i = 0; i <= last; i++) {
      await page.locator("#length").fill(String(i));
      await look(`length ${i}`);
    }
  };
  return { page, look, each, shot, slide, settle, fault, context, files };
}

async function everything(name, options, { pictures, only } = {}) {
  const t = await open(name, options);
  const { page, look, each, shot, slide, settle } = t;
  await look("first view");
  const chosen = await page.locator("#comparison").inputValue();
  const first = (await Promise.all(t.files)).filter(([path]) => !/data\/.+\/bundle/.test(path) || path.includes(`/${chosen}/`));
  const [wire, unpacked] = [1, 2].map((i) => first.reduce((sum, f) => sum + f[i], 0));
  const later = (await Promise.all(t.files)).length - first.length;
  if (wire > 250_000) t.fault(`first load is ${wire} bytes, more than 250 kB`);
  // The reversal in another comparison has to be in plain sight, and its link has to work.
  const links = page.locator("#others button");
  if (!(await page.locator("#lengths").innerText())) t.fault("nothing is said about other averaging lengths");
  if (!(await page.locator("#others").innerText())) t.fault("nothing is said about the other comparisons");
  if (await links.count()) {
    await links.first().click();
    await settle();
    await look("reversal");
    if ((await page.locator("#comparison").inputValue()) === chosen) t.fault("the link to the reversal does nothing");
    await page.locator("#comparison").selectOption(chosen);
    await settle();
  }
  if (pictures) {
    await page.waitForLoadState("networkidle");
    await shot("first");
    await page.screenshot({ path: join(out, `${name}_page.png`), fullPage: true });
  }
  const comparisons = await page.$$eval("#comparison option", (all) => all.map((o) => o.value));
  if (comparisons.length < 1) t.fault("no comparisons");
  await page.locator("summary").evaluateAll((all) => all.forEach((x) => (x.parentElement.open = true)));
  for (const comparison of only ? comparisons.slice(0, only) : comparisons) {
    await page.locator("#comparison").selectOption(comparison);
    await settle();
    await page.locator("#details summary").evaluateAll((all) => all.forEach((x) => (x.parentElement.open = true)));
    await page.waitForLoadState("networkidle");
    await look(`comparison ${comparison}`);
    const close = () => page.locator(".numbers").evaluateAll((all) => all.forEach((x) => (x.open = false)));
    const picture = pictures && (comparison === comparisons[0] || comparison === "first_peak");
    if (picture) await close();
    await each("example", async (v) => picture && shot(`${comparison}_echo_${v}`, "#echo"));
    await each("echo-zoom", async (v) => picture && shot(`${comparison}_echo_zoom_${v}`, "#echo"));
    await page.locator('input[name="echo-zoom"]').first().check();
    await each("echo-show");
    await page.locator('input[name="echo-show"]').first().check();
    await each("view", async (view) => {
      if (picture) await shot(`${comparison}_view_${view}`, "#results");
      if (view === "observed") {
        const bands = page.locator(".band");
        for (let i = 0; i < (await bands.count()); i++) {
          await bands.nth(i).focus();
          await page.keyboard.press("Enter");
          await look(`band ${i}`);
        }
        await page.locator("#show-worst").click();
        await settle();
        const chosen = await page.locator('input[name="example"]:checked').getAttribute("value");
        if (!chosen.startsWith("worst")) t.fault(`the worst-echo button opened ${chosen}`);
      }
      if (view === "simulated") {
        await each("measure", async (v) => picture && shot(`${comparison}_view_simulated_${v}`, "#results"));
        await each("looks", () => each("snr"));
        await each("decay", async (v) => picture && shot(`${comparison}_view_simulated_decay_${v}`, "#results"));
      }
    });
    await each("source", async (source) => {
      if (source === "observed") {
        await each("averaging-band");
        await page.locator('input[name="averaging-band"][value="1"]').check();
      } else await each("averaging-track");
      await slide();
      if (picture) await shot(`${comparison}_averaging_${source}_longer`, "#averaging");
      await page.locator("#length").fill("4");
      if (picture) await shot(`${comparison}_averaging_${source}`, "#averaging");
    });
    if (picture) await shot(`${comparison}_details`, "#details");
    await page.locator('input[name="source"]').first().check();
    await page.locator('input[name="view"]').first().check();
  }

  // Hover layers, drawer and downloads, on whichever comparison is open.
  for (const plot of ["#echo-plot svg", "#track-plot svg", "#results-plot .band", "#averaging-plot svg"]) {
    await page.locator(plot).first().scrollIntoViewIfNeeded();
    await page.locator(plot).first().hover();
    await look(`hover ${plot}`);
    if (await page.locator("#tip").isHidden()) t.fault(`no tooltip on ${plot}`);
  }
  await page.mouse.move(2, 2);
  await page.locator("#open-methods").click();
  await look("methods");
  if (pictures) await shot("methods");
  await page.keyboard.press("Escape");
  if (await page.locator("#methods").evaluate((d) => d.open)) t.fault("Escape does not close the methods");
  for (const button of ["Echo as CSV", "Exact configuration", "Worst list CSV"]) {
    const [file] = await Promise.all([
      page.waitForEvent("download", { timeout: 5000 }),
      page.getByText(button, { exact: true }).click(),
    ]);
    const text = await readFile(await file.path(), "utf8");
    if (text.length < 200 || /NaN|undefined/.test(text)) t.fault(`${button} gives a bad file`);
  }
  await t.context.close();
  return `first view ${(wire / 1000).toFixed(0)} kB compressed, ${(unpacked / 1000).toFixed(0)} kB unpacked, ${later} more files once idle`;
}

/** A result file with holes: a band without passes, a side without answers, no intervals. */
async function holes() {
  const text = await readFile(join(site, "data/main/bundle.json"), "utf8");
  const bundle = JSON.parse(text);
  const nothing = { n_passes: 0, mean: null, low: null, high: null, p: null, per_pass: {}, weak: true };
  const [first] = bundle.observed.bands;
  Object.assign(first, {
    n_passes: 0, weak: true, swh_mean_m: null, shift_cm: nothing, shift_median_cm: nothing,
    shift_spread_cm: null, shift_p95_abs_cm: null, windows: 0, n_passes_averaging: 0,
    averaged_echoes: { groups: 0, single_cm: null, averaged_cm: null },
    all_valid: { shift_median_cm: null, shift_p95_abs_cm: null, share_jumped: null },
  });
  for (const key of ["curves", "gain_percent", "gain_other_support"]) delete first[key];
  for (const row of bundle.observed.decision.by_length) {
    row.measured.gain_percent = nothing;
    row.measured.score_b_minus_a_cm = nothing;
    row.variance_removed_cm2 = nothing;
    row.measured.choice = row.correlation = "not enough passes";
  }
  const { decision } = bundle.observed;
  decision.passes_left_out = [{ pass: "000_001", why: ["12 common echoes at 1 to 2 m, 300 needed", "1 window at 1 to 2 m, 3 needed"] }];
  Object.assign(decision.scaling.removed, { defined: false, ratio: null, low: null, high: null });
  for (const row of decision.sensitivity) delete row.independent;
  for (const t of Object.values(decision.primary)) Object.assign(t, nothing, { p_holm: null, p_sign_flip_holm: null, confirmed: 0 });
  decision.offset.refitted_minus_frozen_cm = nothing;
  Object.assign(bundle.injected_delay[1], {
    n_passes: 0, n_failed: 800, median_error_cm: null, spread_cm: null, p95_abs_error_cm: null, share_jumped: null,
  });
  bundle.simulated.echoes.rows.forEach((r, i) => i % 5 === 1 && (r.a = { n: 2000, failed: 1999 }));
  const t = await open("holes", { viewport: { width: 1440, height: 900 } }, (page) =>
    page.route("**/data/main/bundle.json", (route) =>
      route.fulfill({ body: JSON.stringify(bundle), contentType: "application/json" })));
  await t.page.locator("summary").evaluateAll((all) => all.forEach((x) => (x.parentElement.open = true)));
  await t.look("first view");
  await t.page.locator(".band").first().click();
  await t.look("empty band");
  await t.shot("observed", "#results");
  await t.each("view");
  await t.each("snr");
  await t.shot("simulated", "#results");
  await t.each("averaging-band");
  await t.page.locator('input[name="averaging-band"]').first().check();
  await t.shot("averaging", "#averaging");
  await t.context.close();
}

/** Before the first released run there is an empty list. The page says so and shows nothing else. */
async function empty() {
  const t = await open("empty", { viewport: { width: 1440, height: 900 } }, (page) =>
    page.route("**/data/index.json", (route) => route.fulfill({ body: "[]", contentType: "application/json" })));
  await t.look("first view");
  if (!(await t.page.locator("#finding").innerText()).startsWith("No results yet")) t.fault("does not say that there are no results");
  if (await t.page.locator("#results").isVisible()) t.fault("shows an empty chart section");
  await t.shot("first");
  await t.context.close();
}

const started = Date.now();
try {
  const desktop = { viewport: { width: 1440, height: 900 } };
  const phone = { viewport: { width: 390, height: 844 }, hasTouch: true, deviceScaleFactor: 2 };
  const [size] = await Promise.all([
    everything("desktop", desktop, { pictures: true }),
    everything("phone", phone, { pictures: true }),
    everything("dark", { ...desktop, colorScheme: "dark", reducedMotion: "reduce" }, { pictures: true, only: 1 }),
    holes(),
    empty(),
  ]);
  console.log(`${size}, ${steps} states checked in ${((Date.now() - started) / 1000).toFixed(0)} s`);
} catch (error) {
  faults.push(`stopped: ${error.message}`);
} finally {
  await browser.close();
  server.close();
}
const unique = [...new Set(faults)];
console.log(unique.length ? `${unique.length} faults\n${unique.slice(0, 40).join("\n")}` : "no faults");
process.exit(unique.length ? 1 : 0);

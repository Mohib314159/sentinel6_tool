# Sentinel-6A: does light smoothing help?

A small Python tool that compares two ways of processing the same Sentinel-6A radar echoes, and a static page that shows the result.

**A** finds the half-power point on the rising edge of each echo. **B** does the same after a light [1,2,1]/4 smoothing across range gates. The question: at a fixed averaging distance along the track, is B more precise without shifting the range as the sea gets rougher, and does the answer change once you allow for neighbouring echoes being related?

## Result

<!-- results: written by scripts/write_results.py -->
On 11 held-out passes, B lowers the scatter of 5 km averages by 5.6% (95% interval 5.4 to 5.9). Its range reads 2.2 cm shorter in 1 to 2 m waves and 3.4 cm shorter in 4 to 6 m waves, so the shift depends on sea state.

- **Choice at 4.9 km:** B. Allowing for correlation leaves the choice the same: B.
- **Other comparisons:** A in `first_peak`, B in `five_gate`, B in `edge_fit`. The first-peak rule reverses the choice.
- **At 9.8 km:** no clear choice (exploratory).
- **Left out:** pass 147_133 (265 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed).

Live page: <https://s6-retracking.onrender.com>. All numbers: [`docs/RESULTS.md`](docs/RESULTS.md).
<!-- end of results -->

The rules were fixed and pushed before the held-out echoes were downloaded ([`docs/PREREGISTRATION.md`](docs/PREREGISTRATION.md), commit `72a8392`).

Independent student work. Not an ESA, EUMETSAT or NASA product, not mission validation, and not a model of Sentinel-6 Next Generation.

## Run it

```bash
uv sync --locked
```

```bash
uv run pytest
```

The tests need no network and no mission files. To repeat the real comparison you need a free NASA Earthdata account (put its token in the environment variable `EARTHDATA_TOKEN`) and about 3 GB of disk:

```bash
uv run python scripts/fetch_passes.py development && uv run python scripts/fetch_passes.py test
```

```bash
uv run s6retrack compare config/main.toml --role test
```

That writes `bundles/test/main/`: every number, the settings and their fingerprint, the input files with checksums, charts, CSV files and example echoes. Run one stored echo again, without any download:

```bash
uv run s6retrack replay bundles/test/main/examples/typical_rough.json
```

Two clean runs give the same `content_sha256` in `bundle.json`.

## Change something

- **Compare other settings:** copy `config/main.toml`, edit it and set `confirmatory = false`. Everything not mentioned comes from `config/base.toml`. Then fix the offset of B on the development passes, which the tool insists on after every change:

  ```bash
  uv run s6retrack calibrate config/yours.toml
  ```

- **Add an estimator:** write a function in `src/s6retrack/estimators.py`, put `@register("name")` above it, and use the name in a config file. `edge_fit` was added this way; nothing in the evaluation changed.

## Where things are

| | |
|---|---|
| `docs/RESULTS.md` | Every held-out number, exclusions, reversals and limits |
| `docs/WALKTHROUGH.md` | 60-second walkthrough, screen recording, ten questions, CV bullets |
| `docs/PREREGISTRATION.md` | Rules fixed before the held-out echoes were downloaded |
| `docs/research/` | Product conventions with document and section |
| `docs/METHOD_*.md` | Retracker, delay test, statistics |
| `docs/SOURCES.md` | What we took from the ESA documents |
| `docs/FAILURE.md` | A failure we found, and the test that catches it |
| `docs/EVIDENCE_LOG.md` | What was checked, how, and by whom |
| `DECISIONS.md` | Why things are the way they are |

## Data and licence

Sentinel-6A Poseidon-4, processing baseline G01, from NASA PO.DAAC: L1B high-resolution echoes ([10.5067/S6AP4-1BHNTR-G01](https://doi.org/10.5067/S6AP4-1BHNTR-G01)) and L2 ocean product ([10.5067/S6AP4-2HSNTR-G01](https://doi.org/10.5067/S6AP4-2HSNTR-G01)). Mission files are not in this repository. The example echoes are small excerpts: contains modified Copernicus Sentinel data and modified EUMETSAT data [2022, 2024].

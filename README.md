# Sentinel-6A: does light smoothing help?

A small Python tool that compares two ways of processing the same Sentinel-6A radar echoes, and a static page that shows the result.

**A** finds the half-power point on the rising edge of each echo. **B** does the same after a light [1,2,1]/4 smoothing across range gates. The question: at a fixed averaging distance along the track, is B more precise without shifting the range as the sea gets rougher, and does the answer change once you allow for neighbouring echoes being related?

The 12 held-out passes have not been opened yet. The rules for them are in `docs/PREREGISTRATION_DRAFT.md`.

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
| `docs/PREREGISTRATION.md` | Rules fixed before the held-out echoes were downloaded (still a draft: `PREREGISTRATION_DRAFT.md`) |
| `docs/research/` | Product conventions with document and section |
| `docs/METHOD_*.md` | Retracker, delay test, statistics |
| `docs/SOURCES.md` | What we took from the ESA documents |
| `docs/FAILURE.md` | A failure we found, and the test that catches it |
| `docs/EVIDENCE_LOG.md` | What was checked, how, and by whom |
| `DECISIONS.md` | Why things are the way they are |

## Data and licence

Sentinel-6A Poseidon-4, processing baseline G01, from NASA PO.DAAC: L1B high-resolution echoes ([10.5067/S6AP4-1BHNTR-G01](https://doi.org/10.5067/S6AP4-1BHNTR-G01)) and L2 ocean product ([10.5067/S6AP4-2HSNTR-G01](https://doi.org/10.5067/S6AP4-2HSNTR-G01)). Mission files are not in this repository. The example echoes are small excerpts: contains modified Copernicus Sentinel data and modified EUMETSAT data [2022, 2024].

"""Echoes and tracks with a known answer. Everything here is simulated.

The echo is a simplified shape, not a Sentinel-6 model:

    power(gate) = [ 1/snr + edge(gate) ] * speckle

`edge` is a step at a known gate (the epoch), blurred by a Gaussian of width `edge_gates`,
followed by a decay to a plateau. A slow decay gives a broad peak, a fast one a sharp peak, as
real echoes have in calm seas. `speckle` averages `looks` independent exponential
draws, so its relative variance is 1/looks, and neighbouring gates are correlated because the
product is sampled about 2.5 times more finely than its bandwidth. The edge width is a number
of gates. It is not a wave height: nothing here is calibrated against the sea.

A and B see the same noisy echoes (paired seeds), so their difference has no extra noise.
"""

from __future__ import annotations

from collections.abc import Mapping
from itertools import product

import numpy as np

from .averaging import (
    ar1,
    ar1_covariance,
    averaging_curve,
    expected_after_line,
    expected_shrink,
    remove_line,
)
from .contracts import FloatArray
from .estimators import Estimator
from .passes import CM_PER_GATE
from .synthetic import erf_edge_decay, gamma_speckle

GATES = 256
"""Long enough to hold every gate that an estimator reads (usable gates stop below 243)."""

WILD_GATES = 5.0
"""An answer further than this from the noise-free one has followed another feature."""


def mean_echo(cfg: Mapping, edge_gates: float, snr: float, decay: float = 60.0) -> FloatArray:
    return 1 / snr + erf_edge_decay(
        np.arange(GATES),
        epoch=cfg["epoch_gate"],
        sigma=edge_gates,
        decay=decay,
        tail_fraction=cfg["tail_fraction"],
    )


def timing_errors(gate: FloatArray, epoch: float, clean_gate: float) -> dict:
    """Range errors in centimetres against the known epoch, and how often there was no answer.

    bias_cm            mean error against the epoch
    noise_free_bias_cm the part that is there without any noise. Half power is simply not the
                       epoch, so this is a matter of definition
    noise_bias_cm      the rest: the part caused by noise
    precision_cm       standard deviation, wild answers included
    rmse_cm            noise_bias_cm and precision_cm combined, without the definition part
    """
    error = (gate - epoch) * CM_PER_GATE
    clean = (clean_gate - epoch) * CM_PER_GATE
    ok = error[~np.isnan(error)]
    n = ok.size
    counts = {"n": int(gate.size), "failed": int(gate.size - n)}
    if n < 2:
        return counts
    spread = float(ok.std(ddof=1))
    return counts | {
        "wild": int(np.count_nonzero(np.abs(ok - clean) > WILD_GATES * CM_PER_GATE)),
        "bias_cm": float(ok.mean()),
        "bias_se_cm": spread / float(np.sqrt(n)),
        "noise_free_bias_cm": float(clean),
        "noise_bias_cm": float(ok.mean() - clean),
        "precision_cm": spread,
        "rmse_cm": float(np.sqrt(np.mean((ok - clean) ** 2))),
    }


def echo_test(a: Estimator, b: Estimator, cfg: Mapping, seed: int) -> dict:
    """Both estimators on every combination of looks, SNR, peak shape and edge width."""
    rows = []
    checks = {}
    for looks in cfg["looks"]:
        rng = np.random.default_rng([seed, looks])
        speckle = gamma_speckle(
            cfg["echoes"], GATES, looks=looks, oversampling=cfg["oversampling"], rng=rng
        )
        centred = speckle - 1
        checks[str(looks)] = {
            "mean": float(speckle.mean()),
            "variance_times_looks": float((centred**2).mean() * looks),
            "neighbour_correlation": float(
                (centred[:, :-1] * centred[:, 1:]).mean() / (centred**2).mean()
            ),
        }
        for snr, decay, edge in product(cfg["snr"], cfg["decay_gates"], cfg["edge_gates"]):
            mean = mean_echo(cfg, edge, snr, decay)
            row = {"looks": looks, "snr": snr, "decay_gates": decay, "edge_gates": edge}
            for side, estimator in (("a", a), ("b", b)):
                clean = float(estimator.run(mean[None, :]).gate[0])
                noisy = estimator.run(mean * speckle).gate
                row[side] = timing_errors(noisy, cfg["epoch_gate"], clean)
            rows.append(row)
    return {"rows": rows, "speckle_checks": checks, "settings": dict(cfg)}


TRACKS = {
    "independent": {
        "label": "Independent errors",
        "parts": [{"phi": 0.0, "sigma_cm": 5.0}],
    },
    "correlated": {
        "label": "Correlated errors",
        "parts": [{"phi": 0.6, "sigma_cm": 5.0}],
    },
    "ocean_like": {
        "label": "Independent errors on a slowly varying surface",
        "parts": [{"phi": 0.0, "sigma_cm": 5.0}, {"phi": 0.98, "sigma_cm": 2.0}],
    },
}
"""Known errors injected along simulated tracks. `phi` is the correlation of neighbours."""


def track_test(n_values: list[int], window: int, seed: int, n_windows: int = 4000) -> dict:
    """Run the averaging code on errors with a known covariance and compare with the exact answer.

    `exact` comes from the covariance matrix, including the straight line removed from each
    window. It uses no random numbers and none of the code under test.
    """
    out = {}
    for i, (name, track) in enumerate(TRACKS.items()):
        x = np.zeros((n_windows, window))
        covariance = np.zeros((window, window))
        for j, part in enumerate(track["parts"]):
            x += ar1(n_windows, window, part["phi"], part["sigma_cm"], seed + 10 * i + j)
            covariance += ar1_covariance(part["phi"], part["sigma_cm"], window)
        curve = averaging_curve(remove_line(x), n_values)
        exact = [expected_after_line(covariance, n) for n in n_values]
        error = np.abs(np.array(curve["measured"]) / exact - 1)
        out[name] = track | curve | {"exact": exact, "largest_relative_error": float(error.max())}
    return out


SCALING = {
    "unrelated": {
        "label": "Unrelated noise, sea independent of B minus A",
        "noise_phi": 0.0,
        "coupling": 0.0,
    },
    "related_noise": {
        "label": "Related noise, sea independent of B minus A",
        "noise_phi": 0.3,
        "coupling": 0.0,
    },
    "coupled": {
        "label": "Unrelated noise, but B follows the sea slightly more than A",
        "noise_phi": 0.0,
        "coupling": 0.02,
    },
    "hidden": {
        "label": "Related noise and coupling that cancel",
        "noise_phi": 0.3,
        "coupling": None,  # solved so that the ratio is 1
    },
}
"""Made-up errors for which the reason behind the scaling ratio is known.

    A = sea + removed + noise        B = (1 + coupling) * sea + noise

`removed` is what B takes away. Its neighbours correlate with `noise_phi`. A coupling of 0.02 means
that B shows 2% more of every sea-level change than A. The two are different causes.
"""

SEA = {"phi": 0.98, "sigma_cm": 2.0}
REMOVED_CM, NOISE_CM = 2.0, 5.0


def scaling_test(n: int, window: int, seed: int, n_windows: int = 8000) -> dict:
    """The ratio of removed variance to its unrelated-noise value does not reveal the cause.

    `exact` comes from covariance matrices, `measured` from random tracks and the same functions
    as the real passes. The last column is the same ratio for B minus A alone, where the sea
    cancels unless B follows it differently.
    """
    sea = ar1_covariance(SEA["phi"], SEA["sigma_cm"], window)
    rng_step = 100
    out = {"n": n, "window": window, "cases": {}}
    for i, (name, case) in enumerate(SCALING.items()):
        removed = ar1_covariance(case["noise_phi"], REMOVED_CM, window)
        c = case["coupling"]
        if c is None:  # excess(removed) - x * excess(sea) = 0, with x = (1 + c)^2 - 1
            top_r, base_r = expected_shrink(removed, n)
            top_s, base_s = expected_shrink(sea, n)
            c = float(np.sqrt(1 + (top_r - base_r) / (top_s - base_s)) - 1)
        x = (1 + c) ** 2 - 1
        top, base = expected_shrink(removed - x * sea, n)
        top_d, base_d = expected_shrink(removed + c**2 * sea, n)

        at = seed + 1000 + rng_step * i
        s = ar1(n_windows, window, SEA["phi"], SEA["sigma_cm"], at)
        r = ar1(n_windows, window, case["noise_phi"], REMOVED_CM, at + 1)
        e = ar1(n_windows, window, 0.0, NOISE_CM, at + 2)
        a, b = remove_line(s + r + e), remove_line((1 + c) * s + e)
        curve = {k: averaging_curve(v, [1, n]) for k, v in (("a", a), ("b", b), ("d", b - a))}
        v = {k: np.square(q["measured"]) for k, q in curve.items()}
        shrink = curve["a"]["shrink"][1]
        out["cases"][name] = {
            "label": case["label"],
            "noise_phi": case["noise_phi"],
            "coupling": c,
            "exact": top / base,
            "measured": float((v["a"][1] - v["b"][1]) / ((v["a"][0] - v["b"][0]) * shrink)),
            "difference_exact": top_d / base_d,
            "difference_measured": float(v["d"][1] / (v["d"][0] * shrink)),
        }
    return out

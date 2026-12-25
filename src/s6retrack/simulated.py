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

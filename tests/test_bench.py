from pathlib import Path

import numpy as np

from s6retrack.bench import run_bench
from s6retrack.config import load_config
from s6retrack.estimators import build
from s6retrack.filters import KERNELS
from s6retrack.simulated import GATES, mean_echo
from s6retrack.synthetic import gamma_speckle

CFG = load_config(Path(__file__).parents[1] / "config" / "main.toml")


def test_the_fast_retracker_gives_the_same_answers():
    sim = CFG["simulated"]
    speckle = gamma_speckle(
        40, GATES, looks=50, oversampling=sim["oversampling"], rng=np.random.default_rng(1)
    )
    echoes = mean_echo(sim, 2.5, 30) * speckle
    echoes[3] = 0  # made-up failures, so that "same failures" has something to compare
    echoes[11, 120] = np.nan
    out = run_bench(echoes, build(CFG["a"], CFG["retracker"]).cfg, repeats=1)
    assert out["n_waveforms"] == 40
    assert set(out["kernels"]) == set(KERNELS)
    for entry in out["kernels"].values():
        parity = entry["parity"]
        assert parity["flags_identical"] is True
        assert parity["same_echoes_failed"] is True
        assert 30 <= parity["n_compared"] <= 38
        assert parity["max_gate_difference"] < 1e-9

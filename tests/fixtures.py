"""Made-up passes. Nothing here comes from a mission file."""

import numpy as np

from s6retrack.averaging import ar1
from s6retrack.config import load_config
from s6retrack.passes import CM_PER_GATE, REF_GATE, PassData
from s6retrack.simulated import mean_echo
from s6retrack.synthetic import gamma_speckle

CONFIG = load_config("config/main.toml")
STEP_S = 0.0532


def fixture_pass(
    seed: int, n: int = 4200, *, number: int = 1, ocean_cm: float = 0.0, looks: int | None = 100
) -> PassData:
    """A quiet ocean whose wave height steps through the four primary bands.

    The echo is always at the same gate, so all sea-level scatter is speckle, plus an
    `ocean_cm` surface that changes slowly along the track.
    """
    rng = np.random.default_rng(seed)
    swh = np.repeat([1.5, 2.5, 3.5, 5.0], n // 4)
    edge = 1.5 * swh  # gates; only a fixture, not a calibration
    mean = np.stack([mean_echo(CONFIG["simulated"], e, 100.0) for e in np.unique(edge)])
    power = mean[np.searchsorted(np.unique(edge), edge)]
    if looks:
        power = power * gamma_speckle(n, power.shape[1], looks=looks, rng=rng)
    counts = np.zeros((n, 512), dtype=np.uint16)
    counts[:, :244] = np.round(power[:, :244] * 20000)
    ocean = ar1(1, n, 0.95, ocean_cm, seed)[0] / 100 if ocean_cm else np.zeros(n)
    altitude = np.full(n, 1_347_000.0)
    epoch_m = (CONFIG["simulated"]["epoch_gate"] - REF_GATE) * CM_PER_GATE / 100
    tracker = altitude - ocean - epoch_m  # the echo then sits exactly at the sea surface
    time = 7e8 + STEP_S * np.arange(n)
    everything = np.ones(n, dtype=bool)
    return PassData(
        cycle=1,
        number=number,
        files={"l1b": "FIXTURE", "l2": "FIXTURE"},
        power=counts,
        time_s=time,
        latitude=np.linspace(0, n * 306 / 111_195, n),
        longitude=np.zeros(n),
        tracker_range_m=tracker,
        altitude_m=altitude,
        mean_sea_surface_m=np.zeros(n),
        l2_range_m=altitude - ocean + rng.normal(0, 0.02, n),
        l2_range_nr_m=altitude - ocean,
        l2_usable=everything.copy(),
        swh_20hz_m=swh,
        swh_m=swh,
        swh_model_m=swh,
        coast_m=np.full(n, 1e6),
        rain=~everything,
        raw_mode=~everything,
        record_counter=np.arange(n),
        population=everything.copy(),
        segments=np.array([[0, n]]),
        funnel={"matched": n},
    )

"""Speed of the fast retracker against the plain reference version, on real development echoes.

usage: python scripts/benchmark.py        (writes docs/BENCHMARK.json, about 20 seconds)
"""

import json
from pathlib import Path

import numpy as np

from s6retrack.bench import run_bench
from s6retrack.bundle import _find, sides
from s6retrack.config import load_config
from s6retrack.passes import load_pass

L1B = "S6A_P4_1B_HR______20220520T130931_20220520T140544_20250604T205017_3373_056_091_045"
L2 = "S6A_P4_2__HR_STD__NT_056_091_20220520T130931_20220520T140544_G01"

config = load_config(Path("config/main.toml"))
d = config["data"]
data = load_pass(_find(d["l1b_collection"], L1B), _find(d["l2_collection"], L2))
inside = np.flatnonzero(data.population)
echoes = data.power[inside[np.linspace(0, inside.size - 1, 1000).astype(int)]]
result = {"echoes": "1000 evenly spaced open-ocean echoes of development pass 056/091"}
result |= run_bench(echoes, sides(config)[0].cfg, repeats=3)
Path("docs/BENCHMARK.json").write_text(json.dumps(result, indent=1) + "\n")
for name, k in result["kernels"].items():
    print(
        f"{name:11s} reference {k['retrack_one_loop']['best_us']:6.1f} us, fast "
        f"{k['retrack']['best_us']:5.1f} us per echo, {k['speedup_best']:4.1f} times faster, "
        f"flags identical {k['parity']['flags_identical']}, "
        f"largest gate difference {k['parity']['max_gate_difference']:.1e}"
    )

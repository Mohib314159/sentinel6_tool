import dataclasses

import numpy as np
import pytest
from fixtures import CONFIG, fixture_pass

from s6retrack.averaging import remove_line, window_rows
from s6retrack.bundle import sides
from s6retrack.experiment import (
    band_of,
    describe_echo,
    failed_echo,
    keep_mask,
    range_cm,
    reduce_pass,
    run_pair,
    sea_level_cm,
    typical_echo,
    worst_echoes,
)
from s6retrack.passes import CM_PER_GATE


@pytest.fixture(scope="module")
def quiet():
    data = fixture_pass(1)
    return data, run_pair(data, *sides(CONFIG), CONFIG)


def test_bands_are_closed_below_and_open_above():
    swh = np.array([0.0, 0.99, 1.0, 5.99, 6.0, 7.99, 8.0, np.nan])
    assert band_of(swh, CONFIG["bands"]["edges_m"]).tolist() == [0, 0, 1, 4, 5, 5, -1, -1]


def test_later_echo_is_a_longer_range_and_a_lower_sea(quiet):
    data, _ = quiet
    near, far = (range_cm(np.full(data.time_s.size, g), data.tracker_range_m) for g in (100, 101))
    np.testing.assert_allclose(far - near, CM_PER_GATE, atol=1e-6)
    np.testing.assert_allclose(
        sea_level_cm(data, far) - sea_level_cm(data, near), -CM_PER_GATE, atol=1e-6
    )


def test_outlier_rule_removes_the_spike_and_nothing_else():
    level = np.random.default_rng(0).normal(0, 5, 600)
    level[300] = 400
    level[50] = np.nan
    keep = keep_mask(level, np.array([[0, 600]]), 5.0, 129)
    assert not keep[300] and not keep[50]
    assert keep.sum() >= 597


def test_a_long_disturbance_is_removed():
    """Rain can put 50 echoes in a row metres off. See docs/FAILURE.md."""
    level = np.random.default_rng(2).normal(0, 5, 600)
    level[300:350] += 300
    seg = np.array([[0, 600]])
    assert keep_mask(level, seg, 5.0, 21)[310:340].all()  # the first rule missed it
    records = CONFIG["averaging"]["edit_records"]
    assert not keep_mask(level, seg, 5.0, records)[300:350].any()


def test_a_wild_neighbourhood_is_left_out_altogether():
    """Metres of scatter make five spreads meaningless, so nothing there would be an outlier."""
    rng = np.random.default_rng(3)
    level = np.r_[rng.normal(0, 5, 400), rng.normal(0, 500, 400)]
    seg = np.array([[0, 800]])
    e = CONFIG["averaging"]
    assert keep_mask(level, seg, e["edit_limit"], e["edit_records"])[500:].mean() > 0.9
    capped = keep_mask(level, seg, e["edit_limit"], e["edit_records"], e["steady_max_spread_cm"])
    assert not capped[500:].any() and capped[:300].mean() > 0.98


def test_outlier_rule_does_not_reach_across_a_gap():
    level = np.r_[np.zeros(200), np.full(200, 1000.0)] + np.random.default_rng(1).normal(0, 1, 400)
    assert keep_mask(level, np.array([[0, 200], [200, 400]]), 5.0, 129).mean() > 0.99


def test_same_configuration_twice_gives_zero_everywhere():
    data = fixture_pass(2, 1200)
    a, _ = sides(CONFIG)
    run = run_pair(data, a, a, CONFIG)
    assert np.nanmax(np.abs(run["shift_cm"])) == 0
    assert np.array_equal(run["a"]["kept"], run["b"]["kept"])


def test_failures_stay_in_the_count_and_matched_support_is_shared():
    data = fixture_pass(3, 1200)
    power = data.power.copy()
    power[100] = 0  # no echo at all
    power[200, :244] = 500  # flat
    data = dataclasses.replace(data, power=power)
    run = run_pair(data, *sides(CONFIG), CONFIG)
    band = reduce_pass(data, run, CONFIG)["bands"][1]
    assert band["attempted"] == 300
    assert band["a"]["valid"] == band["b"]["valid"] == 298
    assert band["common"] <= min(band["a"]["kept"], band["b"]["kept"])
    assert sum(band["a"]["fatal"].values()) >= 2
    assert failed_echo(run) == 100
    assert not run["common"][[100, 200]].any()


def test_published_range_outlier_is_dropped_for_both_sides():
    data = fixture_pass(4, 1200)
    l2 = data.l2_range_m.copy()
    l2[500] += 5
    data = dataclasses.replace(data, l2_range_m=l2)
    run = run_pair(data, *sides(CONFIG), CONFIG)
    assert run["a"]["valid"][500] and run["b"]["valid"][500]
    assert not run["a"]["kept"][500] and not run["b"]["kept"][500]


def test_pure_noise_averages_down_and_the_three_numbers_agree(quiet):
    row = reduce_pass(quiet[0], quiet[1], CONFIG)["bands"][2]
    a = row["curves"]["a"]
    assert row["windows"] == 4
    assert a["measured"][4] == pytest.approx(a["independent"][4], rel=0.35)  # only 64 blocks
    assert a["measured"][0] == pytest.approx(a["correlated"][0], rel=1e-9)


def test_windows_do_not_cross_a_gap(quiet):
    data = dataclasses.replace(quiet[0], segments=np.array([[0, 1200], [1200, 4200]]))
    run = run_pair(data, *sides(CONFIG), CONFIG)
    windows = [b["windows"] for b in reduce_pass(data, run, CONFIG)["bands"]]
    assert sum(windows) == 1200 // 256 + 3000 // 256


def test_example_echoes_follow_their_rule(quiet):
    data, run = quiet
    i = typical_echo(run, 2)
    inside = run["common"] & (run["band"] == 2)
    middle = np.median(run["shift_cm"][inside])
    distance = np.abs(run["shift_cm"][inside] - middle)
    assert abs(run["shift_cm"][i] - middle) == distance.min()
    worst = worst_echoes(run, 5, only_common=True)
    sizes = np.abs(run["shift_cm"][worst])
    assert sizes[0] == np.abs(run["shift_cm"][run["common"]]).max()
    assert np.all(np.diff(sizes) <= 0)
    e = describe_echo(data, run, i, CONFIG)
    side = e["a"]
    assert side["range_m"] == pytest.approx(e["tracker_range_m"] + side["offset_m"], abs=1e-9)
    assert e["shift_cm"] == pytest.approx((e["b"]["range_m"] - side["range_m"]) * 100, abs=1e-5)
    lo, hi = e["track"]["records_from_echo"]
    assert (lo, hi) == (-60, 61) and len(e["track"]["level_a_cm"]) == 121


def test_a_nearly_empty_block_counts_in_the_window_shift_but_not_in_the_scatter():
    """Same windows, not identical echoes. This is the rule written in docs/PREREGISTRATION.md."""
    data = fixture_pass(1)
    data = dataclasses.replace(data, swh_m=np.full(data.time_s.size, 2.5))  # every window: 2 to 3 m
    run = run_pair(data, *sides(CONFIG), CONFIG)
    e, n = CONFIG["averaging"], CONFIG["averaging"]["reference"]
    rows = window_rows(data.segments, e["window"])
    common, shift = run["common"], run["shift_cm"]
    first = rows[common[rows].mean(axis=1) >= 0.95][0]
    common[first[:8]] = False  # 8 of 16 left in the first block, 12 needed
    shift[first[8:n]] += 100.0  # what is left there is easy to recognise

    band = reduce_pass(data, run, CONFIG)["bands"][2]
    chosen = rows[common[rows].mean(axis=1) >= e["min_valid"]]
    assert first[0] in chosen[:, 0]
    used = common[chosen]
    assert band["window_shift_mean_cm"] == pytest.approx(shift[chosen][used].mean())

    blocks = used.reshape(len(chosen), -1, n).sum(axis=2)
    full = blocks >= 0.75 * n
    averaged = used & np.repeat(full, n, axis=1)
    assert averaged.sum() < used.sum()
    assert abs(shift[chosen][averaged].mean() - shift[chosen][used].mean()) > 0.01

    level = remove_line(np.where(used, run["a"]["level_cm"][chosen], np.nan))
    total = np.nansum(level.reshape(len(chosen), -1, n), axis=2)
    by_hand = np.sqrt(np.mean((total[full] / blocks[full]) ** 2))
    assert band["curves"]["a"]["measured"][e["records"].index(n)] == pytest.approx(by_hand)

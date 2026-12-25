# A failure we found, and the test that catches it

**What we saw.** On the first run over the development passes, the scatter of single echoes in calm seas (1 to 2 m waves) came out at 39 cm. In moderate seas it was 10 cm. Calm seas should be the easy case.

**What it was.** A few windows were metres off for tens of kilometres: rain cells near 10° N in the eastern Pacific, slicks with very strong echoes, and probably the edge of the sea ice near 66° S. The range published by the mission was off in the same places (33 cm of scatter), so this was the scene and not our retracker.

**Why our own rule missed it.** An outlier was an echo far from the median of its 21 neighbours, about 6 km. Inside a disturbance longer than that, the neighbours are wrong too, and everything looks normal.

**The fix.** Compare with 129 neighbours, about 40 km, and apply the rule first to the published range, with the same mask for A and B. On the development passes this drops about 2% of echoes and brings calm seas to 6 cm.

**The tests.** `test_a_long_disturbance_is_removed` in `tests/test_experiment.py` moves 50 echoes in a row by 3 m. The old window keeps them, the new one removes them. `test_published_range_outlier_is_dropped_for_both_sides` checks that A and B always lose the same scene.

**What we changed our minds about.** Before the fix, the benefit of smoothing in calm seas looked like 2% with a large spread between passes. The spread was the rain, not the smoothing.

**What the review added.** The new rule still let one icy window through: its published sea level scatters by metres, so nothing in it counts as an outlier. A limit of 30 cm on the local spread closes that hole. Test: `test_a_wild_neighbourhood_is_left_out_altogether`.

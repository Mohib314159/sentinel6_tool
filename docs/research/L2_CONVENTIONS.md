# What the Sentinel-6A L2 HR range is, and how to compare with it

Checked 2026-12-25. Product: `JASON_CS_S6A_L2_ALT_HR_STD_OST_NTC_G01` (DOI 10.5067/S6AP4-2HSNTR-G01), compared with `JASON_CS_S6A_L1B_ALT_HR_NTC_G01`.

## Answer

```
range_ocean = tracker_range_calibrated[L2] + epoch_ocean * c / 2

tracker_range_calibrated[L2] = tracker_range_calibrated[L1B]
                               - range_cor_doppler[L1B] + range_cor_doppler[L2]
```

- `range_ocean` already holds every instrumental correction. It holds **no** sea state bias, troposphere, ionosphere or tide correction.
- Compare in epoch, so that the tracker range cancels: `d = c/2 * (tau_threshold - epoch_ocean)`.
- **A 50% threshold range is not the same quantity as `range_ocean`.** The L2 epoch sits near 85% of the peak, not 50%. The threshold range is shorter by about 0.17 m + 0.16 x SWH (0.31 m at 0.8 m SWH, 1.02 m at 5.1 m SWH, one pass). This offset is a definition, not an error.
- Pair files on cycle and pass. Join records on `l1b_record_counter`, then check time, position and tracker range.

## How to read the status labels

| Label | Meaning |
|---|---|
| CONFIRMED | An official document or a file attribute says so |
| MEASURED (G01) | Tested on the real G01 pair, cycle 38 pass 018. One pass, side B |
| MEASURED (F06) | Tested on the F06 version of the same pass |
| INFERRED | Follows from cited facts. The reasoning is given |
| UNRESOLVED | Not settled. What would settle it is named |

Document names in [brackets] are listed under Sources. Page numbers are printed page numbers. [G01] means the attributes and values of the G01 pair, listed in `docs/schema/`. The G01 files cite newer specifications (L2 format v5A, generic format v6) than the public ones read here, so where they differ the file wins.

## Claims

### 1. Groups, dimensions and names

Groups are `data_01`, `data_01/ku` (1 Hz) and `data_20/ku` (20 Hz). Each has one dimension, `time`. The reference pass has 3,372 and 63,361 records. Status: CONFIRMED [G01].

All 20 Hz names below are in `/data_20/ku`.

| Quantity | Variable | Notes |
|---|---|---|
| Ocean range (SAMOSA) | `range_ocean` | m, stored to 0.1 mm |
| Numerical retracker range | `range_ocean_nr` | Not in F06. Added for HR in F09 [PN9] 3.1.2.2, p13 |
| OCOG range | `range_ocog` | |
| Epochs | `epoch_ocean`, `epoch_ocean_nr`, `epoch_ocog` | Seconds, **two-way**, from the middle of the window ("sample 128, counting from 0", which is gate 256 of 512) |
| Tracker range | `tracker_range_calibrated` | Not identical to the L1B variable of the same name. See section 2 |
| Altitude | `altitude` | Centre of mass above WGS84 |
| Wave height | `swh_ocean`, `swh_ocean_nr` | Includes the vertical wave motion correction `vwm_cor_swh_ocean(_nr)` |
| Backscatter | `sig0_ocean`, `sig0_ocean_nr`, `sig0_ocog` | dB |
| Height anomaly | `ssha`, `ssha_nr` | |
| Time | `time` (UTC), `time_tai` | |
| Position | `latitude`, `longitude` | Longitude 0 to 360 |
| Link to L1B | `l1b_record_counter` | Matches the L1B variable of the same name by value |
| Link to 1 Hz | `index_1hz_measurement` | Index into the `data_01` arrays, from 0 |
| Net instrumental correction | `net_instr_cor_range_ocean`, `net_instr_cor_range_ocean_nr` | Information only. **Already applied** |
| Fit quality | `mqe_ocean`, `num_iterations_ocean` | And the `_nr` versions |

Only at 1 Hz: `model_instr_cor_range_ocean`, `sea_state_bias`, `range_ocean_rms`, `range_ocean_numval` (in `data_01/ku`), and the wave model fields such as `significant_wave_height` (in `data_01`).

### 2. What is inside the L2 range

| Claim | Value | Status | Source |
|---|---|---|---|
| L2 range equation | `range_ocean = tracker_range_calibrated + epoch_ocean * c / 2`. OCOG has the same form | CONFIRMED | [L2PGS] 4.6.1.4.2-3, p132 |
| Same, tested | Closes to 0.1 mm for `range_ocean` (56,150 records), `range_ocean_nr` (62,853) and `range_ocog` (63,240) | MEASURED (G01) | [G01] |
| L2 tracker range | L1B tracker, minus L1B Doppler, plus L2 Doppler | CONFIRMED. Exact on 63,361 records | [L2PGS] 4.6.1.4.1, p131; [G01] |
| Why Doppler is swapped | L1B uses the altitude rate only. L2 adds the slope of the mean sea surface. The HR echo already carries the L1B value, applied during stacking | CONFIRMED | [L2PGS] 4.6.1.5, p132; [L1PGS] 7.3.2.9, p144 and 7.3.11.4.1, p183-184 |
| Size of the swap | -1.1 to +1.4 mm over ocean | MEASURED (G01) | [G01] |
| Late additions | `model_instr_cor_range_ocean` (1 Hz, spread to 20 Hz) and `System_Bias_Range_Ku` are added to the range | CONFIRMED that the step exists | [L2PGS] 4.7.2, p147-150 |
| Size of the late additions | Both 0 for SAMOSA HR. The 1 Hz variable is 0 on all 3,372 records, and the equation closes without a bias | MEASURED (G01). The 2021 configuration also has the bias at 0.0 m | [G01]; [L2ADS] p85 |
| Sign | Corrections are **added** to range. Larger range means farther from the satellite | CONFIRMED | [L2PGS] p131-132 |
| Sea state bias, troposphere, ionosphere, tides | **Not** in `range_ocean`. They are supplied apart, and are summed in `ocean_geo_corrections` | CONFIRMED | [G01] comments: SSB "must be added (negative value) to the instrument range" |
| Height anomaly | `ssha = altitude - range_ocean - ocean_geo_corrections - mean_sea_surface_sol1` | CONFIRMED | [G01] `ssha` comment |

### 3. Retrackers and where the epoch sits

| Claim | Value | Status | Source |
|---|---|---|---|
| `range_ocean` | SAMOSA model, fitted to the multilooked echo. No wave skewness. Approximates the instrument response with an alpha-p table | CONFIRMED | [L2PGS] 4.5.2, p93-106; [AR25] 5.3, p55 |
| `range_ocean_nr` | Numerical model with the in-flight instrument response and skewness 0.1 | CONFIRMED | [PN9] 3.1.2.2, p13; [AR25] p55 |
| Meaning of the epoch | Delay of the mean sea surface in the fitted model, from gate 256 | CONFIRMED for the reference gate. The rest is INFERRED from the model equations | [L2PGS] p99 and p103-105 |
| Where the epoch falls on the edge | 84% to 87% of the peak | INFERRED: SAMOSA's leading term f0 is 0.842 of its own maximum at zero delay. Consistent with the next table, where the 80% crossing stays within 6 cm of the epoch at every wave height | [L2PGS] p104-105 |
| SAMOSA against numerical | `range_ocean_nr` is shorter by 0.9 cm at 0.8 m SWH and 2.5 cm at 5.1 m | MEASURED (G01). The mission report shows the same trend, mean -15.8 mm (figure) | [G01]; [G01CV] fig. 40, p41 |

**Threshold crossing against the L2 epoch, G01, cycle 38 pass 018.** Metres, one way, medians. Negative means the threshold range is shorter. The threshold is a fraction of the highest gate, with no noise subtraction. The sample is 27,015 records with `range_ocean_qual` = 1, more than 50 km from the coast, no ice or rain. Bins with SWH below 0.5 m or above 6 m are left out.

| SWH bin (m) | Median SWH | n | 50% - SAMOSA | 50% - numerical | 80% - SAMOSA | OCOG - SAMOSA |
|---|---|---|---|---|---|---|
| 0.5-1 | 0.84 | 1,492 | -0.310 | -0.301 | -0.044 | -0.304 |
| 1-1.5 | 1.20 | 2,216 | -0.369 | -0.358 | -0.057 | -0.355 |
| 1.5-2 | 1.81 | 2,659 | -0.454 | -0.441 | -0.044 | -0.428 |
| 2-2.5 | 2.23 | 3,280 | -0.524 | -0.510 | -0.050 | -0.487 |
| 2.5-3 | 2.75 | 2,781 | -0.600 | -0.584 | -0.043 | -0.551 |
| 3-4 | 3.56 | 8,611 | -0.720 | -0.701 | -0.029 | -0.643 |
| 4-5 | 4.33 | 4,934 | -0.859 | -0.837 | -0.032 | -0.754 |
| 5-6 | 5.14 | 291 | -1.020 | -0.990 | -0.062 | -0.892 |

- A line through these medians gives -0.165 m - 0.162 x SWH for SAMOSA. Using the wave model's SWH instead gives -0.168 m - 0.158 x SWH, so the trend is not produced by errors in the retracked SWH.
- F06 gives the same shape: -0.298 m at 0.81 m SWH, -0.975 m at 5.19 m.
- **This accounts for the 56.6 cm gap on the first G01 echo** in `docs/EVIDENCE_LOG.md`. Its SWH is 2.33 m, and the line predicts -0.54 m.
- Do not reuse these numbers as a correction in the study. They are one pass, for a slightly different threshold rule.

### 4. What changed from F06 to G01

| Baseline | Change that matters for the HR range | Source |
|---|---|---|
| F06 | Looks per echo cut from 448 to 322 | [PN6] 3.1.2, p12 |
| F07 | Internal delay from calibration along the orbit. Millimetres | [PN7A] 3.1.2.2, p13 |
| F08 | Antenna beamwidth 1.33 to 1.34 degrees. About 1.4 mm, varying with SWH | [PN8] 3.1.2, p12-14 |
| F09 | Range walk correction in L1. HR numerical retracker added | [PN9] 3.1.2.1-2, p12-13 |
| G01 | New orbit and tide standards. 20 Hz wave motion correction, on SWH and not on range. External path delay +1.2 mm, now the side B value for both sides. HR SAMOSA drift of about 1 mm/year removed | [PN10B] 3.1.2, p11-17; [G01CV] p37-39 |

Status: CONFIRMED. The whole mission is reprocessed to G01, from cycle 4 pass 13 ([G01CV] p8), so the study should use G01 only.

### 5. Flags

**Trap: the 20 Hz and 1 Hz quality flags have opposite senses.**

| Variable | Values | Status |
|---|---|---|
| `data_20/ku/range_ocean_qual` (and `swh_`, `sig0_`, `_nr`) | 0 `not_used`, **1 `used`** | CONFIRMED [G01] |
| `data_01/ku/range_ocean_qual` (and the same variants) | **0 `good`**, 1 `bad` | CONFIRMED [G01] |
| `data_20/ku/waveform_qual` | Bit mask. 0 ok, 1 total power, 2 noise power, 4 variance, 8 leading edge, 16 low peakiness, 32 high peakiness | CONFIRMED [G01]; tests in [L2PGS] 4.4.1, p78-80 |
| `surface_classification_flag` | 0 `open_ocean`, 1 land, 2 continental water, 3 aquatic vegetation, 4 continental ice or snow, 5 floating ice, 6 salted basin | CONFIRMED [G01] |
| `data_20/ku/telemetry_type_flag` | 0 null, 1 LRM, 2 RAW, 3 RMC | CONFIRMED [G01] |
| `manoeuvre_flag` | 0 none, 1 ongoing | CONFIRMED [G01] |
| `distance_to_coast` | Positive over water, negative over land | CONFIRMED [G01] |
| `data_01/rad_sea_ice_flag`, `amr_sea_ice_flag` | 0 none, 1 sea ice | CONFIRMED [G01] |
| `data_01/rad_rain_flag`, `amr_rain_flag` | 0 none, 1 rain | CONFIRMED [G01] |
| `data_01/rain_flag` | 0 no rain, 1 rain, 2 rain likely, 3 no rain likely, 4 ambiguous, possible ice, 5 not possible to evaluate | CONFIRMED [G01] |
| `data_01/orbit_type_flag` | 8 is the precise orbit. All records of the reference pass are 8 | CONFIRMED [G01] |

**`range_ocean_qual` at 20 Hz is an outlier filter on the L2 answer itself.** It is 0 when a record fails the fit-quality limit or lies too far from a straight line through its 1 Hz block ([L2PGS] 4.8.1, p156-160). The 2021 setting was 2.4 times the spread ([L2ADS] p83); the G01 setting is UNRESOLVED. `range_ocean_numval` at 1 Hz equals the count of `used` records on all 3,372 blocks, MEASURED (G01).

**Official editing.** The mission's own limits are for 1 Hz data ([G01CV] table 6, p18): |SSHA| <= 2 m, at least 10 ranges per block, sigma0 7 to 30 dB, SWH 0 to 11 m, wind 0 to 30 m/s, SSB -0.5 to 0 m. The range spread limit for HR is 0.087 m up to 2 m SWH, then 0.033 x SWH + 0.121. That formula jumps from 0.087 to 0.187 m at 2 m SWH. It is printed the same way in three reports, but may be a misprint (INFERRED). Avoid it. The strict statistics use depth beyond 1,000 m and more than 100 km from the coast (table 7, p20).

### 6. Record correspondence, file boundaries and time

| Claim | Value | Status | Source |
|---|---|---|---|
| Design | One L2 record per L1B record, over the same interval | CONFIRMED | [L2PGS] 2.3.2-2.4, p29-30; [L1PGS] 6.2.4.2, p97-98 |
| File length | One full pass, pole to pole | CONFIRMED | [L1PGS] p97 |
| Time tags | `time_tai` is copied from L1B, and is bitwise equal on 63,361 of 63,361. `time` (UTC) is recomputed and differs by up to 0.6 microseconds | CONFIRMED and MEASURED (G01) | [L2PGS] 3.4.1-2, p35-40; [G01] |
| Position | Recomputed from the orbit. Differs by at most 0.000001 degree, about 0.1 m | CONFIRMED and MEASURED (G01) | Same |
| Altitude | Recomputed. Within 0.1 mm over ocean. Up to 0.45 m apart on 61 land and ice records | MEASURED (G01). INFERRED cause: L1B interpolates surface positions where the tracker jumps | [L1PGS] 7.3.8.4, p166-168. **Use the L2 altitude** |
| `l1b_record_counter` | Same values in both files. Starts at **38**, not 0 | MEASURED (G01) | [G01] |
| `l2_record_counter` | Starts at 0, so it is not the L1B counter | MEASURED (G01) | The specification expected them to be equal, [L2PGS] p35-37 |
| Record spacing | 0.0530 to 0.0534 s, about 306 m. 18 or 19 records per 1 Hz block | MEASURED (G01) | [G01] |
| Epoch | Seconds since 2000-01-01 00:00:00, double precision | CONFIRMED | [GPFS] 4.3.2, p20; [G01] |
| Leap seconds | `time` is UTC and can repeat or jump at one. `time_tai` cannot. TAI - UTC is 37 s (`tai_utc_difference`). The `leap_second` attribute is all zeros when none falls in the file | CONFIRMED | [L2PGS] 3.4.2, p37-40; [G01] |

Some L2 files cover only part of their L1B pass. Over 18,702 pairs in `data/inventory/pairs.csv.gz`, 18,695 start times and 18,700 stop times agree to the second. The exceptions are cycle 46 passes 21, 23, 97 and 99 (large gaps), and one-second start differences in cycles 74 to 77 pass 120 and cycle 78 pass 170. MEASURED on file names.

### 7. File names

Rules: [GFNC] section 2, p17-25. Status: CONFIRMED, and tested on 18,702 pairs.

L1B: `S6A_P4_1B_HR______20261202T223937_20261202T233550_20261225T184421_3373_223_129_064_EUM__OPE_NT_G01.SEN6`

| Characters (from 0) | Example | Meaning |
|---|---|---|
| 0-2, 4-5, 7-8, 10-16 | `S6A`, `P4`, `1B`, `HR_____` | Mission, instrument, level, type |
| 18-32, 34-48 | `20261202T223937`, `...233550` | Sensing start and stop, UTC |
| 50-64 | `20261225T184421` | Time the file was made |
| 66-69 | `3373` | Duration, s |
| 71-73, 75-77 | `223`, `129` | **Cycle, pass** |
| 79-81 | `064` | Relative orbit, 1 to 127. Equals pass // 2, except pass 1, which has 127 |
| 83-86, 88-90 | `EUM_`, `OPE` | Centre. `OPE` is operational, `REP` reprocessed |
| 92-93, 95-97 | `NT`, `G01` | Timeliness (NTC), baseline |

L2: `S6A_P4_2__HR_STD__NT_222_254_20261127T214756_20261127T224409_G01.nc`

| Characters (from 0) | Example | Meaning |
|---|---|---|
| 10-16 | `HR_STD_` | Type |
| 18-19 | `NT` | Timeliness |
| 21-23, 25-27 | `222`, `254` | **Cycle, pass** |
| 29-43, 45-59 | `20261127T214756`, `...224409` | Sensing start and stop, UTC |
| 61-63 | `G01` | Baseline |

The two examples are different passes and do not form a pair. Odd passes ascend and even passes descend ([GPFS] 3.1.1, p12).

### 8. Known issues

| Issue | Dates or size | What to do | Source |
|---|---|---|---|
| Altimeter side A to B | 2021-09-14 | Do not mix sides. The SAMOSA table is the same for both, which leaves a step in SAMOSA against numerical | [AR22] p3; [G01CV] p41 |
| RMC not yet global | Before 2021-09-21 (cycle 32) | Start after this date | [AR22] p3 |
| HR range wrong by -9 m | Cycle 8, passes 12-60, 2021-01-26 to 28. Seen in the 2022 report. Whether G01 fixes it is UNRESOLVED | Excluded by the date rule | [AR22] p18 |
| `range_ocean_nr` constant error | -2.9 mm side A, **-4.0 mm side B**. Fix planned for G02 | State it. SAMOSA is not affected | [PN10C] 5.4, p21 |
| HR SAMOSA range varies with waves | 1.6 cm longer than LR on average, growing 3.8 cm from 1 to 7 m SWH, mostly missing skewness | Say that L2 is a reference, not the truth. Repeat the result against `range_ocean_nr` | [AR25] 5.3, p55 |
| Wind along the track | Changes the HR range, and differently on ascending and descending passes | Balance ascending and descending passes. Size at 20 Hz is UNRESOLVED | [AR25] p55, p109 |
| Swell | HR range noise (quoted at 1 Hz) misses its requirement in high waves, attributed to swell. Size at 20 Hz is UNRESOLVED | Report results by SWH | [PN6] 5.3, p20; [PN10C] 6.2, p22-23 |
| Manoeuvres | Listed by EUMETSAT, each under 1 s of thrust | Use `manoeuvre_flag` | [MAN] |
| Data loss | 2025-07-03 to 2025-07-16 | Avoid | [AR25] p11 |

## Range reconciliation, term by term

Median values over the ocean records of the G01 reference pass.

| Term | Value | In L1B tracker? | In L2 tracker? | In `range_ocean`? | In a threshold range built on the L2 tracker? |
|---|---|---|---|---|---|
| `range_cor_external_group_delay` | -3.5004 m | Yes | Yes | Yes | Yes |
| `range_cor_com` | -0.5252 m | Yes | Yes | Yes | Yes |
| `range_cor_internal_delay_cal` | +0.0235 m | Yes | Yes | Yes | Yes |
| `range_cor_internal_delay_att` (called `_diff` in comments) | +0.0020 m | Yes | Yes | Yes | Yes |
| `range_cor_uso` | -0.0009 m | Yes, through the clock | Yes | Yes | Yes |
| Doppler, altitude rate | -19 to +21 mm | In the echo | In the echo | Yes | Yes |
| Doppler, surface slope | -1.1 to +1.4 mm | **No** | Yes | Yes | Yes |
| Epoch | about -29 m | No | No | SAMOSA epoch | **Threshold epoch** |
| `model_instr_cor_range_ocean` | 0 | No | No | Yes (0) | No. No difference while it is 0 |
| `System_Bias_Range_Ku` | 0 | No | No | Yes (0) | No. No difference while it is 0 |
| SSB, troposphere, ionosphere, tides | - | No | No | **No** | **No. Do not add** |

The only term that differs is the epoch. `net_instr_cor_range_ocean` equals the sum of the first five rows plus the L2 Doppler (to 0.1 mm). It is already applied. Adding it again moves the range by 4 m.

`range_cor_att_cal_delay` is not in the tracker range. The evidence is in `docs/research/L1B_CONVENTIONS.md`, section 4.

**Like for like:**

1. Threshold delay: `tau_thr = (gate - 256) / (395e6 * 2)`, in seconds, two-way.
2. Difference: `d = c/2 * (tau_thr - epoch_ocean)`.
3. To print a range, use `tracker_range_calibrated[L2] + c/2 * tau_thr`. The L1B tracker would leave up to 1.4 mm.

**What `d` can and cannot show (INFERRED).** Its mean is mostly the definition offset above, and it changes with SWH. So a smaller |mean d| does not mean a better retracker. A filter that moves the crossing later brings it nearer to L2 by moving it toward the 85% point. Judge filters on the scatter of `d` over short distances and on how `d` changes with SWH. Report the mean as an offset, by SWH bin.

## Matching records one to one

1. **Pair files** on (mission, cycle, pass, `NT`, `G01`). Do not pair on the start time, which differs in 7 of 18,702 pairs.
2. **Check the pair.** L2 `xref_altimeter_level1b` must name the L1B file. If it names a different production time, stop. Cycle, pass and `source` must agree in both files.
3. **Join** on equal values of `l1b_record_counter`. Never join on array position. Refuse duplicates.
4. **Verify every joined record:**

| Check | Tolerance | Observed | Why this value |
|---|---|---|---|
| `time_tai` difference | 10 microseconds | 0 | More than 10 times the UTC rounding, and over 2,000 times smaller than half a record (26 ms) |
| Position difference | 10 m | about 0.1 m | Far below half a record (153 m) |
| `(tracker[L2] - tracker[L1B]) - (doppler[L2] - doppler[L1B])` | 0.2 mm | 0 | Two storage steps. Neighbouring ocean records differ by 0.56 m in the median, and fewer than 1 in 10,000 by less than 0.2 mm, so a shift of one record fails at once |

5. **Report** records found only in L1B or only in L2. Partial L2 passes are expected (section 6). A failed check on any joined record rejects the pair, because the join would be wrong.
6. **1 Hz values:** use `data_01/...[index_1hz_measurement]`. The index is within 0.5 s of its block on all records, MEASURED (G01).

`src/s6retrack/match.py` matches on time and position. The counter and the tracker check are independent of it and should be added as tests of its result.

## Proposed open-ocean screen

Counts are for the reference pass, applied in order.

| Step | Rule | Records left |
|---|---|---|
| 1 | `surface_classification_flag == 0` | 37,776 |
| 2 | `distance_to_coast > 50 km` | 32,673 |
| 3 | `manoeuvre_flag == 0` | 32,673 |
| 4 | `rad_sea_ice_flag == 0` and `amr_sea_ice_flag == 0` (1 Hz) | 30,092 |
| 5 | `telemetry_type_flag == 3` (RMC) | 30,092 |
| 6 | `waveform_qual == 0` | 30,092 |
| 7 | `rad_rain_flag == 0` (1 Hz) | 29,208 |
| Optional | `rain_flag == 0` (1 Hz) | 27,529 |

- **Steps 1 to 5 and 7 do not depend on any retracker,** so they cannot favour one. Step 6 uses the echo shape. Report how many records it removes.
- **50 km is a choice, not an official value.** The mission reports use 100 km for strict statistics. `scripts/survey_passes.py` uses 20 km. The pre-registration must fix one.
- **Do not use `range_ocean_qual == 1` in the main screen without saying so.** It drops records where the L2 answer is an outlier, which makes any comparison with L2 look better. Here it would remove 514 of 27,529 records (1.9%). Report results with and without it.
- A missing L2 epoch is a failure of the reference and a missing threshold is a failure of the retracker. Count both. Neither leaves the denominator silently. After this screen no L2 epoch was missing on the reference pass. Over all open ocean, 66 SAMOSA and 45 numerical epochs were.
- Sort by SWH with the wave model (`data_01/significant_wave_height`), which does not come from the echo. `swh_ocean` shares its fit errors with `epoch_ocean`.
- Dates: after 2021-09-21, one altimeter side only.

## Checklist for each new file

- [ ] `source` is `Processing Baseline G01` in both files, `altimeter_sensor_name` is `Poseidon-4B`
- [ ] `xref_altimeter_level1b` names the L1B file in hand
- [ ] `range_ocean` closes to 0.1 mm with the L2 tracker and `epoch_ocean`, and `range_ocean_nr` with its epoch
- [ ] `model_instr_cor_range_ocean` is still 0. If not, add it to the threshold range or remove it from L2
- [ ] Tracker and Doppler identity holds on every joined record
- [ ] `l1b_record_counter` has no duplicates
- [ ] `flag_values` and `flag_meanings` match section 5 (read them, do not assume)
- [ ] `range_oversampling_factor` is 2 and the echo has 512 gates
- [ ] `telemetry_type_flag`, since some records are RAW (399 of 63,361 here)
- [ ] `tai_utc_difference` is 37 and `leap_second` is all zeros
- [ ] `orbit_type_flag` is 8

## Unresolved

| Question | Why it matters | What settles it |
|---|---|---|
| G01 values of the L2 configuration and correction tables | Only their net effect is seen, which is 0 | The G01 configuration file, not public. Until then, the closure test on every file |
| How the 20 Hz `range_ocean_qual` limit is set in G01 | Size of the outlier filter | Same file |
| Size of wind and swell effects on the 20 Hz range | Could look like retracker scatter | Split `d` by wind, swell and pass direction on development passes |
| Whether the 50% offset is the same on other passes | One pass so far | Repeat on the development passes |
| Whether cycle 8's -9 m anomaly remains in G01 | None if the date rule is kept | Open one of those files |
| Why the HR spread limit jumps at 2 m SWH | None if it is not used | The report's authors |

## Could not be reached or not read

- L2 generation and format specifications v5A, and generic format v6. They are named in the G01 file but no public copy was found. Versions 5, 4B and 4 were read instead.
- The original papers on SAMOSA, range walk and vertical wave motion. They are cited here only through the mission reports.
- `api.crossref.org`, `www.aviso.altimetry.fr` (the 2022 report was fetched before access closed), `dragon3.esa.int`, `podaac.jpl.nasa.gov`.
- The 2023 and 2024 annual reports and the F08 reprocessing assessment.

## Sources

`U1` is `https://user.eumetsat.int/s3/eup-strapi-media/` and `U2` is `https://user.eumetsat.int/s3/ope-eup-strapi-media/`.

| ID | Document | Number, version, date | URL |
|---|---|---|---|
| [L2PGS] | ALT Level 2 Product Generation Specification | EUM/LEO-JASCS/SPE/17/901321, v5, 2022-07-27 | U1 + `Sentinel_6_Jason_CS_ALT_Level_2_Product_Generation_Specification_L2_ALT_PGS_V5_09f3679da5.pdf` |
| [L1PGS] | ALT Level 1 Product Generation Specification | EUM/LEO-JASCS/SPE/17/901031, v5, 2022-07-05 | U1 + `Sentinel_6_Jason_CS_ALT_Level_1_Product_Generation_Specification_L1_ALT_PGS_V5_4b50a61ada.pdf` |
| [L2ADS] | ALT Level 2 Auxiliary Data Specifications | EUM/LEO-JASCS/SPE/17/900471, v4C, 2021-05-25 | U1 + `Sentinel_6_Jason_CS_ALT_Level_2_Auxiliary_Data_Specifications_L2_ALT_ADS_v4_C_9dddba73ea.pdf` |
| [L2PFS] | ALT Level 2 Product Format Specification (names checked, superseded by [G01]) | EUM/LEO-JASCS/SPE/17/901187, v4B, 2020-09-17 | U1 + `Sentinel_6_Jason_CS_ALT_Level_2_Product_Format_Specification_L2_ALT_PFS_10ffab40d0.pdf` |
| [GPFS] | Generic Product Format Specification | EUM/LEO-JASCS/SPE/17/897975, v4, 2019-11-19 | U1 + `Jason_CS_Sentinel_6_Generic_Product_Format_Specification_GPFS_v4_ea88185c1f.pdf` |
| [GFNC] | Generic File Naming Convention | EUM/LEO-JASCS/SPE/17/899011, v4A, 2020-11-16 | U1 + `Jason_CS_Sentinel_6_Generic_File_Naming_Convention_GFNC_c0ee3fd03a.pdf` |
| [PN6] | Product Notice, Altimetry (F06) | EUM/RSP/DOC/21/1230254, v6, 2022-05-19 | U1 + `Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_V6_d4c19475fd.pdf` |
| [PN7A] | Same (F07) | v7A, 2022-09-21 | U1 + `Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_V7_A_5a4a48870a.pdf` |
| [PN8] | Same (F08) | v8, 2023-03-02 | U1 + `Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_v8_0_44234b1c1c.pdf` |
| [PN9] | Same (F09) | v9, 2024-04-11 | U1 + `Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_V9_a5ee70077d.pdf` |
| [PN10B] | Same (G01) | v10B, 2025-04-03 | U1 + `Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_v10_B_68a7c5ecb4.pdf` |
| [PN10C] | Same (G01, latest) | v10C, 2026-07-14 | https://archive.podaac.earthdata.nasa.gov/podaac-ops-cumulus-docs/web-misc/sentinel-6/docs/Copernicus_Sentinel_6_Mission_Product_Notice_Altimetry_v10C.pdf |
| [G01CV] | G01 Reprocessing Calval Assessment. PDF page is printed page + 20 | CLS-ENVP-RP-25-0250, issue 2.2, 2026-05-11 | U2 + `Sentinel_6_MF_G01_Reprocessing_Calval_Assessment_7e75a56d93.pdf` |
| [AR25] | 2025 Annual Report. PDF page is printed page + 15 | CLS-ENVP-RP-26-0101, issue 1.2, 2026-06-18 | U2 + `S6_MF_2025_annual_report_a87f813ef0.pdf` |
| [AR22] | 2022 Annual Report. PDF page is printed page + 14 | SALP-RP-MA-EA-23618-CLS, issue 1.2, 2023-06-20 | https://www.aviso.altimetry.fr/fileadmin/documents/calval/validation_report/S6A/SALP-RP-MA-EA-23618-CLS_Sentinel6A_AnnualReport_2022_v1_2.pdf |
| [MAN] | Sentinel-6A manoeuvre list | Read 2026-12-25 | U2 + `s6a_man_838f6c7a51.txt` |
| [G01] | The G01 pair, cycle 38 pass 018, 2021-11-20 | Attributes in `docs/schema/L1B_HR_G01.md` and `docs/schema/L2_HR_STD_G01.md` | https://doi.org/10.5067/S6AP4-2HSNTR-G01 |

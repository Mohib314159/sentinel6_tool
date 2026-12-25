# From fractional gate to range: Sentinel-6A Poseidon-4 HR Ku L1B

Checked 2026-12-25. Product: `JASON_CS_S6A_L1B_ALT_HR_NTC_G01`, compared with the L2 HR standard product, G01.

## Answer

```
R(g) = tracker_range_calibrated + (g - g_ref) * c / (2 * f_s)

g        fractional gate, counted from 0, in the 512-sample echo
g_ref    128 * range_oversampling_factor = 256
f_s      395e6 Hz * range_oversampling_factor = 790e6 Hz
```

One gate is 0.189742 m one way. Larger gate means larger range. No other L1B correction is added.

## How to read the status labels

| Label | Meaning |
|---|---|
| CONFIRMED | An official document or an attribute in the G01 file says so |
| MEASURED (G01) | Tested on the values of a real G01 pair. One pass, so re-check the per-file items in the checklist |
| INFERRED | Follows from cited facts. The reasoning is given |
| UNRESOLVED | Not settled. What would settle it is named |

Two file pairs were read. Both are cycle 38, pass 18, 2021-11-20, 63,361 records, so the baselines can be compared record by record.

- **[G01]** L1B and L2, `source = Processing Baseline G01`. This is a development pass.
- **[F06]** L1B and L2, `source = Processing Baseline F06`.

## The test that fixes gate, spacing and sign

The OCOG retracker is fully specified ([L2PGS] 4.4.2.4, p82). Its gate can therefore be recomputed from the L1B echo and compared with the `epoch_ocog` stored in L2.

1. `P = sqrt( sum(y^4) / sum(y^2) )` over all 512 gates of `power_waveform`, in counts.
2. `i0` is the first gate where `y > T * P`. Interpolate linearly between `i0 - 1` and `i0`.
3. Fit the recomputed gate against `epoch_ocog`.

A blind scan of the threshold gives `T = 0.80`, the documented `OCOG_Threshold` ([L2ADS] p77). Then, over 63,240 G01 records:

```
gate = 256.0000000 + epoch_ocog * 790.0000000 MHz        largest residual 4e-7 gate
```

F06 gives the same numbers. The lead repeated it with separate code (`scripts/check_ocog.py`). This one test settles the reference gate, counting from 0, the oversampling, the spacing and the sign. It uses the same echoes as the study and does not depend on wave height, unlike a half-power fit.

## Claims

### 1. File structure

| Claim | Value | Status | Source |
|---|---|---|---|
| Groups | `/`, `/global/ku`, `/data_20/ku`, `/data_ptr/ku`. The last one is not in F06 | CONFIRMED | [G01-NB] cell 26 |
| No 140 Hz group in L1B HR | 140 Hz data is in L1A (`data_140/ku`) | CONFIRMED | [L1PFS] Table 3-2, p12; [G01-NB] |
| Dimensions | `samples` 256, `samples_ov` 512, `looks` 322, `pulses` 64. `time` is in `/data_20/ku` | CONFIRMED | [G01-NB] |
| Waveform | `/data_20/ku/power_waveform(time, samples_ov)`, `uint16`, `_FillValue` 65535, no scale or offset | CONFIRMED | [G01] |
| Power in watts | `power_waveform * waveform_scale_factor(time)`. One factor per record, unit W | CONFIRMED | [G01] comment; [L1PGS] 7.3.14.4.2, p194 |
| Value range | 0 to 65534. Each non-empty record peaks at 65533 or 65534, so counts cannot be compared between records without the scale factor | MEASURED (G01) | [G01] |
| Fill in practice | No gate equals 65535. 25 records are all zero instead, so test for that | MEASURED (G01) | [G01] |
| Time | `time` (UTC) and `time_tai`, `float64`, `seconds since 2000-01-01 00:00:00`. The instant the waveform touches the surface | CONFIRMED | [G01-NB]; [GPFS] 4.3, p20 |
| Leap seconds | Attributes `tai_utc_difference` (37.0) and `leap_second` | CONFIRMED | [G01-NB] |
| "20 Hz" posting | Median step 0.05322 s, which is 18.79 Hz. Use `time`, never an assumed 0.05 s | MEASURED (G01) | [G01] |

### 2. Clock, oversampling and gate spacing

| Claim | Value | Status | Source |
|---|---|---|---|
| Nominal sampling clock | 395 MHz, native spacing c/(2 x 395e6) = 0.379484 m | CONFIRMED | [G01] comment of `range_oversampling_factor` |
| Chirp bandwidth and resolution | 320 MHz, c/(2 x 320e6) = 0.468426 m. Oversampling does not improve it | CONFIRMED | same comment |
| Oversampling factor | 2 | CONFIRMED | [G01] `/global/ku/range_oversampling_factor` |
| Gate spacing | 1/790e6 s = 1.265823 ns two way = 0.189742 m one way | MEASURED (G01) | OCOG test |
| Neighbouring gates | Not independent. The resolution is 2.47 gates | INFERRED: 0.468426 / 0.189742 | above |
| Clock used for the epoch | The **nominal** clock | CONFIRMED | [L2PGS] 4.5.2.3.3, p103, and 4.4.2.4, p82; OCOG test |
| Clock used for the tracker range | The **actual** clock, corrected for USO drift | CONFIRMED | [G01] comment of `tracker_range_calibrated`; [L1PGS] 7.2.2.4.3, p120 |
| Cost of using the nominal clock for the epoch | At most 3e-8 m. The clock is 0.267 Hz above nominal | MEASURED (F06; same offset in G01) | `altimeter_clock` |

### 3. Tracker range and reference gate

| Claim | Value | Status | Source |
|---|---|---|---|
| Variable | `/data_20/ku/tracker_range_calibrated`, metres, **one way**, from the satellite centre of mass | CONFIRMED | [G01] |
| Packing | `int32`, scale 1e-4, offset 1300000, fill -2147483647 | CONFIRMED | [G01] |
| Do not use by mistake | `tracker_range_calibrated_diode` is the DIODE+DEM value | CONFIRMED | [G01-NB] long_name |
| Reference gate | "middle of the range window (sample ns/2 from 0)" = gate **256**, counted from 0 | CONFIRMED and MEASURED (G01) | [G01]; OCOG test; [L2PGS] 4.5.2.3, p99: "defined to be at range bin 256, counting from 0" |
| "Sample 128" in L2 comments | Same point in native samples: 128 x 2 = 256 | CONFIRMED | [L1PGS] 7.2.2.4.7, p123-124: N_ref = 128 "starting from 0" |
| Changed between F06 and G01? | **No** | MEASURED at both ends. For F08 and F09 no change is listed | OCOG test; [PN7A] 3.1; [PN9] 3.1, p12; [PN10B] 3.1.2, p11-17 |

### 4. What the L1B tracker range already contains

**Do not add any of these again.** They are separate variables for monitoring.

| Variable | In the tracker range? | G01 value | Status and source |
|---|---|---|---|
| `/global/ku/range_cor_external_group_delay` | Yes | -3.5004 m | CONFIRMED [G01]; [L1PGS] p123. MEASURED, see below |
| `range_cor_internal_delay_cal` | Yes | +0.0236 m | CONFIRMED [G01]; [L1PGS] 7.2.2.4.6, p123. MEASURED, see below |
| `range_cor_internal_delay_att` | Yes. The comments call it `..._internal_delay_diff` | +0.0020 m | CONFIRMED [G01]; [L1PGS] p123-124. That the two names are one term is INFERRED: no `_diff` variable exists and the L2 sum closes with `_att` |
| `range_cor_com` | Yes | -0.5252 m | CONFIRMED [G01]; [L1PGS] 7.2.2.4.4, p120-122 |
| `range_cor_uso` | Yes, through the clock | -0.0009 m | CONFIRMED [G01]: "applied directly to the clock ... for monitoring purpose" |
| `range_cor_reference_sample` | Yes | 0 | CONFIRMED [L1PGS] 7.2.2.4.7, p123-124 |
| `range_cor_doppler` | **No** for HR. It is compensated inside the delay/Doppler processing, so the echo is already corrected | -0.019 to +0.021 m | CONFIRMED [G01]: "LR tracker range is corrected for the Doppler effect, HR tracker range is not"; [L1PGS] 7.3.2.9, p144; [L2PGS] 4.6.1.5, p132 |
| `range_cor_att_cal_delay` | **No.** New since F06 | +0.0020 m | MEASURED, see below |

**How the last row was settled.** From F06 to G01 the median tracker range grows by 1.1 mm. The external delay changed by +1.2 mm and the internal delay by -0.1 mm. That accounts for all of it (median remainder 0.0 mm). If the new 2.0 mm term were included, 2.0 mm would be left over. The same sum shows that the external and internal delays enter with a plain plus sign.

L2 `net_instr_cor_range_ocean` is the plain sum of the first five rows and the L2 Doppler, to 0.03 mm. It also leaves out `range_cor_att_cal_delay`.

An error in any of these terms moves the L1B and L2 ranges equally, so it **cancels** in a comparison with L2. It matters only for absolute sea level. INFERRED from the shared tracker range.

### 5. Getting to the L2 range

| Claim | Value | Status | Source |
|---|---|---|---|
| L2 range | `range_ocean = tracker_range_calibrated[L2] + epoch_ocean * c / 2` | CONFIRMED. Closes to 0.1 mm, the storage step, on 56,150 records. `range_ocean_nr` closes the same way with `epoch_ocean_nr` on 62,853 | [L2PGS] 4.6.1.4, p132; [G01] |
| L2 tracker range | `tracker[L1B] - range_cor_doppler[L1B] + range_cor_doppler[L2]` | CONFIRMED. Exact on all 63,361 records | [L2PGS] 4.6.1.4.1, p131; [G01] |
| Size of that swap | Sea-surface slope only. 0.2 mm rms, 1.4 mm at most | MEASURED (G01) | [G01] |
| Terms added after retracking | `model_instr_cor_range_ocean` (1 Hz) and `System_Bias_Range_Ku` | CONFIRMED that the steps exist | [L2PGS] 4.7.2.3-4.7.2.4, p149-150 |
| Their size | **Both zero** in HR, for SAMOSA and for the numerical retracker | MEASURED (G01): the model variable is 0 everywhere and nothing is left in the closure | [G01] |
| Known error in the numerical range | `range_ocean_nr` is off by a constant -4.0 mm on S6A side B and -2.9 mm on side A. Fix planned for G02 | CONFIRMED | [PN10C] 5.4, p21 (AR 3422) |

The anomaly text names the numerical retrackers only, so `range_ocean` (SAMOSA) looks unaffected. INFERRED.

### 6. Masked gates and noise

| Claim | Value | Status | Source |
|---|---|---|---|
| Two telemetry types | RAW keeps 256 native samples. RMC keeps 128 and is zero-padded back to 256. One file can mix them: use `telemetry_type_flag` (2 = RAW, 3 = RMC) | CONFIRMED | [L1PGS] 7.2.2.4.7, p124, and 7.3.4, p146-153; [G01] |
| Mix in this pass | 399 RAW, 62,962 RMC | MEASURED (G01) | [G01] |
| Valid gates, RMC | **At most 20 to 263.** Gates 0-19 and 264-511 are exactly zero in every RMC record. A few echoes have a shorter span, so read it per echo | MEASURED (G01) | [G01] |
| Valid gates, RAW | 0 to 511, with a drooping tail | MEASURED (G01) | [G01] |
| Edge of the RMC window | Power is tapered over gates 20-24 (70% to 91% of the level at gates 28-39) | MEASURED (G01) | [G01] |
| Why the RAW tail droops | Slant-range alignment shifts outer looks left and leaves zeros at high gates. `avoid_zeros_in_multilooking` is off, so those zeros enter the average | CONFIRMED; that the zeros lower the tail is INFERRED | [L1PGS] 7.3.13.4.1, p189; [G01] flags |
| Per-look mask | `stack_mask_start_stop`: first zeroed sample of each look, scale 2 | CONFIRMED | [G01-NB] comment |
| Official SAMOSA noise window | Bins 13 to 17 for both RAW and RMC | CONFIRMED for 2021 | [L2ADS] v4C, p80-81 |
| The same in 512-sample gates | **24 to 33**, counted from 0 | INFERRED, see below | |
| Exact window configured for G01 | Set in `S6A_P4_2__CONF_AX ... _025`, which was not found publicly | UNRESOLVED | [PN10C] 4.1, p15 |
| Wrapped echo in the first gates | None visible: median RAW ocean echoes are flat over gates 0-10 | MEASURED (G01), 214 RAW ocean echoes only | [G01] |

**Why gates 24 to 33.** The document's last fit bin is 256 for RAW and 127 for RMC, so its bins are native samples. Reading them as counted from 1 gives (13-1)x2 = 24 to (17-1)x2+1 = 33. As a check, every window between gates 15 and 90 was scanned for the one that best predicts `noise_floor_ocean * peak / amplitude_ocean`. The best was 25-33, then 24-33, in both baselines. The match is not exact: the scatter is 8% and the level is off by 8%. The exact scaling of `noise_floor_ocean` is **UNRESOLVED**, so do not use it as ground truth.

**Practical rule (INFERRED from these echoes).** For RMC, take noise from inside gates 25 to 40. Never include gates below 20, because they pull the estimate toward zero. The level already climbs across the noise region (12% above the 28-39 mean at gate 45, 43% at gate 60), so a wide window is biased high. The `Start_Noise_Gate`/`End_Noise_Gate` pair (6 to 9, [L2ADS] p77) falls in zeros for RMC echoes and must not be reused here.

**Where the leading edge sits.** In RMC ocean echoes it is at gate 101 (1% to 99%: 95 to 115), not near 256. The epoch is therefore about -29 m. This is normal.

### 7. What changed from F06 to G01

| Baseline | Change that touches the L1B echo or range | Status and source |
|---|---|---|
| F06 | Looks per stack cut from 448 to 322 to avoid Doppler ambiguities | CONFIRMED [PN7A] 3.1.1, p12 |
| F07 | Internal delay taken from ECHO CAL along the orbit | CONFIRMED [PN7A] 3.1.2.2, p13. In the pair, one constant becomes 0.0235 to 0.0238 m |
| F08 | Antenna beamwidth 1.33 to 1.34 degrees. No range-window change listed | CONFIRMED [PN9] 3.1.1, p12 |
| F09 | **Range walk correction added to L1 HR.** Without it, off-nadir looks are blurred, so the echo shape changes. SAMOSA range changes by about 2 mm, and a drift of about 1 mm/year goes away | CONFIRMED [PN9] 3.1.2.1, p12-13; [G01CV] 6.1.2.2, printed p39 |
| F09 | HR numerical retracker added in L2 | CONFIRMED [PN9] 3.1.2.2, p13 |
| G01 | **External path delay changed from -3.5016 to -3.5004 m.** HR ranges become 1.2 mm longer | MEASURED; [G01CV] 6.1.2.2, printed p39, reports the 1.2 mm step |
| G01 | New waveform rounding (AR 2859), "not impacting the quality" | CONFIRMED [PN10B] 6.6, p25 |
| G01 | New orbit, tide and MSS standards, 20 Hz wave-motion correction for SWH. These are L2 | CONFIRMED [PN10B] 3.1.2, p11-17 |

Unchanged from F06 to G01: reference gate, oversampling, spacing, valid gates, corrections named in the tracker range, waveform scaling and number of looks.

Added in G01: `range_cor_att_cal_delay`, the group `/data_ptr/ku`, a `range_walk` bit, and the sentence stating that the HR tracker range is not Doppler-corrected (F06 already behaved that way).

| Bit in `/global/ku/hr_processing_configuration_flags` | F06 (value 1) | G01 (value 65) |
|---|---|---|
| 1, Doppler ambiguities removed | on | on |
| 2, azimuth weighting such as Hamming | off | **off** |
| 4, antenna weighting | off | off |
| 8, surface weighting | off | off |
| 16, avoid zeros in multilooking | off | off |
| 32, exact azimuth processing | off (approximate) | off (approximate) |
| 64, range walk | bit does not exist | **on** |

`processing_configuration_flags` is 3 in both: USO and CAL1 corrections on, CAL2 off, CAL1 delay from the centre of gravity.

## Annotated formula

```
R_L1B(g) = T1 + (g - 256) * c / (2 * 790e6)                              [m, one way]
           |    |            |
           |    |            two-way time to one-way metres             [L2PGS p132]
           |    offset from the window centre, nominal clock            [L2PGS p99, p103, p106; OCOG test]
           tracker_range_calibrated, L1B. Contains internal, attenuator, external,
           centre-of-mass, USO and reference-sample terms               [L1PGS p120-124; G01]

R_cmp(g) = R_L1B(g)
         + ( range_cor_doppler[L2] - range_cor_doppler[L1B] )           sea-surface slope, 1.4 mm at most  [L2PGS p131]
         + model_instr_cor_range_ocean                                  1 Hz, zero in G01 HR               [L2PGS p149-150]
         + System_Bias_Range_Ku                                         zero in G01 HR                     [L2PGS p149]
```

`R_cmp` is what compares with L2 `range_ocean`. If the L2 file is open, `tracker_range_calibrated[L2]` can replace `T1` plus the Doppler bracket.

`c` = 299792458 m/s, the SI value. The processor reads it from `S6__P4____CST__AX_..._001`, whose content was not found publicly. The closure to 0.1 mm over epochs of about 29 m rules out a meaningful difference. INFERRED.

For any other oversampling factor `z`: `g_ref = 128*z` and `f_s = 395e6*z`. Read `z` from the file.

## Worked example

Symbols first, with units:

```
tau   = (g - g_ref) / f_s        [gates] / [gates per second] = [s], two way
R     = T1 + c * tau / 2         [m] + [m/s] * [s] = [m], one way
```

Then one real ocean record (F06 pair, index 6874, RMC). It shows the arithmetic and is not a study result.

| Step | Value |
|---|---|
| g, from the stored SAMOSA epoch | 101.795752 |
| tau = (101.795752 - 256) / 790e6 | -1.951953e-07 s |
| c x tau / 2 | -29.2590 m |
| T1 | 1352487.5801 m |
| R_L1B | 1352458.3211 m |
| Doppler swap: -0.0121 - (-0.0123) | +0.0002 m |
| R_cmp | **1352458.3213 m** |
| L2 `range_ocean` | **1352458.3213 m** |

Size of the usual mistakes:

| Mistake | Error |
|---|---|
| Counting gates from 1, or using 255 or 257 | 0.19 m |
| Using 128 as the reference in the 512-sample echo | 24.3 m |
| Forgetting oversampling in the spacing | about 29 m at gate 101 |
| Forgetting the factor 1/2 | about 29 m at gate 101 |
| Adding the instrument corrections again | about 4.0 m |

## Checklist for every new G01 file

Status on cycle 38, pass 18 is in the last column. Stop if any of 1 to 6 fails.

| # | Check | Seen |
|---|---|---|
| 1 | `source` is `Processing Baseline G01` | yes |
| 2 | `range_oversampling_factor` is 2 and `samples_ov` has 512 entries | yes |
| 3 | `tracker_range_calibrated` comment says "sample ns/2 from 0" | yes |
| 4 | OCOG test returns 256.000 and 790.000 MHz | yes |
| 5 | `tracker[L2] - tracker[L1B]` equals the Doppler difference | yes, exact |
| 6 | `range_ocean - tracker[L2] - epoch_ocean*c/2` is within 0.1 mm of zero, and `model_instr_cor_range_ocean` is 0 | yes |
| 7 | `hr_processing_configuration_flags` is 65 | yes |
| 8 | `range_cor_external_group_delay` is -3.5004 m. A side A pass (before the switch of September 2021) may differ | yes, side B only |
| 9 | L1B and L2 have the same record count and times | yes |
| 10 | Share of RAW and RMC records | 0.6% RAW |
| 11 | Zero gates read per echo, not assumed | 20-263 at most for RMC |
| 12 | Median ocean echo over gates 0-60, by type, before fixing the noise window | flat RAW, tapered RMC |

## Still open

- **Exact noise window and scaling of `noise_floor_ocean` in G01.** Needs `S6A_P4_2__CONF_AX ... _025`. It does not affect the range formula.
- **Sign convention of `range_cor_com` as an isolated quantity.** [L1PGS] p120-122 gives it a sign in the equation that is hard to reconcile with the text. L2 adds the stored value as it is, and it did not change between baselines, so the pair cannot test it. It cancels against L2.
- **Side A.** Only a side B pass was read (`altimeter_sensor_name = Poseidon-4B`).
- **The public specifications (v5, July 2022) are older than F09 and G01.** They do not describe range walk or the HR numerical retracker. The G01 file still cites L1 PGS v4C.
- Not reached: `https://www.eumetsat.int/altimetry-resources` (HTTP 403) and the EUMETSAT level 1 data guide (page without content). Not found: the L1 Auxiliary Data Specification, EUM/LEO-JASCS/SPE/17/899679.

## Sources

| Tag | Document | Link |
|---|---|---|
| [L1PGS] | Sentinel-6/Jason-CS ALT Level 1 Product Generation Specification, EUM/LEO-JASCS/SPE/17/901031, v5, 5 July 2022 | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Sentinel_6_Jason_CS_ALT_Level_1_Product_Generation_Specification_L1_ALT_PGS_V5_4b50a61ada.pdf) |
| [L2PGS] | Sentinel-6/Jason-CS ALT Level 2 Product Generation Specification, EUM/LEO-JASCS/SPE/17/901321, v5, 27 July 2022 | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Sentinel_6_Jason_CS_ALT_Level_2_Product_Generation_Specification_L2_ALT_PGS_V5_09f3679da5.pdf) |
| [L2ADS] | Sentinel-6/Jason-CS ALT Level 2 Auxiliary Data Specifications, EUM/LEO-JASCS/SPE/17/900471, v4C, 25 May 2021 | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Sentinel_6_Jason_CS_ALT_Level_2_Auxiliary_Data_Specifications_L2_ALT_ADS_v4_C_9dddba73ea.pdf) |
| [L1PFS] | Jason-CS/Sentinel-6 ALT Level 1 Product Format Specification, EUM/LEO-JASCS/SPE/17/899201, v4, 19 November 2019 | [PDF](https://earth.esa.int/eogateway/documents/20142/1557871/Jason-CS-Sentinel-6-ALT-Level-1-Product-specification-L1-ALT-PFS.pdf) |
| [GPFS] | Jason-CS/Sentinel-6 Generic Product Format Specification, EUM/LEO-JASCS/SPE/17/897975, v4, 19 November 2019 | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Jason_CS_Sentinel_6_Generic_Product_Format_Specification_GPFS_v4_ea88185c1f.pdf) |
| [PN7A] | Sentinel-6 Product Notice (Altimetry), EUM/RSP/DOC/21/1230254, v7A, 21 September 2022 (F06, F07) | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_V7_A_5a4a48870a.pdf) |
| [PN9] | Same notice, v9, 11 April 2024 (F08, F09) | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_V9_a5ee70077d.pdf) |
| [PN10B] | Same notice, v10B, 3 April 2025 (G01) | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Copernicus_Sentinel_6_Michael_Freilich_Product_Notice_Altimetry_v10_B_68a7c5ecb4.pdf) |
| [PN10C] | Same notice, v10C, 14 July 2026 (G01, current anomalies) | PO.DAAC document store, `web-misc/sentinel-6/docs/Copernicus_Sentinel_6_Mission_Product_Notice_Altimetry_v10C.pdf`. It is served through a signed link that expires |
| [G01CV] | Sentinel-6 MF: G01 Reprocessing Calval Assessment, CLS-ENVP-RP-25-0250, issue 2.2, 11 May 2026. PDF page = printed page + 20 | [PDF](https://user.eumetsat.int/s3/eup-strapi-media/Sentinel_6_MF_G01_Reprocessing_Calval_Assessment_7e75a56d93.pdf) |
| [G01-NB] | Printout of a second G01 L1B HR file (cycle 96, pass 213) in EUMETSAT learn-s6, notebook `1_S6_introductory/1_2_S6_file_structure.ipynb`, commit `20a2959a18265b4d65cf079d3a41b310da3d02e0`, 20 August 2026 | [Repository](https://github.com/eumetsat/learn-s6/blob/20a2959a18265b4d65cf079d3a41b310da3d02e0/1_S6_introductory/1_2_S6_file_structure.ipynb) |
| [G01] | `S6A_P4_1B_HR______20211120T051224_20211120T060836_20250602T061728_3372_038_018_009_EUM__REP_NT_G01.SEN6` and `S6A_P4_2__HR_STD__NT_038_018_20211120T051224_20211120T060836_G01.nc` | [PO.DAAC L1B](https://doi.org/10.5067/S6AP4-1BHNTR-G01), [PO.DAAC L2](https://doi.org/10.5067/S6AP4-2HSNTR-G01) |
| [F06] | `S6A_P4_1B_HR______20211120T051224_20211120T060836_20220430T212619_3372_038_018_009_EUM__REP_NT_F06.nc` and `S6A_P4_2__HR_STD__NT_038_018_20211120T051224_20211120T060836_F06.nc` | Public test data of [PySAMOSA](https://github.com/floschl/pysamosa) |

PySAMOSA, an independent open-source retracker, uses the same convention: reference gate 128 x 2, 395 MHz, 320 MHz (commit `fd1b20a29c0631371c75b7fae697cef2ce831006`). It is a cross-check, not an official source.

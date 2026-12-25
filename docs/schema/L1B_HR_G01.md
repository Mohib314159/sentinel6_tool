# Schema of `S6A_P4_1B_HR______20211120T051224_20211120T060836_20250602T061728_3372_038_018_009_EUM__REP_NT_G01.SEN6.measurement.nc`

- size: 111141948 bytes
- data model: NETCDF4

## Group `/`

Attributes:

- `Convention`: `"CF-1.7"`
- `title`: `"Altimeter L1B HR Non Time Critical"`
- `institution`: `"EUMETSAT"`
- `source`: `"Processing Baseline G01"`
- `history`: `"2025-06-02 06:17:28 : Creation"`
- `references`: `"Sentinel-6/Jason-CS ALT Level 1 Product Generation Specification (L1 ALT PGS) (901031 v4C), Jason-CS/Sentinel-6 ALT Level 1 Product Format Specification (899201 v4), Sentinel-6/Jason-CS ALT Level 1 NetCDF Dump (947129 v4B), Jason-CS/Sentinel-6 Generic Product Format Specification (GPFS) (897975 v4)"`
- `product_name`: `"S6A_P4_1B_HR______20211120T051224_20211120T060836_20250602T061728_3372_038_018_009_EUM__REP_NT_G01.SEN6"`
- `contact`: `"ops@eumetsat.int"`
- `mission_name`: `"Sentinel-6A"`
- `altimeter_sensor_name`: `"Poseidon-4B"`
- `radiometer_sensor_name`: `"AMR-C"`
- `doris_sensor_name`: `"DORIS"`
- `gnss_sensor_name`: `"GNSS"`
- `acq_station_name`: `"Fairbanks"`
- `netcdf_version`: `"4.7.0 of Jul 16 2023 05:24:29 $"`
- `cycle_number`: `38`
- `pass_number`: `18`
- `absolute_rev_number`: `4657`
- `first_measurement_time`: `"2021-11-20T05:12:24.534099Z"`
- `last_measurement_time`: `"2021-11-20T06:08:36.454471Z"`
- `first_measurement_latitude`: `66.14857674007526`
- `last_measurement_latitude`: `-66.14931272084752`
- `first_measurement_longitude`: `316.11578342084596`
- `last_measurement_longitude`: `121.84194872875013`
- `equator_time`: `"2021-11-20T05:40:30.290000Z"`
- `equator_longitude`: `38.98291010643149`
- `ellipsoid_flattening`: `0.003352810664747`
- `ellipsoid_semi_major_axis`: `6378137.0`
- `xref_altimeter_level0`: `"S6A_P4_0__HR______20211120T050804_20211120T051804_20211120T065714_0600_038_017_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T051804_20211120T052804_20211120T065934_0600_038_018_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T052804_20211120T053804_20211120T070341_0600_038_018_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T053804_20211120T054804_20211120T070553_0600_038_018_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T054804_20211120T055804_20211120T071317_0600_038_018_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T055804_20211120T060804_20211120T071446_0600_038_018_009_EUM__OPE_NR____.SEN6, S6A_P4_0__HR______20211120T060804_20211120T061804_20211120T071654_0600_038_018_009_EUM__OPE_NR____.SEN6"`
- `xref_processor_configuration`: `"S6A_P4_1__CONF_AX_20151008T000000_20991231T235959_20240925T120000__________________EUM__OPE_AL_015.SEN6"`
- `xref_constants`: `"S6__P4____CST__AX_20151008T000000_20991231T235959_20201006T130828__________________EUM__OPE_AL_001.SEN6"`
- `xref_orbit`: `"S6A_AX____POE__AX_20211119T215923_20211121T015923_20250406T141738__________________SALP_OPE_NT_003.SEN6"`
- `xref_altimeter_characterization`: `"S6A_P4____CHDR_AX_20151008T000000_20991231T235959_20250123T120000__________________EUM__OPE_AL_008.SEN6"`
- `xref_altimeter_characterization_array`: `"S6A_P4_1__CHAR_AX_20151008T000000_20991231T235959_20201006T130723__________________EUM__OPE_AL_001.SEN6"`
- `xref_attitude`: `"S6A_P4_1__PTFA_AX_20211119T215923_20211121T015923_20211121T065402__________________SALP_OPE_SN____.SEN6"`
- `xref_doris_uso`: `"S6A_P4_1__USO__AX_20201126T091028_20250424T025045_20250424T065925__________________SALP_OPE_AL____.SEN6"`
- `xref_center_of_mass`: `"S6A_P4_1__PTFA_AX_20211119T215923_20211121T015923_20211121T065402__________________SALP_OPE_SN____.SEN6"`
- `xref_manoeuvre`: `"S6A_TM_0__NAT_____20211120T051053_20211120T065037_20211120T065115_5984_038_017_009_EUM__OPE_NR____.SEN6"`
- `xref_surface_classification`: `"S6__P4____SURF_AX_20151008T000000_20991231T235959_20201006T130828__________________EUM__OPE_AL_001.SEN6"`
- `xref_cal2_correction_ku`: `"None"`
- `xref_altimeter_power_drift_ku`: `"S6A_P4_1__ECHO_AX_20211119T121156_20211129T120638_20250507T075133__________________PGF__REP_AL____.SEN6"`
- `xref_range_cor_internal_delay_cal_ku`: `"S6A_P4_1__ECHO_AX_20211119T121156_20211129T120638_20250507T075133__________________PGF__REP_AL____.SEN6"`
- `xref_attenuator_table_ku`: `"S6A_P4_1__CHAR_AX_20151008T000000_20991231T235959_20201006T130723__________________EUM__OPE_AL_001.SEN6"`
- `xref_intra_burst_corrections_ku`: `"None"`

Dimensions:

- `space_3d`: 3
- `samples`: 256
- `samples_ptr`: 257
- `samples_ov`: 512
- `pulses`: 64
- `looks`: 322

### `/looks`

- dtype: `"int16"`
- dimensions: `["looks"]`
- shape: `[322]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the looks within a stack (from 0 to 321)"`
- attribute `long_name`: `"index of looks within a stack"`
- attribute `units`: `"1"`
- statistic count: `322`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `321`

### `/pulses`

- dtype: `"int8"`
- dimensions: `["pulses"]`
- shape: `[64]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the pulses within a burst (from 0 to 63)"`
- attribute `long_name`: `"index of pulses within a burst"`
- attribute `units`: `"1"`
- statistic count: `64`
- statistic fill_count: `0`
- statistic fill_source: `"none"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `63`

### `/samples`

- dtype: `"int16"`
- dimensions: `["samples"]`
- shape: `[256]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the waveform samples (from 0 to 255)"`
- attribute `long_name`: `"waveform sample number"`
- attribute `units`: `"1"`
- statistic count: `256`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `255`

### `/samples_ov`

- dtype: `"int16"`
- dimensions: `["samples_ov"]`
- shape: `[512]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the waveform samples after oversampling (from 0 to 511)"`
- attribute `long_name`: `"waveform sample number (with oversampling)"`
- attribute `units`: `"1"`
- statistic count: `512`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `511`

### `/samples_ptr`

- dtype: `"int16"`
- dimensions: `["samples_ptr"]`
- shape: `[257]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the waveform samples (from 0 to 256)"`
- attribute `long_name`: `"waveform sample number"`
- attribute `units`: `"1"`
- statistic count: `257`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `256`

### `/space_3d`

- dtype: `"int8"`
- dimensions: `["space_3d"]`
- shape: `[3]`
- chunking: `"contiguous"`
- attribute `comment`: `"Counter to index the cartesean coordinates (from 1 to 3)"`
- attribute `long_name`: `"index of carteesian coordinates"`
- attribute `units`: `"1"`
- statistic count: `3`
- statistic fill_count: `0`
- statistic fill_source: `"none"`
- statistic nan_count: `0`
- statistic min_raw: `1`
- statistic max_raw: `3`

## Group `/global`

## Group `/global/ku`

### `/global/ku/antenna_gain`

- dtype: `"int32"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Maximum antenna gain from on-ground characterization."`
- attribute `long_name`: `"maximum antenna gain"`
- attribute `scale_factor`: `1e-06`
- attribute `source`: `"xref_altimeter_characterization"`
- attribute `units`: `"dB"`

### `/global/ku/burst_phase_array_cor`

- dtype: `"int32"`
- dimensions: `["pulses"]`
- shape: `[64]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Burst phase correction applied to the SAR Ku waveforms. It is obtained by averaging the burst phase along a configurable time window to reduce noise. The closest burst phase correction in time is used."`
- attribute `long_name`: `"burst phase correction"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `64`
- statistic fill_count: `64`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `null`
- statistic max_raw: `null`

### `/global/ku/burst_power_array_cor`

- dtype: `"int32"`
- dimensions: `["pulses"]`
- shape: `[64]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Burst power correction applied to the SAR Ku waveforms. It is obtained by averaging the burst power along a configurable time window to reduce noise. The closest burst power in time is used."`
- attribute `long_name`: `"burst power correction"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"dB"`
- statistic count: `64`
- statistic fill_count: `64`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `null`
- statistic max_raw: `null`

### `/global/ku/cal2_correction`

- dtype: `"float64"`
- dimensions: `["samples"]`
- shape: `[256]`
- chunking: `"contiguous"`
- attribute `comment`: `"CAL2 to be applied to the science data. It is obtained by normalizing and inverting the average CAL2 waveform. The closest CAL2 in time is used."`
- attribute `long_name`: `"normalized CAL2 for the waveforms correction"`
- attribute `source`: `"xref_transfer_function_ku"`
- attribute `units`: `"1"`
- statistic count: `256`
- statistic fill_count: `256`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `null`
- statistic max_raw: `null`

### `/global/ku/g_scaling`

- dtype: `"int32"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Ratio of losses between the RA transmission/reception and calibration paths from on-ground characterization"`
- attribute `long_name`: `"ratio of losses between the RA transmission/reception path and the calibration path"`
- attribute `scale_factor`: `1e-06`
- attribute `source`: `"xref_altimeter_characterization"`
- attribute `units`: `"dB"`

### `/global/ku/hr_processing_configuration_flags`

- dtype: `"int8"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"remove_doppler_ambiguities (0 - not removed, 1 - removed), azimuth_weighing_applied (0 - not applied, 1 - applied), antenna_weighting_applied (0 - not applied, 1 - applied), surface_weighting_applied (0 - not applied, 1 - applied), avoid_zeros_in_multilooking (0 - not avoided, 1 - avoided), azimuth_processing (0 - approximate method , 1 - exact method), range_walk (0 - not applied , 1 - applied)"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_masks`: `[1, 2, 4, 8, 16, 32, 64]`
- attribute `flag_meanings`: `"remove_doppler_ambiguities azimuth_weighing_applied antenna_weighting_applied surface_weighting_applied avoid_zeros_in_multilooking azimuth_processing range_walk"`
- attribute `long_name`: `"collection of parameters for the HR chain from the processor configuration file"`
- attribute `source`: `"xref_processor_configuration"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 127]`

### `/global/ku/processing_configuration_flags`

- dtype: `"int8"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"uso_correction_activated (0 - deactivated, 1 - activated), cal1_correction_activated (0 - deactivated, 1 - activated), cal1_power_correction_max (0 - total power, 1 - maximum power), cal2_correction_activated (0 - deactivated, 1 - activated), cal1_delay_correction_max (0 - cog , 1 - max power)"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_masks`: `[1, 2, 4, 8, 16]`
- attribute `flag_meanings`: `"uso_correction_activated cal1_correction_activated cal1_power_correction_max cal2_correction_activated cal1_delay_correction_max"`
- attribute `long_name`: `"collection of parameters from the processor configuration file"`
- attribute `source`: `"xref_processor_configuration"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 31]`

### `/global/ku/range_cor_external_group_delay`

- dtype: `"int32"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"The absolute 1-way group delay contribution for parts outside the calibration loop"`
- attribute `long_name`: `"range correction: 1-way external group delay from ground characterization"`
- attribute `scale_factor`: `0.0001`
- attribute `units`: `"m"`

### `/global/ku/range_oversampling_factor`

- dtype: `"int8"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-128`
- attribute `comment`: `"The instrument samples the waveforms with a 395 MHz clock, providing a nominal_sampling = c / 395e6 / 2 = ~0.379m (with c=speed of light). In addition, the ground processor can apply an oversampling factor, providing a waveform_sampling = nominal_sampling / range_oversampling_factor. Note that the altimeter range resolution is fixed and given by the chirp bandwidth of 320 MHz: c / 320e6 / 2 = ~0.468m"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"oversampling factor used in the range compression (FFT)"`
- attribute `source`: `"xref_processor_configuration"`
- attribute `units`: `"1"`

### `/global/ku/residual_fixed_digital_gain_raw`

- dtype: `"int32"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"This variable accounts for any potential residual gain to be applied to the HR RAW waveform."`
- attribute `long_name`: `"power scaling: residual on-board fixed digital processing gain for RAW"`
- attribute `scale_factor`: `1e-06`
- attribute `source`: `"xref_altimeter_characterization"`
- attribute `units`: `"dB"`

### `/global/ku/residual_fixed_digital_gain_rmc`

- dtype: `"int32"`
- dimensions: `[]`
- shape: `[]`
- chunking: `"contiguous"`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"This variable accounts for any potential residual gain to be applied to the HR RMC waveform."`
- attribute `long_name`: `"power scaling: residual on-board fixed digital processing gain for RMC"`
- attribute `scale_factor`: `1e-06`
- attribute `source`: `"xref_altimeter_characterization"`
- attribute `units`: `"dB"`

## Group `/data_20`

## Group `/data_20/ku`

Dimensions:

- `time`: 63361 (unlimited)

### `/data_20/ku/altimeter_clock`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `add_offset`: `395000000.0`
- attribute `comment`: `"This is the actual altimeter clock. The altimeter clock is based upon the USO clock. The nominal USO clock is 10MHz, while the nominal altimeter clock is 395 MHz. The actual USO clock is provided regularly as a drift information: based on the USO drift, the actual altimeter clock is computed, assuming a linear dependency. The USO clock closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"altimeter clock"`
- attribute `scale_factor`: `1e-06`
- attribute `source`: `"xref_doris_uso"`
- attribute `units`: `"Hz"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `266762`
- statistic max_raw: `266768`
- statistic min_scaled: `395000000.266762`
- statistic max_scaled: `395000000.266768`

### `/data_20/ku/altimeter_power_drift`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"This is a measure of the instrument power drift. It is mainly composed of a temperature-dependent harmonic variation along the orbit and a long-term decay. It is regularly measured from CAL1 impulse response with respect to a reference at the beginning of the mission. the instrument power drift closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Power drift due to orbital and aging variations (from CAL1)"`
- attribute `scale_factor`: `0.01`
- attribute `source`: `"xref_altimeter_power_drift_ku"`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-96`
- statistic max_raw: `-92`
- statistic min_scaled: `-0.96`
- statistic max_scaled: `-0.92`

### `/data_20/ku/altitude`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `add_offset`: `1300000.0`
- attribute `comment`: `"Altitude of the satellite center of mass above the reference ellipsoid (WGS-84)."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"center of mass altitude above the reference ellipsoid"`
- attribute `scale_factor`: `0.0001`
- attribute `standard_name`: `"height_above_reference_ellipsoid"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `393568311`
- statistic max_raw: `559464243`
- statistic min_scaled: `1339356.8311`
- statistic max_scaled: `1355946.4243`

### `/data_20/ku/altitude_rate`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Instantaneous altitude rate at the center of mass with respect to the reference ellipsoid (WGS-84)"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"center of mass altitude rate with respect to the reference ellipsoid"`
- attribute `scale_factor`: `0.0001`
- attribute `standard_name`: `"derivative_of_height_above_reference_ellipsoid_wrt_time"`
- attribute `units`: `"m/s"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-140581`
- statistic max_raw: `151506`
- statistic min_scaled: `-14.058100000000001`
- statistic max_scaled: `15.1506`

### `/data_20/ku/attenuation_calibrated`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The ISPs contain the ATT command applied within a radar cycle. The actual ATT value, which slightly differs from the nominal one, is extracted from a look-up table. The Attenuation closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"power scaling: ATT calibrated (from ATT table)"`
- attribute `scale_factor`: `0.01`
- attribute `source`: `"xref_attenuator_table_ku"`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `1822`
- statistic max_raw: `1822`
- statistic min_scaled: `18.22`
- statistic max_scaled: `18.22`

### `/data_20/ku/cal1_power`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Max or Total power of the instrument PTR from the CAL1 measurement. The choice of Max vs Total power is specified in the mcd_flags. Either case, the cal1_power waveform has been corrected for (a) calibrated attenuation correction, (b) variable digital gain and (c) residual cal1 fixed digital gain."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"instrument impulse response maximum or integrated power"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `15200`
- statistic max_raw: `15204`
- statistic min_scaled: `152.0`
- statistic max_scaled: `152.04`

### `/data_20/ku/doppler_angle_start`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Doppler angle of the first contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Doppler angle of the first look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-4077`
- statistic max_raw: `6963`
- statistic min_scaled: `-0.004077`
- statistic max_scaled: `0.006963`

### `/data_20/ku/doppler_angle_stop`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Doppler angle of the last contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Doppler angle of the last look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-7118`
- statistic max_raw: `2496`
- statistic min_scaled: `-0.007117999999999999`
- statistic max_scaled: `0.002496`

### `/data_20/ku/gaussian_fitting_center_look`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"position of the center of the Gaussian that fits the integrated power of the looks within a stack, with respect to look angle"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Gaussian power fitting: center wrt look angle"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-32741`
- statistic max_raw: `32750`
- statistic min_scaled: `-0.032741`
- statistic max_scaled: `0.03275`

### `/data_20/ku/gaussian_fitting_center_pointing`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"position of the center of the Gaussian that fits the integrated power of the looks within a stack, with respect to pointing angle"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Gaussian power fitting: center wrt pointing angle"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-32733`
- statistic max_raw: `32747`
- statistic min_scaled: `-0.032733`
- statistic max_scaled: `0.032747`

### `/data_20/ku/gaussian_fitting_kurtosis`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Kurtosis of the Gaussian that fits the integrated power of the looks within a stack. Kurtosis is a measure of peakiness"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Gaussian power fitting: kurtosis"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-200`
- statistic max_raw: `31700`
- statistic min_scaled: `-2.0`
- statistic max_scaled: `317.0`

### `/data_20/ku/gaussian_fitting_skewness`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Skewness of the Gaussian that fits the integrated power of the looks within a stack. The skewness indicates how symmetric or asymmetric the power within the stack is"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Gaussian power fitting: skewness"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-339`
- statistic max_raw: `1786`
- statistic min_scaled: `-3.39`
- statistic max_scaled: `17.86`

### `/data_20/ku/gaussian_fitting_std`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Standard deviation of the Gaussian that fits the integrated power of the looks within a stack. It is given with respect to the look angle. The width at -3dB of this Gaussian can be retrieved the following way: width_3db = 2*sqrt(2*ln2)*gaussian_fitting_std"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Gaussian power fitting: standard deviation wrt look angle"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-32745`
- statistic max_raw: `32752`
- statistic min_scaled: `-0.032744999999999996`
- statistic max_scaled: `0.032751999999999996`

### `/data_20/ku/hn_mean`

- dtype: `"uint32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `4294967295`
- attribute `comment`: `"This field is for monitoring the H0/COR2 decoding into CAI (Coarse Altitude instruction) and FAI (Fine Altitude Instruction). In LRM it is the altitude instruction (CAI+FAI) averaged and rounded over the radar cycle.  In SAR, it is the altitude instruction (CAI+FAI) averaged and rounded over the burst closest to the nadir of the surface location. NOTE: T0 = 1/altimeter_clock_ku. The mean altitude closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"mean altitude instruction, for monitoring purposes"`
- attribute `units`: `"T0/16/64"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `3608441549`
- statistic max_raw: `3659056907`

### `/data_20/ku/hr_mcd_flags`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"set of error flags linked to the information retrieval only applicable to HR. When equal to 0 the information has been retrieved correctly. If equal to 1 an error has occurred when retrieving the information."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_masks`: `1`
- attribute `flag_meanings`: `"azimuth_weighting_error"`
- attribute `long_name`: `"measurement confidence data (MCD): collection of error flags for the HR processor"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 1]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `0`

### `/data_20/ku/l1b_record_counter`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"The L1B record counter, starting from 0 for each product"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Level 1B record counter"`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `38`
- statistic max_raw: `63398`

### `/data_20/ku/latitude`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Latitude of measurement [-90, +90]. Positive latitude is North latitude, negative latitude is South latitude"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"latitude"`
- attribute `scale_factor`: `1e-06`
- attribute `standard_name`: `"latitude"`
- attribute `units`: `"degrees_north"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-66149313`
- statistic max_raw: `66148577`
- statistic min_scaled: `-66.14931299999999`
- statistic max_scaled: `66.148577`

### `/data_20/ku/longitude`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Longitude of measurement [0, 360). East longitude relative to Greenwich meridian"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"longitude"`
- attribute `scale_factor`: `1e-06`
- attribute `standard_name`: `"longitude"`
- attribute `units`: `"degrees_east"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `1227`
- statistic max_raw: `359997442`
- statistic min_scaled: `0.001227`
- statistic max_scaled: `359.997442`

### `/data_20/ku/look_angle_start`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Look angle of the first contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"look angle of the first look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-4892`
- statistic max_raw: `4957`
- statistic min_scaled: `-0.004892`
- statistic max_scaled: `0.004957`

### `/data_20/ku/look_angle_stop`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Look angle of the last contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"look angle of the last look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-4955`
- statistic max_raw: `1770`
- statistic min_scaled: `-0.004955`
- statistic max_scaled: `0.0017699999999999999`

### `/data_20/ku/manoeuvre_flag`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"Flags contained within the NAVATT file"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_meanings`: `"no_maneuvre maneuvre_ongoing"`
- attribute `flag_values`: `[0, 1]`
- attribute `long_name`: `"flag indicating whether the satellite is in a manoeuvre"`
- attribute `source`: `"xref_manoeuvre"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 1]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `0`

### `/data_20/ku/mcd_flags`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"set of error flags linked to the information retrieval common for LR and HR. When equal to 0 the information has been retrieved correctly. If equal to 1 an error has occurred when retrieving the information."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_masks`: `[1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]`
- attribute `flag_meanings`: `"attitude_retrieval_error com_retrieval_error uso_retrieval_error manoeuvre_flag_retrieval_error surf_class_retrieval_error transfer_function_retrieval_error power_drift_retrieval_error internal_delay_retrieval_error attenuator_table_retrieval_error intra_burst_retrieval_error ptr_retrieval_error"`
- attribute `long_name`: `"measurement confidence data (MCD): collection of error flags"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 2047]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `0`

### `/data_20/ku/num_looks_multilooking`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The number of looks that have been actually used within the multi-looking. The number of non-zero looks after stack-masking"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"number of looks in the stack used in the multi-looking to generate the L1B waveform"`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `322`

### `/data_20/ku/num_looks_start_stop`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The number of looks within the stack between start and stop angle. Some of these looks may be set entirely to zero (according to stack_mask_start_stop and excluded from the multilooking"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"number of looks in the stack between the start and stop angles"`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `322`

### `/data_20/ku/off_nadir_pitch_angle_pf`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `added_bias`: `0.0`
- attribute `comment`: `"Pitch angle with respect to the nadir pointing, measured by the STRs and post-processed by AOCS or by ground facility. The attribute 'added_bias' contains the estimated pitch bias. Note: nominal pointing is at satellite nadir (antenna perpendicular to ellipsoid) and corresponds to: pitch = 0"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"off-nadir pitch angle measured by the platform"`
- attribute `scale_factor`: `1e-07`
- attribute `standard_name`: `"platform_pitch_angle"`
- attribute `units`: `"degrees"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-59989`
- statistic max_raw: `29994`
- statistic min_scaled: `-0.0059989`
- statistic max_scaled: `0.0029993999999999997`

### `/data_20/ku/off_nadir_roll_angle_pf`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `added_bias`: `0.0`
- attribute `comment`: `"Roll angle with respect to the nadir pointing, measured by the STRs and post-processed by Attitude and Orbit Control System(AOCS) or by ground facility. The attribute 'added_bias' contains the estimated roll bias. Note: nominal pointing is at satellite nadir (antenna perpendicular to ellipsoid) and corresponds to: roll = 0"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"off-nadir roll angle measured by the platform"`
- attribute `scale_factor`: `1e-07`
- attribute `standard_name`: `"platform_roll_angle"`
- attribute `units`: `"degrees"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-89999`
- statistic max_raw: `119995`
- statistic min_scaled: `-0.0089999`
- statistic max_scaled: `0.0119995`

### `/data_20/ku/off_nadir_yaw_angle_pf`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `added_bias`: `0.0`
- attribute `comment`: `"Yaw angle with respect to the nadir pointing, measured by the STRs and post-processed by AOCS or by ground facility. The attribute 'added_bias' contains the estimated yaw bias. Note: nominal pointing is at satellite nadir (antenna perpendicular to ellipsoid) and corresponds to: yaw = 0"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"off-nadir yaw angle measured by the platform"`
- attribute `scale_factor`: `1e-07`
- attribute `standard_name`: `"platform_yaw_angle"`
- attribute `units`: `"degrees"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-9992`
- statistic max_raw: `169988`
- statistic min_scaled: `-0.0009992`
- statistic max_scaled: `0.016998799999999998`

### `/data_20/ku/orbit_type_flag`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"Orbit type used for the product generation"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_meanings`: `"navatt fos_pre fos_res doris_nav roe_gnss moe_doris moe_gnss poe"`
- attribute `flag_values`: `[0, 1, 2, 3, 4, 5, 6, 8]`
- attribute `long_name`: `"orbit type used"`
- attribute `source`: `"xref_orbit"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 8]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `8`
- statistic max_raw: `8`

### `/data_20/ku/p4_instrument_configuration_flags`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"It contains flags from ISPs related to P4 configuration and tracking."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_masks`: `[1, 2, 4, 8, 16, 32]`
- attribute `flag_meanings`: `"closed_loop_gain_with_back_off acquisition DEM_MRAM_read_access_disabled loss_of_track navigation_bulletin_status_KO redundant_chain_active"`
- attribute `long_name`: `"collection of flags from the P4 instrument source packets"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 63]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `32`
- statistic max_raw: `40`

### `/data_20/ku/p4_mode_flag`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"Flag containing the mode identifier from the P4 instrument source packets"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_meanings`: `"Acquisition LRM_CL LRM_OL LX_CL LX_OL LRMC_CL LRMC_OL LX2_CL TRANSPONDER Self_test CAL1_INSTR CAL1_LRM CAL1_SAR CAL1_RMC CAL2"`
- attribute `flag_values`: `[5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]`
- attribute `long_name`: `"mode identifier from the P4 instrument source packets"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[5, 19]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `9`
- statistic max_raw: `11`

### `/data_20/ku/pnr_estimation`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Peak to Noise Ratio estimation done on L1A burst-averaged waveform as: peak / noise_level, where noise_level is estimated from the first n (configurable) samples"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"peak to noise ratio estimation on the L1A burst"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `7470`
- statistic min_scaled: `0.0`
- statistic max_scaled: `74.7`

### `/data_20/ku/pointing_angle_start`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Pointing angle of the first contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"pointing angle of the first look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-4874`
- statistic max_raw: `5058`
- statistic min_scaled: `-0.004874`
- statistic max_scaled: `0.005058`

### `/data_20/ku/pointing_angle_stop`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Pointing angle of the last contributing (non-zero) look to the L1B waveform"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"pointing angle of the last look, after stack-masking"`
- attribute `scale_factor`: `1e-06`
- attribute `units`: `"rad"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-5005`
- statistic max_raw: `1787`
- statistic min_scaled: `-0.005005`
- statistic max_scaled: `0.001787`

### `/data_20/ku/position_vector`

- dtype: `"float64"`
- dimensions: `["time", "space_3d"]`
- shape: `[63361, 3]`
- chunking: `[1, 3]`
- attribute `_FillValue`: `"nan"`
- attribute `comment`: `"position vector at the center of mass in ITRF.  The 3 components are given according to the 'space_3d' dimension: [1] x, [2] y, [3] z"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"center of mass position vector in ITRF, components: [1] x, [2] y, [3] z"`
- attribute `units`: `"m"`

### `/data_20/ku/power_scaling_to_antenna`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The overall instrument gain, including: (a) attenuator_calibrated, (b) variable_digital_gain, (c) cal1_power_drift, (d) g_scaling, (e) antenna_gain. This variable is applied to the power waveform, and once it is applied the resulting L1B waveform is equivalent to the ratio of received vs transmitted power."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"power scaling: overall instrument gain"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `10547`
- statistic max_raw: `21886`
- statistic min_scaled: `105.47`
- statistic max_scaled: `218.86`

### `/data_20/ku/power_waveform`

- dtype: `"uint16"`
- dimensions: `["time", "samples_ov"]`
- shape: `[63361, 512]`
- chunking: `[1, 512]`
- attribute `_FillValue`: `65535`
- attribute `comment`: `"The L1B HR oversampled power waveform is a fully calibrated high resolution multi-looked waveform. It includes: (a) all calibrations, which have been applied at L1A, (b) configuration according to flags_processing_configuration_ku and flag_hr_processing_configuration_ku, (c) final scaling, given in the variable 'waveform_scale_factor', in order to best fit the waveform into 2 bytes"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"HR oversampled power waveform: scaled 0-65534"`
- attribute `units`: `"1"`

### `/data_20/ku/ptr_main_lobe_width`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"Width of the CAL1 waveform main lobe at -3dB"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"PTR main lobe width"`
- attribute `scale_factor`: `1e-15`
- attribute `source`: `"xref_transfer_function_ku"`
- attribute `units`: `"s"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `2765158`
- statistic max_raw: `2765613`
- statistic min_scaled: `2.765158e-09`
- statistic max_scaled: `2.765613e-09`

### `/data_20/ku/pulse_repetition_interval`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"The Pulse Repetition Interval. PRI is constant within all received pulses in a radar cycle, but it can change within consecutive radar cycles. It is provided in counters of (T0*8) by the altimeter, with T0 = 1/altimeter_clock_ku. The PRI closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Pulse Repetition Interval converted into seconds"`
- attribute `scale_factor`: `1e-12`
- attribute `units`: `"s"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `108192405`
- statistic max_raw: `109711392`
- statistic min_scaled: `0.00010819240499999999`
- statistic max_scaled: `0.000109711392`

### `/data_20/ku/range_cor_att_cal_delay`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"1-way range correction derived from the delay correction qunatified with CAL1 HR ATT mode. This value is computed from CAL1 HR ATT mode, and applied to other calibration modes when needed. Default value set to 0. For HR, the CAL1 closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way range compensation for delay derived from CAL1 HR ATT mode"`
- attribute `scale_factor`: `0.0001`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `20`
- statistic max_raw: `20`
- statistic min_scaled: `0.002`
- statistic max_scaled: `0.002`

### `/data_20/ku/range_cor_com`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"It is the (1-way) distance in the z-component between the center of mass and the antenna reference point. The z-component closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way distance CoM-antenna"`
- attribute `scale_factor`: `0.0001`
- attribute `source`: `"xref_center_of_mass"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-5253`
- statistic max_raw: `-5251`
- statistic min_scaled: `-0.5253`
- statistic max_scaled: `-0.5251`

### `/data_20/ku/range_cor_doppler`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"One-way Doppler range correction due to satellite altitude rate effectively compensated during delay/Doppler processing."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way Doppler compensation"`
- attribute `scale_factor`: `0.0001`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-191`
- statistic max_raw: `206`
- statistic min_scaled: `-0.019100000000000002`
- statistic max_scaled: `0.0206`

### `/data_20/ku/range_cor_internal_delay_att`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"This is the 1-way range correction due to the delay introduced by the attenuator."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way range compensation for the delay introduced by the attenuator"`
- attribute `scale_factor`: `0.0001`
- attribute `source`: `"xref_attenuator_table_ku"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `20`
- statistic max_raw: `20`
- statistic min_scaled: `0.002`
- statistic max_scaled: `0.002`

### `/data_20/ku/range_cor_internal_delay_cal`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The internal path delay is periodically measured in flight with a dedicated CAL pulse per radar cycle, or by means CAL1 LR and HR sequences. The CAL1 closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way internal calibration path delay (from CAL1)"`
- attribute `scale_factor`: `0.0001`
- attribute `source`: `"range_cor_internal_delay_cal_ku"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `235`
- statistic max_raw: `238`
- statistic min_scaled: `0.0235`
- statistic max_scaled: `0.0238`

### `/data_20/ku/range_cor_reference_sample`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Poseidon 4 includes a 20480 samples IFFT on board. After the IFF there is a range selection block to allow for selecting a subset of these 20480 samples. This subset is then telemetered on ground. The first sample, and the width of the selected echo is configurable per measurement mode and available in telemetry. [N_FS-N_CS+samples]*T0 is the two-way correction, which multiplied by the speed of light and converted to one-way is equivalent to this variable."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way compensation to shift the tracker range to the reference sample"`
- attribute `scale_factor`: `0.0001`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `0`
- statistic min_scaled: `0.0`
- statistic max_scaled: `0.0`

### `/data_20/ku/range_cor_uso`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"It is the USO Drift (1-way) range correction. The USO drift is applied directly to the clock. This variable has been included for monitoring purpose. The USO Drift closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"range correction: 1-way USO drift"`
- attribute `scale_factor`: `1e-05`
- attribute `source`: `"xref_doris_uso"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-92`
- statistic max_raw: `-90`
- statistic min_scaled: `-0.00092`
- statistic max_scaled: `-0.0009000000000000001`

### `/data_20/ku/sig0_scaling_factor`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"The scaling factor in order to retrieve sigma-0 from L1B waveform. It includes the antenna gains and all the geometry factors satellite-surface, according to the radar equation. It is not applied to the l1b waveforms. It has to be applied to the re-tracked value of the (power_waveform*waveform_scale_factor)"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"power scaling: scaling factor for sigma-0 evaluation (from antenna flange)"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `15011`
- statistic min_scaled: `0.0`
- statistic max_scaled: `150.11`

### `/data_20/ku/snr_instr_estimation`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"instrument estimated SNR from Telemetry, converted from engineering to physical units. The SNR is estimated on tracking waveform (N-2). In the L1B HR it is the average of the snr_instr_estimation at 140Hz of all contributing Doppler beams within the stack. This value is only available for Ku band, for C band it should be set to _Fillvalue"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"instrument estimated SNR from telemetry"`
- attribute `scale_factor`: `0.01`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-2338`
- statistic max_raw: `4673`
- statistic min_scaled: `-23.38`
- statistic max_scaled: `46.730000000000004`

### `/data_20/ku/stack_mask_start_stop`

- dtype: `"uint8"`
- dimensions: `["time", "looks"]`
- shape: `[63361, 322]`
- chunking: `[1, 322]`
- attribute `comment`: `"The zero-mask applied to the stack before multilooking. Each element of the mask refers to a look in the stack and indicates the index of the first sample set to zero. The first num_looks_start_stop elements of the mask are valid, while the remaining ones are filled with 0"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"zero-mask between the start and stop looks within the stack"`
- attribute `scale_factor`: `2.0`
- attribute `units`: `"1"`

### `/data_20/ku/surface_classification_flag`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"7-state surface type classification from MODIS and GlobCover"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_meanings`: `"open_ocean land continental_water aquatic_vegetation continental_ice_snow floating_ice salted_basin"`
- attribute `flag_values`: `[0, 1, 2, 3, 4, 5, 6]`
- attribute `long_name`: `"flag indicating the surface type"`
- attribute `source`: `"xref_surface_classification"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 6]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `4`

### `/data_20/ku/telemetry_type_flag`

- dtype: `"int8"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-1`
- attribute `comment`: `"Telemetry packet type: LRM, RAW or RMC. A Level 1B product can include combinations of SAR RAW and RMC telemetry packets"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `flag_meanings`: `"null_record LRM RAW RMC"`
- attribute `flag_values`: `[0, 1, 2, 3]`
- attribute `long_name`: `"telemetry type (LRM, RAW, RMC)"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `standard_name`: `"status_flag"`
- attribute `valid_range`: `[0, 3]`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `2`
- statistic max_raw: `3`

### `/data_20/ku/time`

- dtype: `"float64"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `calendar`: `"Gregorian"`
- attribute `comment`: `"Time refers to the instant the L1B waveform (which is a combination of pulses for both LR and HR) touches the surface. [tai_utc_difference] is the difference between TAI and UTC reference time (seconds) for the first measurement of the data set. [leap_second] is the UTC time at which a leap second occurs in the data set, if any. After this UTC time, the [tai_utc_difference] is increased by 1 second"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `leap_second`: `"0000-00-00_00:00:00"`
- attribute `long_name`: `"time in UTC"`
- attribute `standard_name`: `"time"`
- attribute `tai_utc_difference`: `37.0`
- attribute `units`: `"seconds since 2000-01-01 00:00:00"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `690700344.534099`
- statistic max_raw: `690703716.454471`

### `/data_20/ku/time_tai`

- dtype: `"float64"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `calendar`: `"Gregorian"`
- attribute `comment`: `"Time refers to the instant the L1B waveform (which is a combination of pulses for both LR and HR) touches the surface. [tai_utc_difference] is the difference between TAI and UTC reference time (seconds) for the first measurement of the data set. [leap_second] is the UTC time at which a leap second occurs in the data set, if any. After this UTC time, the [tai_utc_difference] is increased by 1 second"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `leap_second`: `"0000-00-00_00:00:00"`
- attribute `long_name`: `"time in TAI"`
- attribute `standard_name`: `"time"`
- attribute `tai_utc_difference`: `37.0`
- attribute `units`: `"seconds since 2000-01-01 00:00:00"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `690700381.5340992`
- statistic max_raw: `690703753.4544706`

### `/data_20/ku/tm_cor2`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"The COR2 (altitude rate estimation) value, copied from ISP. The altimeter estimates one COR2 value per radar cycle. It is used in combination with the H0 to compute the CAI and FAI instructions. NOTE: T0 = 1/altimeter_clock_ku. The COR2 closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"COR2 telemetry (same in 1 radar cycle)"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `units`: `"T0/16/64"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-9500`
- statistic max_raw: `9963`

### `/data_20/ku/tm_h0`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"The H0 (initial altitude instruction) value, copied from ISP. The altimeter provides one H0 value per radar cycle. It is used in combination with the COR2 to compute the CAI and FAI instructions. NOTE: T0 = 1/altimeter_clock_ku. The closest H0 in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"h0 telemetry (same in 1 rada cycle)"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `units`: `"T0/64"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `225527611`
- statistic max_raw: `228691053`

### `/data_20/ku/tm_source_sequence_counter`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"This is the instrument record counter, copied from ISP."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"instrument source sequence counter"`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `units`: `"1"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0`
- statistic max_raw: `16383`

### `/data_20/ku/tracker_range_calibrated`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `add_offset`: `1300000.0`
- attribute `comment`: `"This is the 1-way distance from the satellite's center of mass to the middle of the range window (sample ns/2 from 0). It includes the following range calibrations: (a) range_corr_internal_delay_cal, (b) range_corr_internal_delay_diff, (c) range_corr_external_group_delay, (d) range_corr_com. In addition, LR tracker range is corrected for the Doppler effect, HR tracker range is not. Note: the actual altimeter clock (variable 'altimeter_clock_ku') has been used to compute the altimeter range"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"calibrated 1-way tracker range: CoM to middle range window (at sample ns/2 from 0)"`
- attribute `scale_factor`: `0.0001`
- attribute `standard_name`: `"altimeter_range"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `372492818`
- statistic max_raw: `560068192`
- statistic min_scaled: `1337249.2818`
- statistic max_scaled: `1356006.8192`

### `/data_20/ku/tracker_range_calibrated_diode`

- dtype: `"int32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-2147483647`
- attribute `add_offset`: `1300000.0`
- attribute `comment`: `"This is the 1-way distance from the satellite's center of mass to the middle of the range window as given by the DIODE+DEM (sample ns/2 from 0). It includes the following range calibrations: (a) range_corr_internal_delay_cal, (b) range_corr_internal_delay_diff, (c) range_corr_external_group_delay, (d) range_corr_com. In addition, LR tracker range is corrected for the Doppler effect, HR tracker range is not. Note: the actual altimeter clock (variable 'altimeter_clock_ku') has been used to compute the altimeter range"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"calibrated 1-way tracker range given by DIODE+DEM: CoM to middle range window (at sample ns/2 from 0)"`
- attribute `scale_factor`: `0.0001`
- attribute `standard_name`: `"altimeter_range"`
- attribute `units`: `"m"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `372492723`
- statistic max_raw: `560068161`
- statistic min_scaled: `1337249.2723`
- statistic max_scaled: `1356006.8161`

### `/data_20/ku/variable_digital_gain`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Variable component of the gain produced by the digital processing unit. The variable gain closest in time is used."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"power scaling: variable digital gain"`
- attribute `scale_factor`: `0.01`
- attribute `source`: `"xref_altimeter_level0"`
- attribute `units`: `"dB"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `-17460`
- statistic max_raw: `-6121`
- statistic min_scaled: `-174.6`
- statistic max_scaled: `-61.21`

### `/data_20/ku/velocity_vector`

- dtype: `"int32"`
- dimensions: `["time", "space_3d"]`
- shape: `[63361, 3]`
- chunking: `[1, 3]`
- attribute `_FillValue`: `-2147483647`
- attribute `comment`: `"velocity vector at the center of mass in ITRF.  The 3 components are given according to the 'space_3d' dimension: [1] x, [2] y, [3] z"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"center of mass velocity vector in ITRF, components: [1] x, [2] y, [3] z"`
- attribute `scale_factor`: `0.0001`
- attribute `units`: `"m/s"`

### `/data_20/ku/waveform_scale_factor`

- dtype: `"float32"`
- dimensions: `["time"]`
- shape: `[63361]`
- chunking: `[500]`
- attribute `_FillValue`: `"nan"`
- attribute `comment`: `"The L1B waveform scaling factor, computed in order to best fit each waveform within 2 bytes. The scaling, needed to convert the L1B waveform into Watt, is applied as follows: power_waveform_watt(time, ns) = power_waveform(time, ns) * waveform_scale_factor(time)"`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"waveform scale factor, to convert power_waveform to power at antenna flange"`
- attribute `units`: `"W"`
- statistic count: `63361`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `0.0`
- statistic max_raw: `1.0228655521595052e-15`

## Group `/data_ptr`

## Group `/data_ptr/ku`

Dimensions:

- `time`: 676 (unlimited)

### `/data_ptr/ku/power_spectrum_ptr_imag`

- dtype: `"float32"`
- dimensions: `["time", "samples_ptr"]`
- shape: `[676, 257]`
- chunking: `[1, 257]`
- attribute `_FillValue`: `"nan"`
- attribute `comment`: `"imaginary part of the Point Target Response (PTR) power spectrum. Information needed for numerical retracking."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Imaginary part of the power spectrum of the Point Target Response"`
- attribute `units`: `"1/Hz"`

### `/data_ptr/ku/power_spectrum_ptr_real`

- dtype: `"float32"`
- dimensions: `["time", "samples_ptr"]`
- shape: `[676, 257]`
- chunking: `[1, 257]`
- attribute `_FillValue`: `"nan"`
- attribute `comment`: `"real part of the Point Target Response (PTR) power spectrum. Information needed for numerical retracking."`
- attribute `coordinates`: `"longitude latitude"`
- attribute `long_name`: `"Real Part of the power spectrum of the Point Target Response"`
- attribute `units`: `"1/Hz"`

### `/data_ptr/ku/range_oversampling_factor`

- dtype: `"int16"`
- dimensions: `["time"]`
- shape: `[676]`
- chunking: `[500]`
- attribute `_FillValue`: `-32767`
- attribute `comment`: `"Oversampling factor applied to the Point Target Response"`
- attribute `long_name`: `"oversampling factor used in the Point Target Response range compression (FFT)"`
- attribute `units`: `"1"`
- statistic count: `676`
- statistic fill_count: `0`
- statistic fill_source: `"_FillValue"`
- statistic nan_count: `0`
- statistic min_raw: `64`
- statistic max_raw: `64`

### `/data_ptr/ku/time`

- dtype: `"float64"`
- dimensions: `["time"]`
- shape: `[676]`
- chunking: `[500]`
- attribute `calendar`: `"Gregorian"`
- attribute `comment`: `"Time refers to the posting rate of the Point Target Response power spectrum after smoothing. [tai_utc_difference] is the difference between TAI and UTC reference time (seconds) for the first measurement of the data set. [leap_second] is the UTC time at which a leap second occurs in the data set, if any. After this UTC time, the [tai_utc_difference] is increased by 1 second"`
- attribute `leap_second`: `"0000-00-00_00:00:00"`
- attribute `long_name`: `"time in UTC for the point target response power spectrum"`
- attribute `standard_name`: `"time"`
- attribute `tai_utc_difference`: `37.0`
- attribute `units`: `"seconds since 2000-01-01 00:00:00"`
- statistic count: `676`
- statistic fill_count: `0`
- statistic fill_source: `"netCDF default"`
- statistic nan_count: `0`
- statistic min_raw: `690700342.547763`
- statistic max_raw: `690703717.547763`

# Data access: Sentinel-6A MF P4 HR, L1B and L2 (PO.DAAC)

Checked 2026-12-25. "Observed" means a request made on that date without any credentials.
"Unconfirmed" means it could not be verified. Nothing here was tested with a real token.

| Level | Short name | Concept ID | DOI | Size per pass |
|---|---|---|---|---|
| L1B | `JASON_CS_S6A_L1B_ALT_HR_NTC_G01` | `C3332203783-POCLOUD` | [10.5067/S6AP4-1BHNTR-G01](https://doi.org/10.5067/S6AP4-1BHNTR-G01) | about 106 MB |
| L2 | `JASON_CS_S6A_L2_ALT_HR_STD_OST_NTC_G01` | `C3332203810-POCLOUD` | [10.5067/S6AP4-2HSNTR-G01](https://doi.org/10.5067/S6AP4-2HSNTR-G01) | about 5.4 MB |

Source: [CMR collection metadata](https://cmr.earthdata.nasa.gov/search/collections.umm_json?concept_id=C3332203783-POCLOUD).

## A. Access

### Token
1. Register or log in at <https://urs.earthdata.nasa.gov>. You land on your profile page.
2. Follow **Generate Token** in the sub-navigation, then press the **Generate Token** button.
3. Press **Show Token** and copy it into an environment variable or secret store. Never commit it.

- Lifetime is **60 days**, with at most **two** valid tokens per user
  ([EDL user token docs](https://urs.earthdata.nasa.gov/documentation/for_users/user_token)).
  Some older forum posts say 90 days; the current official page says 60.
- A token can be renewed with `POST https://urs.earthdata.nasa.gov/api/users/renew_token`
  and `Authorization: Bearer <token>`, which invalidates the old one (same page).

### Bearer header against the archive
- Sending `Authorization: Bearer <token>` with the file request is the documented EDL pattern
  ([EDL Python token script](https://urs.earthdata.nasa.gov/documentation/for_users/data_access/python_user_token_script);
  its example host is NSIDC). The [earthaccess library](https://github.com/nsidc/earthaccess/blob/main/earthaccess/auth.py)
  does the same for NASA archives.
- **Unconfirmed:** that it succeeds directly against `archive.podaac.earthdata.nasa.gov`.
  No official PO.DAAC example for that host was found and no token was available.
  Test one L2 file first.
- Observed: no token, or an invalid one, gives `302` to
  `urs.earthdata.nasa.gov/oauth/authorize?client_id=HrBaq4rVeFgp2aOo6PoUxA...&app_type=401`.
  A client therefore has to treat a redirect to URS as "authentication failed".

### Application approval / EULA
- The collection metadata lists no access or use constraints (`UseConstraints`, `AccessConstraints` are null).
- EDL says applications are usually authorised on first use, and some need a EULA accepted
  ([pre-authorise an application](https://urs.earthdata.nasa.gov/documentation/for_users/how_to_preauth_app),
  [curl and wget guide](https://urs.earthdata.nasa.gov/documentation/for_users/data_access/curl_and_wget)).
- **Unconfirmed:** whether PO.DAAC needs either. No such requirement was found. If a valid token
  gets 401/403, check *Applications > Authorized Apps* and unaccepted EULAs in the EDL profile.

### Redirect hosts
- Final file host: **`deotb6e7tfubr.cloudfront.net`**, with a signed, expiring query string and a path
  containing `podaac-ops-cumulus-protected.s3.us-west-2.amazonaws.com/...`.
- Evidence (observed): an unauthenticated `HEAD` on both an L1B and an L2 URL returned `303` to that
  host (path prefix `head-...`).
- **Unconfirmed:** the authenticated `GET` redirect. It is expected to be the same distribution with a
  different path prefix. Do not hard-code the host; allow `*.cloudfront.net` and check it in the first real run.
- Login host: `urs.earthdata.nasa.gov`, then back to `archive.podaac.earthdata.nasa.gov/login`.
- Do not forward the `Authorization` header to the CloudFront host. Plain `urllib` forwards it on
  redirects by default, so it must be added as an unredirected header.
- Direct S3 (`s3://podaac-ops-cumulus-protected/...`) is intended for code running in AWS `us-west-2`
  ([S3 credentials README](https://archive.podaac.earthdata.nasa.gov/s3credentialsREADME)).

### Manual browser fallback
1. Log in at <https://urs.earthdata.nasa.gov>.
2. Take `l1b_url` and `l2_url` from `data/inventory/pairs.csv.gz`.
3. Paste each URL into the same browser. Approve the application if asked. The file downloads.
4. Alternative: open Earthdata Search for
   [L1B](https://search.earthdata.nasa.gov/search/granules?p=C3332203783-POCLOUD) or
   [L2](https://search.earthdata.nasa.gov/search/granules?p=C3332203810-POCLOUD),
   filter by the granule name, and use its download button.
5. Check the MD5 against `l1b_md5` / `l2_md5`.

## B. Licence (not legal advice)

**Verdict: both (i) redistributing an original granule and (ii) publishing a small derived subset
(for example 200 waveforms as JSON, on a website and a public GitHub repo) are permitted,
with the source notice.**

EUMETSAT states that its Sentinel data are supplied under the Copernicus data policy and points to
the Copernicus legal notice
([EUMETSAT Copernicus terms, v2, 24 Jan 2025](https://user.eumetsat.int/s3/eup-strapi-media/Copernicus_Data_Usage_Terms_and_Condition_05ee8142ce.pdf)).

[Legal notice on the use of Copernicus Sentinel Data](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice):

> EU law grants free access to Copernicus Sentinel Data and Service Information for the purpose of the
> following use in so far as it is lawful: (a) reproduction; (b) distribution; (c) communication to the
> public; (d) adaptation, modification and combination with other data and information; (e) any
> combination of points (a) to (d).

> Where the user communicates to the public or distributes Copernicus Sentinel Data and Service
> Information, he/she shall inform the recipients of the source of that Data and Information by using
> the following notice: (1) 'Copernicus Sentinel data [Year]' for Sentinel data [...]
> Where the Copernicus Sentinel Data and Service Information have been adapted or modified, the user
> shall provide the following notice: (1) 'Contains modified Copernicus Sentinel data [Year]' for
> Sentinel data

[EUMETSAT Data Policy, last amended 25 Nov 2025](https://www-cdn.eumetsat.int/files/2026-01/45173%20-%20Data_Policy.pdf):

> Art. 19: The Jason-CS/Sentinel-6 data and products are made available to all users on a full, free,
> open and unrestricted basis.

> Art. 6.1: Users may redistribute all Core Data and Products.

> Art. 6.3: Users are required to include the following attribution to EUMETSAT in relation to
> EUMETSAT Data and Products, adapted as appropriate: "[Contains modified] EUMETSAT [Meteosat/Metop]
> [data/product] [Year of publication or distribution]".

Art. 19 does not use the word "Core" for Sentinel-6 (Art. 17 and 18 do for Jason-2 and 3), so the
permission relies on the Copernicus notice and Art. 19.

PO.DAAC: its [Data Use and Citation Guideline](https://podaac.jpl.nasa.gov/CitingPODAAC) says data are
"openly shared, without restriction". This was read from a search-result excerpt only; the page itself
could not be fetched from this environment.

### Attribution to use
- Unmodified files: `Copernicus Sentinel data [year]`
- Derived subsets, plots, JSON: `Contains modified Copernicus Sentinel data [year]`
- Also, to satisfy Art. 6.3: `Contains modified EUMETSAT data [year]` (our adaptation of the template).

### Citation
Built from CMR citation metadata and the PO.DAAC pattern. Replace the access date.
Compare with the dataset landing page, which was not reachable from here.

- Ocean Surface Topography Science Team. 2023. Sentinel-6A MF Jason-CS L1B P4 Altimeter High Resolution
  (HR) NTC Geolocated Waveforms G01. Ver. G01. PO.DAAC, CA, USA. Dataset accessed [YYYY-MM-DD] at
  https://doi.org/10.5067/S6AP4-1BHNTR-G01
- Ocean Surface Topography Science Team. 2023. Sentinel-6A MF Jason-CS L2 P4 Altimeter High Resolution
  (HR) NTC Ocean Surface Topography G01. Ver. G01. PO.DAAC, CA, USA. Dataset accessed [YYYY-MM-DD] at
  https://doi.org/10.5067/S6AP4-2HSNTR-G01

## C. Login-free real samples

The PySAMOSA test-data archive is public and needs no login.

- URL: <https://www.dropbox.com/s/ygagj9gebnhsm5b/pysamosa_data.tar?dl=1>
- Referenced by [`pysamosa/download_aux_data.py`](https://github.com/floschl/pysamosa/blob/main/pysamosa/download_aux_data.py)
- 218,451,704 bytes; SHA-256 of the copy fetched: `df43d933517367da3e7d840f18c8fd8ce46d112eb217c8a69a892c2dc83a2082`
- S6A HR L1B (all pass 018, under `./s6/l1b/`), each with an HDF5/NetCDF-4 header (checked):

| Baseline | Timeliness | Cycle | Size (bytes) | File starts |
|---|---|---|---|---|
| F06 | NT (REP) | 038 | 109,520,763 | `S6A_P4_1B_HR______20211120T051224...20220430T212619` |
| F04 | NT (OPE) | 038 | 120,163,449 | `S6A_P4_1B_HR______20211120T051224...20211216T012330` |
| F03 | ST (OPE) | 030 | 81,034,621 | `S6A_P4_1B_HR______20210901T212456...20210902T134009` |

- Matching L2 files for the three are under `./s6/l2/`.
- **Caveats:** these are old baselines, not G01, so variable layout and values may differ.
  The archive states no data licence (the [PySAMOSA code](https://github.com/floschl/pysamosa) is LGPL-3.0,
  which does not by itself license the data). It contains no licence or readme file. The underlying EUMETSAT
  products fall under the terms in section B. A personal Dropbox link may disappear.
- No G01 sample without login was found. Zenodo searches and a web search for EUMETSAT sample files found
  none; this is not proof that none exists.

## D. Inventory

```
python3.13 scripts/inventory.py                      # 2024-01-01 to 2024-01-11, about 1 s
python3.13 scripts/inventory.py --start 2022-01-01 --end 2023-01-01 --start 2024-01-01 --end 2025-01-01
```

Outputs in `data/inventory/`: `pairs.csv.gz` (gzipped because it exceeds 5 MB), `unmatched.csv`,
`duplicates.csv`. Each run overwrites them. `--end` is exclusive; a pass belongs to the range it starts in.

2022 + 2024 result:

| Year | Pairs | L1B total | L2 total |
|---|---|---|---|
| 2022 | 9,331 | about 953 GiB | about 49 GiB |
| 2024 | 9,371 | about 960 GiB | about 49 GiB |

- 18,702 pairs, 0 unmatched, 0 duplicates, all with CMR MD5 checksums, all reprocessed (`REP`) G01.
- Every pair overlaps by at least 90% of the L1B span.
- `l1b_mb` and `l2_mb` are bytes / 1,048,576, matching CMR's "MB".

Test of the duplicate handling on 2026-01-01 to 2026-12-26 (output not kept in the repo): 7,931 pairs,
613 unmatched L1B, 41 unmatched L2, 4 passes with two L1B processing times (newest preferred).
Recent data are operational (`OPE`) and incomplete, so prefer 2022/2024 for reproducible work.

## E. Is there a source that needs no account? (searched 2026-12-25)

No source of G01 echoes was found that allows anonymous download.

| Place | Result |
|---|---|
| Microsoft Planetary Computer | 144 collections. Altimetry is Sentinel-3 L2 only, no Sentinel-6 and no echoes |
| Earth Search (Element 84) | 9 collections, no altimetry |
| Copernicus Data Space | Has Sentinel-6 L1B and L2, including G01. Download needs a free account (`oidc` or `s3` login) |
| AWS open data registry | Lists NASA Sentinel-6, marked "Controlled Access", needs an Earthdata Login |
| NASA's S3 buckets, asked directly | HTTP 403 |
| NOAA NCEI ocean archive | Jason-2 and Jason-3 folders, no Sentinel-6 folder |
| Zenodo | One matching record, code only |

# Changelog

ReCET's releases, newest first. Each entry says what changed, why, and how it was checked; the version is `recet/__init__.py`'s `__version__`.
Releases before 0.1.31 are not recorded here.

- 0.1.119 (2026-12-22, Jake): emissions past the ACC's last year are counted as a copy of that last year. Until now a measure life
  that ran past the ACC added no CO2, NOx or PM10 in those years, while its prices used the nearest ACC year (C5). `emissions._hourly_quarters`
  now repeats the last year's four quarters for `YEARS_PAST_LAST_ACC_YEAR` (60) years, so both emission pricers (the array version and the
  per-measure reference) count every quarter of such a life (CALCULATIONS C14.1). Only `Lifecycle*Elec{CO2,NOx,PM10}` change, and only for
  lives past the ACC's last year; first-year emissions, gas emissions and every dollar value are unchanged. The CET replicas keep CET's own
  emissions. Checked by tests/test_calcs.py (its ACC is shorter than the longest life on purpose; `tests/reference_calc.hourly_co2_quarters`
  copies the last year the same way) and the array-against-reference emissions test.
- 0.1.118 (2026-12-22, Jake): three CET errors that ReCET copied are now fixed (CALCULATIONS C17, differences 14-16). (1) Bill impacts
  discount every billed year from the claim year (`Raf ^ k`); CET, and ReCET before, discounted the boundary year and every 2nd-baseline
  year by `Raf ^ (k + yr1)`, years since the run parameters' `BaseYear`, so one measure's stream was valued at two dates (C9). Lifecycle
  bill impacts rise on measures with an RUL or a claim year after `BaseYear`, and with them RIM costs and PCT benefits. (2) The societal
  discount rate is 5.06% nominal on the 2024 and 2026 ACCs, the rate both ACC models use (3% real with 2% inflation), in place of CET's
  5.03% (`discount_settings.ACC_SCT_DISCOUNT_RATE_ANNUAL`, C3.3); every `_SB` / `_SH` value and `_SCT` cost moves slightly, and a supplied
  run-parameters file still sets its own rate. (3) The nominal `MarkEffectPlusExcessInc` is `MEC * (GrossMeasCost + ExcessIncentives)`;
  CET added the discounted excess incentives to the nominal cost (C8). TRC and PAC values are unchanged. The CET replicas
  (`recet cet-version`) keep CET's arithmetic. The worked examples (CALCULATIONS C18, OUTPUT_FIELDS), `tests/reference_calc.py` and the
  regression fixtures (c3_three_zones, k10_three_zones: only bill, societal, RIM and PCT columns change) are updated.

- 0.1.117 (2026-12-14, Jake): an ACC comparison (`compare_with`) compares the two runs part by part, so a large one no longer runs out of
  memory. It read both runs' whole measure-level tables (every column) and joined them at once: a 250,000-record comparison was killed
  for memory on an 8 GB worker after both of its runs had finished. `outputs.compare_tables` now reads only the columns it compares, in
  parts of 200,000 measures (`iter_table`), and writes the per-measure comparison through a `TableWriter`. The two runs of one job have
  the same measures in the same order, so their parts are compared row by row, and the comparison file is now in the measure-level file's
  order (it was sorted by CEInputID); if the keys ever differ, each run's rows are bucketed by a hash of CEInputID on disk and matched
  bucket by bucket. The log says which ("compared N measures (row by row)"). Values and the portfolio summary are unchanged. Checked by
  tests/test_compare_tables.py (parquet, CSV and zipped CSV files, in the same order and shuffled with measures missing on either side,
  against `compare_frames` on the whole tables) and the worker's comparison test; two 1,500,000-measure, 150-column tables compared in
  1.8 GB at peak against 3.8 GB before (3,000,000 measures: 2.3 GB).

- 0.1.116 (2026-12-13): the rates template (`recet template rates`, `templates.rates_template`) leaves out rate rows with a blank Year,
  as pricing already does. The 2020 and 2021 ACCs' built-in electric rates (CET's export) have 24 such rows each (SCE and SCR), and the
  template failed on them, so the CEDARS platform could not load those ACCs' rates. No pricing change. Checked by
  tests/test_rates.py::test_rates_template_every_acc (every built-in ACC builds its template, no blank years).

- 0.1.115 (2026-12-13, Jake): combined portfolio profiles by PA, a combined monthly gas profile, an always-split summary and a simpler ACC check,
  for the CEDARS platform's simpler New run. No measure-level value changes. (1) The combined 8,760 electric profile (`portfolio_8760`, C16.2) is now
  a choice, `none`, `kwh` or `costs` (`--portfolio-8760 [kwh|costs]`; `True` still means `kwh`): one row per year, hour of the year and PA over every
  year the measures deliver savings (the `profile_years` setting has no effect any more), with net and gross kWh and, for `costs`, net and gross
  `ElecBen` and `ElecSupplyCost` on the TRC rows, undiscounted, split between benefit and supply cost as each measure is, and one column per ACC
  component when components are priced. Each measure's hours follow its quarters exactly (its first and last quarters, market effects in Net,
  a 2nd baseline's shape after the switch), so discounting the profile's dollars gives the measure-level `ElecBen` / `ElecSupplyCost` back. No
  climate-zone columns and no total rows. Always CSV, zipped for a csv.zip run (an hourly file for many years can pass Excel's row limit).
  (2) New: a combined monthly gas profile (`portfolio_gas_monthly`, `gas_monthly_profile.py`, C16.2b, `--portfolio-gas-monthly [therms|costs]`):
  one row per year, month and PA, net and gross therms and, for `costs`, `GasBen` and `GasSupplyCost`, in the run's output format. (3) The portfolio
  summary always has the rows `portfolio`, `without excluded` (all measures except Exclude_From_CE programs) and `excluded`; the
  `apply_exclude_from_ce` setting has no effect. (4) "Priced for" (`acc_purpose`) is retired (accepted, no effect): the ACC check now flags every
  record whose own `ACCVersion` is not the run's ACC (`acc_not_the_runs`, `run_settings.json` `acc_check`, OUTPUT_FIELDS 2.9b); it never stops a run.
  The window and the web New run take the two profile choices as drop-downs; the replica engines refuse the gas profile as they do the 8,760.
  Checked by tests/test_portfolio_profiles.py (the discounted profiles equal ElecBen, ElecSupplyCost, GasBen and GasSupplyCost of the documented
  examples; parts equal the whole job) and the updated summary, ACC check and documentation tests; the regression fixtures' portfolio summaries
  are updated for the two added rows (no other table changed).
- 0.1.114 (2026-12-13, Jake): retail rates per ACC. (1) The 2026 ACC's bill impacts now use CET's Version 2028 retail rates, which CEDARS published
  with the 2026 ACC in December 2026 (electric and gas rates and both sector mappings, added to `data/cet_tables/rate_schedule_*.parquet`); before, they used
  the Version 2027 rows, a copy of the 2024 ACC's. Against those, the 2028 electric rates differ by -8.9% to +3.9% and the gas rates by -17% to +62%. The other CET
  tables have no Version 2028 rows and still read Version 2027 for the 2026 ACC. (2) SCG sells no electricity and SCE no gas: an SCG measure's electric bill is
  priced on SCE's rates and an SCE measure's gas bill on SCG's, on every ACC (`data/cet_tables/rate_stand_ins.csv`, Jake 2026-12-13). CET copies the rows
  instead and has no copies for the 2022 ACC and earlier, so those bills were blank there and now have values. (3) Sector and schedule names match ignoring
  case, as CET's SQL does (CET's 2028 PG&E rates name the schedule `AGRICULTURAL`, its mapping `Agricultural`). (4) A run can be given its own retail rates:
  `rates_file` / `--rates` / New run's **Retail rates** / job spec input `rates`, a workbook, zip or table of CET's four rate tables
  (`overrides.load_rates`, INPUT_FIELDS 4.9); the supplied rows of an (ACC, utility) replace that table's built-in rows. `recet template rates --acc 2026` writes
  an ACC's built-in rates to edit. `run_settings.json` and `receipt.json` record per ACC and table which utilities' rates were supplied (`rates`). The CEDARS
  platform will pass each utility's published rate set this way. Checked by tests/test_rates.py and the reference calculation (tests/reference_calc.py now
  reads the Version 2028 rates); the regression fixtures (2024 ACC jobs, no SCG electric or SCE gas bills) are unchanged.
- 0.1.113 (2026-12-13, Jake): documentation only, no change to any run or output. Three field definitions now say which look-alike field they are not,
  from the CEDARS data dictionary review: `Sector` (not `DEER_Sector`, which a claim files separately), `CreditedPA` (the ProgramCost `PA` as filed) and
  `Prg_PA` (the program list's administrator, not `CreditedPA`). Checked by the documentation tests.
- 0.1.112 (2026-12-13, Jake): documentation only, no change to any run or output. CEDARS corrected its 2028 avoided cost tables (the 2026 ACC) in December
  2026, and the docs now say where CEDARS does what ReCET does. Removed: CEDARS' 2028 table rotating legacy DEER profiles +2 days (it now uses 1991, C4.2,
  and the `real_impact_profiles` notes). Narrowed to the ACCs before the 2026 ACC: CET's per-forecast-year weekday shift with its one-day error (C4.2,
  deliberate difference 7, `cedars_shift_for_year`), its TOU calculators and its SCG quarterly table (difference 7), and CEDARS' mixed SCG hourly files
  (Limitations); the 2028 table is built from the same 8,760s, alignment and SCG routing as ReCET. The 2026 ACC leaves the "not validated against CET"
  list: a new Limitations entry records the check against CEDARS' production CET (electric and gas benefits agree; CEDARS' electric bill impacts read
  the rate of two years later and it reports no electric NOx / PM10, both still CEDARS'). C4.4 now says copied years past the ACC's last year never
  count toward the System zone. The "no Version 2028 rows" note says it means the CET tables ReCET ships.
- 0.1.111 (2026-12-13, Jake): blank and example templates, and clearer profile names. Every template now comes blank, with its header rows only (the
  workbook's Measure and ProgramCost sheets lose their yellow example row, its RunParameters sheet and the run-parameters file their built-in rows;
  `sw-factors` and `programs` keep the built-in table, to edit), or, with `--example` (`write_template(..., example=True)`), with an example job in it:
  five made-up measures of one program (a lighting retrofit, an air conditioner on the example 8,760 profile, a fuel substitution, a boiler replaced
  early, with two baselines, on the example gas profile, and a water-saving measure; `templates.EXAMPLE_MEASURES`), their program costs, the ACC
  version's built-in run parameters, the example profiles (`example_8760_profile`, `example_gas_profile`) and, for the ACC files, a slice of the ACC.
  A new `programcost` template is the ProgramCost.csv header. `write_workbook_template` takes `sheets`, the data sheets to include. The workbook's
  profile sheets are renamed `ElectricProfiles8760` (was `Profiles8760`) and `GasProfilesMonthly` (was `GasProfiles`); the old names are still read
  (`workbook.ALIASES`). Checked by tests/test_example_templates.py: a blank workbook has no data rows, the example passes the input checks and its two
  measures on the example profiles price, the old sheet names still read. For the CEDARS platform's New run, which offers a blank and an example of
  the job workbook and the job zip.
- 0.1.110 (2026-12-13, Jake): price what passes, an option (`RunConfig.price_what_passes`, `--price-what-passes`, any job spec's settings). Off, as
  before and as in CET, any record-level format problem stops the run. On, the records with one are left out and the rest are priced: a blank or
  repeated CEInputID (every copy of a repeated one), a ClaimYearQuarter not like 2028Q1, an IOU_AC_Territory not one of the four, a non-numeric value, a
  required value left blank, a negative life, RUL_Yrs above EUL_Yrs. Each record left out is listed with its problem in the new
  `left_out_records_acc<v>` table, `run_settings.json` records the counts under `price_what_passes`, and a note says how many. A problem with the file
  itself, an unreadable ProgramCost.csv or an ACCVersion that cannot be priced still stops the run, and so does a job with every record left out. The
  checks are preflight's own (`preflight.record_checks`, now one definition that preflight and `passing.py` share; preflight's report is unchanged), and
  Measure.csv is read in blocks, so a 2,000,000-record job is never in memory whole. A CET replica refuses the option. Checked by tests/test_passing.py
  (each problem, repeats across blocks, a run whole and in parts, a run with nothing left) and the existing preflight and parts tests.

- 0.1.109 (2026-12-11, Jake): the packaged System zone catalog is rebuilt again after CEDARS revised the 8,760s of its 72 new Room AC/HP profiles
  (ids 31053-31124, every zone; the hourly values move by up to 0.022). The library file's size changed with them, so the 0.1.108 catalog no longer matched it
  and every System measure's zone was being calculated at run time. Against 0.1.108, one profile chooses another zone: 31061 (PG&E) on the 2024 ACC, climate
  zone 5 instead of 1. Every other row keeps its zone, and only the 72 revised profiles' zone totals change. Only `build_info.json`'s `library_bytes` changes
  there. No code changes. Checked by tests/test_system_zones.py and tests/test_deer_calendar.py, and on the laptop: `recet data verify --full` on the updated
  folder and a row-by-row comparison with the 0.1.108 catalog.

- 0.1.108 (2026-12-10, Jake): the packaged System zone catalog is rebuilt on the current reference data. The library gained the 4,308 profiles CEDARS
  published for 2028 (ids 27003-31316, 1,077 per IOU), took the new 8,760s of 401 profiles CEDARS changed and climate zones 6 and 8 of 21 SDG&E DEER profiles,
  and its TOU 8,760s gained SDG&E CZ14/15 and SCG Misc._Commercial CZ15/16; the electric ACC files carry the hourly NOx/PM10 columns of 0.1.106; and the 2020
  ACC is in it. The previous catalog matched none of these files (`build_info.json` records their sizes), so every System measure's zone was being calculated at
  run time, and it predated the 1991 DEER calendar of 0.1.107. The new one covers all five built-in ACCs and 26,167 profiles with hourly data, and records
  `deer_represents_year` 1991. Against the previous catalog, 416 profiles choose another zone under at least one ACC (2020 ACC not compared, it was not in the
  old one; 2021: 224, 2022: 252, 2024: 235, 2026: 337), all of them profiles whose 8,760s, zones or calendar changed; most are SDG&E TOU profiles, which now
  choose the new CZ14 or CZ15 (211 of 225 on the 2026 ACC, their total avoided cost 1.4% lower on average, 6.7% at most). No code changes: a run on reference
  data that differs from the catalog's still calculates the zone itself (`SystemZoneSource`). Checked by tests/test_system_zones.py and
  tests/test_deer_calendar.py, and on the laptop: `recet data verify --full` on the updated folder, and a job pricing a new, a changed and an SDG&E CZ14 TOU
  profile.

- 0.1.107 (2026-12-08, Jake): the legacy DEER profiles are drawn on 1991. Their catalog rows have no `year_represented`, and ReCET used the 2009 default for
  them; Jake confirmed with the CEDARS team that they represent 1991 (1 January a Tuesday). A profile whose name starts `DEER:` and has no year stated is now
  aligned from 1991: -1 day onto the 2024/2026 ACCs' 2018 weekdays (was -3) and +1 day onto the 2020/2021/2022 ACCs' weekdays (was -1). Other profiles with no
  year keep 2009. The rule is the same in the library (`real_impact_profiles.DEER_REPRESENTS_YEAR`), in consolidating it (`profile_library`, whose same-profile
  test includes the calendar) and in a supplied 8,760 file without `represents_year` (`overrides`). The packaged System zone catalog was built on the 2009
  calendar, so a DEER profile's System zone is now calculated at run time until the catalog is rebuilt (`build_info.json` records `deer_represents_year`; other
  profiles still read the catalog). C4.2 and the input field notes say so. CEDARS' 2028 quarterly table rotates DEER profiles +2 days onto 2018, which is
  neither calendar. Checked by new tests in tests/test_deer_calendar.py: the alignment offsets, the catalog's years, a supplied file's blank year, the
  consolidation key, and the System zone catalog bypass. The regression fixtures' expected outputs are rewritten (`recet regress check --update`): both jobs
  price DEER profiles on the 2024 ACC, and portfolio `ElecBen` moves +2.1% (k10_three_zones 9,576,443 to 9,774,754; c3_three_zones 586,202 to 598,687).

- 0.1.106 (2026-12-04, Jake): electric NOx and PM10 are priced on the ACC's own hourly rates. Every ACC Electric Model (2020-2026) computes hourly NOx and PM10
  rates in pounds per MWh at the meter on its Emissions sheet (heat rate x 0.232008 / 12,500 lb per Btu above the 6,900 Btu/kWh cutoff, 0.072875 / 6,900 at or
  below it, for NOx; 0.0896082 / 12,500 and 0.0564124 / 6,900 for PM10; x the hourly energy loss factor), but shows them only for the dashboard's selected
  utility and year. The research repository's extraction now writes them for every utility's price zone and year as two new columns of the electric ACC
  file, `nox_lb_per_kwh` and `pm10_lb_per_kwh` (checked against each model's own columns to 2e-16 lb/MWh). When the loaded ACC file has both, electric NOx and
  PM10 are the measure's shifted 8,760 x those rates, summed per quarter and counted quarter by quarter like CO2 (`emissions._hourly_quarters`, C14.1a,
  deliberate difference 13); an ACC file without them keeps CET's method (the Emissions table's flat annual rate x AnnualkWh / 4, 0 for a key it lacks).
  CET's Emissions table covers only the legacy TOU and DEER profiles, so CET reports 0 NOx and PM10 for every other profile. `real_avoided_cost_v2`
  reads the rates through `get_emission_rate_series(..., column)` and `has_hourly_nox_pm10()`; supplied ACC files may carry the columns (the check lists
  them as optional), and `recet-web warm-cache` warms them when present. Checked by new tests in tests/test_calcs.py: every electric emission column against
  the reference loops on a synthetic ACC with the rates (a profile with no Emissions-table row now has NOx and PM10), and the array and per-measure
  emissions code giving the same columns with and without the rates. CI now installs the locked versions (`requirements/test.txt`, with hashes) instead
  of the newest release of each dependency: a FastAPI release after 0.162.0 broke every web test through its new telemetry hook.

- 0.1.105 (2026-11-27, Jake): `ProgramCost` has no `ClaimYearQuarter`. A program cost row's year, the year its costs are incurred and discounted
  from, is its `PrgYear` (`cost_tests.program_years`; C11.1, and C17 deliberate difference 12: CET reads the year of the row's `ClaimYearQuarter`,
  which CEDARS requires to equal `PrgYear`, so filed rows price the same). A quarter is only ever a measure's. The column is out of the
  templates, the Edit inputs tables (a new program cost row copies PrgID, PrgYear and PA) and their checks (PrgYear must be a year; a repeated
  PrgID and PrgYear is warned about); a file that still has it is read and the column ignored. Statewide allocation reads a program cost row's
  year from PrgYear. CEDARS' rules that test or read `ProgramCost.ClaimYearQuarter` (its year-and-quarter and not-empty constraints, and "PrgYear
  matches ClaimYearQuarter") are left out of the shipped rule sets (`filing_rules.NOT_TAKEN`: claims 215 to 212 rules, budget filing 221 to 218).
  The CET replicas read the column as CET did when a file has it, else PrgYear. Checked by new tests in tests/test_program_years.py.

- 0.1.104 (2026-11-27, Jake; the validation rules review): five fixes to the filing rule runner (`filing_rules`), found by running the CEDARS
  platform's rule sets against crafted records. (1) A number in a rule's value or a record reads as written: `contains 2027` looked for "2027.0", so
  "LED 2027 retrofit" failed it; starts with / ends with did the same; an `in ['1']` list refused "1.0"; and the year test refused a year written
  "2027.0" (`_plain`). (2) A record with a blank key part is linked to nothing: before, a blank key matched another table's blank-key record
  (`_joined_key`, `_Table._link`), against what the module said. (3) The value lists' `claim_spec` / `filing_spec` marks are honored: a claim may no
  longer use BldgType `Any` or PA `PAC` (`SPEC_FLAGS`, `_for_filing`; a list given with the check is read by its own marks, else the shipped list's;
  an administrator's added code has no mark and is accepted). (4) `UploadPA-YYYY` (budget filing CEInputID) names who files when the check says so
  (`Context.filer`: its PA or SW), else a PA code in effect that year (a retired PA's prefix is refused), then the year and anything but another
  digit (`PGE-20281` is refused) (`_upload_pas`). (5) That PA list is the one given with the check when there is one (`Context.lists`), so a worker
  checking a website's codes reads the website's PAs, an administrator's addition included. CEDARS' accepted ID forms (`PGE-2028Q4-...`,
  `SW-2028-...`) still pass. Checked by new tests in tests/test_filing_rules.py and tests/test_rule_language.py, each failing
  before the change.
- 0.1.103 (2026-11-22, Jake): 0.1.102's numerator rule gave a CET replica without the Societal Cost Test an SCB and SCH ratio of 0 instead
  of blank (CET 25.0 on the 2024 ACC, seen on the CEDARS demo). The SCT benefits are ElecBen_SB, GasBen_SB, WaterEnergyBen_SB and OtherBen, and
  CET 25.0's SCT is electric only (ElecBen_SB, 0 on the 2024 ACC, and no GasBen_SB), so "at least one benefit present" was met. Only a missing
  water-energy or other benefit now counts 0 (`outputs.OPTIONAL_BENEFITS`: streams CET 22.1 and 21.0 did not price), so their ratios stay; a missing
  electric or gas benefit means no numerator, as before 0.1.102. Checked by a new test in tests/test_cost_test_consumers.py and replica runs (22.1, 21.0, 24.3, 25.0, 25.1).
- 0.1.102 (2026-11-22, Jake): two CET replica fixes and the ACC check. (1) The CET 22.1 replica (2021 ACC) wrote no ratio columns in
  portfolio_summary: a table without the measure-level <test>Ben columns builds each ratio's numerator from the test's benefit streams, and a stream
  the table lacked made the whole numerator blank; CET 22.1 and earlier write no WaterEnergyBen. A stream the table does not have now counts 0 when
  it has at least one of the test's benefits (`outputs._numerators`); with none of them the ratio stays blank. (2) The CET 21.0 replica (2019 ACC)
  failed with KeyError 'TotalSystemBenefit' writing key_metrics, because CET 21.0 writes no TotalSystemBenefit; key_metrics now orders the
  drivers by the first headline test's cost and leaves their TSB and share of it blank (`key_metrics.build`). (3) *Any filing*, the default
  "Priced for", no longer checks the ACC against the program year: every record is `not checked` and nothing is flagged (`acc_not_for_program_year`
  is raised only for Quarterly Claims or a named budget filing). Before, a run on the 2026 ACC flagged every program-year-2027 record by default.
  Found by the advanced-options test of the CEDARS demo (75-measure job: CET 22.1 TRC was blank, now 0.387; CET 21.0 failed, now TRC 0.446; the CET
  24.3 control is unchanged at 0.656). Checked by new tests in tests/test_cost_test_consumers.py and tests/test_acc_check.py.
- 0.1.101 (2026-11-21, Jake): a ProgramCost row whose PA has no run parameters at the run's ACC is discounted at SCE's rates instead of
  stopping the run. CET's run-parameter table carries the RENs and CCAs (BAY, MCE, SCR, ...) only through the 2021 ACC, so a REN or CCA filing on
  the 2022 ACC or later failed with "No run parameters for PA='BAY'" (found loading the example filings on the CEDARS demo). CEDARS passes
  non-IOU program costs to CET as SCE's: CET_UI job 123406 (CET 25.1, 2024 ACC) returned ProgramCost rows filed under BAY and MCE as SCE, with
  the same costs as the PG&E control. The CET replica path already did this (`cet_versions/job.cet_programs`); ReCET's own engine now does too
  (`cost_tests.program_cost_sums`, `discount_settings.has_settings`). A PA with its own rows, built-in or supplied in a run-parameters file,
  keeps them; measures are unchanged (they use IOU_AC_Territory). Costs filed in the first year are not discounted, so most results are
  unchanged; only later-year costs move, by SCE's rate. Checked by new tests in tests/test_program_cost_pa.py.
- 0.1.100 (2026-11-21, Jake; the data dictionary overlap review): no change to any run or output. `field_docs.definition` now reads
  INPUT_FIELDS.md section 2 as well as section 1, so the thirteen ProgramCost.csv columns (PrgYear, PA, the ten cost fields, OnBillFinancing) get
  their definitions and links; before, only Measure.csv columns had one, and the CEDARS platform's data dictionary (exported from it) showed those
  thirteen blank. A name both files have (PrgID, ClaimYearQuarter) keeps its Measure.csv entry. OUTPUT_FIELDS no longer lists every code of
  `Prg_ProgramStatus` and `Prg_ProgramSegment` in their definitions (the program list's value lists are versioned, so a fixed list there would go
  stale); each gives two examples. Checked by a new test that every Measure and ProgramCost column has a definition.
- 0.1.99 (2026-11-20, Jake): documentation only, no change to any run or output. The 2026 ACC is CET's Avoided Cost Version 2028, not 2027.
  CALCULATIONS C3.3 and the user guide's version table said 2027; they now give each ACC's Avoided Cost Version (2021, 2022, 2024, 2026, 2028) and,
  separately, the rows ReCET reads from CET's tables: CET has no Version 2028 rows yet, so the 2026 ACC reads the rows labeled 2027, which CET added
  as a corrected Version 2026 for the 2024 ACC and which hold the same values as Version 2026 in every packaged table (checked: run parameters,
  emissions and the four rate-schedule tables). The labels in the outputs and the window already said 2028 (`versions.AVOIDED_COST_VERSION`). The
  user guide now says five built-in versions, not four. Comments in `versions.py` and `discount_settings.py` corrected to match.
- 0.1.98 (2026-11-20, Jake; the second documentation review's shortening items): documentation only, no change to any run or output. The
  README is a one-page front door (about 14 KB to 5 KB): what ReCET is, how to install and start each way of running it, the reference data folder,
  the performance headline and a table of the documents; what it repeated is in the documents. INPUT_FORMATS links INPUT_FIELDS section 4's column
  tables instead of repeating them and keeps the matching, zone, sum and calendar rules; its "What a run writes" links OUTPUT_FIELDS section 2.
  CALCULATIONS C2 keeps the reasons and cites OUTPUT_FIELDS 0.2-0.4 for the quarter, discounting and baseline-phasing formulas, which were in both.
  ARCHITECTURE section 11 keeps only the deployment's limits (1.3's Status column is the record of what is not built). Release-history asides are
  cut from COST_TESTS (its History section), ARCHITECTURE 1.4 and INPUT_FORMATS; CHANGELOG keeps the history.
- 0.1.97 (2026-11-20, Jake; the second documentation review's omissions): documentation only, no change to any run or output. The batch worker's
  contract has its own document, `recet/docs/WORKER.md` (the job spec, what the worker writes, progress and log, the receipt, exit codes, the check spec
  and the image), packaged with the others, listed in the window's Help menu and on the web Docs pages, so the CEDARS platform can show it with the
  engine's other documents; the README keeps a short summary. Also: the README and USER_GUIDE list every installed dependency; the README points at
  USER_GUIDE for every command; WEB_GUIDE covers the "CET outputs to compare against" upload, the run email setting on Your account, and the
  administrators' Users, Audit and value-list pages; INPUT_FIELDS warns that the `base_year` setting (CET's First Year) and the run parameters'
  `BaseYear` are different values; INPUT_FIELDS 4.3 and INPUT_FORMATS name the 2020, 2021 and 2022 ACCs' component columns (the 2024 set without
  `air_quality_adder`, as the extraction scripts write them); ARCHITECTURE 1.2 says other systems integrate through the worker's job spec.
- 0.1.96 (2026-11-18, Jake: "let's just do 2020 ACC, and leave 2019 and prior out"): the **2020 ACC** is a built-in version (`--acc 2020`, New run,
  the window's list; CET's Avoided Cost Version 2021, the ACC of the 2021-2023 filings and claims). Electric: `acc/2020/electric_hourly.parquet` in the
  reference data folder (optional, as for 2021 and 2022: 22 utility and zone pairs, 2020-2050, TRC only); gas: packaged
  (`data/acc/2020/gas_components.parquet`, 279 rows). Run parameters, emission factors and rate schedules were already packaged under CET's Version 2021.
  Both tables come from E3's 2020 models, whose formulas the extraction reproduces to 3.6e-12 $/MWh (electric) and 8.9e-16 $/therm (gas) and whose
  results match the Version 2021 avoided-cost tables of a CET backup (gas 2.4e-9; electric generation 7e-9 and T&D 5e-6 on the time-of-use profiles).
  What is particular to this ACC (CALCULATIONS C3.6): its hours follow the 2025 calendar (read from the table's hour stamps like every ACC's, so no
  pricing code changed); the model has no hourly distribution allocation for SCE zones 13 and 16 (SCE zone 10's stands in) and misfiles SDG&E zone 10's
  (used); methane leakage is at the model's 20-year warming potential; the gas table pairs each year with the previous year's T&D cost and emission prices,
  as the model's dashboard and CET do. A System-zone measure on the 2020 ACC has its zone calculated in the run until the packaged catalog is rebuilt with
  it (the same rule and result, a little slower). `versions.TRC_ONLY` names the three TRC-only ACCs (the tie-out and New run read it or list them);
  `acc_summary` starts at 2020, so New run's "Which ACC applies to my filing?" shows the 2020 ACC as built in. No output of a run on another ACC changes.
- 0.1.95 (2026-11-14, Jake; step 4 of CEDARS-Platform's filing specifications: a filing's rules run in the release its specification names, and the
  rule language grows): `recet worker check check.json` (`checkjob.py`) runs a filing's rules, given as data, on its tables in this release and sends
  `findings.json` (each failing rule's rows and values, notes on rules not checked) and `receipt.json` (engine, the rules' SHA-256, each table's
  SHA-256 and rows, the caller's references) to the spec's outputs URI; exit codes as `worker run`, a spec for another release refused.
  `context.tables` gives tables conditions read but that are not checked (a claims filing's year to date beside the upload's own records).
  `checkjob.run_check` gives the same findings in the caller's process. The rule runner (`filing_rules.py`) gains, for rules kept as data: conditions
  on another table of the filing (linked by the other table's key columns, else this table's; the first linked record; `Context.tables`, `keys`), on
  the program record (`Program`, by PrgID, `Context.programs`) and on who files (`Filer`, `Context.filer`); one level of grouped conditions
  ({"connector", "conds"}); tests "contains", "does not contain", "is true", "is not true", "is before / on or before / after / on or after" (a date,
  a date column or `UploadDate`), "within years of upload" and "in effect on" (a code's first and last year against a date column's year); value lists
  given with the check (`Context.lists`). A rule that reads something not given is noted (`NotCheckable`), never failed. `rule_id`, `describe`,
  `condition_key`, `conditions`, `applies` and `check_tables` are public for the platform. CEDARS' shipped rule files read exactly as before: every
  rule keeps its ID and wording (tests/test_rule_language.py checks both sets), and no pricing output changes.
- 0.1.94 (2026-11-11): the Edit inputs check (`editor.check_tables`, window and web) flags a `PrgID` with no partner row in the other table as a
  warning, as the preflight has since 0.1.59 (the measure is priced with no program costs; the row's costs are in no cost test); it was an error that
  blocked a run the engine allows. Python 3.11+ (`requires-python`, as the locks and CI already were). Documentation shortened after a review: this
  release history moved here from CLAUDE.md (requirement-document references dropped), README Performance cut to the current figures, the retired
  TOU and SCG pricing routes (CALCULATIONS C5.2, C5.3) cut to a line each, version-history notes dropped from the field references.
- 0.1.93 (2026-11-06, Jake: "If left blank could it default to all years the measures in the run would cover?"): a blank `profile_years` is every
  calendar year some measure delivers net kWh in (`profile8760.covered_years`: floor of the earliest claim quarter's start to the last year before the
  latest claim quarter + EUL, every year between; measures with no kWh or no life left out; the First Year when none is left). It was the First Year.
  A run in parts prices each part's own covered years and `combine_profiles` joins them (a year a part was not priced on adds nothing; unshaped kWh
  columns of such a year are 0), so the files equal the one-piece run and a run naming those years (tests/test_profile_zones.py). The log names the
  years as ranges (`years_text`). The profile is built per measure per year, so a long-lived job's profile step grows with its years. CALCULATIONS
  C16.2, OUTPUT_FIELDS, INPUT_FIELDS, CLI / window / web hints.
- 0.1.92 (2026-11-03, Jake; step 2 of CEDARS-Platform's cost-test set builder): the engine's stream catalog. `cost_test_sets.engine_streams()` (a table
  in the module, not read from EE-2026, so a set may leave a stream out without losing the vocabulary): every `source: engine` stream with its fixed facts
  (kind, fuel, naming, gross, internal), the ACC rows the engine prices it on and the unit / definition a set starts from (EE-2026's own text);
  `ENGINE_ROWS` (per ACC rows: the suffix of each naming and the discount rates the engine prices at), `engine_pricing_problem` / `engine_pricings`
  (which of a set's pricings an engine stream can be read in). `validate` now refuses an engine stream the engine does not price (it was a KeyError at
  run time), a changed fixed fact (Jake: a set chooses an engine stream's pricings, unit and definition only), and an engine stream read in a pricing
  whose ACC rows, rates or suffix the engine does not price it at. `recet cost-tests streams`. EE-2026 unchanged; tests/test_cost_test_sets.py runs a
  job and checks every catalog column (every row, gross forms, internal) is in the frame the tests are priced from. COST_TESTS section 3.
- 0.1.91 (2026-11-03, Jake: "are first year bill savings / bill increases in the ReCET outputs yet? If not we still need to add them"): first-year bill
  impacts. The CET has none (its only bill outputs are the lifecycle BillReduc/BillIncr), so they follow its bill calculation (C9) for one year:
  `FY = wt x v(0) x rate(claim year)`, the k = 0 term of the lifecycle sum WITHOUT a discount factor (a boundary year at k = 0, RUL < 1, is discounted by
  Raf^Yr1 in the lifecycle sum; not here), a life under one year counting its fraction. Measure-level `FirstYearBillReducElec`, `FirstYearBillIncrElec`,
  `FirstYearBillReducGas`, `FirstYearBillIncrGas` (net: NTG + MEB, as the lifecycle ones) and the four `...Gross` (no NTG, no MEB), after the lifecycle
  gross block; the same Fuel_Sub_Flag Reduc / Incr split. `engine.BILL_IMPACT_COLUMNS` (price_bill_impact and its per-measure reference both return
  them), `run_poc.FIRST_YEAR_BILL_COLUMNS`. Reported only: no cost test reads them. The four net ones are in `outputs.SUMMARY_TOTALS` (portfolio summary,
  group sums). CALCULATIONS C9.1, OUTPUT_FIELDS 1.5; reference_calc.first_year_bill; regression fixtures gained the columns only (every old column equal).
- 0.1.90 (2026-11-02, Jake: the platform's run page should show the run's log as ReCET's does): the worker keeps the run's log. `worker.run` tees every
  log line, timed, into `<work>/log.txt` (`worker._tee`, `LOG_NAME`); `ProgressSender(..., log=(local, uri))` sends it beside progress.json with each
  progress report when it has grown (`send_log`, never fatal); at the end it is copied into the run folder, so it goes with the outputs and the receipt lists
  it (with the traceback of a failed run). And a job spec's `compare_with` now works on the worker (it was accepted and ignored: `run_job` never
  compared): `worker._run_compare` runs `jobs.run_compare` (each ACC in `run_acc<ACC>/`, the per-measure comparison beside them) and the receipt's
  totals, ACC check and notes are the primary ACC's (`_primary_settings`). tests/test_worker.py.
- 0.1.89 (2026-11-01, Jake): a true-up priced against its parent's profile. Measure columns `AC_Elec_Impact_Profile_Parent` and
  `_Parent_2nd_Baseline` (blank = the parent's 1st): a record naming a parent is priced a second time as the same record filed on the parent's profiles
  (same ACC, timing, quantities, First Year; a blank water profile follows it; a kWh-per-unit profile carries its own kWh). The loader keeps each
  `run_poc.PROFILE_DEPENDENT` column's parent value as `Parent__<col>` (`load_job`: apply_scaled_profiles on `_on_parent_profiles(loaded)`);
  `price_measure_values` prices `parent_profile_measures(...)` again and `with_incremental` writes `<X>Incremental` (`incremental_name`: before a _SB/_SH
  suffix) for `INCREMENTAL_STREAMS` (ElecBen, ElecSupplyCost, WaterEnergyBen, WaterEnergyCost x 3 pricings) and the set's
  `test_evaluator.benefit_totals` (aggregates + <T>Ben, the arithmetic `evaluate` uses), plus `ParentElecPricingStatus`. Blank where no parent;
  no column at all when the file has neither column (so every other job, and the regression fixtures, are unchanged). Reported only: no cost test,
  share or summary reads them. Preflight: stat "true-ups priced against a parent profile", `no_parent_profile`, `parent_2nd_without_parent`; a CET
  replica notes it ignores them. CALCULATIONS C21, OUTPUT_FIELDS 1.17. tests/test_true_up_parent_profile.py: every incremental column == (job as
  filed) - (job with the parents' profiles in the profile columns), bit for bit, one piece and in parts; reference_calc.incremental_elec_value.
- 0.1.88 (2026-10-31): the consolidated library on the real data (Jake's laptop, 2026-10-31): 21,859 stored profiles -> 20,954 (410 profiles carry
  1,315 names, 198 of them under more than one Impact Profile Name), four PG&E filings (21,370 measures) priced bit for bit the same. But 0.1.87 wrote the
  hourly file with pyarrow's defaults (a dictionary on every column): 9.51 -> 13.31 GB. `profile_library.writer_options` now writes each column as the
  source's first row group does (codec; dictionary only where the source has one; otherwise its encoding: the scraped file's ids and hours are
  DELTA_BINARY_PACKED, impacts PLAIN). Every file is written to `<name>.tmp` and `os.replace`d (a `data build --link` copy's hard-linked files and
  manifest are replaced, never written through to the folder they came from), and `update_manifest` gives a reference folder's manifest.json the new
  sizes / SHA-256 (a new file), so `recet data verify --full` passes on the copy. tests/test_profile_library.py: the fixture library is written with the
  scraped encodings; the output keeps them and is smaller; a linked copy leaves its source byte for byte unchanged and both folders verify.
- 0.1.87 (2026-10-31, Jake): the consolidated impact-profile library. Jake's rule: consolidate ONLY profiles that match 100% (the same
  climate zones, every zone's 8,760 bit for bit the same, rows in the same order) and are drawn on the same calendar (represents_year, blank = 2009); no
  tolerance merging; a consolidated profile keeps every name, under any Impact Profile Name. Format: `catalog.parquet` stays one row per name (its own `id`)
  plus `shape_id` = the hourly row group holding its 8,760s (blank = no hourly data; a catalog without the column reads each row's own id); `hourly.parquet`
  holds one row group per STORED profile, id = the smallest source id of its names. `real_impact_profiles`: `match_profile_id` still returns the name's
  id; `_profile_shapes_by_zone(id)` reads `_stored_shapes(shape_id_of(id))` (every name of a profile shares one dict and one disk-cache file; never write
  into it); `_catalog_hourly` = rows whose shape_id has a row group. `recet/profile_library.py` / `recet data consolidate-profiles SRC OUT`: fingerprints
  every row group (SHA-256 over every column but the id, file order), writes the copy, then checks EVERY name's rows in the new file against its source
  fingerprint and refuses on any difference; `consolidation_report.json`; the catalog's Parquet metadata `recet.consolidation` records the source hourly
  file's size, so `system_zones.catalog_usable` accepts a consolidated copy of the library the shipped System-zone catalog was built on
  (`profile_library.equivalent_hourly_sizes`). `system_zones.build_catalog` iterates names (reading each stored profile once); `regress.record` notes
  the stored id read. tests/test_profile_library.py: exact copies under other names merge, a one-ulp change / an extra zone / another calendar do not;
  both regression jobs price bit for bit the same on the consolidated library (every table, signed zeros included), and the System-zone catalog is equal.
- 0.1.86 (2026-10-31; step 4 of `docs/COST_TESTS.md`): input streams. `recet/pipeline/input_streams.py` prices every `source: input` stream of the
  run's set in `run_poc.price_measure_values(..., cost_tests_set=)` (jobs and chunked pass 1 pass the run's set): `one_time` = Q x (NTG + ME) x the
  per-unit columns (undiscounted), `annual_over_life` = the same per year over the life, discounted at the stream's pricing's annual rate with the first
  year undiscounted and brought back to the First Year at its quarterly rate (discounted_savings' A(n), a2 from `columns_2nd` after the RUL); gross = F 1.
  EE-2026's OtherBen / OtherCost / TaxCredits equal `engine.price_other_ben_cost` BIT FOR BIT (same arithmetic, same order; tests/test_input_streams.py),
  which stays the reference, and replace its columns in place (`input_streams.overlay`; inside run_cost_effectiveness too, so TaxCreditsGrossPV follows);
  a set's new stream columns are appended. A set's own Measure columns (`input_streams.extra_columns`: input columns not in templates.MEASURE_COLUMNS):
  `load_job(..., extra_columns=)` keeps them as numbers (blank / missing = 0) and allocates them by the Weighted Factor; `jobs.check_input_columns`
  (after resolve_cost_tests, also on Check inputs only) notes a missing one and raises ValueError on a non-number; `recet template measure --cost-tests
  SET` adds them; `field_docs.table` takes their (and a custom set's stream / test columns') definitions from `cost_test_sets.column_definitions`.
  Validation: `columns_2nd` only with annual_over_life; an annual_over_life stream in pricings with different rates needs `naming: suffix`. EE outputs
  unchanged (regression gate, no --update). A synthetic `EE-2026-neb` set (health NEB + JST) is built in the tests, not shipped.
- 0.1.85 (2026-10-31; step 3 of `docs/COST_TESTS.md`): consumers from the set. The portfolio summary (`outputs.summarize` / `SummaryParts` /
  `group_ratios` / `row_ratios` take `cset`; ratios = `cost_test_sets.ratio_names`, the summary keeps `summary_ratios`: every test's ratio and the headline
  tests' NoAdmin; a numerator missing from an old table is built from the set's benefits + adders), key metrics (`key_metrics.sum_columns / headlines /
  columns(cset)`: a ratio row per test, so EE-2026 runs gain a "PCT ratio" row, drivers on the headline tests), field definitions (`field_attributes.
  benefit_of / cost_of(cset)` from `cost_test_sets.benefit_cost_of`; PCT is now named, e.g. RebatesandIncentsPV "benefit in PCT; cost in TRC, PAC, RIM,
  PCT"), Results (`results_view.ratio_columns / labels(cset)`, `RunResults(cset=)`, from_file reads the run's set), the run page tiles
  (`cost_test_sets.tile_tests`) and the run email (headline tests) follow the run's set. Every run keeps its set as `<run>/cost_tests.yaml`
  (`cost_test_sets.write_to_run` in write_settings, not in RunResult.files; `for_run(run_dir)`: that file, else run_settings' built-in id, else the newest
  EE set). Pass the run's set (`result.cost_tests.set`) to anything new that summarises tests. run_poc no longer computes per-measure TRC/PAC/RIM/SCB/SCH
  without program costs (it was dropped before the tests). Regression fixtures: the key_metrics PCT row inserted, nothing else changed.
- 0.1.84 (2026-10-31; step 2 of `docs/COST_TESTS.md`): the evaluator. `recet/pipeline/test_evaluator.py` prices every aggregate and test of the run's
  cost-test set (Ben = benefits + numerator adders, CostNoAdmin = costs, Cost = share x the pricing's program-cost NPV + costs, Gross on the gross forms and
  gross share, ratios, lifecycle net benefit, levelized; `formulas(cset)` writes it out). `cost_tests.compute_cost_tests(d, prog, totals, cset)` keeps
  the program sums, the shares' mechanics (`_share`, share_totals; share keys are now `<T>` / `<T>Gross` of `test_evaluator.share_bases`) and the
  Weighted* / Wtd* / WeightedElecAlloc / TotalExpenditures block on the headline test's share, and calls it; `share_inputs(d, cset)`,
  `run_poc.program_share_totals(d, cset)`, `apply_program_costs(..., cost_tests_set=)` take the run's set (jobs._run, chunked pass 1 and 2; None = the
  newest published EE set). PCT is the set's: `run_poc.participant_cost_test` returns the gross bills and `TaxCreditsGrossPV` (internal: never written).
  0.1.81's arithmetic is frozen in `tests/reference_cost_tests.py`; tests/test_test_evaluator.py holds EE-2026 to it at 1e-9 on every column (one piece,
  parts, no program costs, ME 5%, zero NTG) and CALCULATIONS C12's generated block (between `<!-- cost-test-set ... -->` markers) to `formulas`. Column
  order changed (values identical; OUTPUT_FIELDS 2.1): aggregates, the Weighted block, each test's columns together, LevBenElec / LevBenGas; the
  regression fixtures' expected measure_level tables were reordered only. Never write test arithmetic outside the evaluator: a new test is a new set.
- 0.1.83 (2026-10-31, Jake; step 1 of `docs/COST_TESTS.md`, first numbered 0.1.82; design in the "Cost tests and value streams as configuration" doc): cost-test definition sets.
  `recet/data/cost_tests/<id>/definition.yaml` (+ CHANGES.md; `cost_test_set.schema.json` beside them, kept in step with `cost_test_sets.validate` by
  tests/test_cost_test_sets.py), `recet/cost_test_sets.py` (load / validate / builtin / in_force / years / resolve / describe). Ids `<workstream>-<first
  program year>` (Jake: "EE-2026", so IQP etc. add their own); EE-2026 = today's TRC/PAC/RIM/SCB/SCH/PCT written out (program_years open). A published set
  is never edited: a change is a new folder. `RunConfig.cost_test_set` (id or YAML path; `--cost-tests`; New run select + Cost-test set upload; window
  box); blank = the set in force for the job's first program year (Jake), resolved after preflight (`jobs.resolve_cost_tests`); a set outside the job's
  years warns `cost_tests_not_for_program_year`. A filing run (`jobs.is_filing_run`: filing_validation or acc_purpose) takes a PUBLISHED BUILT-IN set only
  (Jake: filings use the CPUC's set, users may not edit it; standalone runs may use their own); a draft is labelled "(draft)", a supplied file "custom: <file>". Recorded: measure-level
  `Used_CostTestSet` after Used_ACCVersion, run_settings.json / receipt.json `cost_tests` (id, version, source, SHA-256 ...), job spec `settings.cost_test_set`
  or `inputs.cost_tests` (a pinned file; worker refuses a bad set, exit 2), regression manifest per job (`regress check` fails when the set changed). CET
  replicas refuse it (`fixed_by: CET <release>`). `recet cost-tests list|show|check`. NO arithmetic change: pipeline/cost_tests.py still prices; a test
  checks every column the set names is one a run writes and that the set says what field_attributes' BENEFIT_OF / COST_OF say. `.gitattributes` keeps the
  sets' bytes (their SHA-256 is pinned). New dependency pyyaml (engine), jsonschema (test extra). Next: step 2, the evaluator.
- 0.1.82 (2026-10-31, Jake: "Recet should not have its own program set within the platform at all now that we have the programs on the platform itself"):
  `RunConfig.programs_replace` (`--programs-replace`): the supplied `programs_file` is the WHOLE program table (`programs.set_user_programs(table, replace=True)`;
  `programs.table()` then holds only it, reindexed to every built-in column so the Prg_ columns do not change), so a PrgID it leaves out is "(not found)";
  with it the file may have no rows (`load_programs(allow_empty=)`). `jobs.load_programs(cfg, log)` reads the table for ReCET's engine and for a CET replica
  (which now attaches the supplied programs too; it used the built-in table whatever was supplied). Receipt `programs` {table, file, sha256, mode}.
  The platform passes its registry with this on (CEDARS-Platform). tests/test_programs.py, tests/test_worker.py.
- 0.1.81 (2026-10-30): the impact-profile library re-scraped after CEDARS fixed its duplicate hours (2026-10-29). The old library had, in every zone of
  19,374 profiles, the spring-forward DST hour twice and the hour before it missing (`shapes_from_frame` deduplicated and interpolated); every zone now has
  exactly 8,760 hours. 21,859 profiles with hourly data (1,362 new start-year-2028 load shapes; PacifiCorp's 21 are in the catalog with no hourly rows).
  Reference folder: new `impact_profiles/hourly.parquet` (9.51 GB) and `catalog.parquet`. Rebuilt with it: `data/system_zones` (12 of 81,988 choices flip,
  all near-ties) and the regression fixtures (k10 per-measure changes up to 0.006%). Four PG&E consolidated 2028-2031 filings: ElecBen +0.0000009%,
  largest per-measure change 0.009%. Method and diff: CEDARS-Research `poc/impact_profile_rescrape/`, `notes/impact_profile_library.md`.
- 0.1.80 (2026-10-30, phase 0 of the CEDARS platform build plan; 0.1.76 record cap, 0.1.78 worker, 0.1.79 regression gate; first numbered 0.1.79): data-pack
  acceptance. `datapack` manifest format 2: `pack` {type "reference", version (`--pack-version`, default the date)} and per file `type` (the REF_FILES key),
  `acc_version`, `draft`; `set_draft` / `recet data draft FOLDER ACC [--final]`; `file_info(path)` finds a file's entry. A draft ACC (also a supplied
  file with `RunConfig.acc_draft` / `--acc-draft`): `jobs.apply_draft` refuses a run with filing_validation or acc_purpose, otherwise appends " (draft)" to
  the ACC label (Used_ACCVersion, run_settings.json acc.label / acc.draft) and adds a note. `recet/tieout.py`, `recet data tie-out FOLDER --acc Y
  [--source-totals CSV]`: structure (8,760 hours per block, no NaN, components = total within 1e-6 $/MWh, contiguous years, the cost tests),
  control totals per (iou, zone, test, year) against the workbook's (1e-9; the workbook-side totals are for the extraction scripts in CEDARS-Research to
  write), and 6 reference measures (each IOU's first zone, single and dual baseline) priced by run_job and by tests/reference_calc.py.elec_value on the
  file read with pandas (1e-9). Report tieout_acc<Y>.json/.md with the pack version, SHA-256 and engine release. tests/test_datapack_acceptance.py.
- 0.1.79 (2026-10-30, phase 0 of the CEDARS platform build plan; 0.1.76 record cap, 0.1.78 worker; first numbered 0.1.77): the regression gate. `recet/regress.py`,
  `recet regress build|check|compare`. build (laptop, full reference data): runs each job under `regress.record()` (wraps AccStore.series and
  real_impact_profiles._profile_shapes_by_zone; a value is "read" when its key is read or the dict is iterated), `slice_reference` writes only the ACC
  rows of the (utility, zone) pairs read with every unread value NaN (same years, tests and columns) and the profiles' row groups with only the zones read,
  then reruns each job on the slice in a new process and stops unless every table equals the full run's to 1e-12. check: runs `tests/data/regression`'s
  jobs on its `ref/` against `expected/` (TOLERANCE rtol 1e-9, atol 1e-6; `--update` after a deliberate change; tests/test_regression_gate.py in CI).
  compare: two run folders' tables. Fixture jobs: the C3 and 10k jobs' records in PG&E 13, SCE 9 (5) and SDG&E 7 (6, 8), no System zones (their slice
  would be most of the ACC). The pricing reads every year of a series it uses, so a pair costs about 7 MB of the 2024 ACC (total_avoided_cost, TRC
  emission rate). tests/test_regress_tool.py tests the tool on synthetic data.
- 0.1.78 (2026-10-30, phase 0 of the CEDARS platform build plan; 0.1.76 record cap, 0.1.77 regression gate): the job spec and the worker, the contract
  the platform's Calculations module calls (its job API, run records and S3 layout are the platform's, not ReCET's FastAPI). `recet/jobspec.py` (spec
  version 1; `validate`, kept in step with `data/job_spec/job_spec_v1.schema.json` by tests/test_worker.py), `recet/storage.py` (local, file://, s3:// via
  boto3 only when used; extra `.[s3]`), `recet/worker.py` (`recet worker run|validate|schema`): refuses (exit 2) a wrong release, a pinned input / reference
  file that differs (manifest.json hashes, else computed), an allocation table that differs, an unknown setting; runs `jobs.run_job` in a work folder;
  writes `receipt.json` (RECEIPT_VERSION 1) even when the run fails (exit 1); sends the run folder to outputs.uri. Settings a spec may set:
  `jobspec.settings_fields()` (RunConfig minus files, folders, names, engine, format, subset_step). Asked for by the platform thread: `context` (any object,
  echoed verbatim into the receipt), `progress.json` sent to outputs.uri during the run (`worker.ProgressSender`: each stage change, else at most every 10 s),
  and the receipt's `allocation` names a supplied table's URI, SHA-256 and the `allocation_version` requested (the platform passes the sha256).
  Then (platform thread): `RunConfig.sw_factors_replace` (`--sw-factors-replace`): the supplied factor table is the WHOLE table, no built-in row used
  (`statewide_allocation.set_user_factors(table, replace=True)`), so a pinned allocation version is exactly that table; receipt `allocation.mode`
  replace / merge. A statewide program the pinned table lacks is not allocated (the loader warns).
- 0.1.76 (2026-10-30, phase 0 of the CEDARS platform build plan): the record cap. `RunConfig.max_records` (2,000,000 =
  `preflight.MAX_RECORDS`; `--max-records`; 0 = no cap): `preflight.check_inputs(max_records=)` counts the rows first and refuses a larger job with the
  single error `too_many_records` (`too_many_records_message`), nothing else checked; run_job does not split such a job; a CET replica refuses it in
  `cet_versions/job._check_record_cap` (ValueError, same message). tests/test_record_cap.py.
- 0.1.75 (2026-10-29, Jake: "CEDARS is always assuming SCE for programs with SW PA in the CET, but SCE is not all of the programs' lead. SCE has
  historically been the largest funder"): a CEDARS upload's statewide ProgramCost rows (PA SW) are costed as SCE's (`cet_versions/job.cet_programs`,
  logged), as CEDARS passes them; a job in CET's input form (Measure PA column) is priced as given. Found by running the two 10k jobs on the published
  CET 25.1 (CET_UI 122716 IOU-only, 122714 with 8,927 statewide records; CET's echoed ProgramCost had the 72 SW rows as SCE): the replica on the raw
  uploads now equals CET's outputs in all 180 exported columns of all 10,000 records of each, to 1e-9 (before: 31 program-cost columns differed on the
  statewide records). Then CET_UI 122738 (35 records under MCE / BAY / SCR / SDRN / SW / PGE programs): CEDARS passes EVERY record's IOU_AC_Territory as
  its PA (CCA / REN records priced at their IOU's rates) and EVERY non-IOU ProgramCost PA as SCE (`job.IOUS`; PGE kept), so cet_inputs takes the
  territory for all records and cet_programs maps any non-IOU PA. tests/test_engine.py: the C3 upload equals RunCET on the SW -> SCE program table, and RunCET's own outputs off the statewide records.
  Then (Jake: "every ProgramCost row whose PA doesn't have settings defined is priced as SCE ... if we define discount rates for BayREN etc in the
  future they will use their own setting"): cet_programs maps a PA to SCE only when it has no E3Settings row at the run's Version (`job.settings_pas`,
  the PAs `inputs.settings` selects; called after the tables are read, in run_job and `recet cet-version run`), not by a list of IOUs. Same result on
  25.1's current Versions (IOUs + PAC; all three CET_UI jobs still 180 / 180); on Versions up to 2022 a CCA keeps its PA and own rates.
- 0.1.74 (2026-10-29, Jake: "make the replicas more memory efficient. Someone could try to run 1M rows thru the replicas too"): a replica prices a job in
  parts, `RunConfig.replica_part_size` (10,000; `--replica-part-size`; 0 = whole; Jake chose a setting of its own rather than `chunk_size`'s 50,000: a
  200k job on 25.1 peaks at 1.2 GB with 10,000, 4.2 GB with 50,000, same time). `cet_versions.price` runs two passes: pass 1 prices each part's benefits and
  adds up the program sums (`calc_ce.program_sums` / `calc_ce_2021.program_sums`: positive benefits and claim count per PrgID; `calc_savings.program_sums`:
  the savings weights' totals), spilling the benefits to parquet; pass 2 finishes each part with the whole job's sums (costs, bills, ratios, savings,
  emissions, CalcCost) and yields it. `run` is `price` over a DataFrame (parts by CET_ID, every row of a CET_ID in one part, output in CET_ID order).
  `cet_versions/parts.py`: Measure.csv split once (delimited.split_file), scanned for the table keys, First Year, repeated CEInputIDs (priced together in
  a last part) and ACCVersion; job.run_job and `recet cet-version run` write Saved*, measure-level, summary, key metrics and Results sums part by part
  (one-part jobs exactly as before). Tables: the avoided-cost parquet is read row group by row group, key columns first (dictionary-encoded), the whole
  group only if a row matches, single-threaded, ID / ACKey skipped, also filtered on climate zone; max Qac from the row-group statistics; Arrow's pool
  released after. Pricing: the quarterly joins carry only the columns they use; the rebased sources are built once per run (`QuarterlyTables.cached`);
  `sql.dec_pow` computes each distinct (rate, n) once; emissions' NULL-row test checks the distinct CET_IDs (pandas' Arrow-string isin over millions
  of rows was 45% of the time). Measured on the laptop, 25.1 (its 23.3M-row 2026 table), C3 rows repeated: 20k measures 4.8 GB / 25 s -> 0.6 GB / 8 s;
  1,000,000 measures 1.32 GB peak / 435 s (`cet-version run`), 1.37 GB / 427 s (`recet run --engine cet-25.1`, every output file). One part: outputs
  bit-identical to 0.1.73; in parts: equal to rounding (5e-16, the program sums' order). Also: a CEInputID on two rows no longer stops the measure-level
  table (each row shows its CET_ID's outputs). tests: every reference run priced 7 measures at a time, the CLI and a run in parts, a repeated CEInputID.
- 0.1.73 (2026-10-29): a replica run takes a CEDARS upload's Measure.csv (the first server run of the 10k job failed: `'DataFrame' object has no attribute
  'PA'`). `cet_versions/job.cet_inputs` builds CET's input table as the reference runs did (CEDARS-Research `poc/cet_reference_jobs.py`): PA = the program's
  ProgramCost PA (else the PrgID prefix), a statewide record's = its IOU_AC_Territory (with a note: CEDARS does not pass SW to CET), FuelID -> FuelType;
  a file that has CET's PA column is used as it is. tests/test_engine.py prices the C3 job in upload form equal to RunCET.
- 0.1.72 (2026-10-29, Jake: enable the prior CET releases as an engine choice in ReCET calculations): the calculation engine. `RunConfig.engine` ("" / "recet" = ReCET, "cet-<release>" =
  a replica), CLI `--engine`, New run's Calculation engine select (with "Which ACCs each engine has"; replica-only ACCs in their own optgroup). `jobs.run_job`
  hands a replica to `cet_versions/job.run_job`, which writes the release's Saved* tables and a measure-level file in ReCET's layout (`measure_level`: inputs,
  Saved* columns under ReCET's names via `cet_outputs_to_recet`, Prg_ columns), the summary and group sums, so Results / Compare work across engines.
  run_settings.json has an `engine` block (`engine_record`); run page and Compare show it (`Ctx.engine_label`). `job.REFUSED`: a replica refuses supplied
  ACC / profile files, statewide allocation, components, 8,760, a second ACC, filing checks and Check inputs only (a filing accepts only ReCET's release);
  the web drops server run_defaults in REFUSED for replicas. File inputs are 24 px tall (axe target-size with every details open; New run, run, Results and Compare clean in both schemes). Replica runs need the parquet export in `<reference folder>/cet_versions/`. tests/test_engine.py.
- 0.1.71 (2026-10-29): `cet_versions.QuarterlyTables.from_release` reads an avoided-cost parquet in 1M-row batches and keeps only the job's PA / end-use
  rows before it becomes a DataFrame (the largest quarter is read from the Qac column alone). The first real 25.1 run on the laptop ran out of memory
  (17.3 GB) loading the whole 23.3M-row 2026 electric table; C3 needs about 1,100 rows. 24.3 (2022 ACC) and 25.0 (2024 ACC) already matched RunCET on the full export.
- 0.1.70 (2026-10-29, Jake; 0.1.69 is the prior-CET-releases release): the screen-reader pass. `tests/screenreader` is an NVDA walk-through of the web
  app (Guidepup 0.36 + Playwright, Windows only, not part of pytest): `serve_a11y.py` serves this checkout on a throwaway state, `recet.nvda.spec.ts` drives
  NVDA and Chrome through sign in, Runs, New run, a run, Results and Edit inputs and writes what NVDA said after each key to `results/<flow>.json` (ignored
  by git). Guidepup finds the browser with Alt+Esc and failed on a busy desktop; `focusWindow.ps1` raises Chrome by its title first, and the title match
  ignores spaces (NVDA says "Re CET"). A locked PC fails every run. Fixes from NVDA 2026.2's transcripts: Run / Results / Compare cards get a visually
  hidden h2 each (only the h1 was a heading); Validate inputs keeps the focus while busy (aria-disabled, not disabled); its result and the row-filter count
  (500 ms after typing pauses) are spoken through one page-wide `#announcer` (base.html; `window.recetAnnounce` in app.js clears it and sets the text 150 ms
  later: NVDA spoke neither as a role=status beside the control, nor a result that replaced "Saving…" at once); New run's ACC select is described by the
  help box's title, not its whole table, and Priced for is named by its label only. The value-list pager hands the focus over when its button disables
  itself. Never disable the focused control; announce through `recetAnnounce`, not a new live region. Edit inputs grid (`edit.js cellFocus`): it is one
  tab stop and the focus sits on the active cell (roving tabindex 0; the scroll box gets -1 while a cell is drawn and hands the focus on), so NVDA
  switches to focus mode by itself and reads each cell with its column and problem; Tab / Shift+Tab leave the grid (Tabulator's Tab moved to the next
  cell: a keyboard trap, 2.1.2), an open editor still moves on with Tab. Moving a cell's tabindex blurs it, so `toCell` notes the focus first. The help line
  is no longer a live region (NVDA read the whole description before every cell); it sits just before the grid. NVDA keeps Escape (edits end with Enter
  or Tab). Guidepup's default capture keeps only the first phrase after a key: the spec sets `nvdaStartOptions: { capture: true }`.
- 0.1.69 (2026-10-29, Jake; plan and evidence in CEDARS-Research `notes/cet_prior_versions.md`): prior CET releases as exact replicas. `recet/cet_versions`
  prices a job as RunCET of CET 21.0, 22.1, 24.1, 24.2, 24.3, 25.0 or 25.1 does, on that release's own quarterly tables, CET's errors included (Jake: "exact
  replicas, labelled"; a deliberate exception to "ReCET does not copy CET errors", for evaluation and history only; ReCET's own engine is untouched and
  shares no code with it). `releases.Release` holds each release's switches; `calc_ce` (22.1+), `calc_ce_2021`, `calc_savings`, `calc_emissions`,
  `calc_cost` port the SQL; `sql.py` copies SQL Server's arithmetic (NULLs, decimal(18,6) POWER rounded to 6 places, 1.000/n, UNION, collation keys that
  ignore case and trailing spaces but not line breaks, positional column lists). Accepted only at 1e-9 on every column of every measure:
  `tests/test_cet_versions.py` over 19 reference runs in `tests/data/cet_versions/` (10 MB, built by CEDARS-Research `poc/cet_version_fixtures.py`).
  Every copied error is marked "CET error kept" and listed in CALCULATIONS C20. Real runs: `recet cet-version run --release R --acc YEAR`, small tables
  shipped in `data/cet_versions/<release>/`, large ones from the parquet export at `<reference folder>/cet_versions/` (`QuarterlyTables.from_release`,
  filtered to the job's PAs and end uses). No web page yet (phase 4).
- 0.1.68 (2026-10-29, Jake; WCAG 2.2 AA audit rows 1, 2, 15, 16: the Edit inputs grid; 0.1.67 is the rest of the pages): `edit.js fixRoles` repairs
  Tabulator 6.3.1's grid roles on tableBuilt (header contents and body table = presentation, the scroll box = the body rowgroup, grid aria-label); the help
  line (`#help`, aria-live, focusable) follows the active cell on arrow keys as well as clicks and leads with the cell's problems (`showHelp(t, col, cellEl)`,
  repeated text not re-announced); flagged cells carry a corner symbol (x stops the run, ! warning) and no-effect headings are italic (not colour alone);
  `:focus-visible` rings on cells, the scroll box and the header; Measure / ProgramCost tabs follow the ARIA tabs pattern (arrows, roving tabindex; the grid's
  redraw takes the focus, so the tab takes it back for 0.5 s); "Show this cell" focuses the cell (`goTo` no longer waits on Tabulator's scroll promises,
  which did not settle for a row already in view, so its flash never ran); the Validate inputs log is a focusable region. Left: column widths change only
  by dragging (2.5.7; the text stays readable in the editor and help line). axe-core 4.10.2: Edit inputs clean in both schemes.
- 0.1.67 (2026-10-29, Jake; WCAG 2.2 AA audit of 0.1.64, all gaps outside the Edit inputs grid; 0.1.66 is the SCT-off PR): `--control` is the border of
  fields and buttons (3:1 in both schemes; `--line` is decoration only), `color-scheme: light dark`, `:focus-visible` ring, skip link (`main#main`), `.sr-only`.
  Results / Compare filters are sent by an Apply button, never on change (3.2.2; `select[data-view]` drops the unsaved columns when the view changes). Run page
  and runs list announce status changes in `#run-announce` / `#runs-announce` and reload at a run's end only when nothing has the focus (`reloadWhenIdle`).
  Help that was only a tooltip is on the page: "What these numbers are" (`tile_help` macro), "Column definitions", Priced for / Check inputs only / why Edit
  inputs and rerun is off. Sortable headings hold a `.sort-btn` button; `<p class="alert">` has role=alert and takes the focus on load; Docs `<pre>` / `<table>`
  get tabindex=0 (app.doc), the ARCHITECTURE diagrams `accTitle` / `accDescr`; admin, audit and value-list tables scroll in `.hscroll` at 320 px. Checked with
  axe-core 4.10.2 on every page in both schemes: only the Tabulator grid still fails.
- 0.1.66 (2026-10-29; 0.1.65 is the OpenBCA PR): the step 0 server checks (CEDARS-Research TIER2_PLAN) found two small things. A run with SCT off
  logged a pandas PerformanceWarning per part: `run_poc` blanked the societal columns one by one (fragmenting the frame, which `assemble_measure_level`'s
  reset_index then warned about); now one `assign(...).copy()`. tests/test_run.py and test_water.py pass with `-W error::pandas.errors.PerformanceWarning`.
  And SCT is about 15% of a run, not "about two thirds" (server, 1M: 392 s with, 334 s without; pricing 190 -> 133 s): New run's label, WEB_GUIDE, jobs.py.
- 0.1.65 (2026-10-28, Jake; 0.1.58-0.1.64 are the stack of PRs #45 and #47-#52; scope: the scope document "OpenBCA module for ReCET: scope"): step 1 of the OpenBCA module.
  `recet openbca run|compare` (`recet/openbca/run.py`) runs OpenBCA's own engine (its Integrated pathway: the SQLmesh projects on DuckDB, unchanged) on a
  Program Input + Configuration workbook. ReCET never imports SQLmesh/DuckDB: RECET_OPENBCA_HOME names a pinned checkout (a release tag, `uv sync` done;
  RECET_OPENBCA_PYTHON overrides its .venv), each run copies its config/core/excel_input_parsing into `<run>/openbca/` with the workbooks under OpenBCA's
  fixed names, and `openbca/engine.py` runs in OpenBCA's interpreter, exporting OpenBCA's own outputs (results_summary_by_id, jst_ratio, the five
  validation views) as they stand: nothing recomputed on them (Jake). C1 (v1.0.4 demo, 58 measures): every one of OpenBCA's tables equal to its own
  `model_runners.py` run; 50.6 s, 1.81 GiB peak. Scale (demo measures copied, 4 cores): 580 measures 207 s, 6.2 GiB, 16 GB of DuckDB spill
  (final_value_calculations_ts); 1,160+ ran out of ~28 GB disk. So (Jake, 2026-10-28) OpenBCA is tested on the laptop from the command line only: no web
  page, no server, no performance comparisons (C5 cut); results comparisons only, on a sample (C4 = ~50 measures of the 2028 PG&E job). Step 2 (C2): `openbca/ca_config.py` builds California's
  jurisdiction tables from an ACC file (hourly total_avoided_cost / 1000 per IOU + climate zone, subset "PG&E CZ12"; TRC = "CA TRC", PAC = "USI";
  inflation 0, quarterly discounting, line losses 0) and `run --jurisdiction <folder>` stages replacement parser models that read them (a stub
  Configuration supplies the CUSTOM 1-5 names); `openbca/workbook.py` writes a Program Input. OpenBCA rounds every avoided cost to $0.001/kWh (its
  `::NUMERIC` cast is DECIMAL(18,3); up to 0.03% on annual sums), left as is; C2 on the 2024 ACC equals the ACC rounded that way within one rounding step.
  Step 3: `openbca/translate.py` sends a CET job to OpenBCA on ReCET's own pricing inputs (the route's resolved, ACC-aligned 8,760 per load shape; the
  route's get_acc_series per subset "PGE CZ13", nearest ACC year beyond the file; Unit Quantity x NTG x savings = AC_Net_kWh_ScaledProfile_1st_Baseline;
  rate = 4 x DiscountRateQtr; incentives = rebate + to-others + DI; measure cost = CET's nominal one; ProgramCost's ten fields -> Program Admin Costs), set
  up from the run's RunConfig (`jobs.prepare`), and flags each measure's known differences (`VALUE_DIFFERENCES`: fractional_eul, ntg_cost, dual_baseline,
  excess_incentive, unpriced; plus start_quarter, fractional_units, water, other). `recet openbca compare-recet` (compare_job) runs ReCET and OpenBCA (TRC
  as "CA TRC", PAC as "USI") and writes compare_<test>.csv and summary.csv. OpenBCA discounts from each measure's own start quarter (CalcCE from Q1 of
  the First Year) and leaves upfront costs undiscounted, so a measure's benefits and costs are both higher by (1 + r/4)^quarters; compare after that
  factor. Results 2026-10-28 (2024 ACC, records from the 2028 consolidated job): C3, 20 matched records: electric within 1.7e-4 (the $0.001/kWh
  rounding), costs equal, jst_ratio 0.119238 / 0.147843 vs ReCET on the same terms 0.119238 / 0.147844; C4, a 50-measure sample: 47 within 5e-5
  after the start-quarter factor, the other 3 are a fractional EUL (+9.4%), a dual baseline (x2.29) and an excess incentive (TRC cost x0.15).
  Gas (Jake, same day): each gas profile (gas_savings_profiles.get_shape) goes as a monthly Natural Gas load shape and each (IOU, gas sector, profile)
  route's get_years_for_measure TRC series (clamped to the gas ACC's years) as stream `ca_config.GAS_STREAM` in $/MMBtu (x10), savings in MMBtu; OpenBCA
  has one subset per measure, so a gas measure's is "<elec subset> | G<n>"; one NTG per measure (NTGRkWh, NTGRTherm when no kWh), each fuel's savings
  divided by it so the product is ReCET's priced quantity. C3 gas, 13 matched records (12 dual fuel, PGE/SCE/SCG/SDGE, Annual and Winter Only):
  gas within 6e-6 per measure, jst_ratio 1.370003 / 1.382122 vs 1.369957 / 1.382075. C4 with gas: 20 of 21 gas measures within 3e-6 after the
  start-quarter factor (the fractional EUL one x1.058); jst 0.666 / 1.119 vs 0.655 / 1.078 on the same terms (start quarters and the 3 differences).
  Same PR: run_poc.run_gas_benefit crashed under pandas 3 on a job whose gas profiles are named but none has gas savings (an empty str Series sums to "").
- 0.1.64 (2026-10-28, Jake): the data dictionary's attributes. `field_docs.table(columns, acc=)` adds
  `recet/field_attributes.py`'s unit, source, version, cost_tests, time_basis, aggregation, rounding, years_in_use to every run's `field_definitions`
  (OUTPUT_FIELDS 2.11). Rules on the column name and the documented "Unit:" text, not a registry; `BENEFIT_OF` / `COST_OF` must follow
  `cost_tests.compute_cost_tests` (tests/test_field_attributes.py adds them up to each test's Ben / CostNoAdmin). The research repo's field dictionary
  workbook does not carry them yet.
- 0.1.63 (2026-10-28, Jake): compare any two runs and share a run. `results_view.compare(a, b, level, keys, pa, years)`
  (`<key>__a/__b/__diff/__pct`, groups matched on their id, a group in one run only blank for the other; `COMPARE_LEVELS` has no measure level); web
  `/runs/{id}/compare?with=<id>` and `compare.csv`, offered on a finished run's page for the user's own and shared finished runs. Sharing: table
  `run_shares`; `Ctx.run_for` lets a user a run is shared with read it (pages, results, files, compare, rerun as their own run), and `owner=True` (Stop,
  Delete, share / unshare) keeps the rest with the owner or an admin. Runs list: "Shared with you". Audit `run shared` / `run unshared`. tests/test_share_compare.py.
- 0.1.62 (2026-10-28, Jake): run emails. `recet/web/notify.py`: when a run ends, `Runner._finish` starts a thread that
  emails the owner (finished or failed; not a stopped run or a passing input check) through RECET_WEB_SMTP_* (none set = no email; docker-compose passes
  them from the server's .env), with headline totals from run_settings.json and the RECET_WEB_BASE_URL link. Account page: "Email me when a run finishes
  or fails" (user_settings `notify_runs`, on by default). Audit `run email sent` / `run email failed`. ARCHITECTURE 8.6; tests/test_notify.py.
- 0.1.61 (2026-10-28, Jake): the combined 8,760 by climate zone. `profile8760.portfolio_profile` adds
  `net_kwh_<Y>_CZ<zone>` (`zone_label`: the filed AC_Climate_Zone, CZ prepended to a bare number), `combine_profiles` adds them up over parts, and
  `profile8760.peaks` writes `portfolio_8760_peaks_<tag>` (per year: portfolio, each PA, each zone; own peak, largest added load, kWh and share at the
  portfolio's peak hour). The peak is the max net-savings hour, not a DEER peak-period definition. tests/test_profile_zones.py.
- 0.1.60 (2026-10-28, Jake): results by program year. The portfolio summary has a `program year` group (Used_Year;
  `SummaryParts.GROUPS`, which summarize now shares). Results: group-sum key `_year` (CUBE_VERSION 2, so kept sums are rebuilt), a Program year level, and
  `years` (a list; empty = every year) on RunResults.table / count / measure_level_allowed and results_view.table / filter_pa; web `?years=2028&years=2029`
  (checkboxes under Program years, also on results.csv), window: a Program years menu. `year_of` falls back to ClaimYearQuarter for old runs.
- 0.1.59 (2026-10-28, Jake): PrgIDs that do not line up between Measure.csv and ProgramCost.csv no longer stop the run (CET stops
  it; C17 item 11). `run_poc.load_job` no longer raises; `preflight._program_alignment` warns `measures_without_program_costs` (priced with no program costs,
  CreditedPA blank) and `program_costs_without_measures` (with the nominal dollars no cost test includes), in one piece and in parts. A load ValueError is now
  `inputs_unreadable` (it was mislabelled program_alignment). tests/test_program_alignment.py: the result equals the aligned job with those costs at 0.
- 0.1.58 (2026-10-28, Jake): statewide allocation reconciles. `statewide_allocation._allocate`'s report carries
  `reconciliation` (per Year, SW PrgID, allocated field: the total before allocation and over each IOU's produced rows; Measure fields as NumUnits x field),
  `statewide_allocation.reconciliation(files, programcost)` adds them over a job's file or parts, and `jobs.write_reconciliation` writes
  `statewide_reconciliation_<tag>` after preflight (OUTPUT_FIELDS 2.13) with a log note per field that does not reconcile (factors not summing to 1, usually
  a fuel whose factors are all 0). tests/test_statewide_reconciliation.py prices a job both ways: benefits add up wherever the inputs do. ARCHITECTURE 1.3
  marks the cost-tests-as-configuration requirement partly met (tests are code).
- 0.1.57 (2026-10-28, Jake): an RUL_Yrs equal to EUL_Yrs is no RUL, as CalcCE's InputMeasurevw has it (`CASE WHEN RUL >= EUL THEN 0 ELSE RUL END`):
  `engine.rul_in_use` in the electric / gas / water lifetime values, bill impacts and participant cost (grouped and per measure) and in
  `tests/reference_calc.py`. Before, a fractional life blended the 2nd baseline into its last part-quarter / year, and the participant cost took the
  2nd-baseline cost plus the deferred difference; emissions, the combined 8,760 and the savings already treated it as single-baseline (the savings give the
  same values either way). test_calcs' EX4 is such a measure. Same release: a docs audit (stale names and formulas after 0.1.50-0.1.56).
- 0.1.56 (2026-10-28; made 2026-10-27 for 0.1.52 but released later): default `chunk_size` 50,000 (was 20,000), as the web server
  already ran; about 1 GiB peak at 1M on the server. Diagrams use SVG text labels (`htmlLabels: false` in each diagram's front matter, for GitHub,
  and in docs.js): HTML labels sit in a foreignObject that clips any text wider than Mermaid measured (e.g. a font that loads after measuring).
  No `<b>` in labels (it prints literally as SVG text).
- 0.1.55 (2026-10-28, Jake; plan and workbook in CEDARS-Review `deliverables/recet_renaming/`): the calculation code uses the input and output field names.
  The loader (`data_loading._derive_fields`) keeps the Measure fields under their own names (no `num_units`, `ntgr_kwh`, `shape_key` ... aliases) and names
  each derived value for the output it is written as (`Used_Year`, `AC_Net_kWh_1st_Baseline`, `Fuel_Sub_Flag`) or `Used_<field>` (`Used_UnitkWh1stBaseline`:
  a kWh-per-unit profile's own annual kWh, flagged by the new output `Scaled_Profile_Flag`). Measure side `PA` is now `IOU_AC_Territory`; result frames are
  keyed by `CEInputID`. Rules for new code: never put a non-input value under an input's name (NTG + MEBens is `NTGRkWh_plus_MEBens`; market effects are a
  factor applied when a pricer's `Priced_Quantity_1st/2nd_Baseline` / `Billed_*` columns are filled, never a rewrite of `AC_Net_*`); the profile multiplier is
  `AC_Net_kWh_ScaledProfile_*_Baseline` (= `AC_Net_kWh_*_Baseline` except on a kWh-per-unit profile). Outputs renamed (old names still accepted in templates and
  views): `AC_kWh_*` / `AC_Therms_*` -> `AC_Net_kWh_*` / `AC_Net_Therms_*`, the four `*_sct` participant PVs -> `*_SCT`. Pricing result: `HourlyPricingResult`
  (`values` with `LifetimeValuePV` grouped / `QuarterValuePV` per measure, `unpriced_ids`, `route`); the first proof of concept's batching fields and the
  fallback-shape / portfolio paths are gone. Preflight: every CET NotEmpty numeric field is required (`blank_required_value`; the loader no longer fills NTG / IR /
  RR / costs), negative EUL/RUL (`negative_life`) and RUL > EUL (`rul_above_eul`) are errors, RUL = EUL a warning; `blank_second_baseline` is gone. The 0.25-year
  EUL floor is gone (CalcCE has none). Checked: all eight real jobs of `before_after.py` (2028-2031 consolidated, 2028 allocated with 5% ME and components, 2029 on
  the 2026 ACC, SWWH025 in parts, CET 121841) give every output identical to 0.1.54 (1e-9), the only new column `Scaled_Profile_Flag`.
- 0.1.54 (2026-10-28, Jake): output templates are built with a two-list field picker (web Templates page: `static/app.js` over a JSON catalog in the
  page, the textarea kept as the submitted value and the paste box; window: `gui_templates.py`, replacing the text box). Left list: Show = all / input
  fields / program fields (Prg_*) / output fields / one OUTPUT_FIELDS group (`output_templates.KINDS`, `kind()`), search over names and definitions;
  right list in file order with Top / Up / Down / Bottom. A saved default template starts new runs: web `user_settings` table (key
  `default_output_template`; a fresh New run page preselects it, a rerun keeps its own), window config key `default_output_template` (applied at
  startup over the restored last-run template once a default is set). Skipped 0.1.53 (the ratio-numerators change used it).
- 0.1.53 (2026-10-27, Jake): every ratio has its numerator as its own column, just before its ratios: `TRCBen` (B + TaxCredits), `PACBen` (B), `RIMBen`
  (B + bill increases), `SCBBen` / `SCHBen` (the _SB / _SH benefits + OtherBen); PCT already had `PCTBen`. So `<test>Ratio = <test>Ben / <test>Cost` and
  `<test>RatioNoAdmin = <test>Ben / <test>CostNoAdmin` from two columns of one file (0 when the cost is 0). The portfolio summary, Results group sums and
  two-version comparison carry them too; `outputs._numerators` reads the `<test>Ben` totals, falling back to their parts for files written before 0.1.53.
  Statewide allocation: Weighted Factor, like the costs. Column order changed: SCBBen, SCBRatio, SCBRatioNoAdmin, SCHBen, SCHRatio, SCHRatioNoAdmin.
- 0.1.52 (2026-10-27, Jake): `docs/ARCHITECTURE.md` (requirements, layers, every module, run flow, data, web deployment and security, performance
  design; its module map and web settings table are checked by tests). The web Docs pages draw ```mermaid blocks: Mermaid 11.4.1 is vendored in
  `web/static/vendor/mermaid/` (npm tarball, integrity checked; the CSP allows only same-origin scripts, so never load it from a CDN) and `static/docs.js`
  turns `code.language-mermaid` into diagrams; app.doc loads them only on a page that has one. The desktop window shows the Mermaid source as text.
- 0.1.51 (2026-10-27): `key_metrics.sums` grouped on the key columns first and builds the "PrgID - name" label only for the groups; it built it row by row
  (`apply(axis=1)`), 0.9 s of every 50,000-row part (0.047 s now, same table). The 0.1.50 server run's pass 2 took 109 s against 0.1.43's 57 s because of it.
- 0.1.50 (2026-10-27, Jake's field dictionary, CEDARS-Research `deliverables/recet_field_dictionary/ReCET_Field_Dictionary.xlsx`): output columns renamed and
  dropped, and the input / output definitions and units replaced by Jake's. `fieldnames.OUTPUT_RENAMES` (39: `POC_ACC` -> `Used_ACCVersion`, the kept `poc_`
  values -> `Used_Year`, `AC_kWh_1st_Baseline` ..., bills -> `LifecycleBill...`, emissions -> `FirstYear...` / `Lifecycle...` with PM10 -> `...ElecPM10`,
  `CreditedIOU` -> `CreditedPA`; two of Jake's names were typos, fixed with his OK) and `OUTPUT_REMOVED` (36 `poc_` restatements, `ProgramCosts`,
  `WeightedSavings`, `FilingValidation` / `FilingRules` / `ACCCheck`, which are now only in filing_validation and preflight). Renamed throughout the code, not
  just at write time; `outputs.DERIVED_OUTPUTS` lists the nine derived columns written (`AC_kWh_*_Baseline` = annual net kWh x IR x RR, which differs from
  `shape_scale` on a kWh-per-unit profile). Old names still work in output templates and saved Results views (`output_templates.current`,
  `results_view.current_keys`), a CET outputs file's own names are read as ReCET's (`fieldnames.cet_outputs_to_recet`), and the Results page still opens a
  run written before 0.1.50. The summary group "credited IOU" is now "credited PA". OUTPUT_FIELDS: section 1 entries carry Jake's descriptions (per-column
  "- `Col`: ..." lines where they differ, which `field_docs` reads); 1.17 / 1.18 moved to 2.10 / 2.9b; the rename table is in 2.1. INPUT_FIELDS: Jake's
  definitions, one row per field, with an "In ReCET:" note where ReCET's use differs (e.g. RateScheduleElec/Gas not used; CombustionType has no Res Furnace
  default, blank = gas NOx 0). `run_poc.program_share_totals(d)` no longer takes the measures; `outputs.restated_differs` and chunked's per-part raw re-read are gone.
- 0.1.49 (2026-10-27, Jake): the minimal input set. `templates.DESCRIPTIVE_MEASURE_COLUMNS` (MeasDescription, Sector: the
  preflight's required columns that editor.EFFECTS gives no effect, CEInputID aside; a test keeps them in step) may be left out: `templates.with_defaults`
  adds them blank in the loader, `outputs.read_raw` and preflight, which warns `missing_descriptive_column`; a missing calculation column
  (`preflight.CALCULATION_MEASURE_COLUMNS`) is still the `missing_columns` error, now saying it changes the results. `outputs.restated_differs` no longer
  needs the optional columns a derived field restates (a file without CombustionType crashed there before). ReCET does NOT take lifecycle savings (Jake,
  2026-10-27): inputs stay CET's per-unit annual gross values with NTG given separately. A file with only the calculation columns gives the same results
  as the full file (test).
- 0.1.48 (2026-10-27, Jake): output templates and the key-metrics summary. `RunConfig.output_template` (column list, in
  order) + `output_template_name`: `outputs.TableWriter(select=)` writes only those columns to the measure-level file; with a template the table always goes
  through parquet and the FULL table is kept in `_results/` (every format), so the Results tables, summary and key metrics see every column; a column the
  run did not produce is left out with a note (`writer.left_out`). `recet/output_templates.py`: `catalog()` (input columns, then OUTPUT_FIELDS section 1
  groups, with definitions), `BUILTIN` (Key results, Participant costs), `check`/`parse`/`read_file`, window templates in the config file
  (`output_templates` key); web: per-user table `output_templates`, page `/output-templates` (nav "Templates"; Add buttons in app.js), New run picker; CLI
  `--output-template NAME_OR_FILE`. `recet/field_docs.py` reads each column's definition from OUTPUT_FIELDS.md (#### entries' first paragraph, or a table
  row's second cell) or INPUT_FIELDS.md (echoed input columns), with the web Docs anchor (Python-Markdown toc slug). Every run writes
  `field_definitions_<tag>` (each column of the file: definition, documentation link) and `key_metrics_<tag>` (`recet/key_metrics.py`: Portfolio headline
  rows with definitions; top 10 programs, program sectors (Prg_PrimarySector) and end uses (UseCategory) by |share of TSB|, with TRC cost share and TRC/PAC
  ratios; a run in parts adds `key_metrics.sums` per part). A ratio whose cost is 0 is blank, as in the summary. The five ratio entries in OUTPUT_FIELDS
  got a definition sentence. Real 2028 job (5,518 measures, parts): key metrics equal the portfolio summary; the SW codes-and-standards programs carry 93% of TSB.
- 0.1.47 (2026-10-27, Jake): the ACC check. Run option `acc_purpose` ("Priced for": "" any filing, "claims", or a
  `versions.FILINGS` key, the filing name slugged, e.g. "2028-2035-application"; CLI `--priced-for`, window and New run). `versions.expected_accs(year,
  purpose)`: claims = the ACC of the year's final budget filing (claims_acc); a filing = its ACC within its years, none outside; any = the latest
  application covering the year and every filing after it (so 2028-2029: 2024/2026, 2030-2031: 2024/2026/2028; the 2024-2031 application's 2021 ACC no
  longer counts once the 2028-2035 application covers the year); None = not in the table (not checked). Each record's ACC = its ACCVersion, else the run's
  (`acc_year_of`: a built-in's ACC, or a four-digit new label). Preflight warns `acc_not_for_program_year` per (ACC, program year), cells on ACCVersion when the
  record names it, else ClaimYearQuarter; `PreflightReport.acc_check` (counts by ACC version and program year, added up over parts) goes to preflight.json, the
  "ACC check" stat, `run_settings.json` `acc_check`, and a line on the web run page's input check. Measure-level column `ACCCheck` (ok / not for this program
  year / not checked) after the Prg_ columns (OUTPUT_FIELDS 1.18). Never stops a run. Real 2030 PG&E job on the 2024 ACC: claims 5,100 of 5,100 flagged,
  2028-2035 application 0, any filing 0.
- 0.1.46 (2026-10-26, Jake): web usability pass (the plan is CEDARS-Research `UI_UPDATE_PLAN.md`). Edit inputs: one verdict line at the top of the check
  panel combines the cell checks (every save) with the latest Validate inputs result, which never says "the run can start" once the tables changed; the cell
  list is in the panel (was below the grid); Run these inputs shows the first blocking cell. Run page: Input check card from preflight.json
  (`app.check_summary`; UNPRICED_CODES listed first), portfolio tiles from the group sums (`Ctx.headline`), one settings line (`settings_summary`, from
  config.json), deletion date, log folded once ended. "Rerun with different settings" = `/runs/new?from=<run>`: the run's job files are hard-linked
  (`edit_api.link_or_copy`) into the new run (`input_mode=from_run`), its supplied files kept unless unticked; Edit inputs and rerun is disabled above
  editor.MAX_EDIT_ROWS (size from eta). A blank run name becomes "<file stem> · <ACC> ACC" (a rerun: "<name> (rerun) · ..."); drafts from a run are dated.
  Runs list: expired hidden (`?expired=1`), measures from `eta.known_size` (never counts a file on a page view), run time, deletion date; live rows updated
  from `/runs/live` (the page used to reload, and in fact never did: runs.html did not load app.js). New run: sections Pricing / Outputs / CEDARS filing checks,
  Check inputs only is a submit button named preflight_only (app.js copies the pressed button into a hidden field: a disabled submitter is not sent), XHR
  upload with a percentage. Results: tiles, TSB-by-sector bars, Portfolio level first, sortable / filterable tables (app.js, numbers sort by data-v),
  column picker at the top in `results_view.GROUP_ORDER` groups with `display_label` names (display only: CSV downloads keep Column.label). The kept results
  parquet's folder (outputs.RESULTS_DIR) is no longer offered as a comparison sub-run (it showed a "_results" tab on CSV runs). Docs home = `docs/WEB_GUIDE.md`,
  documents named by title (`app.DOC_TITLES`). `[hidden]` is display:none !important (a styled button ignored the attribute). Same PR: the web pages name
  ACCs "2026 ACC" and New run's "Which ACC applies to my filing?" box shows `versions.BUDGET_FILING_ACC` and `claims_acc()` (see the ACC rule above).
  Also (Jake): preflight `Issue.impact` totals the first-year net kWh / therms of a finding's records (`no_electric_profile`, `loose_profile_match`: shape_scale;
  `no_gas_profile`: annual_net_therms_1st), added up across parts, shown in preflight.txt, preflight.json, the Findings sheet (two columns) and the web pages.
  `loose_profile_match` now names its records (cells on AC_Elec_Target_Sector, examples "end use | IOU | sector") and so does `kwh_per_unit_profile`: every
  finding about records names its cells; the ones without cells are about the whole file or set-up (missing file / columns, delimiter, unreadable ACC or
  ProgramCost, no profile library, unknown run parameters, rules not checked). On the 2028 job: 4 loose matches (102,136 kWh); 36 measures with no gas profile
  carry -26,024 therms (gas increases, so their gas supply cost is left out).
- 0.1.45 (2026-10-26, Jake; 0.1.44 is the queue-estimate PR): CEDARS filing checks in pass 2. The first server runs with them (0.1.43, 1M, csv.zip)
  took 468 s (claims) and 483 s (budget filing) against 425 s without: preflight +7-8 s as expected, but assembly 57 -> 91 / 108 s, because
  `attach_filing` rebuilt dicts from all 139,612 flagged records and copied the 344-column part, in every part (~1 s a part on the laptop). Now
  `outputs.filing_lookup` indexes them once per run and `attach_filing` reindexes each part against it, in place (0.08 s a part). `progress.plan`
  takes `filing` and adds FILING_PREFLIGHT_SECONDS (8) to preflight (the queue estimate too: eta.size keeps `filing`). Peak memory on those server runs: 1.101 / 1.095 GiB with checks, 1.028 without.
  Laptop 1M after the fix, same sitting: 189 s without checks, 195 s with claims checks (preflight 33 -> 36 s, assembly 22 -> 24 s).
- 0.1.44 (2026-10-26, Jake): queued runs show when they should start and finish (`recet/web/eta.py`). A run's size (measure rows; workbook
  Measure sheet) is counted when it is queued and kept as `estimate.json`; its time = 10 s + the progress weights' seconds per 1M (format, SCT, emissions;
  x2 for a comparison; preflight-only = the input-check stages) x measures / 1M, times a calibration = median actual/estimate over the last 10 finished
  full runs of >= 20,000 measures (only runs with a kept estimate.json; clamped 0.25-4). `queue` walks the queue in claim order (input checks first) over
  `workers` slots, each free when its running run's live time left runs out (else its estimate less its elapsed time). Shown on the run page (and its
  poll, `wait`) and the runs list: "starts in about 6 min, done in about 13 min (estimated)".
- 0.1.43 (2026-10-26, Jake; 0.1.41 / 0.1.42 are the progress-estimate and filing-checks PRs): run downloads. Every run writes `preflight_findings.xlsx`
  (`PreflightReport.write_xlsx`, `jobs.write_findings`): Summary, Findings (errors first) and Cells (file, line = data row + 2, record ID, column; IDs read
  from one column of the file only when a finding points at it: 2 s at 1M on the laptop). The web run page's Files list hides `preflight.txt` and
  `preflight.json` (still written: the runner finds a failed run's folder by preflight.txt, the Validate inputs panel reads the JSON), and adds `run_log.txt`
  (the run's log.txt, route `/runs/{id}/run_log.txt`) and `inputs.zip`. Download everything carries `run_log.txt` (was `log.txt`).
- 0.1.42 (2026-10-26, Jake; 0.1.41 is the progress-estimate PR): CEDARS filing checks (Tier 2 item 9).
  `recet/filing_rules.py` reads CEDARS' own source-of-truth files, shipped unchanged in `data/cet_rules/<set>_<effective date>/` (claims_2026-03-12 from
  /cet_ui/spec/, budget_filing_2026-03-11 from /filings/spec/; re-downloaded 2026-10-26, the claims files unchanged, the budget-filing spec newer than the
  copy in the research repo): validation_rules (reject), warning_rules (warning) and the spec's field constraints (NotEmpty, CedarsValueList, CedarsNumRange,
  GreaterThanOrEqualTo, nvarchar length, numeric, bit, CedarsYearQuarter, StartsWith, a two-column primary key). 215 / 221 rules. IDs are content hashes
  (V/W/S + 6 hex), the same in both sets for a shared rule. `RunConfig.filing_validation` ("" | claims | budget_filing) + `filing_year` (CLI, window, New run,
  reruns, Edit inputs' Validate inputs): preflight adds `cet_reject` / `cet_warning` issues with cells, `cet_rule_not_checked` notes, the
  `CET filing validation` stat, `PreflightReport.filing` (failing records) and `.filing_rules`; the run writes `filing_validation_<tag>` and the
  measure-level columns FilingValidation (pass/warning/reject) and FilingRules. Nothing is blocked. `outside_cet_range` is skipped when the rules are on.
  Choices (CEDARS' code is not published): a blank makes a comparison unknown (condition false, test fails), text case-insensitive, value lists by claim
  year, AvoidedCostCombo checked against the profile library (exact end use + IOU + sector; not checked without it), UploadPA-YYYY a plain prefix (CEDARS
  accepted "PGE-2028Q4-..."; a split-on-dash version gave 703 false rejects). Messages follow the one CEDARS wording seen. Found while building: the spec-line
  regex dropped every nvarchar line (`\b` after ")"), caught by a test that counts the spec's constraints; tests also give every rule a passing and a
  failing record. Checked on the 1M job (PG&E's accepted 2028-2031 filings): 0 measures rejected under either set, 139,612 with warnings (the
  UnitMeaCost1stBaseline = 0 warning is the one CEDARS' own upload showed); budget filing rejects 282 ProgramCost rows because the job spans four years.
  Cost at 1M, laptop, warm: preflight 28.6-30.1 s -> 38.0 s.
- 0.1.41 (2026-10-26, Jake): progress estimate. Replaying `progress.fraction` over the 2026-10-26 server log (1M, csv.zip, 412 s) showed it ran low
  all run (-13% at preflight, -19% at pricing, -35% mid-writing) and sat at 98% saying "about 10 s left" for the 58 s the csv.zip conversion took (no
  report inside TableWriter.close). Now: `progress.plan(in_parts, format)` (called in run_job once the split is known) weights stages by their seconds in that
  server run (`SECONDS_IN_PARTS` / `SECONDS_IN_ONE_PIECE`, the file stage by `FILE_SECONDS[format]`: csv.zip 58, parquet 18; csv 45 and xlsx 5 are guesses); a
  skipped stage gets no weight (no "loading" in a run in parts). New "file" stage: chunked reports it from `TableWriter.close(on_progress)` as the parquet parts
  are joined and the CSV batches written (`file_share`); writing's parts are now len(parts), not +1. The web pages count the time left down between reports
  (`progress.live`; "almost done" at 0). Every report is also appended to `progress_log.jsonl` in the run folder (with `elapsed`), to check estimates against
  the real finish. Same replay with the new weights: within 0-4% while more than 30 s are left, but in sample (the weights come from that run).
  Pricing and writing are scaled by `OPTION_FACTORS[(societal, emissions)]` (100k laptop runs: pricing 20 / 12 / 17 / 10 s for both on / no SCT / no
  emissions / neither); `replan(societal=False)` when the ACC has no SCT avoided costs. Before it, a no-SCT run's estimate was up to 73-83% high early on;
  after, the bar's stage shares are within ~2 points of the time shares in all four cases (estimate within about +-20-30%, the misses in the first seconds).
- 0.1.40 (2026-10-25, Jake): a run in parts adds up the Results page's group sums part by part in pass 2 (`results_view.group_sums` of each part's
  frame, `combine_parts` orders them as the whole table's) instead of reading the measure-level file back at the end. On the 0.1.39 server run that read-back
  was the run's memory peak (1.11-1.15 GiB of 1.367 GiB, in its last 7 s, on top of the ~1 GiB the process already held). 1M laptop run, csv.zip, 50,000-row
  parts and groups, same sitting: the step goes 4 s -> 0 s (run 311 -> 305 s), pass 2 unchanged at 37 s; kept sums equal the file's (test).
- 0.1.39 (2026-10-25, Jake): Results page and progress bar. The Results page read the whole measure-level table (1M run: 6.89 GB committed, 2.91 GB RAM,
  too much for the server's 1.4 GB container). `results_view.RunResults` builds every level above the measure from group sums: one row per (PA, PrgID,
  program name, sector, segment) with the summed additive columns and a count, read from the parquet in 20,000-row batches of only the needed columns and
  kept as `_results/group_sums1_<file>.parquet` (never named measure_level_*: outputs.results_source globs that). The run writes it at the end
  (`keep_group_sums`: from the frame in a one-piece run, from the file in a run in parts); the page rebuilds it when missing or older. 1M run: first build
  3.8 s / 0.38 GiB, later loads 0.4 s / 0.08 GiB; tables equal the frame-based ones. The measure level streams only its columns, and is off above
  `MAX_RUN_MEASURE_ROWS` (50,000) for the whole run (web tab disabled, CSV 400; desktop note) besides the 5,000-per-PA limit. Progress: `recet/progress.py`
  writes `progress.json` (stage, parts done, fraction, seconds left) when RECET_PROGRESS_FILE is set (the web runner sets it; window and CLI unaffected);
  stages weighted by the 0.1.38 server run (split 0.04, preflight 0.17, loading 0.03, pricing 0.48, writing 0.26); parts reported in preflight, pricing
  and writing; a comparison gives each child RECET_PROGRESS_SLICE. Shown on the run page (updated with the log poll) and the runs list (reloads every 10 s
  while a run is queued or running). Time left = elapsed x (1 - f) / f, none before 3% or 5 s. No email yet.
- 0.1.38 (2026-10-25, Jake): splitting and preflight. `delimited._first_line` read the WHOLE file to get its header (600 MB on a 1M Measure.csv, on every
  separator check); it reads 64 KB now. `split_file` copies lines for a pipe-delimited file with no quotes (CET's format), rewriting only the header
  (`_split_lines`; blank lines dropped, cp1252 re-encoded; anything else still goes through pandas): 35 -> 2 s. `read_cet_csv` keeps each distinct read
  of a part (a folder with `PARTS_MARKER`, written by split_file) beside it -- text reads (dtype=str) as parquet, typed reads as pickle, both exact -- and
  later identical reads load that: a part was parsed 7 times a run, now 3 (part_dtypes' inference reads are not kept). Preflight reads the raw text once
  (`raw.mask(raw == "")` = the old na_values=[""] read). Also: `_nonblank_numeric_problems` tries one pyarrow cast per column first (exact to_numeric
  check only when a value fails, or casts to NaN); `programs.lookup` uses plain dicts and builds one row per distinct PrgID (0.25 -> 0.09 s a part; the
  built-in table is read once, `programs.builtin()` returns a copy); `outputs.credited_iou` reads the ProgramCost maps once per file (unallocated case).
  The run log now times splitting, column types, preflight, pass 2 assembly, the final table write and the summary, and reports the parts folder's
  disk use (1M job: 1.9 GB, including 1 GB of kept typed reads). 1M job, same sitting: 386 -> 313 s; before pricing 112 -> 79 s; peak memory before
  pricing 0.78 -> 0.27 GB; outputs and preflight report identical to 0.1.37.
  Also the writing stage (pass 2): `SummaryParts.add` sums each grouping with one vectorised groupby (it looped over the groups; summary equal to 1.5e-15),
  `programs.lookup` keeps its row dicts until `set_user_programs` changes the table (`_table_records`), and `credited_iou` is read once per file. 1M job,
  same sitting as main: writing stage 100 -> 62 s (parquet), 153 -> 112 s (csv.zip); whole run 391 -> 297 s / 436 -> 345 s; peak memory unchanged
  (1.63 / 1.77 GB). Tried and dropped: temporary part files without dictionary encoding (0.2 s a part faster to write, but the join's peak 0.4 GB
  higher). Left: compute_cost_tests (~0.2 s a part, spread over many column assignments) and the CSV conversion (~50 s of a csv.zip run).
- 0.1.37 (2026-10-24, Jake): lifetime values priced per route. `engine.price_real_hourly` / `price_gas_benefit` no longer expand measures into one row per
  quarter: `_lifetime_values` writes value = scale_1st x A + scale_2nd x B, with A, B (the quarter sums of f(k) or 1 - f(k) x weight x discount x U, each quarter
  still discounted on its own) computed once per distinct (route, claim year, claim quarter, EUL, RUL). They now return ONE ROW PER MEASURE (measure_id plus
  annual_value / gas_benefit = the lifetime value; the *_per_measure references keep their per-quarter rows). Also `profile_meta` reads a cached id index
  (it scanned the catalog per call); the grouped engines read each route's first measure with ONE `iloc[...].to_dict("records")` (callbacks get a dict, not a
  Series); the grouped engine shifts each route's profile once when `shift_fn.year_independent` (set on `shift_for_year`; a year-dependent shift such as
  cedars_shift_for_year is still applied year by year), and emissions shifts once per route. 1M job, 20,000-row parts, same sitting: pricing 173 -> 105 s,
  whole run 298 -> 229 s, peak memory unchanged, outputs equal to 2.2e-12. At 100,000-row parts pricing's peak falls 2.11 -> 1.20 GB (run peak still 2.29 GB,
  set by writing). The earlier "about 2x" estimate held for a one-piece run only. Tried and dropped: a cross-part cache of each route's quarterly sums (saved
  ~3 s of 229; once shifted once, U is cheap). Shifting each profile once per run instead of once per pricing call would save at most ~3.5 s (72 ms a part).
- 0.1.36 (2026-10-23, Jake): output format `csv.zip` (`outputs.table_path`, `_CsvZipStream`): each CSV written straight into `<table>.csv.zip`, byte-identical
  to the plain CSV inside; `read_table` reads it. The web app always uses it for CSV. Parquet and xlsx are not zipped (10% and 3.5% smaller zipped; parquet with
  zstd instead of snappy would be 71% smaller, not done). Web "Download all" / inputs.zip are built in `<state>/tmp` (`app.zip_to_file`, already-compressed files
  stored) and streamed, never in memory; runner.cleanup removes stale ones.
  Also: a run in parts joins its parquet parts into row groups of `RunConfig.parquet_row_group` (200,000; full groups, remainder carried): the 1M measure-level
  parquet is 253 MB in 5 groups (was 666 MB in 50 groups of 20,000), peak 1.65 GB. docker-compose takes RECET_MEM_LIMIT (1400m; 3000m on a 4 GiB server).
  Timing note: the laptop ran about 1.7x slower from mid-afternoon 2026-10-23 (6 s vs 3.5 s per 20,000-row part on the same code), so compare runs only within
  one sitting.
  Also (same PR): CSV is written PARQUET FIRST. TableWriter(csv/csv.zip) joins its parts into parquet, then `write_csv_from_parquet` formats it with pyarrow
  (8x faster than pandas' to_csv) on a second thread while the first compresses (`write_csv`); ISA-L level 1 when `isal` is installed (web extra and
  `.[fast]`; about 6x faster than zlib, files ~11% larger), else zlib 6. Booleans written True/False, timestamps to the second, zip entries dated now. The
  measure-level parquet is kept in `<run>/_results/` (`outputs.RESULTS_DIR`) and the Results tables read it (`outputs.results_source`); the web app hides it.
  pyarrow's number text differs from pandas' (0 vs 0.0, no exponent for small values) with identical values.
  Also (Jake): Excel output is for jobs of up to `RunConfig.excel_max_rows` measures (50,000; writing is ~400 rows/s); a larger Excel job writes EVERY
  table as `excel_fallback` (csv.zip), decided once the measure count is known (`jobs.run_format`, before any table is written), with a note in the log,
  RunResult.notes and run_settings.json. `outputs.ExcelLimit` stays as a per-table guard.
- 0.1.35 (2026-10-23, Jake): the web app takes a job's CET files only as ONE .zip (Measure.csv required, ProgramCost.csv optional; `web/jobzip.py`), as CET
  does: a bare CSV is refused on New run and Edit inputs. The zip may hold only those two files (any case, .csv/.txt, top level or one folder; macOS/Windows
  extras skipped); each is copied out to `inputs/measures.csv` / `inputs/programcost.csv` (the zip is deleted), byte-counted against
  RECET_WEB_MAX_UNZIPPED_MB (1024). Uploads are capped at 150 MB per file (RECET_WEB_MAX_UPLOAD_MB, was 50); the edge nginx must allow it too.
- 0.1.34 (2026-10-23): default `chunk_size` 20,000; `import recet` sets `OPENBLAS_NUM_THREADS=1` unless set (numpy's OpenBLAS reserves a buffer per thread; the
  pricing gains nothing from them), so import recet before numpy in new entry points; `AccStore.series` returns read-only views of a memory-mapped, already-divided
  cache file (`scaled_column`) instead of copies (bit-identical; copies only without the cache), so never write into a series in place. 1,000,000 records:
  5.0 min, 0.96 GB committed.
- 0.1.33 (2026-10-23): a job with more Measure.csv rows than `RunConfig.chunk_size` (50,000; 0 = never) runs in parts (`recet/chunked.py`): split once into
  `<run>/_parts` with the whole file's column types (`delimited.split_file`, `part_dtypes`), preflight per part with the whole-file checks done once
  (`preflight._check_parts`), pass 1 prices each part and adds up the program totals (`run_poc.program_share_totals`), pass 2 shares program costs with those
  totals (`apply_program_costs(..., totals=)`), writes parts (`outputs.TableWriter`) and sums the summary (`outputs.SummaryParts`). RunResult.frame is None then.
  Anything new that needs the whole job (a program-level share, a summary, a cross-row check) must get a parts version too; `tests/test_chunked.py` compares
  every output file of a run in parts with the whole-job run. 1,000,000 records: 4.6 min, 2.3 GB committed (was 17.8 GB; the 7.4 GB first reported was RAM only).
- 0.1.32 (2026-10-23): price_bill_impact, price_participant_cost, price_other_ben_cost (engine) and price_emissions (emissions) are column-wise; their
  row-by-row originals are kept as *_per_measure references (tests/test_performance.py, and the re-check showed every output unchanged to 3e-14). Change the
  arithmetic in both. 1,000,000 records: 4.5 min, 7.4 GB peak (README Performance).
- Every CET measure-level output column is produced (0.1.31, 2026-10-23) except JobID and PA (= IOU_AC_Territory): savings quantities and WeightedSavings
  (run_poc.savings_outputs / weighted_savings), discounted savings per ACC group (run_poc.discounted_savings), nominal participant-cost columns (engine), Wtd* /
  ProgramCosts / WeightedElecAlloc / lifecycle net benefits / Lev* (cost_tests). Deliberate differences: LevBenElec is TRC ElecBen per kWh (CET's export is
  ElecBen_SB: a column-order mix-up in CalcCost); gross discounted savings on dual-baseline measures use the net formula (CET's has two errors). C17 items 8-10.

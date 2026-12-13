"""Templates for every kind of user-supplied input (and the CET Measure.csv header and an Excel job workbook), plus an exporter that turns an existing library profile
into an editable file.

  profiles-8760   long CSV: end_use_name, pa, target_sector, climate_zone, hour_of_year, impact, represents_year      (overrides.load_user_profiles)
  profiles-gas    CSV: Profile, Month, Impact                                                                          (overrides.load_user_gas_profiles)
  acc-electric    CSV/Parquet: one row per (iou, climate_zone, cost_test, year, hour_of_year) with the component columns   (overrides.check_electric_acc)
  acc-gas         CSV/Parquet: one row per (utility, class, cost_test, scc, year) with monthly market/td and annual components (overrides.check_gas_acc)
  run-parameters  CSV: one row per PA with the built-in run parameters of the chosen ACC version (discount rates, base year, gas CO2)   (overrides.load_run_parameters)
  sw-factors      CSV: the built-in statewide allocation factor table, to edit                                                   (overrides.load_sw_factors)
  programs        CSV: the built-in program metadata (CEDARS Programs list), to edit                                             (programs.load_programs)
  rates           XLSX: the ACC version's built-in retail rates, four sheets (ElectricRates, GasRates, ElectricMapping, GasMapping), to edit   (overrides.load_rates)
  workbook        XLSX: a job workbook -- Instructions, Measure, ProgramCost, RunParameters, SWAllocation, Programs, GasProfilesMonthly, ElectricProfiles8760   (workbook.extract)
  measure         the CET Measure.csv header (pipe-delimited)
  programcost     the CET ProgramCost.csv header (pipe-delimited)

Each template comes blank (header rows only; sw-factors and programs keep the built-in table, to edit) or, with `example=True` (`recet template KIND --example`), as
an example with a few rows of made-up data in it: five measures (EXAMPLE_MEASURES) and their program costs, one 8,760 electric profile and one gas monthly profile that
two of the measures name, and the ACC version's built-in run parameters. The example measures pass the input checks, and with the ACC and the profile library they price.

`recet template KIND --out FILE` and the GUI's "Save template" buttons call `write_template`. Where the reference data is available the ACC templates are real slices
of the built-in ACC (so the values are realistic and the layout is exactly what the run reads); otherwise they are filled with zeros. The full format description is
`recet/docs/INPUT_FORMATS.md` (also written next to any template by `write_all`).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from . import overrides, paths, versions

KINDS = ("workbook", "profiles-8760", "profiles-gas", "acc-electric", "acc-gas", "run-parameters", "sw-factors", "programs", "rates", "measure", "programcost")
DOCS_DIR = Path(__file__).resolve().parent / "docs"

# CET's 74 Measure.csv columns in CET's order, under ReCET's names: seven E3-calculator names are renamed (recet.fieldnames), the legacy names still accepted.
_CET_MEASURE_HEADER = [
    "CEInputID", "PrgID", "ClaimYearQuarter", "Sector", "DeliveryType", "BldgType", "AC_Climate_Zone", "AC_Gas_Impact_Profile", "AC_Gas_Target_Sector", "AC_Elec_Impact_Profile",
    "AC_Elec_Target_Sector", "MeasAppType", "MeasCode", "MeasDescription", "MeasImpactType", "FuelID", "MeasureID", "TechGroup", "TechType", "UseCategory", "UseSubCategory",
    "WaterUse", "PreDesc", "StdDesc", "SourceDesc", "Version", "NormUnit", "NumUnits", "UnitkW1stBaseline", "UnitkWh1stBaseline", "UnitTherm1stBaseline",
    "UnitkW2ndBaseline", "UnitkWh2ndBaseline", "UnitTherm2ndBaseline", "UnitkWhIOUWater1stBaseline", "UnitkWhIOUWater2ndBaseline", "UnitMeaCost1stBaseline",
    "UnitMeaCost2ndBaseline", "UnitDirectInstallLab", "UnitDirectInstallMat", "UnitEndUserRebate", "UnitIncentiveToOthers", "NTG_ID", "NTGRkW", "NTGRkWh", "NTGRTherm",
    "NTGRCost", "EUL_ID", "EUL_Yrs", "RUL_ID", "RUL_Yrs", "GSIA_ID", "RealizationRatekW", "RealizationRatekWh", "RealizationRateTherm", "InstallationRatekW",
    "InstallationRatekWh", "InstallationRateTherm", "Residential_Flag", "Upstream_Flag", "IOU_AC_Territory", "UnitGasInfraBens", "UnitRefrigCosts", "UnitRefrigBens",
    "UnitMiscCosts", "MiscCostsDesc", "UnitMiscBens", "MiscBensDesc", "UnitTaxCredits", "RateScheduleElec", "RateScheduleGas", "CombustionType", "MeasInflation", "Comments",
]


def _electric_template(acc_key: str) -> pd.DataFrame:
    """One year of one zone (PG&E CZ13, TRC) from the built-in ACC if it can be read, else zeros in the same layout."""
    p = paths.ref_path(versions.BUILTIN[acc_key].electric_key)
    if p is not None:
        try:
            first = pd.read_parquet(p, columns=["year"], filters=[("iou", "==", "PG&E"), ("climate_zone", "==", "CZ13"), ("cost_test", "==", "TRC")])["year"].min()
            df = pd.read_parquet(p, filters=[("iou", "==", "PG&E"), ("climate_zone", "==", "CZ13"), ("cost_test", "==", "TRC"), ("year", "==", int(first))])
            df = df.drop(columns=[c for c in ("dr_total_ghg",) if c in df.columns])
            for c in ("iou", "climate_zone", "cost_test", "price_zone"):
                if c in df.columns:
                    df[c] = df[c].astype(str)
            return df.reset_index(drop=True)
        except Exception:
            pass
    return _electric_template_zeros()


def _electric_template_zeros() -> pd.DataFrame:
    """One year of one zone in the electric ACC layout, every value zero."""
    year = 2026
    df = pd.DataFrame({"iou": "PG&E", "climate_zone": "CZ13", "cost_test": "TRC", "year": year, "hour_of_year": np.arange(1, 8761),
                       "datetime": pd.date_range(f"{year}-01-01", periods=8760, freq="h")})
    for c in ("ghg_cap_and_invest", "ghg_adder", "air_quality_adder", "energy", "generation_capacity", "transmission", "distribution", "avoided_as_procurement",
              "losses", "methane_leakage", "total_avoided_cost", "emission_rate_tonnes_per_kwh"):
        df[c] = 0.0
    return df


def _gas_template(acc_key: str) -> pd.DataFrame:
    p = paths.package_data(*versions.BUILTIN[acc_key].gas_rel)
    df = pd.read_parquet(p)
    first = int(df["year"].min())
    df = df[(df["utility"] == "PG&E") & (df["class"] == "Residential") & (df["year"].isin([first, first + 1]))]
    return df.reset_index(drop=True)


_PROGRAMCOST_HEADER = ["PrgID", "PrgYear", "AdminCostsOverheadAndGA", "AdminCostsOther", "MarketingOutreach", "DIActivity", "DIInstallation",
                       "DIHardwareAndMaterials", "DIRebateAndInspection", "EMV", "UserInputIncentive", "OnBillFinancing", "CostsRecoveredFromOtherSources", "PA"]

# One realistic example row for the workbook template (a PG&E commercial lighting measure on a TOU end use); the user replaces it.
_EXAMPLE_MEASURE = {
    "CEInputID": "EXAMPLE_1", "PrgID": "EXAMPLE_PRG", "ClaimYearQuarter": "2028Q3", "Sector": "Commercial", "DeliveryType": "DnDeemed", "BldgType": "Com",
    "AC_Climate_Zone": "13", "AC_Gas_Impact_Profile": "Annual", "AC_Gas_Target_Sector": "Commercial", "AC_Elec_Impact_Profile": "1 = Commercial Indoor Lighting",
    "AC_Elec_Target_Sector": "COMMERCIAL", "MeasAppType": "NR", "MeasDescription": "Example: LED troffer retrofit (replace this row)", "MeasImpactType": "Deem",
    "FuelID": "EE-Elec-Only", "NormUnit": "Each", "NumUnits": "100", "UnitkW1stBaseline": "0.03", "UnitkWh1stBaseline": "120", "UnitTherm1stBaseline": "-0.5",
    "UnitkW2ndBaseline": "0", "UnitkWh2ndBaseline": "0", "UnitTherm2ndBaseline": "0", "UnitkWhIOUWater1stBaseline": "0", "UnitkWhIOUWater2ndBaseline": "0",
    "UnitMeaCost1stBaseline": "85", "UnitMeaCost2ndBaseline": "0", "UnitDirectInstallLab": "0", "UnitDirectInstallMat": "0", "UnitEndUserRebate": "25",
    "UnitIncentiveToOthers": "0", "NTGRkW": "0.6", "NTGRkWh": "0.6", "NTGRTherm": "0.6", "NTGRCost": "0.6", "EUL_Yrs": "15", "RUL_Yrs": "0",
    "RealizationRatekW": "1", "RealizationRatekWh": "1", "RealizationRateTherm": "1", "InstallationRatekW": "1", "InstallationRatekWh": "1",
    "InstallationRateTherm": "1", "Residential_Flag": "0", "Upstream_Flag": "0", "IOU_AC_Territory": "PGE", "UnitGasInfraBens": "0", "UnitRefrigCosts": "0",
    "UnitRefrigBens": "0", "UnitMiscCosts": "0", "UnitMiscBens": "0", "UnitTaxCredits": "0", "CombustionType": "Small Boilers (<100 MMBtu/hr Heat Input):Uncontrolled", "MeasInflation": "0",
}
_EXAMPLE_PROGRAMCOST = {"PrgID": "EXAMPLE_PRG", "PrgYear": "2028", "AdminCostsOverheadAndGA": "1500", "AdminCostsOther": "0",
                        "MarketingOutreach": "500", "DIActivity": "0", "DIInstallation": "0", "DIHardwareAndMaterials": "0", "DIRebateAndInspection": "0", "EMV": "0",
                        "UserInputIncentive": "0", "OnBillFinancing": "0", "CostsRecoveredFromOtherSources": "0", "PA": "PGE"}


# The example job (example templates, 0.1.111): five made-up measures of one program, each showing a kind of record, two of them on the example profiles below.
EXAMPLE_8760_PROFILE = ("EXAMPLE_HVAC_COOLING", "PGE", "Residential", "ALL")  # end_use_name, pa, target_sector, climate_zone
EXAMPLE_GAS_PROFILE = "EXAMPLE_BOILER_HEATING"
_EX_COMMON = {
    "PrgID": "EXAMPLE_PRG", "ClaimYearQuarter": "2028Q3", "DeliveryType": "DnDeemed", "AC_Climate_Zone": "13", "IOU_AC_Territory": "PGE", "NumUnits": "1",
    "UnitkW1stBaseline": "0", "UnitkWh1stBaseline": "0", "UnitTherm1stBaseline": "0", "UnitkW2ndBaseline": "0", "UnitkWh2ndBaseline": "0", "UnitTherm2ndBaseline": "0",
    "UnitkWhIOUWater1stBaseline": "0", "UnitkWhIOUWater2ndBaseline": "0", "UnitMeaCost1stBaseline": "0", "UnitMeaCost2ndBaseline": "0", "UnitDirectInstallLab": "0",
    "UnitDirectInstallMat": "0", "UnitEndUserRebate": "0", "UnitIncentiveToOthers": "0", "NTGRkW": "0.6", "NTGRkWh": "0.6", "NTGRTherm": "0.6", "NTGRCost": "0.6",
    "RUL_Yrs": "0", "RealizationRatekW": "1", "RealizationRatekWh": "1", "RealizationRateTherm": "1", "InstallationRatekW": "1", "InstallationRatekWh": "1",
    "InstallationRateTherm": "1", "Upstream_Flag": "0", "UnitGasInfraBens": "0", "UnitRefrigCosts": "0", "UnitRefrigBens": "0", "UnitMiscCosts": "0",
    "UnitMiscBens": "0", "UnitTaxCredits": "0", "MeasInflation": "0", "MeasImpactType": "Deem-WP",
}
EXAMPLE_MEASURES = [
    {**_EX_COMMON, **_EXAMPLE_MEASURE, "CEInputID": "EXAMPLE_1", "MeasImpactType": "Deem-WP",
     "MeasDescription": "Example: LED troffer retrofit, on a library end-use shape"},
    {**_EX_COMMON, "CEInputID": "EXAMPLE_2", "Sector": "Residential", "BldgType": "SFm", "AC_Gas_Impact_Profile": "Annual", "AC_Gas_Target_Sector": "Residential",
     "AC_Elec_Impact_Profile": EXAMPLE_8760_PROFILE[0], "AC_Elec_Target_Sector": EXAMPLE_8760_PROFILE[2], "MeasAppType": "NR", "FuelID": "EE-Elec-Only",
     "MeasDescription": "Example: high-efficiency central air conditioner, on the example 8,760 profile", "NormUnit": "Cap-Tons", "NumUnits": "40",
     "UnitkW1stBaseline": "0.25", "UnitkWh1stBaseline": "180", "UnitMeaCost1stBaseline": "350", "UnitEndUserRebate": "150", "EUL_Yrs": "15",
     "Residential_Flag": "1", "CombustionType": "", },
    {**_EX_COMMON, "CEInputID": "EXAMPLE_3", "Sector": "Residential", "BldgType": "SFm", "AC_Gas_Impact_Profile": "Annual-FuelSub-ToElec",
     "AC_Gas_Target_Sector": "Residential", "AC_Elec_Impact_Profile": "21 = Res. Wtr. Heating", "AC_Elec_Target_Sector": "Residential", "MeasAppType": "NR",
     "FuelID": "FuelSub-ToElec", "MeasImpactType": "Deem-WP-FuelSub", "MeasDescription": "Example: heat pump water heater replacing a gas water heater (fuel substitution)",
     "NormUnit": "Each", "NumUnits": "20", "UnitkW1stBaseline": "-0.1", "UnitkWh1stBaseline": "-1100", "UnitTherm1stBaseline": "160",
     "UnitMeaCost1stBaseline": "2400", "UnitEndUserRebate": "1000", "EUL_Yrs": "13", "Residential_Flag": "1", "CombustionType": "", },
    {**_EX_COMMON, "CEInputID": "EXAMPLE_4", "Sector": "Commercial", "BldgType": "Com", "AC_Gas_Impact_Profile": EXAMPLE_GAS_PROFILE,
     "AC_Gas_Target_Sector": "Commercial", "AC_Elec_Impact_Profile": "3 = Commercial HVAC", "AC_Elec_Target_Sector": "COMMERCIAL", "MeasAppType": "AR",
     "FuelID": "EE-Gas", "MeasDescription": "Example: early replacement of a boiler (two baselines), on the example gas profile", "NormUnit": "Cap-kBTUh",
     "NumUnits": "500", "UnitTherm1stBaseline": "1.2", "UnitTherm2ndBaseline": "0.4", "UnitMeaCost1stBaseline": "45", "UnitMeaCost2ndBaseline": "30",
     "UnitEndUserRebate": "8", "EUL_Yrs": "20", "RUL_Yrs": "5", "Residential_Flag": "0",
     "CombustionType": "Small Boilers (<100 MMBtu/hr Heat Input):Uncontrolled", },
    {**_EX_COMMON, "CEInputID": "EXAMPLE_5", "Sector": "Residential", "BldgType": "SFm", "AC_Gas_Impact_Profile": "Annual", "AC_Gas_Target_Sector": "Residential",
     "AC_Elec_Impact_Profile": "21 = Res. Wtr. Heating", "AC_Elec_Target_Sector": "Residential", "MeasAppType": "NR", "FuelID": "EE-Gas", "WaterUse": "Indoor",
     "MeasDescription": "Example: low-flow showerhead, saving gas and the water utility's electricity", "NormUnit": "Each", "NumUnits": "300",
     "UnitTherm1stBaseline": "6", "UnitkWhIOUWater1stBaseline": "25", "UnitMeaCost1stBaseline": "12", "UnitEndUserRebate": "12", "EUL_Yrs": "10",
     "Residential_Flag": "1", "CombustionType": "", },
]
EXAMPLE_PROGRAMCOSTS = [
    {**_EXAMPLE_PROGRAMCOST, "AdminCostsOverheadAndGA": "12000", "AdminCostsOther": "3000", "MarketingOutreach": "8000", "EMV": "2500"},
]


def example_8760_profile() -> pd.DataFrame:
    """The example electric profile: cooling, mostly on summer afternoons and evenings, summing to 1 over the year."""
    h = np.arange(8760)
    day, hour = h // 24, h % 24
    summer = np.exp(-(((day - 205) / 45.0) ** 2))
    afternoon = np.exp(-(((hour - 17) / 3.0) ** 2))
    w = 0.02 + summer * afternoon
    name, pa, sector, zone = EXAMPLE_8760_PROFILE
    return pd.DataFrame({"end_use_name": name, "pa": pa, "target_sector": sector, "climate_zone": zone, "hour_of_year": h + 1, "impact": w / w.sum(),
                         "represents_year": 2018})


def example_gas_profile() -> pd.DataFrame:
    """The example gas profile: heating, mostly in winter, summing to 1 over the year."""
    w = np.array([0.18, 0.15, 0.12, 0.08, 0.04, 0.02, 0.02, 0.02, 0.03, 0.07, 0.12, 0.15])
    return pd.DataFrame({"Profile": EXAMPLE_GAS_PROFILE, "Month": np.arange(1, 13), "Impact": w / w.sum()})

# Public names (the input editor, editor.py, builds its tables from these)
# Optional ReCET columns, not CET fields, kept after CET's 74: a separate electric shape for the 2nd-baseline years and for the water energy, and an ACC
# version per measure (blank = the measure's own shape / the run's version). CET files written by the editor leave them out when they are all blank.
# Required by the CET layout but changing no result (the minimal input set): a file may leave them out, and they are then read as blank
# (with_defaults). They are the preflight's required columns that editor.EFFECTS gives no effect, CEInputID (the key) aside; a test keeps the two in step.
DESCRIPTIVE_MEASURE_COLUMNS = ("MeasDescription", "Sector")


def with_defaults(df):
    """A Measure table with any missing descriptive column (DESCRIPTIVE_MEASURE_COLUMNS) added as blank text, after its last column."""
    missing = [c for c in DESCRIPTIVE_MEASURE_COLUMNS if c not in df.columns]
    return df.assign(**{c: "" for c in missing}) if missing else df


RECET_MEASURE_COLUMNS = ["AC_Elec_Impact_Profile_2nd_Baseline", "AC_Elec_Impact_Profile_Water", "ACCVersion", "AC_Elec_Impact_Profile_Parent",
                         "AC_Elec_Impact_Profile_Parent_2nd_Baseline"]
MEASURE_COLUMNS = _CET_MEASURE_HEADER + RECET_MEASURE_COLUMNS
PROGRAMCOST_COLUMNS = _PROGRAMCOST_HEADER
EXAMPLE_MEASURE = _EXAMPLE_MEASURE
EXAMPLE_PROGRAMCOST = _EXAMPLE_PROGRAMCOST


def run_parameters_template(acc_key: str = "2026") -> pd.DataFrame:
    """The built-in run parameters (the RunParameters table) of an ACC version, one row per IOU, in the run-parameters file layout."""
    from .pipeline import discount_settings
    version = versions.BUILTIN[acc_key].acc if acc_key in versions.BUILTIN else versions.BUILTIN[versions.NEWEST_BUILTIN].acc
    t = discount_settings._table()
    t = t[(t["ACC"] == version) & t["PA"].isin(["PGE", "SCE", "SDGE", "SCG"])].set_index("PA").loc[["PGE", "SCE", "SDGE", "SCG"]].reset_index()
    return t[["PA", "DiscountRateAnnual", "DiscountRateQtr", "DiscountRateAnnual_SCT", "DiscountRateQtr_SCT", "BaseYear", "CO2Gas"]]


def sw_factors_template() -> pd.DataFrame:
    from .pipeline import statewide_allocation
    return pd.read_csv(statewide_allocation.FACTORS_CSV)


def programs_template() -> pd.DataFrame:
    from . import programs
    return programs.builtin()


def write_workbook_template(out_path: str | Path, acc_key: str = "2026", example: bool = False, sheets=None) -> Path:
    """An Excel job workbook: an Instructions sheet and the data sheets with their header rows. Blank: nothing else (an optional sheet with only its header row
    is not given). Example: the example job in every sheet (EXAMPLE_MEASURES, their program costs, the ACC version's built-in run parameters, the first rows of the
    built-in SW factors and program metadata, the example profiles), in yellow. `sheets`: the data sheets to include (workbook.SHEETS names; default all)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from . import workbook as wbmod

    head_font, body_font = Font(name="Arial", bold=True, color="FFFFFF", size=10), Font(name="Arial", size=10)
    head_fill, example_fill = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFF2CC")
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    lines = [
        ("ReCET - job workbook", True),
        ("Use this workbook instead of separate files: choose it as 'Job workbook' in the window, or run  recet run --workbook FILE.xlsx", False),
        ("", False),
        ("Sheet", True),
        ("Measure        REQUIRED. CET Measure.csv columns, one measure per row. The last five columns are optional ReCET-only "
         "columns (not CET fields; leave blank for the defaults): AC_Elec_Impact_Profile_2nd_Baseline (2nd-baseline shape), AC_Elec_Impact_Profile_Water (water-energy shape), "
         "ACCVersion (2020, 2021, 2022, 2024 or 2026; blank = the run's version), AC_Elec_Impact_Profile_Parent and AC_Elec_Impact_Profile_Parent_2nd_Baseline (a "
         "true-up's parent profiles: the record is also priced on them and the ...Incremental columns give the difference).", False),
        ("ProgramCost    Optional. CET ProgramCost.csv columns.", False),
        ("RunParameters  Optional. Discount rates, base year and gas CO2 per PA; a listed PA replaces the built-in row (the example has ACC " + acc_key
         + "'s built-in values, so list only the PAs whose values you change). Rates are fractions (0.0766 = 7.66%).", False),
        ("SWAllocation   Optional. Statewide allocation factors. Used only when 'Allocate statewide programs' is on; "
         "a (Year, ProgramID) row replaces the built-in one and a new one is added.", False),
        ("Programs       Optional. Program metadata (the CEDARS Programs list). A PrgID replaces the built-in row and a new one "
         "is added; it adds Prg_ columns to the results and drives the 'program segment' summary rows and the Exclude_From_CE option.", False),
        ("GasProfilesMonthly     Optional. Gas monthly profiles (Profile, Month 1-12, Impact). A name in the built-in library replaces it.", False),
        ("ElectricProfiles8760   Optional. 8,760 electric profiles in long format (8,760 rows per profile and zone; Excel fits about 119). For more, use a separate file.", False),
        ("", False),
        ("Rules", True),
        ("Keep the header row and the sheet names. A sheet with only its header row is treated as not given; other sheets (like this one) are ignored.", False),
        ("An example workbook's rows (in yellow) are made up, to show what the values look like: replace them, or delete the rows of a sheet you do not use.", False),
        ("Whole numbers are read without decimals, so a climate zone typed as 13 is read as '13'. No cell may contain the character '|'.", False),
        ("The ACC files are too large for Excel: supply them as separate files if you need them.", False),
        ("A file chosen separately in the window (for example a run-parameters CSV) wins over the matching sheet.", False),
        ("Full formats: Help > Documentation > Input formats.", False),
    ]
    for i, (text, bold) in enumerate(lines, start=1):
        c = ins.cell(i, 1, text)
        c.font = Font(name="Arial", size=12 if i == 1 else 10, bold=bold)
    ins.column_dimensions["A"].width = 150

    def sheet(name, columns, rows, example=False):
        ws = wb.create_sheet(name)
        for j, col in enumerate(columns, start=1):
            c = ws.cell(1, j, col)
            c.font, c.fill = head_font, head_fill
            c.alignment = Alignment(vertical="center")
            ws.column_dimensions[get_column_letter(j)].width = max(10, min(40, len(str(col)) + 2))
        for i, r in enumerate(rows, start=2):
            for j, col in enumerate(columns, start=1):
                v = r.get(col, "")
                if isinstance(v, str) and v != "":
                    try:
                        v = float(v) if any(ch in v for ch in ".eE") else int(v)
                    except ValueError:
                        pass
                elif not isinstance(v, str) and pd.isna(v):
                    v = None
                c = ws.cell(i, j, v)
                c.font = body_font
                if example:
                    c.fill = example_fill
        ws.freeze_panes = "A2"
        return ws

    want = set(sheets) if sheets is not None else set(wbmod.SHEETS)
    unknown = want - set(wbmod.SHEETS)
    if unknown:
        raise ValueError(f"unknown workbook sheet(s) {sorted(unknown)}; choose from {list(wbmod.SHEETS)}")
    if "Measure" not in want:
        raise ValueError("a job workbook always has its Measure sheet")
    rp, sw, pg = run_parameters_template(acc_key), sw_factors_template(), programs_template()
    tables = {
        "Measure": (MEASURE_COLUMNS, EXAMPLE_MEASURES),
        "ProgramCost": (_PROGRAMCOST_HEADER, EXAMPLE_PROGRAMCOSTS),
        "RunParameters": (list(rp.columns), rp.to_dict("records")),
        "SWAllocation": (list(sw.columns), sw.head(3).to_dict("records")),
        "Programs": (list(pg.columns), pg.head(3).to_dict("records")),
        "GasProfilesMonthly": (["Profile", "Month", "Impact"], example_gas_profile().to_dict("records")),
        "ElectricProfiles8760": (["end_use_name", "pa", "target_sector", "climate_zone", "hour_of_year", "impact", "represents_year"],
                                 example_8760_profile().to_dict("records")),
    }
    for name in wbmod.SHEETS:
        if name not in want:
            continue
        columns, rows = tables[name]
        ws = sheet(name, columns, rows if example else [], example=example)
        if name == "Measure" and example:
            for col in ("CEInputID", "PrgID", "ClaimYearQuarter", "AC_Climate_Zone"):           # keep these as text even when they look like numbers
                j = MEASURE_COLUMNS.index(col) + 1
                for i, r in enumerate(rows, start=2):
                    ws.cell(i, j).number_format = "@"
                    ws.cell(i, j).value = str(r[col])
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def _blank(df: pd.DataFrame) -> pd.DataFrame:
    return df.iloc[0:0]


def _cet_text(columns: list[str], rows: list[dict]) -> str:
    """A CET pipe-delimited table, header and rows."""
    return "\r\n".join(["|".join(columns)] + ["|".join(str(r.get(c, "")) for c in columns) for r in rows]) + "\r\n"


def write_template(kind: str, out_path: str | Path, acc_key: str = "2026", cost_tests: str | None = None, example: bool = False,
                   sheets=None) -> Path:
    """Write one template file (format chosen by the file extension for tables: .csv or .parquet), blank (header rows only; sw-factors and programs keep the
    built-in table) or, with `example`, with the example job's rows in it (EXAMPLE_MEASURES and the rest). `cost_tests` (measure only): a cost-test set's id or
    YAML file, whose own Measure columns (its input streams', pipeline/input_streams.extra_columns) are added after ReCET's. `sheets` (workbook only): the data
    sheets to include."""
    if kind not in KINDS:
        raise ValueError(f"unknown template {kind!r}; choose from {KINDS}")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if kind == "profiles-8760":
        df = example_8760_profile()
        df = df if example else _blank(df)
    elif kind == "profiles-gas":
        df = example_gas_profile()
        df = df if example else _blank(df)
    elif kind == "acc-electric":
        df = _electric_template(acc_key) if example else _blank(_electric_template_zeros())
    elif kind == "acc-gas":
        df = _gas_template(acc_key)
        df = df if example else _blank(df)
    elif kind == "run-parameters":
        df = run_parameters_template(acc_key)
        df = df if example else _blank(df)
    elif kind == "sw-factors":
        df = sw_factors_template()
    elif kind == "programs":
        df = programs_template()
    elif kind == "rates":
        return write_rates_template(out, acc_key)
    elif kind == "workbook":
        return write_workbook_template(out, acc_key, example=example, sheets=sheets)
    elif kind == "programcost":
        out.write_text(_cet_text(_PROGRAMCOST_HEADER, EXAMPLE_PROGRAMCOSTS if example else []), encoding="utf-8")
        return out
    else:
        extra = []
        if cost_tests:
            from . import cost_test_sets
            from .pipeline import input_streams
            extra = input_streams.extra_columns(cost_test_sets.load(cost_tests))
        out.write_text(_cet_text(MEASURE_COLUMNS + extra, EXAMPLE_MEASURES if example else []), encoding="utf-8")
        return out
    if out.suffix.lower() == ".parquet":
        df.to_parquet(out, index=False)
    else:
        df.to_csv(out, index=False)
    return out


def rates_template(acc_key: str = "2026") -> dict[str, pd.DataFrame]:
    """The built-in retail rates of an ACC version, as overrides.load_rates reads them: {sheet: frame} with an ACC column."""
    from . import versions
    from .pipeline import rate_schedules
    acc = versions.BUILTIN.get(str(acc_key))
    acc_year = int(acc.acc) if acc is not None else int(acc_key)
    out = {}
    for sheet, key, cols in (("ElectricRates", "electric_rates", ["PA", "Schedule", "Year", "RateE"]), ("GasRates", "gas_rates", ["PA", "Schedule", "Year", "RateG"]),
                             ("ElectricMapping", "electric_mapping", ["PA", "TargetSector", "Schedule"]),
                             ("GasMapping", "gas_mapping", ["PA", "GasSector", "GasRateSchedule"])):
        t = rate_schedules._read(rate_schedules.TABLES[key])
        t = t[t["Version"] == acc_year].rename(columns={"GasRateSchedule": "Schedule"} if key == "gas_mapping" else {})
        cols = [c if c != "GasRateSchedule" else "Schedule" for c in cols]
        t = t[cols].copy()
        if "Year" in t:
            t = t.dropna(subset=["Year"])  # pricing drops them too (rate_schedules): gaps in CET's 2020/2021 ACC exports
            t["Year"] = t["Year"].astype(int)
        t.insert(0, "ACC", acc_year)
        out[sheet] = t.sort_values([c for c in cols if c in ("PA", "Schedule", "Year", "TargetSector", "GasSector")]).reset_index(drop=True)
    return out


def write_rates_template(out: Path, acc_key: str = "2026") -> Path:
    """The ACC version's built-in retail rates as a workbook of four sheets, to edit and supply as a run's rates (`--rates`)."""
    out = Path(out)
    if out.suffix.lower() not in (".xlsx", ".xlsm"):
        out = out.with_suffix(".xlsx")
    with pd.ExcelWriter(out) as xw:
        for sheet, t in rates_template(acc_key).items():
            t.to_excel(xw, sheet_name=sheet, index=False)
    return out


def write_all(out_dir: str | Path, acc_key: str = "2026", example: bool = False) -> list[Path]:
    """Every template (blank, or the examples) plus INPUT_FORMATS.md into out_dir."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    pre = "example" if example else "template"
    written = [write_template("workbook", d / f"{pre}_job_workbook.xlsx", acc_key, example=example),
               write_template("run-parameters", d / f"{pre}_run_parameters.csv", acc_key, example=example),
               write_template("sw-factors", d / f"{pre}_sw_allocation_factors.csv"),
               write_template("programs", d / f"{pre}_programs.csv"),
               write_template("rates", d / f"{pre}_retail_rates.xlsx", acc_key),
               write_template("profiles-8760", d / f"{pre}_electric_8760_profiles.csv", example=example),
               write_template("profiles-gas", d / f"{pre}_gas_monthly_profiles.csv", example=example),
               write_template("acc-electric", d / f"{pre}_acc_electric.csv", acc_key, example=example),
               write_template("acc-gas", d / f"{pre}_acc_gas.csv", acc_key, example=example),
               write_template("measure", d / (f"{pre}_Measure.csv" if example else "template_Measure_header.csv"), example=example),
               write_template("programcost", d / (f"{pre}_ProgramCost.csv" if example else "template_ProgramCost_header.csv"), example=example)]
    doc = DOCS_DIR / "INPUT_FORMATS.md"
    if doc.exists():
        shutil.copy(doc, d / "INPUT_FORMATS.md")
        written.append(d / "INPUT_FORMATS.md")
    return written


def export_library_profile(end_use_name: str, pa: str, target_sector: str, out_path: str | Path) -> Path:
    """Write the CEDARS library's 8,760 profile for (end use, IOU, sector) -- all its climate zones -- as an editable long-format file. Edit it and supply it as a
    user 8,760 profile: because the keys match, it replaces the library profile."""
    from .pipeline import real_impact_profiles as rip
    pid, exact = rip.match_profile_id(end_use_name, overrides.norm_pa(pa) or pa, target_sector)
    if pid is None:
        raise ValueError(f"no library profile for end use {end_use_name!r}, IOU {pa!r}, sector {target_sector!r}")
    meta = rip.profile_meta(pid)
    rows = []
    for zone, shape in rip._profile_shapes_by_zone(pid).items():
        rows.append(pd.DataFrame({"end_use_name": end_use_name, "pa": overrides.norm_pa(pa) or pa, "target_sector": target_sector, "climate_zone": zone,
                                  "hour_of_year": np.arange(1, 8761), "impact": shape, "represents_year": meta["represents_year"]}))
    df = pd.concat(rows, ignore_index=True)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False) if out.suffix.lower() == ".parquet" else df.to_csv(out, index=False)
    return out

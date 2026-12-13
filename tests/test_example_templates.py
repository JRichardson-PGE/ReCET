"""Blank and example templates (0.1.111): a blank template has its header rows only; an example has the example job's rows, which pass the input checks and,
on the example profiles, price."""
from __future__ import annotations

import pandas as pd
import pytest
from openpyxl import load_workbook

from recet import preflight, templates, workbook
from recet.jobs import RunConfig, run_job
from conftest import make_electric_acc

QUIET = dict(log=lambda s: None)


def test_a_blank_workbook_has_header_rows_only(tmp_path):
    p = templates.write_template("workbook", tmp_path / "blank.xlsx", "2026")
    wb = load_workbook(p)
    data = [n for n in workbook.SHEETS if n not in ("SWAllocation", "Programs")]
    assert all(wb[n].max_row == 1 for n in data), {n: wb[n].max_row for n in data}
    with pytest.raises(workbook.WorkbookError, match="no Measure sheet with data"):
        workbook.extract(p, tmp_path / "x")


def test_the_example_workbook_fills_every_sheet_and_reads_as_the_example_files(tmp_path):
    p = templates.write_template("workbook", tmp_path / "example.xlsx", "2026", example=True)
    out = workbook.extract(p, tmp_path / "x")
    assert set(out) == {"measures", "programcost", "run_parameters_file", "sw_factors_file", "programs_file", "profiles_8760_file", "profiles_gas_file"}
    m = pd.read_csv(out["measures"], sep="|", dtype=str, keep_default_na=False)
    assert list(m["CEInputID"]) == [r["CEInputID"] for r in templates.EXAMPLE_MEASURES]
    assert m.loc[0, "AC_Climate_Zone"] == "13" and m.loc[0, "ClaimYearQuarter"] == "2028Q3"
    files = tmp_path / "files"
    mf = templates.write_template("measure", files / "Measure.csv", example=True)
    assert pd.read_csv(mf, sep="|", dtype=str, keep_default_na=False).equals(m[list(templates.MEASURE_COLUMNS)])


def test_sheets_can_be_left_out_but_not_the_measure_sheet(tmp_path):
    p = templates.write_template("workbook", tmp_path / "w.xlsx", "2026", example=True, sheets=["Measure", "ProgramCost", "ElectricProfiles8760"])
    assert load_workbook(p).sheetnames == ["Instructions", "Measure", "ProgramCost", "ElectricProfiles8760"]
    with pytest.raises(ValueError, match="Measure sheet"):
        templates.write_template("workbook", tmp_path / "w2.xlsx", "2026", sheets=["ProgramCost"])


def test_the_old_profile_sheet_names_are_still_read(tmp_path):
    p = templates.write_template("workbook", tmp_path / "old.xlsx", "2026", example=True)
    wb = load_workbook(p)
    wb["ElectricProfiles8760"].title, wb["GasProfilesMonthly"].title = "Profiles8760", "GasProfiles"
    wb.save(p)
    out = workbook.extract(p, tmp_path / "x")
    assert {"profiles_8760_file", "profiles_gas_file"} <= set(out)
    assert workbook.sheet_names(p)["ElectricProfiles8760"] == "Profiles8760"


@pytest.mark.parametrize("kind", ["profiles-8760", "profiles-gas", "run-parameters", "acc-electric", "acc-gas", "measure", "programcost"])
def test_blank_files_are_headers_and_examples_have_rows(tmp_path, kind):
    sep = "|" if kind in ("measure", "programcost") else ","
    blank = pd.read_csv(templates.write_template(kind, tmp_path / "b.csv", "2026"), sep=sep, dtype=str)
    example = pd.read_csv(templates.write_template(kind, tmp_path / "e.csv", "2026", example=True), sep=sep, dtype=str)
    assert blank.empty and len(example) > 0 and list(blank.columns) == list(example.columns)


def test_the_example_profiles_sum_to_one_and_are_the_ones_the_measures_name():
    e, g = templates.example_8760_profile(), templates.example_gas_profile()
    assert len(e) == 8760 and e["impact"].sum() == pytest.approx(1.0) and g["Impact"].sum() == pytest.approx(1.0)
    names = {r["AC_Elec_Impact_Profile"] for r in templates.EXAMPLE_MEASURES} | {r["AC_Gas_Impact_Profile"] for r in templates.EXAMPLE_MEASURES}
    assert templates.EXAMPLE_8760_PROFILE[0] in names and templates.EXAMPLE_GAS_PROFILE in names


def test_the_example_job_passes_the_input_checks_and_prices_on_its_profiles(tmp_path):
    m = templates.write_template("measure", tmp_path / "Measure.csv", example=True)
    pc = templates.write_template("programcost", tmp_path / "ProgramCost.csv", example=True)
    rep = preflight.check_inputs(m, pc)
    assert not [i for i in rep.issues if i.severity == "error"], [(i.code, i.message) for i in rep.issues if i.severity == "error"]
    # without the profile library here, price the two measures on the example profiles (the other three name library end uses)
    name, _pa, sector, _zone = templates.EXAMPLE_8760_PROFILE
    rows = [r if r["CEInputID"] == "EXAMPLE_2" else {**r, "AC_Elec_Impact_Profile": name, "AC_Elec_Target_Sector": sector}  # the boiler saves no kWh
            for r in templates.EXAMPLE_MEASURES if r["CEInputID"] in ("EXAMPLE_2", "EXAMPLE_4")]
    m = tmp_path / "Measure_example_profiles.csv"
    m.write_text(templates._cet_text(templates.MEASURE_COLUMNS, rows), encoding="utf-8")
    cfg = RunConfig(measures=str(m), programcost=str(pc), out_dir=str(tmp_path / "out"), run_name="example", acc_version="2026", emissions=False,
                    acc_electric_file=str(make_electric_acc(tmp_path / "acc.parquet", years=tuple(range(2028, 2050)))),
                    profiles_8760_file=str(templates.write_template("profiles-8760", tmp_path / "p8760.csv", example=True)),
                    profiles_gas_file=str(templates.write_template("profiles-gas", tmp_path / "gas.csv", example=True)))
    f = run_job(cfg, **QUIET).frame.set_index("CEInputID")
    assert f.loc["EXAMPLE_2", "ElecBen"] > 0                    # the air conditioner, on the example 8,760 profile
    assert f.loc["EXAMPLE_4", "GasBen"] > 0                     # the boiler, on the example gas profile

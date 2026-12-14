"""Retail rates (0.1.114): the 2026 ACC's CET Version 2028 rates, the SCE / SCG stand-ins, names matched ignoring case, and supplied rates
(overrides.load_rates, RunConfig.rates_file) replacing the built-in rows of their ACC and utility."""
import zipfile

import pandas as pd
import pytest

from recet import jobspec, overrides, paths, runtime, templates
from recet.pipeline import rate_schedules as rs

RAW = paths.package_data("cet_tables")


@pytest.fixture(autouse=True)
def _clean():
    rs.set_user_rates(None)
    runtime.clear_caches()
    yield
    rs.set_user_rates(None)
    runtime.clear_caches()


def _raw(kind: str, pa: str, version: int, schedule: str) -> dict[int, float]:
    t = pd.read_parquet(RAW / f"rate_schedule_{kind}.parquet")
    t = t[(t.PA == pa) & (t.Version == version) & (t.Schedule == schedule)].dropna(subset=["Year"])
    return dict(zip(t.Year.astype(int), t["RateE" if kind == "elec" else "RateG"]))


def test_the_2026_acc_reads_cet_version_2028_rates():
    assert rs.RATE_CET_VERSION[2028] == 2026 and 2027 not in rs.RATE_CET_VERSION
    assert rs.get_elec_rate_years("PGE", "Residential", 2026) == _raw("elec", "PGE", 2028, "Residential")
    assert rs.get_gas_rate_years("SDGE", "Residential", 2026) == _raw("gas", "SDGE", 2028, "Residential")
    assert rs.get_elec_rate_years("PGE", "Residential", 2026) != _raw("elec", "PGE", 2027, "Residential")
    assert rs.get_elec_rate_years("PGE", "Residential", 2024) == _raw("elec", "PGE", 2026, "Residential")


def test_names_match_ignoring_case():
    # CET's Version 2028 PG&E rates call the schedule "AGRICULTURAL"; the mapping says "Agricultural"
    assert rs.get_elec_rate_years("PGE", "agricultural", 2026) == _raw("elec", "PGE", 2028, "AGRICULTURAL")
    assert rs.get_gas_rate_years("PGE", "residential", 2026) == _raw("gas", "PGE", 2028, "Residential")


def test_scg_electric_is_sces_and_sce_gas_is_scgs_on_every_acc():
    assert rs.rates_pa("SCG", "Electric") == "SCE" and rs.rates_pa("SCE", "Gas") == "SCG"
    assert rs.rates_pa("PGE", "Electric") == "PGE" and rs.rates_pa("SCG", "Gas") == "SCG"
    for acc in (2020, 2021, 2022, 2024, 2026):
        assert rs.get_elec_rate_years("SCG", "Residential", acc) == rs.get_elec_rate_years("SCE", "Residential", acc) is not None
    for acc in (2022, 2024, 2026):  # CET's 2020 and 2021 ACC rows map SCG's gas sectors to schedules it has no rates for: no gas bill for either utility
        assert rs.get_gas_rate_years("SCE", "Residential", acc) == rs.get_gas_rate_years("SCG", "Residential", acc) is not None
    assert rs.get_gas_rate_years("SCG", "Residential", 2020) is None
    # SCG's own mapping is used where it has the sector and SCE's does not (Office), the rates are SCE's
    assert rs.get_elec_rate_years("SCG", "Office", 2026) == rs.get_elec_rate_years("SCE", "Small_Office", 2026) == _raw("elec", "SCE", 2028, "Commercial")


def _supplied_pge(tmp_path, factor=2.0):
    book = templates.rates_template("2026")
    pge = {k: v[v.PA == "PGE"].copy() for k, v in book.items()}
    pge["ElectricRates"]["RateE"] *= factor
    out = tmp_path / "pge.xlsx"
    with pd.ExcelWriter(out) as xw:
        for k, v in pge.items():
            v.to_excel(xw, sheet_name=k, index=False)
    return out


def test_supplied_rates_replace_only_their_acc_and_utility(tmp_path):
    before = {pa: rs.get_elec_rate_years(pa, "Residential", 2026) for pa in ("PGE", "SCE")}
    old_2024 = rs.get_elec_rate_years("PGE", "Residential", 2024)
    tables, notes = overrides.load_rates(_supplied_pge(tmp_path))
    assert notes == [] and set(tables) == set(rs.TABLES)
    rs.set_user_rates(tables)
    runtime.clear_caches()
    after = rs.get_elec_rate_years("PGE", "Residential", 2026)
    assert after == pytest.approx({y: 2 * r for y, r in before["PGE"].items()}, rel=1e-12)
    assert rs.get_elec_rate_years("SCE", "Residential", 2026) == before["SCE"]
    assert rs.get_elec_rate_years("PGE", "Residential", 2024) == old_2024
    rec = rs.record([2026])["acc"]["2026"]
    assert rec["electric_rates"] == {"supplied": ["PGE"], "built_in": "CET Version 2028"}


def test_a_table_without_acc_is_for_the_runs_acc(tmp_path):
    t = templates.rates_template("2026")["ElectricRates"].drop(columns="ACC")
    t = t[t.PA == "SDGE"]
    f = tmp_path / "e.csv"
    t.to_csv(f, index=False)
    tables, _ = overrides.load_rates(f)
    assert list(tables) == ["electric_rates"] and tables["electric_rates"]["ACC"].isna().all()
    filled = overrides.fill_rate_acc(tables, 2024)
    assert set(filled["electric_rates"]["ACC"]) == {2024}


def test_cets_own_export_is_read_by_version(tmp_path):
    t = pd.read_parquet(RAW / "rate_schedule_gas.parquet")
    f = tmp_path / "rates.zip"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("E3RateScheduleGas.csv", t.to_csv(index=False))
        z.writestr("__MACOSX/._E3RateScheduleGas.csv", "x")
    tables, notes = overrides.load_rates(f)
    g = tables["gas_rates"]
    assert set(g["ACC"]) == {2017, 2018, 2019, 2020, 2021, 2022, 2024, 2026}
    assert len(g[g.ACC == 2026]) == len(t[t.Version == 2028])
    assert any("Version column" in n for n in notes)


@pytest.mark.parametrize("bad, message", [
    (lambda t: t.assign(RateE=-1.0), "negative"),
    (lambda t: t.assign(RateE=None), "blank"),
    (lambda t: t.assign(Year="x"), "Year"),
    (lambda t: pd.concat([t, t.head(1)]), "repeated"),
])
def test_bad_rates_are_refused(tmp_path, bad, message):
    t = bad(templates.rates_template("2026")["ElectricRates"].head(20))
    f = tmp_path / "bad.csv"
    t.to_csv(f, index=False)
    with pytest.raises(overrides.OverrideError, match=message):
        overrides.load_rates(f)


def test_a_mapping_to_a_schedule_with_no_rates_is_noted(tmp_path):
    book = templates.rates_template("2026")
    f = tmp_path / "r.xlsx"
    with pd.ExcelWriter(f) as xw:
        book["ElectricRates"][book["ElectricRates"].Schedule != "Residential"].to_excel(xw, sheet_name="ElectricRates", index=False)
        book["ElectricMapping"].to_excel(xw, sheet_name="ElectricMapping", index=False)
    _, notes = overrides.load_rates(f)
    assert any("no electric rates" in n for n in notes)


def test_the_job_spec_takes_a_rates_file():
    assert jobspec.FILE_INPUTS["rates"] == "rates_file"


def test_rates_template_every_acc():
    # CET's 2020/2021 ACC exports have rate rows with a blank Year; the template leaves them out, as pricing does.
    from recet import versions
    for acc in sorted({str(v.acc) for v in versions.BUILTIN.values()}):
        book = templates.rates_template(acc)
        for sheet in ("ElectricRates", "GasRates"):
            assert len(book[sheet]) and book[sheet]["Year"].notna().all(), (acc, sheet)

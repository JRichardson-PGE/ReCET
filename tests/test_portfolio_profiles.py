"""The combined profiles (Jake, 2026-12-13): the 8,760 electric profile and the monthly gas profile, one row per year, hour (month) and PA, with net and gross
quantities and, for "costs", the TRC dollars undiscounted. Discounted to the First Year they add up to the measure-level ElecBen / ElecSupplyCost and
GasBen / GasSupplyCost, a run in parts gives the same files, and the peaks table reads the profile."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from recet import gas_monthly_profile, outputs, profile8760, versions
from recet.jobs import RunConfig, run_job
from recet.pipeline import discount_settings
from recet.pipeline.engine import QUARTER_BOUNDS
from doc_examples import run_example_result
from test_chunked import CHUNK, _cfg, _job, _same

QUIET = dict(log=lambda s: None)


def _discount(year, quarter, base_year: int, acc_key: str = "2026"):
    rate = discount_settings.get_discount_rate_qtr("PGE", versions.BUILTIN[acc_key].acc)
    return 1.0 / (1.0 + rate) ** ((np.asarray(year) - base_year) * 4 + np.asarray(quarter))


def _hour_quarter(hour_of_year):
    h = np.asarray(hour_of_year) - 1
    return np.searchsorted([hi for _lo, hi in QUARTER_BOUNDS], h, side="right")


@pytest.mark.parametrize("key", ["A", "B"])
def test_discounted_profiles_add_up_to_the_benefits_and_supply_costs(tmp_path, key):
    """Example B is a fuel-substitution heat pump with 5% market effects and a second baseline: its added electric load is a supply cost, its gas savings a
    benefit, and both profiles discounted give exactly its ElecSupplyCost and GasBen."""
    r = run_example_result(tmp_path, key, portfolio_8760="costs", portfolio_gas_monthly="costs", components=True)
    f = r.frame.iloc[0]
    base = int(f["Used_Year"]) if "Used_Year" in r.frame else int(str(f["ClaimYearQuarter"])[:4])
    e = outputs.read_table(r.files["portfolio_8760"])
    assert list(e.columns[:6]) == ["Year", "HourOfYear", "DateTime", "PA", "Net_kWh", "Gross_kWh"] and set(e["PA"]) == {"PGE"}
    d = _discount(e["Year"], _hour_quarter(e["HourOfYear"]), base)
    for side in ("ElecBen", "ElecSupplyCost"):
        assert (e[f"Net_{side}"] * d).sum() == pytest.approx(f[side], rel=1e-9, abs=1e-6), side
    comps = [c for c in e.columns if c.startswith("Net_ElecValue_")]
    assert comps and (e[comps].sum(axis=1) * d).sum() == pytest.approx(f["ElecBen"] - f["ElecSupplyCost"], rel=1e-9, abs=1e-6)
    g = outputs.read_table(r.files["portfolio_gas_monthly"])
    assert list(g.columns[:5]) == ["Year", "Month", "PA", "Net_Therms", "Gross_Therms"]
    dg = _discount(g["Year"], (g["Month"] - 1) // 3, base)
    for side in ("GasBen", "GasSupplyCost"):
        assert (g[f"Net_{side}"] * dg).sum() == pytest.approx(f[side], rel=1e-9, abs=1e-6), side
    if key == "B":
        assert f["ElecSupplyCost"] > 0 and (e["Net_ElecBen"] == 0).all() and (e["Net_ElecSupplyCost"] >= 0).all()
    # gross has no NTG and no market effects
    ntg = float(f["NTGRkWh"]) if "NTGRkWh" in r.frame else None
    if ntg:
        meb = 0.05 if key == "B" else 0.0
        assert e["Net_kWh"].sum() == pytest.approx(e["Gross_kWh"].sum() * (ntg + meb), rel=1e-9)


def test_the_kwh_choice_writes_no_dollars_and_the_profile_is_always_csv(tmp_path):
    m, pc = _job(tmp_path)
    r = run_job(_cfg(tmp_path, m, pc, run_name="k", chunk_size=0, portfolio_8760="kwh", output_format="xlsx"), **QUIET)
    assert r.files["portfolio_8760"].name.endswith(".csv")
    e = outputs.read_table(r.files["portfolio_8760"])
    assert list(e.columns) == ["Year", "HourOfYear", "DateTime", "PA", "Net_kWh", "Gross_kWh"]
    assert len(e) == 8760 * e["Year"].nunique()                     # one PA
    assert "portfolio_gas_monthly" not in r.files


@pytest.mark.parametrize("extra", [{"portfolio_8760": "kwh"}, {"portfolio_8760": "costs", "components": True, "market_effects": 0.05}])
def test_parts_give_the_same_profile_and_peaks(tmp_path, extra):
    m, pc = _job(tmp_path)
    whole = run_job(_cfg(tmp_path, m, pc, run_name="whole", chunk_size=0, **extra), **QUIET)
    parts = run_job(_cfg(tmp_path, m, pc, run_name="parts", chunk_size=CHUNK, **extra), **QUIET)
    for key in ("portfolio_8760", "portfolio_8760_peaks"):
        _same(outputs.read_table(whole.files[key]), outputs.read_table(parts.files[key]))


def test_every_year_a_measure_is_in_service(tmp_path):
    """The profile covers every year some measure is in service, quarter by quarter: a measure claimed in Q3 has no hours in the first half of its year."""
    m, pc = _job(tmp_path)
    meas = pd.read_csv(m, sep="|", dtype=str, keep_default_na=False)
    meas.loc[0, "EUL_Yrs"] = "13.5"
    meas.to_csv(m, sep="|", index=False)
    r = run_job(_cfg(tmp_path, m, pc, run_name="y", chunk_size=0, portfolio_8760="kwh"), **QUIET)
    e = outputs.read_table(r.files["portfolio_8760"])
    loaded = meas.assign(start=meas["ClaimYearQuarter"].str[:4].astype(int) + (meas["ClaimYearQuarter"].str[-1].astype(int) - 1) / 4)
    end = loaded["start"] + loaded["EUL_Yrs"].astype(float)
    assert sorted(e["Year"].unique()) == list(range(int(loaded["start"].min()), int(np.ceil(end.max()))))


def test_peaks_report_added_load():
    prof = profile8760.Profile(["Net_kWh", "Gross_kWh"], 8760)
    prof.block(2028, "PGE")[0] = np.r_[[-5.0], np.ones(8759)]
    prof.block(2028, "SCE")[0] = np.ones(8760)
    pk = profile8760.peaks(prof).set_index("value")
    assert pk.loc["PGE", "max_added_load_hour_of_year"] == 1 and pk.loc["PGE", "max_added_load_kwh"] == -5.0 and pk.loc["PGE", "peak_kwh"] == 1.0
    assert pk.loc["all measures", "peak_kwh"] == 2.0 and pk.loc[["PGE", "SCE"], "share_of_portfolio_peak"].sum() == pytest.approx(1.0)


def test_old_settings_still_read():
    assert RunConfig(measures="m.csv", portfolio_8760=True).portfolio_8760 == "kwh"
    assert RunConfig(measures="m.csv", portfolio_8760=False).portfolio_8760 == "none"
    assert RunConfig(measures="m.csv", portfolio_gas_monthly="").portfolio_gas_monthly == "none"
    with pytest.raises(ValueError, match="combined profile"):
        profile8760.mode_of("hourly")
    with pytest.raises(ValueError, match="combined gas profile"):
        gas_monthly_profile.mode_of("kwh")
    assert profile8760.years_text([2030, 2028, 2029, 2035]) == "2028-2030, 2035"

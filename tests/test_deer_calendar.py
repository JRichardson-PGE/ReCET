"""The legacy DEER profiles are drawn on 1991 (0.1.107, Jake 2026-12-08, confirmed with the CEDARS team): a profile named "DEER:..." with no year stated is
aligned from 1991's weekdays, every other profile with no year from 2009's."""
from __future__ import annotations

import datetime

import numpy as np
import pandas as pd

from recet import overrides, paths, profile_library, runtime
from recet.pipeline import real_impact_profiles as rip
from test_profile_library import REF


def test_1991_starts_on_a_tuesday_and_moves_one_day():
    assert datetime.date(1991, 1, 1).weekday() == 1
    assert rip.DEER_REPRESENTS_YEAR == profile_library.DEER_REPRESENTS_YEAR == overrides.DEER_REPRESENTS_YEAR == 1991
    assert rip.DEFAULT_REPRESENTS_YEAR == profile_library.DEFAULT_REPRESENTS_YEAR == overrides.DEFAULT_REPRESENTS_YEAR == 2009
    assert rip.alignment_offset_days(1991, 2018) == -1                     # the 2024 / 2026 ACCs (2009 gave -3)
    assert rip.alignment_offset_days(1991, 2020) == 1                      # the 2021 / 2022 ACCs (2009 gave -1)
    assert rip.alignment_offset_days(1991, 2025) == 1                      # the 2020 ACC
    s = np.arange(8760, dtype=float)
    assert np.array_equal(rip.shift_to_acc(s, 1991, 2018), np.roll(s, 24))   # shifted[i] = shape[i - 24]


def test_the_library_draws_deer_names_on_1991():
    try:
        paths.set_reference_dir(REF)
        runtime.clear_caches()
        cat = rip._catalog()
        deer = cat["end_use_name"].str.startswith("DEER:")
        blank = cat["year_represented"].isna()
        assert (deer & blank).any() and not (~deer & blank).any()          # in CEDARS' library only the DEER rows have no year
        assert (cat.loc[deer & blank, "represents_year"] == 1991).all()
        assert (cat.loc[~blank, "represents_year"] == cat.loc[~blank, "year_represented"].astype(int)).all()   # a stated year is kept
        pid = int(cat.loc[deer & blank, "id"].iloc[0])
        assert rip.profile_meta(pid) == {"represents_year": 1991, "is_deer": True}
    finally:
        runtime.clear_caches()


def test_a_supplied_profile_without_a_year(tmp_path):
    rows = []
    for name in ("DEER:Custom_Test", "Custom_Test"):
        rows.append(pd.DataFrame({"end_use_name": name, "pa": "PGE", "target_sector": "Res", "climate_zone": "13",
                                  "hour_of_year": np.arange(1, 8761), "impact": 1 / 8760}))
    p = tmp_path / "p.csv"
    pd.concat(rows).to_csv(p, index=False)
    u = overrides.load_user_profiles(p)
    assert u.lookup("DEER:Custom_Test", "PGE", "Res", "13")[1] == 1991
    assert u.lookup("Custom_Test", "PGE", "Res", "13")[1] == 2009
    with_year = pd.concat(rows).assign(represents_year=2012)
    with_year.to_csv(p, index=False)
    assert overrides.load_user_profiles(p).lookup("DEER:Custom_Test", "PGE", "Res", "13")[1] == 2012   # a stated year wins


def test_an_old_system_zone_catalog_is_not_used_for_deer_profiles(monkeypatch):
    from recet.pipeline import system_zones
    try:
        paths.set_reference_dir(REF)
        runtime.clear_caches()
        cat = rip._catalog()
        row = cat.loc[cat["end_use_name"].str.startswith("DEER:")].iloc[0]
        deer_id = rip.match_profile_id(row["end_use_name"], row["iou_ac_territory"], row["target_sector"])[0]
        others = cat.loc[~cat["end_use_name"].str.startswith("DEER:") & cat["shape_id"].notna()]
        other = next(r for _, r in others.iterrows() if rip.match_profile_id(r["end_use_name"], r["iou_ac_territory"], r["target_sector"])[0] is not None)
        other_id = rip.match_profile_id(other["end_use_name"], other["iou_ac_territory"], other["target_sector"])[0]
        assert rip.profile_meta(deer_id)["is_deer"] and not rip.profile_meta(other_id)["is_deer"]
        monkeypatch.setattr(system_zones, "catalog_usable", lambda: ("2024", ""))
        monkeypatch.setattr(system_zones, "_catalog", lambda: {("2024", deer_id): "99", ("2024", int(other_id)): "98"})
        monkeypatch.setattr(system_zones, "_build_info", lambda: {"acc": {"2024": {}}})                  # built before 0.1.107
        monkeypatch.setattr(system_zones, "zone_totals", lambda pa, shapes, year, *a, **k: {"13": float(year)})
        system_zones.resolve.cache_clear()
        old = system_zones.resolve(row["end_use_name"], row["iou_ac_territory"], row["target_sector"])
        assert old.source.startswith("calculated") and "older DEER calendar" in old.source and old.totals == {"13": 1991.0}
        o = system_zones.resolve(other["end_use_name"], other["iou_ac_territory"], other["target_sector"])
        assert (o.zone, o.source) == ("98", "catalog")                                               # other profiles still read it
        monkeypatch.setattr(system_zones, "_build_info", lambda: {"acc": {"2024": {}}, "deer_represents_year": 1991})
        system_zones.resolve.cache_clear()
        assert system_zones.resolve(row["end_use_name"], row["iou_ac_territory"], row["target_sector"]).source == "catalog"
    finally:
        system_zones.resolve.cache_clear()
        runtime.clear_caches()

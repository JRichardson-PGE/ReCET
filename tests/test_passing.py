"""Price what passes (Jake, 2026-12-13): the records with a record-level format problem are left out and listed, and the rest are priced; off, any
such problem stops the run as before."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from recet import passing, preflight
from recet.jobs import RunConfig, run_job
from conftest import make_electric_acc, make_flat_profile_csv, make_measure_csv


def _job(tmp_path, bad: dict[str, dict]) -> "Path":  # noqa: F821
    """A Measure.csv of a clean record GOOD plus one record per entry of `bad` (CEInputID -> the values that break it)."""
    lines = make_measure_csv(tmp_path / "good.csv", CEInputID="GOOD").read_text(encoding="utf-8").splitlines()
    rows = [lines[0], lines[1]]
    for i, (cid, values) in enumerate(bad.items()):
        one = make_measure_csv(tmp_path / f"bad{i}.csv", **{"CEInputID": cid, **values}).read_text(encoding="utf-8").splitlines()
        rows.append(one[1])
    path = tmp_path / "Measure.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


BAD = {
    "BAD_CYQ": {"ClaimYearQuarter": "2028-1"},
    "BAD_IOU": {"IOU_AC_Territory": "PACIFIC"},
    "BAD_NUMBER": {"NumUnits": "ten"},
    "BAD_BLANK": {"NTGRkWh": ""},
    "BAD_LIFE": {"EUL_Yrs": "5", "RUL_Yrs": "8"},
}


def test_leave_out_lists_each_record_and_keeps_the_rest(tmp_path):
    path = _job(tmp_path, BAD)
    left = passing.leave_out(path, tmp_path / "passing")
    assert left is not None and left.records == 5 and left.kept == 1
    kept = pd.read_csv(left.measures, sep="|", dtype=str, keep_default_na=False)
    assert kept["CEInputID"].tolist() == ["GOOD"]
    t = left.table.set_index("CEInputID")
    assert t.loc["BAD_CYQ", "Problem"] == "bad_claim_year_quarter" and t.loc["BAD_CYQ", "Record"] == 2
    assert t.loc["BAD_IOU", "Problem"] == "bad_iou" and t.loc["BAD_NUMBER", "Column"] == "NumUnits"
    assert t.loc["BAD_BLANK", "Problem"] == "blank_required_value" and t.loc["BAD_LIFE", "Problem"] == "rul_above_eul"
    assert set(left.table["Problem"]) <= set(preflight.RECORD_LEVEL)
    assert preflight.check_inputs(left.measures).ok, "the records left in pass preflight's record checks"
    assert left.record()["problems"] == {"bad_claim_year_quarter": 1, "bad_iou": 1, "blank_required_value": 1, "non_numeric": 1, "rul_above_eul": 1}


def test_every_copy_of_a_repeated_id_is_left_out_across_blocks(tmp_path):
    lines = make_measure_csv(tmp_path / "m.csv", CEInputID="SAME").read_text(encoding="utf-8").splitlines()
    other = make_measure_csv(tmp_path / "o.csv", CEInputID="OTHER").read_text(encoding="utf-8").splitlines()
    path = tmp_path / "Measure.csv"
    path.write_text("\n".join([lines[0], lines[1], other[1], lines[1]]) + "\n", encoding="utf-8")
    left = passing.leave_out(path, tmp_path / "passing", rows=1)               # one record a block: the repeat is in another block
    assert left.records == 2 and left.kept == 1
    assert left.table["Record"].tolist() == [1, 3] and set(left.table["Problem"]) == {"duplicate_id"}


def test_a_clean_job_or_a_file_problem_is_left_as_it_is(tmp_path):
    assert passing.leave_out(_job(tmp_path, {}), tmp_path / "p") is None
    no_cols = tmp_path / "cols.csv"
    no_cols.write_text("CEInputID|PrgID\nA|P\n", encoding="utf-8")
    assert passing.leave_out(no_cols, tmp_path / "p") is None                 # a required column missing: preflight stops the run


def test_every_record_level_error_preflight_reports_is_one_leave_out_handles(tmp_path):
    """One definition of the checks: what preflight reports as a record-level error is what price what passes leaves out."""
    path = _job(tmp_path, {**BAD, "": {}, "NEG": {"EUL_Yrs": "-1", "RUL_Yrs": "0"}})
    codes = {i.code for i in preflight.check_inputs(path).errors}
    assert codes <= set(preflight.RECORD_LEVEL) and {"blank_id", "negative_life"} <= codes
    left = passing.leave_out(path, tmp_path / "passing")
    assert codes == set(left.table["Problem"])


def _reference(tmp_path):
    ref = tmp_path / "ref"
    (ref / "acc" / "2026").mkdir(parents=True, exist_ok=True)
    make_electric_acc(ref / "acc" / "2026" / "electric_hourly.parquet")
    return ref


def _cfg(tmp_path, **kw):
    return RunConfig(measures=str(_job(tmp_path, BAD)), out_dir=str(tmp_path / "out"), acc_version="2026", reference_dir=str(_reference(tmp_path)),
                     profiles_8760_file=str(make_flat_profile_csv(tmp_path / "p.csv")), emissions=False, output_format="csv", **kw)


def test_a_run_stops_on_a_format_problem_unless_it_prices_what_passes(tmp_path):
    with pytest.raises(RuntimeError, match="blocking problems"):
        run_job(_cfg(tmp_path, run_name="strict"), log=lambda s: None)
    r = run_job(_cfg(tmp_path, run_name="passes", price_what_passes=True), log=lambda s: None)
    assert r.frame["CEInputID"].tolist() == ["GOOD"] and r.frame.loc[0, "ElecBen"] > 0
    table = pd.read_csv(r.files["left_out_records"], encoding="utf-8-sig")
    assert list(table.columns) == passing.LEFT_OUT_COLUMNS and len(table) == 5
    assert any("5 records with a format problem were left out and 1 priced" in n for n in r.notes)
    settings = json.loads((r.run_dir / "run_settings.json").read_text(encoding="utf-8"))
    assert settings["price_what_passes"]["records_left_out"] == 5 and settings["config"]["price_what_passes"] is True
    assert settings["inputs"]["measures"].endswith("Measure.csv") and "_passing" not in settings["inputs"]["measures"]
    assert not (r.run_dir / "_passing").exists()


def test_a_run_in_parts_prices_what_passes_the_same(tmp_path):
    whole = run_job(_cfg(tmp_path, run_name="whole", price_what_passes=True, chunk_size=0), log=lambda s: None)
    parts = run_job(_cfg(tmp_path, run_name="parts", price_what_passes=True, chunk_size=1), log=lambda s: None)
    a = pd.read_csv(whole.files["measure_level"], encoding="utf-8-sig")
    b = pd.read_csv(parts.files["measure_level"], encoding="utf-8-sig")
    assert a["CEInputID"].tolist() == b["CEInputID"].tolist() == ["GOOD"]
    assert a["ElecBen"].iloc[0] == pytest.approx(b["ElecBen"].iloc[0])


def test_a_run_with_every_record_left_out_stops(tmp_path):
    cfg = _cfg(tmp_path, run_name="none", price_what_passes=True)
    path = _job(tmp_path, {"ONLY": {"ClaimYearQuarter": "x"}})
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")   # the bad record alone
    cfg.measures = str(path)
    with pytest.raises(RuntimeError, match="every record has a format problem"):
        run_job(cfg, log=lambda s: None)


def test_a_cet_replica_refuses_it():
    from recet.cet_versions import job as cet_job
    assert any(f == "price_what_passes" for f, _ in cet_job.REFUSED)

"""The ACC check (Jake, 2026-12-13; it replaced the check against the ACCs that normally apply to a program year): records whose own ACCVersion is not
the run's ACC are flagged -- in preflight and run_settings.json -- and still priced on their own. The built-in filing table stays as help."""
from __future__ import annotations

import json

import pytest

from recet import preflight, versions
from recet.jobs import RunConfig, run_job
from conftest import make_electric_acc, make_flat_profile_csv, make_measure_csv


def test_which_accs_apply_to_a_program_year():
    # claims: the ACC of the year's final budget filing, one per year
    assert versions.expected_accs(2026, "claims") == {2024}
    assert versions.expected_accs(2028, "claims") == {2026}
    assert versions.expected_accs(2030, "claims") == {2028}
    assert versions.expected_accs(2036, "claims") is None                  # after CLAIMS_LAST_YEAR: not checked
    # any filing: every filing covering the year
    assert versions.expected_accs(2028) == {2024, 2026}
    assert versions.expected_accs(2030) == {2024, 2026, 2028}
    assert versions.expected_accs(2019) is None                            # before the first filing in the table
    # one filing: its ACC within its program years, nothing outside them
    assert versions.expected_accs(2028, "2028-2035-application") == {2024}
    assert versions.expected_accs(2029, "true-up-advice-letter-september-2027") == {2026}
    assert versions.expected_accs(2027, "2028-2035-application") == set()
    with pytest.raises(ValueError):
        versions.expected_accs(2028, "no-such-filing")


def test_every_filing_has_a_key_and_a_purpose_label():
    keys = [k for k, _ in versions.acc_purposes()]
    assert keys[:2] == ["", "claims"] and set(keys[2:]) == set(versions.FILINGS) and len(versions.FILINGS) == len(versions.BUDGET_FILING_ACC)
    assert "2028-2035-application" in versions.FILINGS


def test_the_acc_year_of_a_version_key():
    assert versions.acc_year_of("2026") == 2026 and versions.acc_year_of("2030") == 2030 and versions.acc_year_of("2026-draft") is None


def _two_measures(tmp_path):
    a = make_measure_csv(tmp_path / "a.csv", CEInputID="ON_RUN", ACCVersion="").read_text(encoding="utf-8").splitlines()
    b = make_measure_csv(tmp_path / "b.csv", CEInputID="ON_2024", ACCVersion="2024").read_text(encoding="utf-8").splitlines()
    path = tmp_path / "Measure.csv"
    path.write_text("\n".join([a[0], a[1], b[1]]) + "\n", encoding="utf-8")          # both claimed in 2028
    return path


def _reference(tmp_path):
    ref = tmp_path / "ref"
    for year in (2026, 2024):
        (ref / "acc" / str(year)).mkdir(parents=True)
        make_electric_acc(ref / "acc" / str(year) / "electric_hourly.parquet")
    return ref


def _run(tmp_path, **kw):
    return run_job(RunConfig(measures=str(_two_measures(tmp_path)), out_dir=str(tmp_path / "out"), run_name="any", acc_version="2026",
                             reference_dir=str(_reference(tmp_path)), profiles_8760_file=str(make_flat_profile_csv(tmp_path / "p.csv")), emissions=False,
                             **kw), log=lambda s: None)


def test_a_record_on_another_acc_than_the_runs_is_flagged_and_still_priced(tmp_path):
    r = _run(tmp_path, acc_purpose="claims")                                 # an old job spec's Priced for: accepted, no effect
    f = r.frame.set_index("CEInputID")
    assert "ACCCheck" not in f.columns                                       # the check is in preflight and run_settings, not the measure table
    assert f.loc["ON_2024", "ElecBen"] > 0                                   # flagged, not stopped
    assert r.acc_check["flagged"] == 1 and r.acc_check["measures"] == 2 and r.acc_check["acc"] == 2026
    rows = {(x["acc"], x["program_year"]): x for x in r.acc_check["by_acc_and_year"]}
    assert rows[(2024, 2028)]["status"] == "flagged" and rows[(2024, 2028)]["expected_accs"] == [2026] and rows[(2026, 2028)]["status"] == "ok"
    settings = json.loads((r.run_dir / "run_settings.json").read_text(encoding="utf-8"))
    assert settings["acc_check"]["flagged"] == 1
    text = (r.run_dir / "preflight.txt").read_text(encoding="utf-8")
    assert "acc_not_the_runs" in text and "ACC check: 1 of 2 measures priced on an ACC other than the run's ACC (2026 ACC)" in text


def test_the_flag_points_at_the_records_accversion(tmp_path):
    rep = preflight.check_inputs(_two_measures(tmp_path), acc=versions.resolve_acc("2026", tmp_path / "e.parquet", None))
    hit = [i for i in rep.issues if i.code == "acc_not_the_runs"]
    assert len(hit) == 1 and hit[0].count == 1 and "the 2024 ACC" in hit[0].message and "the run's 2026 ACC" in hit[0].message
    assert hit[0].cells == [("Measure", 1, "ACCVersion")] and hit[0].severity == "warning"
    same = preflight.check_inputs(_two_measures(tmp_path), acc=versions.resolve_acc("2024", tmp_path / "e.parquet", None))
    assert not [i for i in same.issues if i.code == "acc_not_the_runs"]          # on a 2024 run both records are on the run's ACC


def test_the_check_adds_up_over_parts(tmp_path):
    lines = make_measure_csv(tmp_path / "a.csv", ACCVersion="").read_text(encoding="utf-8").splitlines()
    head = lines[0].split("|")
    i = head.index("ACCVersion")

    def row(n):
        cells = lines[1].replace("T1", f"T{n}", 1).split("|")
        cells[i] = "2024" if n % 2 else ""
        return "|".join(cells)
    path = tmp_path / "M.csv"
    path.write_text("\n".join([lines[0], *(row(n) for n in range(7))]) + "\n", encoding="utf-8")
    acc = versions.resolve_acc("2026", tmp_path / "e.parquet", None)
    whole = preflight.check_inputs(path, acc=acc)
    parts = preflight.check_inputs(path, acc=acc, chunk_size=3)
    assert whole.acc_check == parts.acc_check and whole.acc_check["flagged"] == 3
    assert whole.stats["ACC check"] == parts.stats["ACC check"]

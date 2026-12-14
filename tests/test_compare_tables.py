"""outputs.compare_tables: two runs' measure-level files compared part by part give what compare_frames gives on the whole tables."""
import numpy as np
import pandas as pd
import pytest

from recet import outputs


def _runs(n=1_000, seed=0):
    rng = np.random.default_rng(seed)
    a = pd.DataFrame({"CEInputID": [f"M{i:05d}" for i in range(n)], "PrgID": [f"P{i % 7}" for i in range(n)],
                      "MeasDescription": ["lamp"] * n, "IOU_AC_Territory": ["PGE"] * n,
                      "ElecPricingStatus": ["PRICED"] * n, "GasPricingStatus": [None] * n, "Other": ["x"] * n})
    for c in ("ElecBen", "GasBen", "TRCCost", "TRCRatio"):
        a[c] = rng.normal(100, 30, n)
    b = a.copy()
    for c in ("ElecBen", "GasBen", "TRCCost", "TRCRatio"):
        b[c] = a[c] * rng.normal(1.1, 0.05, n)
    a.loc[3, "ElecBen"] = 0.0                                  # a 0 gives no pct
    b.loc[5, "GasPricingStatus"] = "UNPRICED"
    return a, b


def _compare(a, b, tmp_path, fmt_in, fmt_out="parquet", chunk_rows=128):
    pa_, pb_ = (outputs.write_table(df, tmp_path / name, fmt_in) for df, name in ((a, "measure_level_a"), (b, "measure_level_b")))
    w = outputs.TableWriter(tmp_path / "comparison", fmt_out, max(len(a), len(b)))
    summ = outputs.compare_tables(pa_, pb_, "accA", "accB", w, chunk_rows=chunk_rows, work_dir=tmp_path)
    return outputs.read_table(w.close()), summ


def _same(got, want):
    key = "CEInputID"
    got = got.sort_values(key).reset_index(drop=True)
    want = want.sort_values(key).reset_index(drop=True)[list(got.columns)]
    assert list(got.columns) == list(want.columns)
    for c in got.columns:                                       # a blank is None, NaN or "" depending on the file it was read from
        if "Status" in c:
            got[c], want[c] = got[c].astype(object).where(got[c].notna(), ""), want[c].astype(object).where(want[c].notna(), "")
    pd.testing.assert_frame_equal(got, want, check_dtype=False)


@pytest.mark.parametrize("fmt_in", ["parquet", "csv.zip", "csv"])
def test_parts_in_the_same_order_are_compared_row_by_row(tmp_path, fmt_in):
    a, b = _runs()
    got, summ = _compare(a, b, tmp_path, fmt_in)
    per, want_summ = outputs.compare_frames(a, b, "accA", "accB")
    assert got["CEInputID"].tolist() == a["CEInputID"].tolist()            # the measure-level file's order
    _same(got, per)
    pd.testing.assert_frame_equal(summ, want_summ, check_exact=False, rtol=1e-12)
    assert "Other" not in "".join(got.columns) and "TRCRatio" not in summ["metric"].tolist()


def test_runs_whose_measures_differ_are_matched_on_the_key(tmp_path):
    a, b = _runs()
    b = b.drop(index=[10, 500]).sample(frac=1, random_state=1)              # two measures missing, the rest shuffled
    b = pd.concat([b, b.iloc[:1].assign(CEInputID="ONLY_B")], ignore_index=True)
    got, summ = _compare(a, b, tmp_path, "parquet", fmt_out="csv.zip")
    per, want_summ = outputs.compare_frames(a, b, "accA", "accB")
    assert len(got) == len(a) + 1 and not list(tmp_path.glob("compare_*"))   # its bucket files are gone
    _same(got, per)
    pd.testing.assert_frame_equal(summ, want_summ, check_exact=False, rtol=1e-12)


def test_table_rows_and_columns_without_reading_the_table(tmp_path):
    a, _ = _runs(300)
    for fmt in ("parquet", "csv.zip"):
        p = outputs.write_table(a, tmp_path / f"t_{fmt.replace('.', '_')}", fmt)
        assert outputs.table_rows(p) == 300 and outputs.table_columns(p) == list(a.columns)

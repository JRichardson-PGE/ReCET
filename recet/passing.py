"""Price what passes (Jake, 2026-12-13): an option that leaves out the Measure.csv records with a record-level format problem and prices the
rest, instead of stopping the whole run.

The record-level problems are preflight's (`preflight.RECORD_LEVEL`): a blank or repeated CEInputID, a ClaimYearQuarter not like 2028Q1, an
IOU_AC_Territory not one of the four, a non-numeric value, a required value left blank, a negative life, RUL_Yrs above EUL_Yrs. Every
record with one of them is left out (every copy of a repeated CEInputID: which copy was meant cannot be told), and each problem is listed in
the run's left-out records table, one row per record and column, so nothing is dropped silently. A problem with the file itself (no
delimiter, a required column missing, an unreadable ProgramCost.csv) and every other preflight error still stop the run.

`leave_out` reads Measure.csv in blocks (a 2,000,000-row job never sits whole in memory), applies the same checks as preflight
(`preflight.record_checks`, one definition), and writes the records that pass to a pipe-delimited file with ReCET's column names, which the
run then prices as its Measure.csv. A job with no such problem is left as it is.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import preflight
from .pipeline import delimited

LEFT_OUT_COLUMNS = ["Record", "CEInputID", "Column", "Problem", "Message"]
BLOCK_ROWS = 200_000


@dataclass
class LeftOut:
    measures: Path                                   # the Measure.csv to price: the records that pass
    source: Path = Path()                            # the Measure.csv given
    records: int = 0                                 # records left out
    kept: int = 0                                    # records priced
    table: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=LEFT_OUT_COLUMNS))

    def record(self) -> dict:
        """What run_settings.json keeps: how many records were left out and priced, and how many of each problem."""
        return {"records_left_out": self.records, "records_priced": self.kept,
                "problems": {str(k): int(v) for k, v in self.table.drop_duplicates(["Record", "Problem"])["Problem"].value_counts().sort_index().items()}}

    def note(self) -> str:
        return (f"Price what passes: {self.records:,} record{'s' if self.records != 1 else ''} with a format problem "
                f"{'were' if self.records != 1 else 'was'} left out and {self.kept:,} priced; the left-out records table lists each one and why.")


def _blocks(path: Path, rows: int):
    sep = delimited.detect_sep(path) or "|"
    enc = delimited.file_encoding(path)
    from .fieldnames import to_recet
    from .templates import with_defaults
    for df in pd.read_csv(path, sep=sep, encoding=enc, dtype=str, keep_default_na=False, chunksize=rows):
        df.columns = [str(c).strip() for c in df.columns]
        yield with_defaults(to_recet(df))


def leave_out(measure_csv: str | Path, out_dir: str | Path, rows: int = BLOCK_ROWS) -> LeftOut | None:
    """The records of `measure_csv` with no record-level format problem, written to `out_dir`/Measure.csv, and the ones left out. None when
    the file cannot be checked record by record (missing, no delimiter, a required column missing: preflight stops the run on those) or when
    no record has such a problem (the run then prices the file as it is)."""
    p = Path(measure_csv)
    if not p.exists() or delimited.detect_sep(p) is None:
        return None
    header = [c.strip() for c in delimited.header_columns(p)]
    from .fieldnames import to_recet
    names = set(to_recet(pd.DataFrame(columns=header)).columns)
    if any(c not in names for c in preflight.CALCULATION_MEASURE_COLUMNS):
        return None
    seen: Counter = Counter()
    for df in _blocks(p, rows):                     # first pass: CEInputIDs given more than once, across the whole file
        seen.update(v.strip() for v in df["CEInputID"] if v.strip())
    repeated = {k for k, n in seen.items() if n > 1}
    del seen
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "Measure.csv"
    found: list[pd.DataFrame] = []
    start = kept = left = 0
    first = True
    for df in _blocks(p, rows):
        text = df.mask(df == "")                    # blank -> NA, as preflight reads it
        bad = pd.Series(False, index=df.index)
        rows_found = []
        ids = text["CEInputID"]
        dup = ids.notna() & ids.astype(str).str.strip().isin(repeated)
        if dup.any():
            rows_found.append(_rows(df, dup, "CEInputID", "duplicate_id", preflight.DUPLICATE_ID_MESSAGE, start))
            bad |= dup
        for code, message, col, mask, _examples in preflight.record_checks(text):
            mask = pd.Series(mask, index=df.index).fillna(False).astype(bool)
            rows_found.append(_rows(df, mask, col, code, message, start))
            bad |= mask
        found += [f for f in rows_found if len(f)]
        good = df[~bad]
        good.to_csv(target, sep="|", index=False, encoding="utf-8", mode="w" if first else "a", header=first)
        first = False
        kept += len(good)
        left += int(bad.sum())
        start += len(df)
    if not left:
        target.unlink(missing_ok=True)
        return None
    table = pd.concat(found, ignore_index=True).sort_values(["Record", "Column"], kind="stable").reset_index(drop=True)
    return LeftOut(measures=target, source=p, records=left, kept=kept, table=table)


def _rows(df: pd.DataFrame, mask: pd.Series, col: str, code: str, message: str, start: int) -> pd.DataFrame:
    hit = df[mask]
    return pd.DataFrame({
        "Record": (start + np.flatnonzero(mask.to_numpy()) + 1).tolist(),   # the record's number in Measure.csv, the first is 1
        "CEInputID": hit["CEInputID"].tolist(),
        "Column": col,
        "Problem": code,
        "Message": message,
    }, columns=LEFT_OUT_COLUMNS)

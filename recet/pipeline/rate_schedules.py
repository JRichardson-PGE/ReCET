"""
Real CET retail rate schedules, for the RIM (Ratepayer Impact Measure) test's
bill-impact columns (`LifecycleBillReducElec`, `LifecycleBillIncrElec`, `LifecycleBillReducGas`,
`LifecycleBillIncrGas`) -- pulled directly from `dbo.E3RateScheduleElec`,
`dbo.E3RateScheduleElecMapping`, `dbo.E3RateScheduleGas`, and
`dbo.E3RateScheduleGasMapping` (Jake exported all four as CSVs, 2026-09-17,
after this project confirmed via `CET_v25.1_documentation_extracted.txt`
that only the table SCHEMAS -- not the row data -- were already in this
repo; converted to parquet and shipped in `data/cet_tables/` as RateScheduleElec, RateScheduleElecMapping, RateScheduleGas and
RateScheduleGasMapping, without CET's E3 prefix).

Distinct from avoided costs: these are what a customer actually PAYS at
retail (used only for the ratepayer bill-impact side of the RIM test), not
what it costs the utility system to serve them.

SCHEMA, confirmed from the real CREATE TABLE statements (not the PDF's own
garbled "Properties" table renderer, which interleaves columns across two
visual columns and cannot be trusted for column order):
  RateScheduleElec: ID, PA, Version, Year, Qy, Schedule, RateE
  RateScheduleElecMapping: PA, TargetSector, Schedule, ID, Version
  RateScheduleGas: ID, PA, Version, Year, Qy, Schedule, RateG
  RateScheduleGasMapping: PA, Version, GasSector, GasRateSchedule

"Qy" is misleadingly named -- despite the name, it's an ANNUAL index, not
quarterly (confirmed empirically: each (PA, Version, Schedule) has exactly
one row per calendar YEAR, Qy incrementing by 1 per year). Version=2026's
Qy=0 lines up with Year=2024 (also confirmed empirically) -- this matches
`CalcCE`'s own view definition (`E3RateScheduleElecvw`,
CET_v25.1_documentation_extracted.txt:9333), which hardcodes
"Yr1 = year(claim_qtr) - 2024" as its PV-sum's lower bound. Because both
Qy and Yr1 share that same "-2024" reference point, `Qy - Yr1` in that
view's discount exponent reduces to simply `Year - claim_year` -- i.e.
plain "years elapsed since the measure's own claim year", with NO
dependency on any run's BaseYear/FirstYear. `engine.price_bill_impact()`
relies on this directly (see its own docstring).

PA values match Measure.csv's raw IOU_AC_Territory string exactly (PGE,
SCE, SDGE, SCG -- no "PG&E"-style relabeling needed, unlike
real_avoided_cost_v2.py's IOU-label conversion for the raw hourly ACC
extraction). PA also legitimately includes CCAs (MCE, BAY, RCEA, SJCE,
PAC, ...) beyond the 4 IOUs -- not exercised by this POC's ground-truth
datasets (all 4 core IOUs only), but real data, not an anomaly.

MAPPING: `CalcCE`'s real E3RateScheduleElecvw/Gasvw join a measure to its
retail rate two ways -- (1) if the measure has its own explicit
RateScheduleElec/RateScheduleGas value set, join straight to that Schedule
name, skipping the mapping table entirely; (2) otherwise, map the measure's
own TargetSector (elec) or AC_Gas_Target_Sector (gas) through
RateScheduleElecMapping/RateScheduleGasMapping to find the Schedule.
Every real measure in this POC's two ground-truth datasets uses path (2)
(RateScheduleElec/RateScheduleGas are blank for all 73,024 SWWH025 rows,
confirmed) -- path (1) is supported here (`explicit_schedule` param) but
unexercised/unvalidated.

RATE VERSIONS (0.1.114): each ACC reads the rate rows of its own CET avoided-cost version (versions.CET_VERSION_TO_ACC), except the 2026 ACC, which reads
CET's Version 2028 rows (RATE_CET_VERSION): the rates CEDARS published with the 2026 ACC in December 2026 (electric and gas rates and both mappings, Jake
2026-12-13). The other CET tables have no Version 2028 rows yet and still read Version 2027 for the 2026 ACC; the rate tables' Version 2027 rows are
not read.

STAND-INS (0.1.114, Jake 2026-12-13): SCE sells no gas and SCG no electricity. An SCG measure's electric bill is priced on SCE's electric rates and an
SCE measure's gas bill on SCG's gas rates (`data/cet_tables/rate_stand_ins.csv`), on every ACC. The measure's own utility's mapping is used when it has
one for the sector (SCG's electric mapping has Office and Retail, SCE's does not), else the stand-in's. CET copies the rows instead (its SCG electric
rows equal SCE's); its 2022 ACC rows and earlier have no copies, which left those bills blank.

NAMES ARE MATCHED IGNORING CASE (0.1.114), as CET's SQL Server joins do: target and gas sectors to the mappings, and a mapping's schedule to the
rates. CET's Version 2028 PG&E rates name two schedules "AGRICULTURAL" and "COMMERCIAL" while its mapping says "Agricultural"; no (PA, version) has
two names that differ only in case.

SUPPLIED RATES (0.1.114): `set_user_rates` takes overrides.load_rates' tables. For each table, the supplied rows of an (ACC, PA) replace that table's
built-in rows of the same (ACC, PA); everything else stays built-in. The CEDARS platform passes each utility's published rate set this way.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from .. import paths, versions
DATA_DIR = paths.package_data("cet_tables")


# CET avoided-cost version -> ACC, for the rate tables only: the 2026 ACC reads Version 2028 (the rates published with it), not Version 2027
RATE_CET_VERSION = {**{cet: acc for cet, acc in versions.CET_VERSION_TO_ACC.items() if acc != 2026}, 2028: 2026}
FUELS = ("Electric", "Gas")
TABLES = {  # overrides.load_rates' table name -> (packaged file, the columns that key a row besides ACC / PA)
    "electric_rates": "rate_schedule_elec.parquet",
    "gas_rates": "rate_schedule_gas.parquet",
    "electric_mapping": "rate_schedule_elec_mapping.parquet",
    "gas_mapping": "rate_schedule_gas_mapping.parquet",
}
_USER: dict[str, pd.DataFrame] = {}
_USER_SOURCE: dict = {}


def set_user_rates(tables: dict[str, pd.DataFrame] | None, source: dict | None = None) -> None:
    """Supplied rate tables ({TABLES key: frame with ACC, PA and the packaged columns}) or None; `source` is recorded in `record()`."""
    global _USER, _USER_SOURCE
    _USER = dict(tables or {})
    _USER_SOURCE = dict(source or {})


def _read(name: str) -> pd.DataFrame:
    """One CET rate-schedule export with its Version column (CET's numbering) replaced by the ACC that version's rates hold (RATE_CET_VERSION); rows of
    other versions (2013, 2017, and 2027, a copy of 2026) are dropped. Supplied rows (set_user_rates) replace the built-in rows of their (ACC, PA). The
    rest of this module keys on that ACC year, still under the column name "Version"."""
    df = pd.read_parquet(DATA_DIR / name)
    df["Version"] = df["Version"].map(RATE_CET_VERSION)
    df = df[df["Version"].notna()].astype({"Version": int}).reset_index(drop=True)
    key = next((k for k, f in TABLES.items() if f == name), None)
    user = _USER.get(key)
    if user is not None and len(user):
        user = user.rename(columns={"ACC": "Version"})
        given = pd.MultiIndex.from_frame(user[["Version", "PA"]].astype({"Version": int, "PA": str}))
        keep = ~pd.MultiIndex.from_frame(df[["Version", "PA"]].astype({"Version": int, "PA": str})).isin(given)
        df = pd.concat([df[keep], user[[c for c in df.columns if c in user.columns]]], ignore_index=True)
    return df


@lru_cache(maxsize=1)
def stand_ins() -> dict[tuple[str, str], str]:
    """{(PA, fuel): the utility whose rates price it}: SCG electric -> SCE, SCE gas -> SCG."""
    t = pd.read_csv(DATA_DIR / "rate_stand_ins.csv")
    return {(str(r.PA).strip(), str(r.Fuel).strip()): str(r.RatesOf).strip() for r in t.itertuples()}


def rates_pa(pa: str, fuel: str) -> str:
    """The utility whose `fuel` ("Electric" / "Gas") rates price a measure of `pa`."""
    return stand_ins().get((pa, fuel), pa)


def record(acc_years) -> dict:
    """What a run's run_settings.json says about the retail rates it used: per ACC and utility, whether each table is built in or supplied."""
    acc_years = sorted({int(a) for a in acc_years})
    cet = {a: c for c, a in RATE_CET_VERSION.items()}
    out = {"stand_ins": {f"{pa} {fuel.lower()}": of for (pa, fuel), of in sorted(stand_ins().items())}, "acc": {}}
    for a in acc_years:
        tables = {}
        for key in TABLES:
            u = _USER.get(key)
            supplied = sorted(set(u.loc[u["ACC"].astype(int) == a, "PA"].astype(str))) if u is not None and len(u) else []
            tables[key] = {"supplied": supplied, "built_in": f"CET Version {cet[a]}" if a in cet else ""}
        out["acc"][str(a)] = tables
    if _USER_SOURCE:
        out["file"] = _USER_SOURCE
    return out

_FILES = [
    "rate_schedule_elec.parquet",
    "rate_schedule_elec_mapping.parquet",
    "rate_schedule_gas.parquet",
    "rate_schedule_gas_mapping.parquet",
]


def is_available() -> bool:
    return all((DATA_DIR / f).exists() for f in _FILES)


@lru_cache(maxsize=1)
def _elec_rates() -> pd.DataFrame:
    return _read("rate_schedule_elec.parquet")


@lru_cache(maxsize=1)
def _elec_mapping() -> pd.DataFrame:
    return _read("rate_schedule_elec_mapping.parquet")


@lru_cache(maxsize=1)
def _gas_rates() -> pd.DataFrame:
    return _read("rate_schedule_gas.parquet")


@lru_cache(maxsize=1)
def _gas_mapping() -> pd.DataFrame:
    return _read("rate_schedule_gas_mapping.parquet")


@lru_cache(maxsize=1)
def _elec_schedule_index() -> dict[tuple[str, int, str], str]:
    m = _elec_mapping()
    return {
        (pa, int(version), str(ts).upper()): schedule
        for pa, ts, schedule, version in zip(m["PA"], m["TargetSector"], m["Schedule"], m["Version"])
    }


@lru_cache(maxsize=1)
def _gas_schedule_index() -> dict[tuple[str, int, str], str]:
    m = _gas_mapping()
    return {
        (pa, int(version), str(sector).upper()): schedule
        for pa, version, sector, schedule in zip(m["PA"], m["Version"], m["GasSector"], m["GasRateSchedule"])
    }


@lru_cache(maxsize=1)
def _elec_rate_index() -> dict[tuple[str, int, str], dict[int, float]]:
    df = _elec_rates().dropna(subset=["Year"])  # 144 rows, all legacy Version=2017 SCE/SCR, genuine gaps in the source export
    index: dict[tuple[str, int, str], dict[int, float]] = {}
    for key, sub in df.groupby(["PA", "Version", "Schedule"], sort=False):
        pa, version, schedule = key
        index[(pa, int(version), str(schedule).upper())] = dict(zip(sub["Year"].astype(int), sub["RateE"]))
    return index


@lru_cache(maxsize=1)
def _gas_rate_index() -> dict[tuple[str, int, str], dict[int, float]]:
    df = _gas_rates()
    index: dict[tuple[str, int, str], dict[int, float]] = {}
    for key, sub in df.groupby(["PA", "Version", "Schedule"], sort=False):
        pa, version, schedule = key
        index[(pa, int(version), str(schedule).upper())] = dict(zip(sub["Year"].astype(int), sub["RateG"]))
    return index


def _schedule(index: dict, pa: str, of: str, acc_version: int, sector: str) -> str | None:
    """The schedule a sector maps to: the measure's own utility's mapping, else the stand-in's."""
    return index.get((pa, acc_version, sector)) or (index.get((of, acc_version, sector)) if of != pa else None)


def get_elec_rate_years(
    pa: str, target_sector: str, acc_version: int, explicit_schedule: str | None = None
) -> dict[int, float] | None:
    """{year: RateE} for one measure's electric bill-impact rate schedule,
    or None if no mapping/schedule covers it. An SCG measure is priced on SCE's rates (stand_ins)."""
    of = rates_pa(pa, "Electric")
    schedule = explicit_schedule or _schedule(_elec_schedule_index(), pa, of, acc_version, str(target_sector).upper())
    if schedule is None:
        return None
    return _elec_rate_index().get((of, acc_version, str(schedule).upper()))


def get_gas_rate_years(
    pa: str, gas_sector: str, acc_version: int, explicit_schedule: str | None = None
) -> dict[int, float] | None:
    """{year: RateG} for one measure's gas bill-impact rate schedule, or
    None if no mapping/schedule covers it. An SCE measure is priced on SCG's rates (stand_ins)."""
    of = rates_pa(pa, "Gas")
    schedule = explicit_schedule or _schedule(_gas_schedule_index(), pa, of, acc_version, str(gas_sector).upper())
    if schedule is None:
        return None
    return _gas_rate_index().get((of, acc_version, str(schedule).upper()))

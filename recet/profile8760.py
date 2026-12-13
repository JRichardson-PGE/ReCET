"""Combined 8,760-hour electric load profile of a portfolio, and its avoided costs (`RunConfig.portfolio_8760`: "kwh" or "costs").

One row per calendar year, hour of the ACC year and PA (IOU_AC_Territory), for every year some measure of that PA is in service (Jake, 2026-12-13):

    Year, HourOfYear, DateTime, PA, Net_kWh, Gross_kWh
    "costs" adds   Net_ElecBen, Gross_ElecBen, Net_ElecSupplyCost, Gross_ElecSupplyCost
    with components also   Net_ElecValue_<c>, Gross_ElecValue_<c>  for each electric ACC component

Each measure is spread over its life exactly as the electric benefit prices it (engine.price_real_hourly): quarter by quarter from its claim quarter, the
1st-baseline quantity before the RUL and the 2nd after (blended in the quarter that holds it), the last quarter of a fractional EUL prorated, and within a
quarter the hours of that quarter of its own 8,760 profile, aligned to the ACC calendar. So for an hour h of year Y in quarter q

    Net_kWh(h, Y, PA)   = sum over the PA's measures m in service in (Y, q) of  weight_m(Y, q) x quantity_m(Y, q) x shape_m(h)
    Gross_kWh           = the same on the quantity without NTG (AC_Net_kWh_ScaledProfile / NTGRkWh; 0 where NTG is 0)
    Net_ElecBen ...     = the same kWh times the hour's TRC avoided cost ($/kWh) of the ACC year the benefit prices that year on (the nearest)

The net quantity is the one the electric benefit is priced on: market effects included (NTG + MEBens). Dollars are TRC avoided costs, undiscounted (dollars of
each year): discounted quarter by quarter at the PA's rate to the First Year, a measure's hours add up to its ElecBen - ElecSupplyCost, so the file's net
dollars discounted add up to the portfolio's ElecBen and ElecSupplyCost. Each measure's dollars follow its own split (run_poc._split_ben_supply): a
fuel-substitution measure whose lifetime electric value is negative has every hour under ElecSupplyCost (as a positive cost), every other measure under ElecBen
(signed). Components are signed and add up to ElecBen - ElecSupplyCost. TRC only (no societal values), no climate zone, no portfolio total rows.

Shapes and calendar: every measure uses its 8,760 profile (CEDARS library, which includes the Gen-based TOU H-factor 8,760s, or user-supplied), a separate
2nd-baseline profile for its 2nd-baseline part (run_poc.split_by_baseline_shape), System priced in the profile's System zone. `HourOfYear` is the ACC hour
(1 = Jan 1 00:00) and `DateTime` labels it on the ACC's calendar. A measure with no shape is left out and listed in the unshaped table.

The file is always CSV (Jake, 2026-12-13: a profile soon passes Excel's row limit), zipped when the run writes zipped CSV. `peaks()` gives the peaks table:
per year, for the portfolio and each PA, the net kWh, the hour of the largest net savings and of the largest added load, and the kWh in the portfolio's
peak hour.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .pipeline import real_impact_profiles, system_zones
from .pipeline.engine import QUARTER_BOUNDS, _quarter_rows, rul_in_use

HOURS = 8760
MODES = ("none", "kwh", "costs")


def mode_of(value) -> str:
    """A portfolio-profile setting as one of MODES: True / "true" (the old checkbox) = "kwh", False / "" / None = "none"."""
    if value is True:
        return "kwh"
    if value in (False, None):
        return "none"
    v = str(value).strip().lower()
    if v in ("true", "1", "yes", "on"):
        return "kwh"
    if v in ("", "false", "0", "no", "off"):
        return "none"
    if v not in MODES:
        raise ValueError(f"unknown combined profile choice {value!r}; choose from {', '.join(MODES)}")
    return v


def years_text(years) -> str:
    """Years for the log: runs of consecutive years as ranges ("2028-2045"), others listed ("2028, 2030")."""
    ys, out = sorted({int(y) for y in years}), []
    for y in ys:
        if out and y == out[-1][1] + 1:
            out[-1][1] = y
        else:
            out.append([y, y])
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in out)


def gross_quantity(net: pd.Series, ntg: pd.Series) -> pd.Series:
    """The quantity without NTG: net / NTG, 0 where the NTG is 0 (the net is 0 and the gross is not recoverable)."""
    ntg = pd.to_numeric(ntg, errors="coerce").fillna(0.0)
    return (pd.to_numeric(net, errors="coerce").fillna(0.0) / ntg.where(ntg > 0, 1.0)).where(ntg > 0, 0.0)


def quarter_weights(keys: pd.DataFrame, net_1st, net_2nd, gross_1st, gross_2nd, life: pd.DataFrame) -> pd.DataFrame:
    """Each group's quantity in each quarter of its measures' lives, undiscounted: one row per (key columns, Year, Quarter 0-3) with Net and Gross (the
    quantity x the quarter's weight, the RUL's baseline phasing applied), summed over the measures of the group. `life` holds Used_Year, Used_Quarter,
    EUL_Yrs and RUL_Yrs per measure, aligned with `keys` and the four quantities. Measures that share a key and a life are expanded once."""
    cols = list(keys.columns)
    frame = keys.reset_index(drop=True).copy()
    frame["_cy"] = pd.to_numeric(life["Used_Year"], errors="coerce").to_numpy()
    frame["_cq"] = pd.to_numeric(life["Used_Quarter"], errors="coerce").to_numpy()
    frame["_eul"] = pd.to_numeric(life["EUL_Yrs"], errors="coerce").to_numpy(dtype=float)
    frame["_rul"] = rul_in_use(pd.to_numeric(life["RUL_Yrs"], errors="coerce").fillna(0.0), frame["_eul"])
    for name, q in (("_n1", net_1st), ("_n2", net_2nd), ("_g1", gross_1st), ("_g2", gross_2nd)):
        frame[name] = np.asarray(q, dtype=float)
    frame = frame.dropna(subset=["_cy", "_cq", "_eul"])
    lives = frame.groupby(cols + ["_cy", "_cq", "_eul", "_rul"], sort=False, dropna=False)[["_n1", "_n2", "_g1", "_g2"]].sum().reset_index()
    if not len(lives):
        return pd.DataFrame(columns=cols + ["Year", "Quarter", "Net", "Gross"])
    n = len(lives)
    row, year, quarter, weight, share_1st, _discount = _quarter_rows(
        lives["_cy"].to_numpy(dtype=np.int64), lives["_cq"].to_numpy(dtype=np.int64), lives["_eul"].to_numpy(dtype=float),
        lives["_rul"].to_numpy(dtype=float), np.ones(n), np.zeros(n), np.ones(n), 0)      # quantities 1 and 0: the 1st-baseline share of each quarter
    rows = lives.iloc[row][cols].reset_index(drop=True)
    rows["Year"], rows["Quarter"] = year, quarter
    rows["Net"] = weight * (share_1st * lives["_n1"].to_numpy()[row] + (1.0 - share_1st) * lives["_n2"].to_numpy()[row])
    rows["Gross"] = weight * (share_1st * lives["_g1"].to_numpy()[row] + (1.0 - share_1st) * lives["_g2"].to_numpy()[row])
    return rows.groupby(cols + ["Year", "Quarter"], sort=False, dropna=False)[["Net", "Gross"]].sum().reset_index()


class Profile:
    """A portfolio profile being built: per (year, PA) one array of `columns` x `steps` (8,760 hours or 12 months). Parts of a job (a chunked run, or the
    measures of each ACC version) are added with `add`; `frames()` gives the rows year by year, PA by PA."""

    def __init__(self, columns: list[str], steps: int):
        self.columns, self.steps = list(columns), steps
        self.data: dict[tuple[int, str], np.ndarray] = {}
        self.unshaped: list[pd.DataFrame] = []
        self.delivered: dict[int, float] = {}            # year -> net quantity of every measure in service, shaped or not
        self.unshaped_total: dict[int, float] = {}       # year -> net quantity of the measures with no shape

    def block(self, year: int, pa: str) -> np.ndarray:
        key = (int(year), str(pa))
        if key not in self.data:
            self.data[key] = np.zeros((len(self.columns), self.steps))
        return self.data[key]

    def add(self, other: "Profile") -> "Profile":
        for c in other.columns:                          # a part priced on an ACC with fewer components: the columns are the union
            if c not in self.columns:
                self.columns.append(c)
                self.data = {k: np.vstack([v, np.zeros((1, self.steps))]) for k, v in self.data.items()}
        index = [self.columns.index(c) for c in other.columns]
        for key, v in other.data.items():
            self.block(*key)[index] += v
        self.unshaped += other.unshaped
        for y, v in other.delivered.items():
            self.delivered[y] = self.delivered.get(y, 0.0) + v
        for y, v in other.unshaped_total.items():
            self.unshaped_total[y] = self.unshaped_total.get(y, 0.0) + v
        return self

    def years(self) -> list[int]:
        return sorted({y for y, _pa in self.data})

    def unshaped_table(self) -> pd.DataFrame:
        return pd.concat(self.unshaped, ignore_index=True) if self.unshaped else pd.DataFrame()

    def frames(self, lead: Callable[[int], dict]):
        """One frame per (year, PA), in order: the `lead(year)` columns (Year, HourOfYear, DateTime / Year, Month), PA, then the value columns."""
        for year, pa in sorted(self.data):
            v = self.data[(year, pa)]
            f = pd.DataFrame(lead(year))
            f["PA"] = pa
            for i, c in enumerate(self.columns):
                f[c] = v[i]
            yield f

    def total(self, year: int, column: str) -> np.ndarray:
        i = self.columns.index(column)
        return sum((v[i] for (y, _pa), v in self.data.items() if y == year), np.zeros(self.steps))


def columns_for(mode: str, components=(), fuel: str = "Elec", unit: str = "kWh") -> list[str]:
    cols = [f"Net_{unit}", f"Gross_{unit}"]
    if mode == "costs":
        cols += [f"Net_{fuel}Ben", f"Gross_{fuel}Ben", f"Net_{fuel}SupplyCost", f"Gross_{fuel}SupplyCost"]
        for c in components:
            cols += [f"Net_{fuel}Value_{c}", f"Gross_{fuel}Value_{c}"]
    return cols


def portfolio_profile(measures: pd.DataFrame, mode: str = "kwh", *, components=(), supply_ids=(), market_effects_bens: float = 0.0,
                      log: Callable[[str], None] = print) -> Profile:
    """The combined 8,760 of `measures` (run_poc.load_job's measures) on the ACC loaded now. `supply_ids`: the CEInputIDs whose lifetime electric value is a
    supply cost (ElecSupplyCost > 0). `components`: the ACC components to add, for "costs". See the module docstring."""
    from . import run_poc
    from .pipeline import real_avoided_cost_v2
    components = tuple(components) if mode == "costs" else ()
    prof = Profile(columns_for(mode, components), HOURS)
    if not len(measures):
        return prof
    parts = run_poc.split_by_baseline_shape(measures.reset_index(drop=True))          # a separate 2nd-baseline profile adds its own part
    ntg_factor = run_poc.ntg_factor_with_market_effects(parts["NTGRkWh"], market_effects_bens)
    q1, q2 = (pd.to_numeric(parts[c], errors="coerce").fillna(0.0) for c in run_poc.ELEC_QUANTITIES)
    keep = (q1 != 0) | (q2 != 0)
    parts, q1, q2, ntg_factor = parts[keep].reset_index(drop=True), q1[keep].reset_index(drop=True), q2[keep].reset_index(drop=True), ntg_factor[keep].reset_index(drop=True)
    if not len(parts):
        return prof
    zone = [system_zones.priced_zone(k, pa, ts, cz) for k, pa, ts, cz in
            zip(parts["Used_AC_Elec_Impact_Profile"], parts["IOU_AC_Territory"], parts["AC_Elec_Target_Sector"], parts["AC_Climate_Zone"])]
    keys = pd.DataFrame({"profile": parts["Used_AC_Elec_Impact_Profile"].astype(str).to_numpy(), "pa": parts["IOU_AC_Territory"].astype(str).to_numpy(),
                         "sector": parts["AC_Elec_Target_Sector"].astype(str).to_numpy(), "zone": [str(z) for z in zone],
                         "supply": parts["CEInputID"].isin(set(supply_ids)).to_numpy()})
    weights = quarter_weights(keys, q1 * ntg_factor, q2 * ntg_factor, gross_quantity(q1, parts["NTGRkWh"]), gross_quantity(q2, parts["NTGRkWh"]), parts)

    shapes: dict[tuple, np.ndarray | None] = {}
    for key in {tuple(k) for k in keys[["profile", "pa", "sector", "zone"]].itertuples(index=False)}:
        hit = real_impact_profiles.resolve_shape(*key)
        shapes[key] = None if hit is None else real_impact_profiles.shift_for_year(hit[0], 0, int(hit[1]))    # aligned to the ACC calendar once
    series: dict[tuple, dict] = {}

    def prices(pa, zone, component=None):
        k = (pa, zone, component)
        if k not in series:
            series[k] = real_avoided_cost_v2.get_acc_series(pa, zone, "TRC", component)[0]
        return series[k]

    def nearest(s: dict, year: int) -> np.ndarray:
        return s[min(s, key=lambda v: abs(v - year))]

    col = {c: i for i, c in enumerate(prof.columns)}
    unshaped_rows = []
    for w in weights.itertuples(index=False):
        key = (w.profile, w.pa, w.sector, w.zone)
        y = int(w.Year)
        prof.delivered[y] = prof.delivered.get(y, 0.0) + w.Net
        shape = shapes[key]
        if shape is None:
            prof.unshaped_total[y] = prof.unshaped_total.get(y, 0.0) + w.Net
            continue
        lo, hi = QUARTER_BOUNDS[int(w.Quarter)]
        block = prof.block(y, w.pa)
        hours = shape[lo:hi]
        block[col["Net_kWh"], lo:hi] += w.Net * hours
        block[col["Gross_kWh"], lo:hi] += w.Gross * hours
        if mode != "costs":
            continue
        value = hours * nearest(prices(w.pa, w.zone), y)[lo:hi]
        side, sign = ("SupplyCost", -1.0) if w.supply else ("Ben", 1.0)
        block[col[f"Net_Elec{side}"], lo:hi] += sign * w.Net * value
        block[col[f"Gross_Elec{side}"], lo:hi] += sign * w.Gross * value
        for c in components:
            v = hours * nearest(prices(w.pa, w.zone, c), y)[lo:hi]
            block[col[f"Net_ElecValue_{c}"], lo:hi] += w.Net * v
            block[col[f"Gross_ElecValue_{c}"], lo:hi] += w.Gross * v
    no_shape = [shapes[tuple(k)] is None for k in keys[["profile", "pa", "sector", "zone"]].itertuples(index=False)]
    if any(no_shape):
        m = parts[no_shape]
        unshaped_rows = m[["CEInputID", "IOU_AC_Territory", "Used_AC_Elec_Impact_Profile", "AC_Elec_Target_Sector", "AC_Climate_Zone"]].rename(
            columns={"Used_AC_Elec_Impact_Profile": "AC_Elec_Impact_Profile"}).drop_duplicates()
        prof.unshaped.append(unshaped_rows.reset_index(drop=True))
        log(f"  {unshaped_rows['CEInputID'].nunique()} measure(s) have no 8,760 shape and are left out of the profile (listed in the unshaped table)")
    return prof


def hour_columns(year: int) -> dict:
    stamps = pd.date_range(f"{real_impact_profiles.acc_calendar_year()}-01-01", periods=HOURS, freq="h")
    return {"Year": np.full(HOURS, int(year)), "HourOfYear": np.arange(1, HOURS + 1), "DateTime": stamps}


def write(prof: Profile, path: Path, run_format: str) -> Path:
    """The profile as CSV (always; zipped when the run writes zipped CSV), written (year, PA) by (year, PA): the whole table is never held."""
    from . import outputs
    zipped = run_format == "csv.zip"
    target = outputs.table_path(path, "csv.zip" if zipped else "csv")
    target.parent.mkdir(parents=True, exist_ok=True)
    frames = list(prof.frames(hour_columns)) or [pd.DataFrame(columns=["Year", "HourOfYear", "DateTime", "PA", *prof.columns])]

    def batches():
        for f in frames:
            yield from outputs._frame_batches(f)
    return outputs.write_csv(batches(), target, zipped=zipped)


def summary(prof: Profile) -> dict:
    """Per year: the net kWh delivered (shaped or not), in the profile, of unshaped measures, and the portfolio's peak hour."""
    out = {}
    for y in sorted(set(prof.delivered) | set(prof.years())):
        total = prof.total(y, "Net_kWh")
        out[y] = {"delivered_net_kwh": prof.delivered.get(y, 0.0), "in_profile_kwh": float(total.sum()), "unshaped_kwh": prof.unshaped_total.get(y, 0.0),
                  "peak_hour_kwh": float(total.max()), "peak_hour_of_year": int(np.argmax(total)) + 1}
    return out


def peaks(prof: Profile) -> pd.DataFrame:
    """The portfolio_8760_peaks table: one row per year and group (the portfolio, then each PA)."""
    rows = []
    stamps = hour_columns(0)["DateTime"]
    i = prof.columns.index("Net_kWh")
    for y in prof.years():
        port = prof.total(y, "Net_kWh")
        peak_i = int(np.argmax(port))
        groups = [("portfolio", "all measures", port)] + [("PA", pa, v[i]) for (yy, pa), v in sorted(prof.data.items()) if yy == y]
        for group, value, v in groups:
            hi, lo = int(np.argmax(v)), int(np.argmin(v))
            rows.append({"year": y, "group": group, "value": value, "net_kwh": float(v.sum()),
                         "peak_hour_of_year": hi + 1, "peak_datetime": stamps[hi], "peak_kwh": float(v[hi]),
                         "max_added_load_hour_of_year": lo + 1 if v[lo] < 0 else None, "max_added_load_kwh": float(v[lo]) if v[lo] < 0 else 0.0,
                         "kwh_at_portfolio_peak": float(v[peak_i]),
                         "share_of_portfolio_peak": float(v[peak_i] / port[peak_i]) if port[peak_i] else None})
    return pd.DataFrame(rows)

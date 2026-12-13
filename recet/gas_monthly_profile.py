"""Combined monthly gas impact profile of a portfolio, and its avoided costs (`RunConfig.portfolio_gas_monthly`: "therms" or "costs"; Jake, 2026-12-13).

One row per calendar year, month and PA (IOU_AC_Territory), for every year some gas measure of that PA is in service:

    Year, Month, PA, Net_Therms, Gross_Therms
    "costs" adds   Net_GasBen, Gross_GasBen, Net_GasSupplyCost, Gross_GasSupplyCost
    with components also   Net_GasValue_<c>, Gross_GasValue_<c>  for each gas ACC component (market, td, nox, co2, upstream_methane, behind_meter_methane,
                           air_quality_adder: each one the loaded gas ACC has)

The gas counterpart of profile8760 and spread the same way the gas benefit prices it (engine.price_gas_benefit): quarter by quarter from the claim quarter,
the RUL's baseline phasing, the last quarter of a fractional EUL prorated, and within a quarter that quarter's months of the measure's monthly gas profile
(no calendar shift). Dollars are the TRC gas avoided costs ($/therm) of the year (years outside the gas ACC use its first or last year), undiscounted;
discounted to the First Year they add up to the portfolio's GasBen and GasSupplyCost. Net includes market effects (NTG + MEBens); Gross has no NTG (0 where
NTG is 0). Each measure's dollars follow its split: a fuel-substitution measure whose lifetime gas value is negative is under GasSupplyCost. The table is
written in the run's own format.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from .pipeline.engine import GAS_QUARTER_MONTHS
from .profile8760 import Profile, columns_for, gross_quantity, quarter_weights

MONTHS = 12
MODES = ("none", "therms", "costs")


def mode_of(value) -> str:
    """The setting as one of MODES: "" / None / False = "none"."""
    v = "none" if value in (None, False) else str(value).strip().lower() or "none"
    if v in ("false", "0", "no", "off"):
        return "none"
    if v not in MODES:
        raise ValueError(f"unknown combined gas profile choice {value!r}; choose from {', '.join(MODES)}")
    return v


def portfolio_profile(measures: pd.DataFrame, mode: str = "therms", *, components=(), supply_ids=(), market_effects_bens: float = 0.0,
                      log: Callable[[str], None] = print) -> Profile:
    """The combined monthly gas profile of `measures` on the gas ACC loaded now. `supply_ids`: CEInputIDs whose lifetime gas value is a supply cost."""
    from . import run_poc
    from .pipeline import gas_avoided_cost, gas_savings_profiles
    components = tuple(components) if mode == "costs" else ()
    prof = Profile(columns_for(mode, components, fuel="Gas", unit="Therms"), MONTHS)
    if not len(measures):
        return prof
    m = measures.reset_index(drop=True)
    q1, q2 = (pd.to_numeric(m[c], errors="coerce").fillna(0.0) for c in run_poc.GAS_QUANTITIES)
    keep = (q1 != 0) | (q2 != 0)
    m, q1, q2 = m[keep].reset_index(drop=True), q1[keep].reset_index(drop=True), q2[keep].reset_index(drop=True)
    if not len(m):
        return prof
    ntg_factor = run_poc.ntg_factor_with_market_effects(m["NTGRTherm"], market_effects_bens)
    keys = pd.DataFrame({"profile": m["AC_Gas_Impact_Profile"].astype(str).where(m["AC_Gas_Impact_Profile"].notna(), "").to_numpy(),
                         "pa": m["IOU_AC_Territory"].astype(str).to_numpy(), "sector": m["AC_Gas_Target_Sector"].astype(str).to_numpy(),
                         "supply": m["CEInputID"].isin(set(supply_ids)).to_numpy()})
    weights = quarter_weights(keys, q1 * ntg_factor, q2 * ntg_factor, gross_quantity(q1, m["NTGRTherm"]), gross_quantity(q2, m["NTGRTherm"]), m)

    shapes = {p: (gas_savings_profiles.get_shape(p) if p else None) for p in keys["profile"].unique()}
    series: dict[tuple, dict] = {}

    def prices(pa, sector, profile, component=None):
        k = (pa, sector, profile, component)
        if k not in series:
            series[k] = gas_avoided_cost.get_years_for_measure(pa, sector, profile or None, "TRC", "", component)
        return series[k]

    def clamp(s: dict, year: int) -> np.ndarray:
        return s[min(max(year, min(s)), max(s))]

    col = {c: i for i, c in enumerate(prof.columns)}
    for w in weights.itertuples(index=False):
        y = int(w.Year)
        prof.delivered[y] = prof.delivered.get(y, 0.0) + w.Net
        shape = shapes[w.profile]
        if shape is None:
            prof.unshaped_total[y] = prof.unshaped_total.get(y, 0.0) + w.Net
            continue
        lo, hi = GAS_QUARTER_MONTHS[int(w.Quarter)]
        block = prof.block(y, w.pa)
        months = np.asarray(shape, dtype=float)[lo:hi]
        block[col["Net_Therms"], lo:hi] += w.Net * months
        block[col["Gross_Therms"], lo:hi] += w.Gross * months
        if mode != "costs":
            continue
        value = months * clamp(prices(w.pa, w.sector, w.profile), y)[lo:hi]
        side, sign = ("SupplyCost", -1.0) if w.supply else ("Ben", 1.0)
        block[col[f"Net_Gas{side}"], lo:hi] += sign * w.Net * value
        block[col[f"Gross_Gas{side}"], lo:hi] += sign * w.Gross * value
        for c in components:
            v = months * clamp(prices(w.pa, w.sector, w.profile, c), y)[lo:hi]
            block[col[f"Net_GasValue_{c}"], lo:hi] += w.Net * v
            block[col[f"Gross_GasValue_{c}"], lo:hi] += w.Gross * v
    no_shape = keys["profile"].map(lambda p: shapes[p] is None).to_numpy()
    if no_shape.any():
        u = m.loc[no_shape, ["CEInputID", "IOU_AC_Territory", "AC_Gas_Impact_Profile", "AC_Gas_Target_Sector"]].drop_duplicates().reset_index(drop=True)
        prof.unshaped.append(u)
        log(f"  {u['CEInputID'].nunique()} measure(s) have no monthly gas profile and are left out of the gas profile (listed in the unshaped table)")
    return prof


def month_columns(year: int) -> dict:
    return {"Year": np.full(MONTHS, int(year)), "Month": np.arange(1, MONTHS + 1)}


def table(prof: Profile) -> pd.DataFrame:
    frames = list(prof.frames(month_columns))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["Year", "Month", "PA", *prof.columns])

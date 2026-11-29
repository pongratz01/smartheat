"""PV surplus controller (no HA imports).

Consumers (heating rod, air conditioners in heat mode) are switched on one after
another, in a fixed priority order, when enough solar power would otherwise be
exported, and switched off in reverse order when the house starts importing.
Delays, minimum on/off times and a smoothed surplus prevent flapping on cloudy days.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class Consumer:
    cid: str
    power: float              # W drawn when on
    allowed: bool = True      # e.g. room warm enough / water hot -> False
    min_on: float = 10        # minutes
    min_off: float = 5


@dataclass
class SurplusState:
    on: dict = field(default_factory=dict)        # cid -> since (datetime)
    off_since: dict = field(default_factory=dict) # cid -> since (datetime)
    smoothed: float | None = None
    above_since: datetime | None = None
    below_since: datetime | None = None


def step(
    st: SurplusState, consumers: list[Consumer], surplus: float | None, now: datetime,
    margin: float = 200, import_tolerance: float = 150, on_delay: float = 3, off_delay: float = 2,
    enabled: bool = True,
) -> tuple[list[str], list[str]]:
    """Advance one tick. ``surplus`` = W exported to the grid (negative = import).

    Returns (turn_on, turn_off) lists of consumer ids.
    """
    turn_on: list[str] = []
    turn_off: list[str] = []
    by_id = {c.cid: c for c in consumers}

    # consumers that disappeared or are no longer allowed go off at once
    for cid in list(st.on):
        c = by_id.get(cid)
        if not enabled or c is None or not c.allowed:
            turn_off.append(cid)
            del st.on[cid]
            st.off_since[cid] = now
    if not enabled or surplus is None:
        st.above_since = st.below_since = None
        return turn_on, turn_off

    st.smoothed = surplus if st.smoothed is None else 0.5 * st.smoothed + 0.5 * surplus
    s = st.smoothed

    candidate = next(
        (c for c in consumers if c.cid not in st.on and c.allowed
         and (c.cid not in st.off_since or now - st.off_since[c.cid] >= timedelta(minutes=c.min_off))),
        None,
    )
    if candidate and s >= candidate.power + margin:
        st.above_since = st.above_since or now
        st.below_since = None
        if now - st.above_since >= timedelta(minutes=on_delay):
            st.on[candidate.cid] = now
            st.off_since.pop(candidate.cid, None)
            turn_on.append(candidate.cid)
            st.above_since = None
            st.smoothed = s - candidate.power   # its draw lowers the export right away
    elif s <= -import_tolerance and st.on:
        st.below_since = st.below_since or now
        st.above_since = None
        if now - st.below_since >= timedelta(minutes=off_delay):
            # switch off the most recently started consumer that may go off
            for cid in sorted(st.on, key=lambda k: st.on[k], reverse=True):
                c = by_id[cid]
                if now - st.on[cid] >= timedelta(minutes=c.min_on):
                    del st.on[cid]
                    st.off_since[cid] = now
                    turn_off.append(cid)
                    st.below_since = None
                    st.smoothed = s + c.power
                    break
    else:
        st.above_since = None
        st.below_since = None
    return turn_on, turn_off

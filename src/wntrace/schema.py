"""Canonical inputs a city adapter must provide. Coordinates are projected (metres) in the city's CRS."""
from dataclasses import dataclass, field


@dataclass
class CityInput:
    # Pipes: dict(id, coords=[(x, y), ...], diam (mm), dflag (None | "unknown" | note), mat, year (None if unknown),
    #             asset, gid, optional zone label used by build.valve_junction_rule = "zone_minority").
    #             Ids must be unique and EPANET-safe (<= ~27 chars, no spaces).
    pipes: list
    pipes_skipped: dict = field(default_factory=dict)
    # Pump points: (xy, (label, ref)); points closer than build.pump_cluster form one station.
    pumps: list = field(default_factory=list)
    # PRV points: (xy, (label, ref)).
    prvs: list = field(default_factory=list)
    # Sources: (xy, kind "WTP" | "RES", (label, ref, owner)[, head_override_m]).
    sources: list = field(default_factory=list)
    # Normally-closed valve points: xy, or dict(xy=..., zone_boundary_only=True) to close only where the incident
    # pipes' zone labels differ (e.g. district-metered-area boundaries inside one pressure zone are skipped).
    # dict(xy=..., in_zone=True): closed, unless Builder.open_idle_in_zone_valves shows it cannot be a boundary.
    closed_valves: list = field(default_factory=list)
    # Customers in source order: dict(xy, cls "RES" | "NR"[, w]) or dict(skip="reason") for skipped records. Optional
    # weight w (default 1): a class's volume is shared in proportion to w (e.g. service size for non-residential).
    customers: list = field(default_factory=list)
    # Hydrant points used by the fire-flow check: xy.
    hydrants: list = field(default_factory=list)
    # (option band_anchor_valves) points of in-service isolating/check valves, xy: inferred zone boundaries are moved
    # onto pipes carrying one. Flow-meter points, xy: pipes carrying one are never closed as boundaries.
    valves: list = field(default_factory=list)
    meters: list = field(default_factory=list)
    # Free-form adapter diagnostics copied into the build report (e.g. inferred reservoirs).
    notes: dict = field(default_factory=dict)

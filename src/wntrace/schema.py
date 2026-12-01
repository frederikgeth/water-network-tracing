"""Canonical inputs a city adapter must provide. Coordinates are projected (metres) in the city's CRS."""
from dataclasses import dataclass, field


@dataclass
class CityInput:
    # Pipes: dict(id, coords=[(x, y), ...], diam (mm), dflag (None | "unknown" | note), mat, year (None if unknown),
    #             asset, gid). Ids must be unique and EPANET-safe (<= ~27 chars, no spaces).
    pipes: list
    pipes_skipped: dict = field(default_factory=dict)
    # Pump points: (xy, (label, ref)); points closer than build.pump_cluster form one station.
    pumps: list = field(default_factory=list)
    # PRV points: (xy, (label, ref)).
    prvs: list = field(default_factory=list)
    # Sources: (xy, kind "WTP" | "RES", (label, ref, owner)).
    sources: list = field(default_factory=list)
    # Normally-closed valve points: xy.
    closed_valves: list = field(default_factory=list)
    # Customers in source order: dict(xy, cls "RES" | "NR") or dict(skip="reason") for skipped records.
    customers: list = field(default_factory=list)
    # Hydrant points used by the fire-flow check: xy.
    hydrants: list = field(default_factory=list)

"""Hazen-Williams C from material and age."""


def hw_c(material, year, table, default, ref_year, unknown_age):
    """table: {MATERIAL: (C_new, loss_per_year, floor)}; year None means unknown age."""
    c0, loss, floor = table.get((material or "").strip().upper(), default)
    age = unknown_age if year is None else max(0, ref_year - year)
    return round(max(floor, c0 - loss * age), 1)

"""Rebuild Townsville and compare with the committed model (needs downloaded data; opt in).

    WNTRACE_REGRESSION=1 pytest tests/test_regression_townsville.py
"""
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

pytestmark = pytest.mark.skipif(
    os.environ.get("WNTRACE_REGRESSION") != "1" or not (ROOT / "data" / "townsville" / "raw").exists(),
    reason="set WNTRACE_REGRESSION=1 and run `wntrace fetch townsville` first")


def test_townsville_rebuild_matches_committed(tmp_path):
    from wntrace.city import City
    from wntrace.pipeline import build_city
    committed = {s: (ROOT / "models" / "townsville" / f"townsville{s}").read_bytes()
                 for s in (".inp", "_nodes.geojson", "_links.geojson")}
    report = json.loads((ROOT / "models" / "townsville" / "townsville_build_report.json").read_text())
    city = City("townsville", ROOT)
    city.out_dir = tmp_path
    build_city(city, verbose=False)
    for s, data in committed.items():
        assert (tmp_path / f"townsville{s}").read_bytes() == data, f"townsville{s} differs"
    assert json.loads((tmp_path / "townsville_build_report.json").read_text())["model"] == report["model"]

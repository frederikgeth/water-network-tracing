"""Gold Coast: which of the pipes marked out of service belong in the model."""
import importlib.util
import pathlib

PATH = pathlib.Path(__file__).parents[1] / "cities" / "goldcoast" / "adapter.py"
spec = importlib.util.spec_from_file_location("goldcoast_adapter", PATH)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


def pipe(owner, status, coords, kind="LineString"):
    return dict(properties=dict(GIS_OWNER=owner, GIS_USER_STATUS=status), geometry=dict(type=kind, coordinates=coords))


def test_only_seqwater_pipes_at_a_supply_point_are_taken():
    points = [(0.0, 0.0)]
    near, far = [[50, 0], [300, 0]], [[100, 0], [300, 0]]

    def takes(f, radius=60.0):
        return adapter._bulk_station_pipe(f, points, radius)
    assert takes(pipe("SEQW", "OTSV;ASBS;NONM", near))
    assert takes(pipe("SEQW", "OTSV;ASBS;NONM", [far, near], "MultiLineString"))
    assert not takes(pipe("SEQW", "OTSV;ASBS;NONM", far))
    assert not takes(pipe("SEQW", "OTSV;ASBS;ABND", near))  # abandoned
    assert not takes(pipe("GCCC", "OTSV;ASBS", near))       # the council's own, out of service
    assert not takes(pipe("SEQW", "OTSV;ASBS;NONM", near), radius=0)
    assert not takes(dict(properties=dict(GIS_OWNER="SEQW", GIS_USER_STATUS="OTSV"), geometry=None))

import math

from wntrace.geom import SegIndex, cluster_points, endpoint_degree, plen, proj_seg, split_polylines
from wntrace.roughness import hw_c


def test_plen_and_projection():
    assert plen([(0, 0), (3, 4), (3, 10)]) == 11
    d, t, q = proj_seg((5, 5), (0, 0), (10, 0))
    assert (d, t, q) == (5, 0.5, (5, 0))
    d, t, q = proj_seg((-3, 4), (0, 0), (10, 0))  # clamps to the segment start
    assert t == 0 and d == 5


def test_segindex_nearest_and_chainage():
    idx = SegIndex([[(0, 0), (100, 0), (100, 100)], [(0, 50), (0, 60)]])
    d, i, k, t, q, ch = idx.nearest((100.5, 30), 5)
    assert i == 0 and k == 1 and math.isclose(ch, 130) and math.isclose(d, 0.5)
    assert idx.nearest((50, 50), 5) is None
    assert idx.nearest((0.2, 55), 1, exclude=1) is None


def test_split_polylines_keeps_geometry_and_ids():
    pipes = [dict(id="A", coords=[(0, 0), (10, 0), (20, 0)]), dict(id="B", coords=[(0, 5), (1, 5)])]
    out = split_polylines(pipes, [(0, 0, 0.5, (5, 0)), (0, 1, 0.5, (15, 0))])
    ids = [p["id"] for p in out]
    assert ids == ["A_1", "A_2", "A_3", "B"]
    assert math.isclose(sum(plen(p["coords"]) for p in out if p["id"].startswith("A")), 20)
    assert out[1]["coords"] == [(5, 0), (10, 0), (15, 0)]


def test_cluster_and_endpoint_degree():
    cl = cluster_points([((0, 0), "a"), ((5, 0), "b"), ((100, 0), "c")], 10)
    assert [c[1] for c in cl] == [["a", "b"], ["c"]]
    pipes = [dict(coords=[(0, 0), (10, 0)]), dict(coords=[(10.001, 0), (20, 0)])]
    E, uf, deg = endpoint_degree(pipes, 0.01)
    assert uf.f(1) == uf.f(2) and deg[uf.f(1)] == 2 and deg[uf.f(0)] == 1


def test_hw_c_age_and_floor():
    table = {"AC": (130, 0.3, 100), "PVC": (145, 0, 145)}
    assert hw_c("pvc", 1970, table, (120, 0.3, 90), 2026, 40) == 145
    assert hw_c("AC", 2016, table, (120, 0.3, 90), 2026, 40) == 127.0
    assert hw_c("AC", 1900, table, (120, 0.3, 90), 2026, 40) == 100  # floor
    assert hw_c("XX", None, table, (120, 0.3, 90), 2026, 40) == 108.0  # default, unknown age

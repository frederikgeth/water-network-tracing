"""Planar geometry helpers (projected coordinates in metres)."""
import collections
import math


def plen(c):
    """Length of a polyline."""
    return sum(math.dist(a, b) for a, b in zip(c, c[1:]))


class UF:
    """Union-find."""

    def __init__(s, n):
        s.p = list(range(n))

    def f(s, x):
        while s.p[x] != x:
            s.p[x] = s.p[s.p[x]]
            x = s.p[x]
        return x

    def u(s, a, b):
        s.p[s.f(a)] = s.f(b)


def proj_seg(p, a, b):
    """Project p onto segment ab -> (distance, t in [0,1], projected point)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    q = (a[0] + t * dx, a[1] + t * dy)
    return math.hypot(p[0] - q[0], p[1] - q[1]), t, q


class SegIndex:
    """Grid index over polyline segments for nearest-segment queries."""
    CELL = 10.0

    def __init__(s, polylines):
        s.pl = polylines
        s.g = collections.defaultdict(list)
        for i, c in enumerate(polylines):
            if c is None:
                continue
            for k, (a, b) in enumerate(zip(c, c[1:])):
                for gx in range(int(min(a[0], b[0]) // s.CELL), int(max(a[0], b[0]) // s.CELL) + 1):
                    for gy in range(int(min(a[1], b[1]) // s.CELL), int(max(a[1], b[1]) // s.CELL) + 1):
                        s.g[(gx, gy)].append((i, k))

    def nearest(s, p, r, exclude=None, accept=None):
        """-> (dist, polyline, seg, t, point, chainage) of the nearest polyline within r, else None."""
        best = None
        gx, gy = int(p[0] // s.CELL), int(p[1] // s.CELL)
        R = int(r // s.CELL) + 1
        seen = set()
        for X in range(gx - R, gx + R + 1):
            for Y in range(gy - R, gy + R + 1):
                for i, k in s.g.get((X, Y), ()):
                    if (i, k) in seen or i == exclude or (accept and not accept(i)):
                        continue
                    seen.add((i, k))
                    c = s.pl[i]
                    d, t, q = proj_seg(p, c[k], c[k + 1])
                    if d <= r and (best is None or d < best[0]):
                        best = (d, i, k, t, q)
        if best is None:
            return None
        d, i, k, t, q = best
        c = s.pl[i]
        ch = sum(math.dist(a, b) for a, b in zip(c[:k + 1], c[1:k + 1])) + t * math.dist(c[k], c[k + 1])
        return d, i, k, t, q, ch


def split_polylines(pipes, requests):
    """Split pipes (dicts with 'coords', 'id') at requests (pipe_index, seg, t, point).

    Returns a new pipe list; split pieces copy the properties and get ids suffixed _1, _2, ...
    """
    by = collections.defaultdict(list)
    for i, k, t, q in requests:
        by[i].append((k, t, q))
    out = []
    for i, p in enumerate(pipes):
        if i not in by:
            out.append(p)
            continue
        c = p["coords"]
        cuts = sorted(set((k, round(t, 6), q) for k, t, q in by[i]), key=lambda x: (x[0], x[1]))
        pieces, cur = [], [c[0]]
        ci = 0
        for k, t, q in cuts:
            while ci < k:
                ci += 1
                cur.append(c[ci])
            if math.dist(cur[-1], q) < 1e-6 and len(cur) == 1:
                continue
            if math.dist(cur[-1], q) > 1e-6:
                cur.append(q)
            if len(cur) >= 2 and plen(cur) > 1e-6:
                pieces.append(cur)
            cur = [q]
        cur += c[ci + 1:]
        if len(cur) >= 2 and plen(cur) > 1e-6:
            pieces.append(cur)
        for n, pc in enumerate(pieces):
            q2 = dict(p)
            q2["coords"] = pc
            q2["id"] = f"{p['id']}_{n + 1}" if len(pieces) > 1 else p["id"]
            out.append(q2)
    return out


def cluster_points(items, r):
    """Greedy clustering. items: list of (xy, payload) -> list of [xy_of_first, [payloads]]."""
    out = []
    for xy, pl in items:
        for c in out:
            if math.dist(c[0], xy) <= r:
                c[1].append(pl)
                break
        else:
            out.append([xy, [pl]])
    return out


def endpoint_degree(pipes, tol):
    """Cluster pipe endpoints within tol. Returns (endpoints, union-find, degree per root)."""
    E = []
    for p in pipes:
        E += [p["coords"][0], p["coords"][-1]]
    uf = UF(len(E))
    cell = collections.defaultdict(list)
    for e, pt in enumerate(E):
        cell[(int(pt[0] // tol), int(pt[1] // tol))].append(e)
    for (gx, gy), es in cell.items():
        for X in (gx - 1, gx, gx + 1):
            for Y in (gy - 1, gy, gy + 1):
                for e in es:
                    for e2 in cell.get((X, Y), ()):
                        if e2 > e and math.dist(E[e], E[e2]) <= tol:
                            uf.u(e, e2)
    deg = collections.Counter(uf.f(e) for e in range(len(E)))
    return E, uf, deg

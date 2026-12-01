"""Synthetic 5 x 5 grid city for tests (no files needed)."""
from wntrace.schema import CityInput

X0, Y0, S = 400000.0, 7800000.0, 100.0


def load(city):
    pipes = []
    n = 0

    def add(a, b, diam=150.0, mat="PVC"):
        nonlocal n
        n += 1
        pipes.append(dict(id=f"P{n}", coords=[a, b], diam=diam, dflag=None, mat=mat, year=2000, asset=n, gid=None))

    for i in range(5):
        for j in range(5):
            p = (X0 + i * S, Y0 + j * S)
            if i < 4:
                add(p, (X0 + (i + 1) * S, Y0 + j * S))
            if j < 4:
                add(p, (X0 + i * S, Y0 + (j + 1) * S))
    # dangling stub whose end stops 0.2 m short of the middle of pipe (0,0)-(100,0): T-junction repair
    add((X0 + 50.0, Y0 - 60.0), (X0 + 50.0, Y0 - 0.2), diam=100.0)
    # pipe with unknown diameter, hanging off the far corner
    pipes.append(dict(id="PU", coords=[(X0 + 400.0, Y0 + 400.0), (X0 + 450.0, Y0 + 400.0)], diam=100.0,
                      dflag="unknown", mat=None, year=None, asset=None, gid=None))
    # ring pipe (same start and end node) off the far corner: must be split for EPANET
    pipes.append(dict(id="PR", coords=[(X0 + 450.0, Y0 + 400.0), (X0 + 470.0, Y0 + 420.0),
                                       (X0 + 490.0, Y0 + 400.0), (X0 + 450.0, Y0 + 400.0)],
                      diam=100.0, dflag=None, mat="PVC", year=2000, asset=None, gid=None))
    sources = [((X0 - 30.0, Y0 + 200.0), "RES", ("RESERVOIR", "R1", "TEST"))]
    closed_valves = [(X0 + 300.0, Y0 + 350.0)]  # mid-pipe on (300,300)-(300,400)
    customers = []
    for i in range(5):
        for j in range(5):
            customers.append(dict(xy=(X0 + i * S + 20.0, Y0 + j * S + 3.0), cls="RES"))
    customers.append(dict(xy=(X0 + 200.0, Y0 + 203.0), cls="NR"))
    customers.append(dict(skip="skipped (test)"))
    return CityInput(pipes=pipes, pipes_skipped={"not in use": 2}, sources=sources, closed_valves=closed_valves,
                     customers=customers, hydrants=[(X0 + 200.0, Y0 + 200.0)])


def ground(xy):
    """Flat 10 m plain with a 50 m hill under the reservoir."""
    return 50.0 if xy[0] < X0 - 10 else 10.0

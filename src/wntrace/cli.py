"""Command line: wntrace fetch|build|check <city> [--root DIR]."""
import argparse


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wntrace", description=__doc__)
    ap.add_argument("command", choices=["fetch", "build", "check", "all"])
    ap.add_argument("city", help="city folder name under cities/, e.g. townsville")
    ap.add_argument("--root", default=None, help="repository root (default: current directory)")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--no-epanet", action="store_true", help="check: skip the EPANET 24 h run")
    a = ap.parse_args(argv)

    from .city import City
    city = City(a.city, a.root)
    if a.command in ("fetch", "all"):
        from .fetch import fetch_city
        fetch_city(city)
    if a.command in ("build", "all"):
        from .pipeline import build_city
        build_city(city, verbose=not a.quiet)
    if a.command in ("check", "all"):
        from .check import check_city
        check_city(city, epanet=not a.no_epanet)


if __name__ == "__main__":
    main()

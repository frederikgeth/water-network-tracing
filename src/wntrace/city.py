"""City configuration (cities/<name>/city.toml) and adapter loading."""
import importlib.util
import tomllib
from pathlib import Path


class City:
    def __init__(self, name, root=None):
        self.root = Path(root or Path.cwd()).resolve()
        self.name = name
        self.dir = self.root / "cities" / name
        cfg_path = self.dir / "city.toml"
        if not cfg_path.exists():
            raise SystemExit(f"no city config at {cfg_path} (run from the repository root or pass --root)")
        with open(cfg_path, "rb") as f:
            self.cfg = tomllib.load(f)
        c = self.cfg["city"]
        self.title = c["title"]
        self.epsg = c["epsg"]
        self.dem_epsg = c.get("dem_epsg", 7844)
        self.crs_label = c["crs_label"]
        self.build = self.cfg["build"]
        r = self.cfg["roughness"]
        self.roughness = {"table": {k: tuple(v) for k, v in r["table"].items()}, "default": tuple(r["default"])}
        p = self.cfg["patterns"]
        self.patterns = {k: [round(v * 24 / sum(vals), 4) for v in vals] for k, vals in p.items()}  # mean 1.0
        self.output = self.cfg["output"]
        self.check = self.cfg.get("check", {})
        self.opt = self.cfg.get("opt")  # None: no optimisation variant
        self.fetch = self.cfg.get("fetch", {})
        self.data_dir = self.root / "data" / name
        self.shared_dir = self.root / "data" / "shared"
        self.out_dir = self.root / "models" / name

    @property
    def dem_path(self):
        return self.data_dir / self.cfg["city"].get("dem", "dem.tif")

    def out(self, suffix):
        return self.out_dir / f"{self.name}{suffix}"

    def adapter(self):
        spec = importlib.util.spec_from_file_location(f"wntrace_city_{self.name}", self.dir / "adapter.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

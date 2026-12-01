"""Bilinear sampling of a geographic (lon/lat) GeoTIFF DEM at projected coordinates."""
import math

import numpy as np
import pyproj
import tifffile


class DEM:
    def __init__(self, path, src_epsg, dem_epsg=7844):
        with tifffile.TiffFile(path) as tf:
            pg = tf.pages[0]
            self.a = pg.asarray().astype("float64")
            self.sx, self.sy, _ = pg.tags["ModelPixelScaleTag"].value
            _, _, _, self.X0, self.Y0, _ = pg.tags["ModelTiepointTag"].value
        self.a[self.a < -1000] = np.nan
        self.to_ll = pyproj.Transformer.from_crs(src_epsg, dem_epsg, always_xy=True)

    def __call__(self, xy):
        """Ground elevation (m) at projected xy, or None outside the DEM / on no-data."""
        lon, lat = self.to_ll.transform(xy[0], xy[1])
        c = (lon - self.X0) / self.sx - 0.5
        r = (self.Y0 - lat) / self.sy - 0.5
        c0, r0 = int(math.floor(c)), int(math.floor(r))
        fc, fr = c - c0, r - r0
        vals, wts = [], []
        for dr, dc, w in ((0, 0, (1 - fr) * (1 - fc)), (0, 1, (1 - fr) * fc), (1, 0, fr * (1 - fc)), (1, 1, fr * fc)):
            rr, cc = r0 + dr, c0 + dc
            if 0 <= rr < self.a.shape[0] and 0 <= cc < self.a.shape[1] and not math.isnan(self.a[rr, cc]):
                vals.append(self.a[rr, cc])
                wts.append(w)
        if not vals or sum(wts) == 0:
            return None
        return sum(v * w for v, w in zip(vals, wts)) / sum(wts)

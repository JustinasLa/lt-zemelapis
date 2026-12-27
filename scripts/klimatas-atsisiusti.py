#!/usr/bin/env python3
"""WorldClim 2.1 (1970–2000 m. klimato normos, 30″ ≈ 1 km) – Lietuvos iškarpa skaitoma tiesiai iš serverio (HTTP range per GDAL
/vsizip//vsicurl/, viso 4 GB failo nesiunčiant). Rezultatas: <katalogas>/<kintamasis>.tif (12 mėnesių juostų, LT + paraštė).
Licencija CC BY 4.0: Fick, S.E. and R.J. Hijmans, 2017. WorldClim 2: new 1km spatial resolution climate surfaces for global land areas.
Naudojimas: python3 scripts/klimatas-atsisiusti.py <katalogas> [kintamieji...]   (numatyta: tavg prec srad wind)"""
import os, sys, time
import numpy as np, rasterio
from rasterio.windows import from_bounds

os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
os.environ.setdefault('CPL_VSIL_CURL_ALLOWED_EXTENSIONS', '.zip,.tif')
BOX = (20.6, 53.6, 27.2, 56.8)
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
for v in sys.argv[2:] or ['tavg', 'prec', 'srad', 'wind']:
    fn = os.path.join(OUT, v + '.tif')
    if os.path.exists(fn): continue
    bands, prof = [], None
    for m in range(1, 13):
        u = f'/vsizip//vsicurl/https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_30s_{v}.zip/wc2.1_30s_{v}_{m:02d}.tif'
        for att in range(5):  # tinklo trūkiai – kartojama
            try:
                with rasterio.open(u) as s:
                    w = from_bounds(*BOX, transform=s.transform); a = s.read(1, window=w).astype('float32')
                    tr, crs = s.window_transform(w), s.crs
                break
            except Exception as e:
                print('  kartojama', v, m, e, flush=True); time.sleep(5 * (att + 1))
        else:
            raise SystemExit(f'nepavyko {v} {m}')
        if True:
            a[a < -1e30] = np.nan
            if prof is None:
                prof = dict(driver='GTiff', dtype='float32', width=a.shape[1], height=a.shape[0], count=12, crs=crs,
                            transform=tr, nodata=np.nan, compress='deflate', predictor=3)
        bands.append(a); print(v, m, flush=True)
    with rasterio.open(fn, 'w', **prof) as d:
        for i, a in enumerate(bands, 1): d.write(a, i)

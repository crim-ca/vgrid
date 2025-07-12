# Vgrid
**Vgrid -  A Python package for working with popular geodesic DGGS and graticule_based DGGS**

Vgrid supports a wide range of popular geodesic DGGS including H3, S2, A5, rHEALPix, Open-EAGGR ISEA4T, EASE-DGGS, QTM, as well as graticule-based systems such as OLC, Geohash, MGRS, GEOREF, TileCode, Quadkey, Maidenhead, and GARS.

[![logo](https://raw.githubusercontent.com/thangqd/vgridtools/main/images/readme/dggs.png)](https://raw.githubusercontent.com/thangqd/vgridtools/main/images/readme/dggs.png)


[![image](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/opengeoshub/vgrid/blob/main/notebook/00-intro.ipynb)
[![image](https://studiolab.sagemaker.aws/studiolab.svg)](https://studiolab.sagemaker.aws/import/github/opengeoshub/vgrid/blob/main/docs/notebooks/00_intro.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/opengeoshub/vgrid/HEAD?filepath=%2Fnotebook%2F00-intro.ipynb)
[![PyPI version](https://badge.fury.io/py/vgrid.svg)](https://badge.fury.io/py/vgrid)
[![image](https://static.pepy.tech/badge/vgrid)](https://pepy.tech/project/vgrid)
[![image](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)


## Installation
### pip
[![image](https://img.shields.io/pypi/v/vgrid.svg)](https://pypi.python.org/pypi/vgrid)
```bash
pip install vgrid --upgrade
```

## Key Features

| conversion | Convert latlon to DGGS, geojson to DGGS, raster to DGGS, CSV to DGGS, compact, expand DGGS |
| generator  | Generate DGGS at a specfic bounding box and resolution                                     |
| resampling | Resampling different DGGS                                                                  |
| binning    | Point binning to DGGS                                                                      |


- **DGGS Conversion:** Convert latlon to DGGS, geojson to DGGS, raster to DGGS, CSV to DGGS, compact, expand DGGS.
- **DGGS Generator:** Generate DGGS at a specfic bounding box and resolution.
- **DGGS Resampling** Resampling different DGGS.
- **DGGS Binning:** Aggregate points into DGGS cells, supporting common statistics like count, min, max, and category-based groups.

## Usage examples

### Latlong to DGGS

```python
>>> from vgrid.conversion.latlon2dggs import latlon2h3
>>> lat = 10.775276
>>> lon = 106.706797
>>> res = 10
h3_id = latlon2h3(lat, lon, res)
h3_id
'8a65b56628e7fff'
```

### DGGS to GeoJSON
```python
>>> from vgrid.conversion.dggs2geojson import h32geojson
>>> h3_geojson = h32geojson(h3_id)
>>> h3_geojson

{'type': 'FeatureCollection', 'features': [{'type': 'Feature', 'geometry': {'type': 'Polygon', 'coordinates': (((106.70713615426936, 10.774978441229653), (106.70721514572995, 10.775713374905791), (106.70661718075799, 10.776150587194028), (106.70594022237229, 10.77585286364977), (106.70586123315323, 10.77511792678204), (106.70645920007833, 10.774680716650128), (106.70713615426936, 10.774978441229653)),)}, 'properties': {'h3': '8a65b56628e7fff', 'resolution': 10, 'center_lat': 10.7754157, 'center_lon': 106.7065382, 'avg_edge_len': 81.374, 'cell_area': 17202.984}}]}
```

### Further examples
For more examples, see the 
[example notebooks](https://nbviewer.jupyter.org/github/opengeoshub/vgrid/tree/main/docs/notebooks/).
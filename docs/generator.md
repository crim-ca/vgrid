# Generator Module

The generator module provides comprehensive functions to generate discrete global grid systems (DGGS) for various coordinate systems and geographic areas.

## Overview

The generator module supports the creation of grid systems for multiple DGGS types:

- **H3**: Uber's hexagonal hierarchical geospatial indexing system
- **S2**: Google's spherical geometry library
- **A5**: Pentagonal DGGS
- **RHEALPix**: Equal-area hierarchical triangular mesh
- **ISEA4T**: Icosahedral Snyder Equal Area Aperture 4 Triangle
- **ISEA3H**: Icosahedral Snyder Equal Area Aperture 3 Hexagon
- **EASE**: Equal-Area Scalable Earth Grid
- **QTM**: Quaternary Triangular Mesh
- **OLC**: Open Location Code (Plus Codes)
- **Geohash**: Hierarchical spatial data structure
- **GEOREF**: World Geographic Reference System
- **MGRS**: Military Grid Reference System
- **Tilecode**: Hierarchical tiling system
- **Quadkey**: Microsoft's hierarchical spatial index
- **Maidenhead**: Amateur radio grid square system
- **GARS**: Global Area Reference System
 - **DGGAL**: External DGGS family via the `dgg` CLI (e.g., GNOSIS, ISEA3H/9R, IVEA3H/9R, RTEA3H/9R, RHEALPix)
 - **DGGRID**: DGGRIDv7-based generators

## Generation Methods

Each DGGS system supports multiple generation methods:

- **Global Grid**: Generate grid cells covering the entire world
- **Bounded Grid**: Generate grid cells within a specified bounding box

## Output Formats

Grid generation functions support multiple output formats:

- **GeoPandas**: `gpd` / `geopandas` / `gdf` / `geodataframe` (returns a GeoDataFrame)
- **GeoJSON dict**: `geojson_dict` / `json_dict` (returns a Python dict)
- **GeoJSON file**: `geojson` / `json`
- **Shapefile**: `shapefile` / `shp`
- **GeoPackage**: `gpkg` / `geopackage`
- **Parquet**: `parquet` / `geoparquet`
- **CSV**: `csv`

## Usage Examples

### Generate H3 Grid
```python
from vgrid.generator.h3grid import h3_grid, h3_grid_within_bbox

# Generate global H3 grid at resolution 8
grid = h3_grid(8)

# Generate H3 grid within bounding box
bbox = [106.699007, 10.762811, 106.717674, 10.778649]  # [min_lon, min_lat, max_lon, max_lat]
grid = h3_grid_within_bbox(8, bbox=bbox)

# Generate H3 grid as CSV
grid_csv = h3grid(8, output_format="csv")
```

### Generate S2 Grid
```python
from vgrid.generator.s2grid import s2_grid, s2grid

# Generate S2 grid within bounding box at level 13
bbox = [106.699007, 10.762811, 106.717674, 10.778649]
grid = s2_grid(13, bbox)

# Save as GeoJSON
s2grid(13, bbox=bbox, output_format="geojson")
```

### Generate DGGAL Grid
```python
from vgrid.generator.dggalgen import dggalgrid

# Generate ISEA3H grid via the external `dgg` CLI (requires `dggal` installed and `dgg` on PATH)
gdf = dggalgrid(dggs_type="isea3h", resolution=10, output_format="gpd")
```

Note: When writing files, outputs are saved in the current folder with an auto-generated name like `<base>_grid_<resolution>.<ext>`.

### DGGRID (Linux only)
DGGRID generation is available on Linux and requires an installed DGGRID executable. See `vgrid.generator.dggridgen` for CLI usage and details.

::: vgrid.generator 
# Binning Module

The binning module provides functions to aggregate and analyze spatial data using various discrete global grid systems (DGGS) and arbitrary polygons. It supports statistical analysis, data categorization, and spatial binning operations.

## Overview

The binning module supports multiple types of spatial binning:

- **DGGS-based binning**: Bin data into hexagonal, triangular, or square grid cells
- **Polygon-based binning**: Bin data into arbitrary polygon features
- **Statistical aggregation**: Compute various statistics on binned data
- **Categorical analysis**: Group and analyze data by categories

## Supported Statistics

The module supports the following statistical operations:

- **count**: Number of points in each bin
- **sum**: Sum of numeric values
- **min**: Minimum value
- **max**: Maximum value
- **mean**: Arithmetic mean
- **median**: Median value
- **std**: Standard deviation
- **var**: Variance
- **range**: Range (max - min)
- **minority**: Least frequent value
- **majority**: Most frequent value
- **variety**: Number of unique values

## Supported DGGS Systems

The module supports binning with the following discrete global grid systems:

- **H3**: Uber's hexagonal hierarchical geospatial indexing system
- **S2**: Google's spherical geometry library
- **A5**: Pentagonal DGGS
- **RHEALPix**: Equal-area hierarchical triangular mesh
- **ISEA4T**: Icosahedral Snyder Equal Area Aperture 4 Triangle
- **QTM**: Quaternary Triangular Mesh
- **OLC**: Open Location Code (Plus Codes)
- **Geohash**: Hierarchical spatial data structure
- **Tilecode**: Hierarchical tiling system
- **Quadkey**: Microsoft's hierarchical spatial index

## Core Functions

### H3 Binning

::: vgrid.binning.h3bin
    options:
      show_source: false

### S2 Binning

::: vgrid.binning.s2bin
    options:
      show_source: false

### A5 Binning

::: vgrid.binning.a5bin
    options:
      show_source: false

### RHEALPix Binning

::: vgrid.binning.rhealpixbin
    options:
      show_source: false

### ISEA4T Binning

::: vgrid.binning.isea4tbin
    options:
      show_source: false

### QTM Binning

::: vgrid.binning.qtmbin
    options:
      show_source: false

### OLC Binning

::: vgrid.binning.olcbin
    options:
      show_source: false

### Geohash Binning

::: vgrid.binning.geohashbin
    options:
      show_source: false

### Tilecode Binning

::: vgrid.binning.tilecodebin
    options:
      show_source: false

### Quadkey Binning

::: vgrid.binning.quadkeybin
    options:
      show_source: false

### Polygon Binning

::: vgrid.binning.polygonbin
    options:
      show_source: false

### DGGAL Binning

::: vgrid.binning.dggalbin
    options:
      show_source: false

## Usage Examples

### Basic H3 Binning

```python
from vgrid.binning import h3bin

# Bin points by count
result = h3bin(
    data="points.geojson",
    resolution=8,
    stats="count"
)

# Bin points with numeric statistics
result = h3bin(
    data="points.geojson",
    resolution=8,
    stats="mean",
    numeric_field="temperature"
)
```

### Categorical Binning

```python
from vgrid.binning import h3bin

# Bin by category with statistics
result = h3bin(
    data="points.geojson",
    resolution=8,
    stats="count",
    category="type"
)
```

### Polygon Binning
      
```python
from vgrid.binning import polygonbin

# Bin points into administrative boundaries
result = polygonbin(
    polygon_data="admin_boundaries.geojson",
    point_data="points.geojson",
    stats="count"
)
```

### Output Formats

All binning functions support multiple output formats:

- **GeoPandas**: `gpd` / `geopandas` / `gdf` / `geodataframe` (returns a GeoDataFrame)
- **GeoJSON dict**: `geojson_dict` / `json_dict` (returns a Python dict)
- **GeoJSON file**: `geojson` / `json`
- **Shapefile**: `shapefile` / `shp`
- **GeoPackage**: `gpkg` / `geopackage`
- **Parquet**: `parquet` / `geoparquet`
- **CSV**: `csv`

```python
from vgrid.binning import h3bin

# Return a GeoDataFrame
gdf = h3bin(
    data="points.geojson",
    resolution=8,
    stats="count",
    output_format="gpd"
)
```

## Parameters

### Common Parameters

- **data**: Input data (file path, DataFrame, GeoDataFrame, or GeoJSON)
- **resolution**: Grid resolution (integer, range varies by DGGS)
- **stats**: Statistical operation to perform
- **category**: Optional field for categorical grouping
- **numeric_field**: Field name for numeric calculations
- **lat_col**: Latitude column name (default: "lat")
- **lon_col**: Longitude column name (default: "lon")
- **output_format**: Output file format
  
Note: When writing files, outputs are saved in the current folder with an auto-generated name like `<base>_<system>bin_<resolution>.<ext>`.

Notes on specific functions:

- `polygonbin`: uses parameter names `stat` and `field_name` (instead of `stats` and `numeric_field`).
- `dggalbin`: requires `dggs_type` to specify the model (e.g., `gnosis`, `isea3h`, `rhealpix`, ...).

### Resolution Ranges

- **H3**: 0-15
- **S2**: 0-30
- **A5**: 0-29
- **RHEALPix**: 0-15
- **ISEA4T**: 0-39
- **QTM**: 1-24
- **OLC**: 2, 4, 6, 8, 10-15
- **Geohash**: 1-12
- **Tilecode**: 0-29
- **Quadkey**: 0-29

## Data Input Formats

The binning functions accept various input formats:

- **File paths**: `.geojson`, `.shp`, `.gpkg`, `.csv`, `.parquet`
- **GeoDataFrame**: Direct GeoPandas DataFrame
- **DataFrame**: Pandas DataFrame with lat/lon columns
- **GeoJSON**: Dictionary or string representation
- **List of dictionaries**: Point features with coordinates

## Output

All binning functions return or write a dataset that includes:

- **geometry**: Cell or polygon geometries
- **DGGS identifier**: Column name varies by system (e.g., `h3`, `s2`, `a5`, `isea4t`, `geohash`, `tilecode`, `quadkey`; `zoneID` for DGGAL). For polygon binning, original polygon attributes are preserved.
- **resolution**: Grid resolution used (for DGGS binning)
- **statistics**: Computed statistical values
- **category columns**: Per-category statistics when `category` is provided (e.g., `<category>_count`, `<category>_mean`)

All outputs use CRS `EPSG:4326` by default and can be exported to multiple spatial formats.
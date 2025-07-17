# Generator Module

The generator module provides comprehensive functions to generate discrete global grid systems (DGGS) for various coordinate systems and geographic areas.

## Overview

The generator module supports the creation of grid systems for multiple DGGS types:

- **H3**: Uber's hexagonal hierarchical geospatial indexing system
- **S2**: Google's spherical geometry library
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

## Generation Methods

Each DGGS system supports multiple generation methods:

- **Global Grid**: Generate grid cells covering the entire world
- **Bounded Grid**: Generate grid cells within a specified bounding box
- **Resampled Grid**: Generate grid cells based on existing geometries

## Output Formats

Grid generation functions support multiple output formats:

- **GeoJSON**: Standard geographic data output_format with feature collections
- **CSV**: Tabular output_format with cell identifiers

## Usage Examples

### Generate H3 Grid
```python
from vgrid.generator import h3grid

# Generate global H3 grid at resolution 8
grid = h3grid(8)

# Generate H3 grid within bounding box
bbox = [-180, -90, 180, 90]  # [min_lon, min_lat, max_lon, max_lat]
grid = h3grid(8, bbox=bbox)

# Generate H3 grid as CSV
grid_csv = h3grid(8, output_format="csv")
```

### Generate S2 Grid
```python
from vgrid.generator import s2_generate_grid

# Generate S2 grid at resolution 15
grid = s2_generate_grid(15, [-180, -90, 180, 90])
```

### Generate RHEALPix Grid
```python
from vgrid.generator import rhealpixgrid

# Generate RHEALPix grid at resolution 10
grid = rhealpixgrid(10)
```

::: vgrid.generator 
# Conversion Module

The conversion module provides comprehensive functions to convert between different coordinate systems, geographic data formats, and discrete global grid systems (DGGS).

## Overview

The conversion module supports multiple types of conversions:

- **Latitude/Longitude to DGGS**: Convert lat/lon coordinates to various DGGS cell IDs
- **DGGS to GeoJSON**: Convert DGGS cell IDs to GeoJSON features
- **Vector to DGGS**: Convert vector geometries to DGGS cells
- **DGGS Compact**: Compact/ Expand DGGS cells
- **Raster to DGGS**: Convert raster data to DGGS cells
- **DGGAL Conversions**: Use the external `dgg` CLI to convert DGGAL ZoneIDs and lat/lon

## Supported DGGS Systems

The module supports the following discrete global grid systems:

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
 - **DGGAL**: External DGGS family accessed via the `dgg` CLI (e.g., GNOSIS, ISEA3H/9R, IVEA3H/9R, RTEA3H/9R, RHEALPix)

## DGGAL Usage

### Lat/Lon to DGGAL ZoneID
```python
from vgrid.conversion.latlon2dggs import latlon2dggal

# Compute a DGGAL ZoneID (requires `dgg` on PATH)
zone_id = latlon2dggal("isea3h", 10.7752755672, 106.7067973757, res=8)
```

### DGGAL ZoneID to GeoJSON
```python
from vgrid.conversion.dggs2geo.dggal2geo import dggal2geojson

# Convert ZoneID to GeoJSON FeatureCollection
fc = dggal2geojson("isea3h", zone_id)
```

::: vgrid.conversion 
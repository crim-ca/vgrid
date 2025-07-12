# Conversion Module

The conversion module provides comprehensive functions to convert between different coordinate systems, geographic data formats, and discrete global grid systems (DGGS).

## Overview

The conversion module supports multiple types of conversions:

- **CSV to DGGS**: Convert CSV files containing DGGS cell IDs to GeoJSON
- **Latitude/Longitude to DGGS**: Convert lat/lon coordinates to various DGGS cell IDs
- **DGGS to GeoJSON**: Convert DGGS cell IDs to GeoJSON features
- **Vector to DGGS**: Convert vector geometries to DGGS cells
- **Raster to DGGS**: Convert raster data to DGGS cells
- **GeoJSON to CSV**: Convert GeoJSON features to CSV format
- **DGGS Compaction**: Compact DGGS cell collections

## Supported DGGS Systems

The module supports the following discrete global grid systems:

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

::: vgrid.conversion 
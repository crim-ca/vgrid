# Statistics Module

The statistics module provides functions to calculate and display statistics for various discrete global grid systems (DGGS), including cell counts, areas, and edge lengths.

## Overview

The statistics module enables:

- **Cell Count Analysis**: Calculate the number of cells at each resolution
- **Area Calculations**: Determine average cell areas for each resolution
- **Edge Length Analysis**: Calculate average edge lengths for grid cells

## Supported DGGS Systems

The statistics module supports comprehensive analysis of all major DGGS systems:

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

## Key Metrics

### Cell Counts
- Total number of cells at each resolution
- Hierarchical cell relationships
- Global coverage statistics

### Area Analysis
- Average cell area in square meters
- Area consistency across resolutions
- Equal-area vs. non-equal-area systems

### Edge Lengths
- Average edge length in meters
- Edge length consistency
- Geometric properties

## Usage Examples

### H3 Statistics
```python
from vgrid.stats import h3_stats

# Display H3 statistics in terminal
h3_stats()
```

### S2 Metrics
```python
from vgrid.stats import s2_metrics

# Get S2 metrics for resolution 15
num_cells, edge_length, cell_area = s2_metrics(15)
```

### RHEALPix Statistics
```python
from vgrid.stats import rhealpix_stats

# Display RHEALPix statistics
rhealpix_stats()
```

### DGGAL Statistics
```python
from vgrid.stats import dggalstats

# Get DGGAL statistics (DataFrame) for a specific model
# Available types include: "gnosis", "isea3h", "isea9r", "ivea3h", "ivea9r", "rtea3h", "rtea9r", "rhealpix"
df = dggalstats("isea3h", unit="m")
print(df.head())
```

### Compare Multiple Systems
```python
from vgrid.stats import h3_metrics, s2_metrics, rhealpix_metrics

# Compare cell areas at equivalent resolutions
h3_cells, h3_edge, h3_area = h3_metrics(8)
s2_cells, s2_edge, s2_area = s2_metrics(15)
rhp_cells, rhp_edge, rhp_area = rhealpix_metrics(10)
```

## Output Formats

Statistics can be displayed in multiple formats:

- **Terminal Tables**: Dataframe for console display
- **Metrics Arrays**: Python arrays for programmatic use

::: vgrid.stats 
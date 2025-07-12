"""
Generator module for vgrid.

This module provides functions to generate discrete global grid systems (DGGS)
for various coordinate systems and geographic areas.
"""

# Main grid generation functions
from .h3grid import h3grid, generate_grid as h3_generate_grid, generate_grid_within_bbox as h3_generate_grid_within_bbox, generate_grid_resample as h3_generate_grid_resample
from .s2grid import generate_grid as s2_generate_grid, generate_grid_resample as s2_generate_grid_resample, s2_cell_to_polygon
from .rhealpixgrid import rhealpixgrid, generate_grid as rhealpix_generate_grid, generate_grid_within_bbox as rhealpix_generate_grid_within_bbox, generate_grid_resample as rhealpix_generate_grid_resample
from .isea4tgrid import isea4tgrid, generate_grid as isea4t_generate_grid, generate_grid_within_bbox as isea4t_generate_grid_within_bbox, generate_grid_resample as isea4t_generate_grid_resample
from .isea3hgrid import isea3hgrid, generate_grid as isea3h_generate_grid, generate_grid_within_bbox as isea3h_generate_grid_within_bbox, generate_grid_resample as isea3h_generate_grid_resample
from .easegrid import easegrid, generate_grid as ease_generate_grid, generate_grid_within_bbox as ease_generate_grid_within_bbox, generate_grid_resample as ease_generate_grid_resample
from .qtmgrid import qtmgrid, generate_grid as qtm_generate_grid, generate_grid_within_bbox as qtm_generate_grid_within_bbox, generate_grid_resample as qtm_generate_grid_resample
from .olcgrid import olcgrid, generate_grid as olc_generate_grid, generate_grid_within_bbox as olc_generate_grid_within_bbox, generate_grid_resample as olc_generate_grid_resample
from .geohashgrid import geohashgrid, generate_grid as geohash_generate_grid, generate_grid_within_bbox as geohash_generate_grid_within_bbox, generate_grid_resample as geohash_generate_grid_resample
from .georefgrid import georefgrid, generate_grid as georef_generate_grid, generate_grid_within_bbox as georef_generate_grid_within_bbox, generate_grid_resample as georef_generate_grid_resample
from .mgrsgrid import mgrsgrid, generate_grid as mgrs_generate_grid, generate_grid_within_bbox as mgrs_generate_grid_within_bbox, generate_grid_resample as mgrs_generate_grid_resample
from .tilecodegrid import tilecodegrid, generate_grid as tilecode_generate_grid, generate_grid_within_bbox as tilecode_generate_grid_within_bbox, generate_grid_resample as tilecode_generate_grid_resample
from .quadkeygrid import quadkeygrid, generate_grid as quadkey_generate_grid, generate_grid_within_bbox as quadkey_generate_grid_within_bbox, generate_grid_resample as quadkey_generate_grid_resample
from .maidenheadgrid import maidenheadgrid, generate_grid as maidenhead_generate_grid, generate_grid_within_bbox as maidenhead_generate_grid_within_bbox, generate_grid_resample as maidenhead_generate_grid_resample
from .garsgrid import garsgrid, generate_grid as gars_generate_grid, generate_grid_within_bbox as gars_generate_grid_within_bbox, generate_grid_resample as gars_generate_grid_resample

# DGGRID integration
from .dggridgen import dggridgen

# GZD (Global Zone Designator) utilities
from .gzd import gzd_grid

__all__ = [
    # Main grid functions
    'h3grid', 's2_generate_grid', 'rhealpixgrid', 'isea4tgrid', 'isea3hgrid',
    'easegrid', 'qtmgrid', 'olcgrid', 'geohashgrid', 'georefgrid', 'mgrsgrid',
    'tilecodegrid', 'quadkeygrid', 'maidenheadgrid', 'garsgrid',
    # Grid generation with specific parameters
    'h3_generate_grid', 'h3_generate_grid_within_bbox', 'h3_generate_grid_resample',
    's2_generate_grid', 's2_generate_grid_resample', 's2_cell_to_polygon',
    'rhealpix_generate_grid', 'rhealpix_generate_grid_within_bbox', 'rhealpix_generate_grid_resample',
    'isea4t_generate_grid', 'isea4t_generate_grid_within_bbox', 'isea4t_generate_grid_resample',
    'isea3h_generate_grid', 'isea3h_generate_grid_within_bbox', 'isea3h_generate_grid_resample',
    'ease_generate_grid', 'ease_generate_grid_within_bbox', 'ease_generate_grid_resample',
    'qtm_generate_grid', 'qtm_generate_grid_within_bbox', 'qtm_generate_grid_resample',
    'olc_generate_grid', 'olc_generate_grid_within_bbox', 'olc_generate_grid_resample',
    'geohash_generate_grid', 'geohash_generate_grid_within_bbox', 'geohash_generate_grid_resample',
    'georef_generate_grid', 'georef_generate_grid_within_bbox', 'georef_generate_grid_resample',
    'mgrs_generate_grid', 'mgrs_generate_grid_within_bbox', 'mgrs_generate_grid_resample',
    'tilecode_generate_grid', 'tilecode_generate_grid_within_bbox', 'tilecode_generate_grid_resample',
    'quadkey_generate_grid', 'quadkey_generate_grid_within_bbox', 'quadkey_generate_grid_resample',
    'maidenhead_generate_grid', 'maidenhead_generate_grid_within_bbox', 'maidenhead_generate_grid_resample',
    'gars_generate_grid', 'gars_generate_grid_within_bbox', 'gars_generate_grid_resample',
    # DGGRID
    'dggridgen',
    # GZD
    'gzd_grid'
]

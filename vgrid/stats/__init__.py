"""
Statistics module for vgrid.

This module provides functions to calculate and display statistics for various
discrete global grid systems (DGGS), including cell counts, areas, and edge lengths.
"""

# DGGS statistics functions
import platform

from .h3stats import h3_stats
from .s2stats import s2_metrics, s2_stats
from .rhealpixstats import rhealpix_metrics, rhealpix_stats
# if platform.system() == "Windows":
    # Temporarily commented out to avoid circular import
    # from .isea4tstats import isea4t_metrics, isea4t_stats
    # from .isea3hstats import isea3h_metrics, isea3h_stats
from .easestats import ease_stats
from .qtmstats import qtm_metrics, qtm_stats
from .olcstats import olc_metrics, olc_stats
from .geohashstats import geohash_metrics, geohash_stats
from .georefstats import georef_metrics, georef_stats
from .mgrsstats import mgrs_metrics, mgrs_stats
from .tilecodestats import tilecode_metrics, tilecode_stats
from .quadkeystats import quadkey_metrics, quadkey_stats
from .maidenheadstats import maidenhead_metrics, maidenhead_stats
from .garsstats import gars_metrics, gars_stats

# DGGRID statistics
from .dggridstats import dggrid_stats

__all__ = [
    # H3 statistics
    'h3_stats',
    # S2 statistics
    's2_metrics', 's2_stats',
    # RHEALPix statistics
    'rhealpix_metrics', 'rhealpix_stats',
    # ISEA4T statistics - temporarily disabled due to circular import
    # ISEA3H statistics
    # 'isea3h_metrics', 'isea3h_stats',
    # EASE statistics
    'ease_stats',
    # QTM statistics
    'qtm_metrics', 'qtm_stats',
    # OLC statistics
    'olc_metrics', 'olc_stats',
    # Geohash statistics
    'geohash_metrics', 'geohash_stats',
    # GEOREF statistics
    'georef_metrics', 'georef_stats',
    # MGRS statistics
    'mgrs_metrics', 'mgrs_stats',
    # Tilecode statistics
    'tilecode_metrics', 'tilecode_stats',
    # Quadkey statistics
    'quadkey_metrics', 'quadkey_stats',
    # Maidenhead statistics
    'maidenhead_metrics', 'maidenhead_stats',
    # GARS statistics
    'gars_metrics', 'gars_stats',
    # DGGRID statistics
    'dggrid_stats'
]

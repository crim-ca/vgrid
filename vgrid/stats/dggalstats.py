"""
This module provides lightweight wrappers for DGGAL using the external `dgg` CLI directly.

Per request, `dggalstats` simply returns the direct output from
`dgg <dggs_type> level` without computing any additional metrics.
"""

import argparse
import shutil
import subprocess
import sys
import json
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1 import make_axes_locatable
from matplotlib.colors import TwoSlopeNorm

from vgrid.utils.geometry import check_crossing_geom, geod
from vgrid.utils.constants import DGGAL_TYPES
from vgrid.generator.dggalgen import dggalgen


def _compute_geodesic_metrics_for_gdf(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Ensure the GeoDataFrame contains geodesic metrics: cell_area (m^2),
    cell_perimeter (m), and avg_edge_len (m). If they already exist, keep them;
    otherwise, compute from geometry using pyproj.Geod.
    """
    # If all needed columns exist, return as-is
    required_cols = {"cell_area", "cell_perimeter", "avg_edge_len"}
    if required_cols.issubset(set(gdf.columns)):
        return gdf

    areas = []
    perimeters = []
    avg_edges = []
    for geom in gdf.geometry:
        try:
            area, perimeter = geod.geometry_area_perimeter(geom)
            area = abs(area)
            perimeter = abs(perimeter)
        except Exception:
            area, perimeter = float("nan"), float("nan")

        try:
            # Use ring segment count as number of edges; minimum 3
            if geom is not None and geom.geom_type == "Polygon":
                num_edges = max(3, len(list(geom.exterior.coords)) - 1)
            else:
                num_edges = 3
            avg_edge = perimeter / num_edges if num_edges else float("nan")
        except Exception:
            avg_edge = float("nan")

        areas.append(area)
        perimeters.append(perimeter)
        avg_edges.append(avg_edge)

    if "cell_area" not in gdf.columns:
        gdf["cell_area"] = areas
    if "cell_perimeter" not in gdf.columns:
        gdf["cell_perimeter"] = perimeters
    if "avg_edge_len" not in gdf.columns:
        gdf["avg_edge_len"] = avg_edges
    return gdf


def dggalstats(dggs_type: str) -> str | None:
    """
    Return the direct stdout from `dgg <dggs_type> level`.

    Args:
        dggs_type: DGGS type supported by DGGAL (see vgrid.utils.constants.DGGAL_TYPES)

    Returns:
        stdout string on success; None on failure.
    """
    if dggs_type not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {DGGAL_TYPES}")

    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print(
            "Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.",
            file=sys.stderr,
        )
        return None

    # Use the style: `dgg <dggs_type> level`
    cmd = [dgg_exe, dggs_type, "level"]

    try:
        completed = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        stdout = completed.stdout
    except Exception as exc:
        print(f"Failed to run {' '.join(cmd)}: {exc}", file=sys.stderr)
        return None
    # Return the textual table directly for display
    return stdout


def dggalstats_cli():
    """
    Command-line interface for generating DGGAL DGGS statistics.

    CLI options:
      -t, --dggs_type {gnosis, isea3h, isea9r, ivea3h, ivea9r, rtea3h, rtea9r, rhealpix}
      -unit, --unit {m,km}
      --minres, --maxres
    """
    parser = argparse.ArgumentParser(add_help=False)
    # Positional shorthand: dggalstats isea3h
    parser.add_argument("pos_dggs_type", nargs="?", choices=DGGAL_TYPES)
    # Optional flag remains supported for type
    parser.add_argument("-t", "--dggs_type", dest="dggs_type", choices=DGGAL_TYPES)
    args, _ = parser.parse_known_args()

    # Resolve parameters from positional or flagged inputs
    dggs_type = args.pos_dggs_type or args.dggs_type

    if dggs_type is None:
        raise SystemExit("Error: dggs_type is required. Usage: dggalstats <dggs_type> or with flag -t")

    result = dggalstats(dggs_type)
    if result is not None:
        print(result)


def dggalinspect(dggs_type: str, res: int) -> gpd.GeoDataFrame:
    """
    Generate detailed inspection data for a DGGAL DGGS type at a given resolution.

    Columns:
      - ZoneID (as provided by DGGAL output; no renaming is performed)
      - resolution
      - geometry
      - cell_area (m^2)
      - cell_perimeter (m)
      - crossed (bool)
      - norm_area (area/mean_area)
      - ipq (4πA/P²)
      - zsc (sqrt(4πA - A²/R²)/P), with R=WGS84 a
    """
    gdf = dggalgen(dggs_type, res, output_format="gpd")
    if gdf is None or len(gdf) == 0:
        return gpd.GeoDataFrame(columns=[
            "resolution", "geometry", "cell_area", "cell_perimeter",
            "crossed", "norm_area", "ipq", "zsc"
        ], geometry="geometry", crs="EPSG:4326")

    gdf = _compute_geodesic_metrics_for_gdf(gdf)

    # Keep identifier columns as provided by DGGAL (e.g., 'ZoneID'); do not add or rename IDs.

    gdf["resolution"] = res
    gdf["crossed"] = gdf["geometry"].apply(check_crossing_geom)

    mean_area = gdf["cell_area"].mean()
    gdf["norm_area"] = gdf["cell_area"] / mean_area if mean_area and mean_area != 0 else np.nan
    gdf["ipq"] = 4 * np.pi * gdf["cell_area"] / (gdf["cell_perimeter"] ** 2)
    gdf["zsc"] = np.sqrt(4*np.pi*gdf["cell_area"] - np.power(gdf["cell_area"],2)/np.power(6378137,2)) / gdf["cell_perimeter"]
    return gdf


def dggal_norm_area(gdf: gpd.GeoDataFrame, dggs_type: str = "DGGAL"):
    """
    Plot normalized area map for DGGAL cells (generic visualization).
    """
    fig, ax = plt.subplots(figsize=(10, 5))
    divider = make_axes_locatable(ax)
    cax = divider.append_axes("bottom", size="5%", pad=0.1)
    vmin, vmax, vcenter = gdf['norm_area'].min(), gdf['norm_area'].max(), 1
    norm = TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)
    gdf = gdf[~gdf['crossed']]
    gdf.to_crs('proj=moll').plot(column='norm_area', ax=ax, norm=norm, legend=True, cax=cax,
                                 cmap='RdYlBu_r', legend_kwds={'label': "cell area/mean cell area",
                                                              'orientation': "horizontal"})
    world_countries = gpd.read_file('https://raw.githubusercontent.com/opengeoshub/vopendata/refs/heads/main/shape/world_countries.geojson')
    world_countries.boundary.to_crs('proj=moll').plot(color=None, edgecolor='black', linewidth=0.2, ax=ax)
    ax.axis('off')
    cb_ax = fig.axes[1]
    cb_ax.tick_params(labelsize=14)
    cb_ax.set_xlabel(xlabel=f"{dggs_type.upper()} Normalized Area", fontsize=14)
    ax.margins(0)
    ax.tick_params(left=False, labelleft=False, bottom=False, labelbottom=False)
    plt.tight_layout()


def dggal_compactness(gdf: gpd.GeoDataFrame, dggs_type: str = "DGGAL"):
    """
    Plot IPQ compactness map for DGGAL cells (generic visualization).
    """
    fig, ax = plt.subplots(figsize=(10, 5))
    divider = make_axes_locatable(ax)
    cax = divider.append_axes("bottom", size="5%", pad=0.1)
    vmin, vmax = gdf['ipq'].min(), gdf['ipq'].max()
    vcenter = np.nanmean([vmin, vmax])
    norm = TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)
    gdf = gdf[~gdf['crossed']]
    gdf.to_crs('proj=moll').plot(column='ipq', ax=ax, norm=norm, legend=True, cax=cax,
                                 cmap='viridis', legend_kwds={'orientation': "horizontal"})
    world_countries = gpd.read_file('https://raw.githubusercontent.com/opengeoshub/vopendata/refs/heads/main/shape/world_countries.geojson')
    world_countries.boundary.to_crs('proj=moll').plot(color=None, edgecolor='black', linewidth=0.2, ax=ax)
    ax.axis('off')
    cb_ax = fig.axes[1]
    cb_ax.tick_params(labelsize=14)
    cb_ax.set_xlabel(xlabel=f"{dggs_type.upper()} IPQ Compactness", fontsize=14)
    ax.margins(0)
    ax.tick_params(left=False, labelleft=False, bottom=False, labelbottom=False)
    plt.tight_layout()


def dggalinspect_cli():
    """
    Command-line interface for DGGAL cell inspection.

    CLI options:
      -t, --dggs_type
      -r, --resolution
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-t', '--dggs_type', dest='dggs_type', choices=DGGAL_TYPES, required=True)
    parser.add_argument('-r', '--resolution', dest='resolution', type=int, default=None)
    args, _ = parser.parse_known_args()
    res = args.resolution if args.resolution is not None else 0
    print(dggalinspect(args.dggs_type, res))


if __name__ == "__main__":
    dggalstats_cli()



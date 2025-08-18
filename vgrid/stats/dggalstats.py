"""
This module provides lightweight wrappers for DGGAL using the external `dgg` CLI directly.

Per request, `dggalstats` simply returns the direct output from
`dgg <dggs_type> level` without computing any additional metrics.
"""

import argparse
import shutil
import subprocess
import sys
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt
from mpl_toolkits.axes_grid1 import make_axes_locatable
from matplotlib.colors import TwoSlopeNorm

from vgrid.utils.geometry import check_crossing_geom, geod
from vgrid.utils.constants import DGGAL_TYPES, VMIN_QUAD, VMAX_QUAD, VCENTER_QUAD, VMIN_HEX, VMAX_HEX, VCENTER_HEX
from vgrid.generator.dggalgen import dggalgen
from pyproj import Geod, CRS
geod = Geod(ellps="WGS84")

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
	  -dggs, --dggs_type {gnosis, isea3h, isea9r, ivea3h, ivea9r, rtea3h, rtea9r, rhealpix}
	  -unit, --unit {m,km}
	  --minres, --maxres
	"""
	parser = argparse.ArgumentParser(add_help=False)
	# Positional shorthand: dggalstats isea3h
	parser.add_argument("pos_dggs_type", nargs="?", choices=DGGAL_TYPES.keys())
	# Optional flag remains supported for type
	parser.add_argument("-dggs", "--dggs_type", dest="dggs_type", choices=DGGAL_TYPES.keys())
	args, _ = parser.parse_known_args()

	# Resolve parameters from positional or flagged inputs
	dggs_type = args.pos_dggs_type or args.dggs_type

	if dggs_type is None:
		raise SystemExit("Error: dggs_type is required. Usage: dggalstats <dggs_type> or with flag -t")

	result = dggalstats(dggs_type)
	if result is not None:
		print(result)


def dggalinspect(dggs_type: str, res: int, crs: str | None = None) -> gpd.GeoDataFrame:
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
	dggal_gdf = dggalgen(dggs_type, res, output_format="gpd", crs=crs)	

	# Determine whether current CRS is geographic; compute metrics accordingly
	if dggal_gdf.crs.is_geographic:
		dggal_gdf["cell_area"] = dggal_gdf.geometry.apply(lambda g: abs(geod.geometry_area_perimeter(g)[0]))
		dggal_gdf["cell_perimeter"] = dggal_gdf.geometry.apply(lambda g: abs(geod.geometry_area_perimeter(g)[1]))
		dggal_gdf["crossed"] = dggal_gdf.geometry.apply(check_crossing_geom)
	else:
		dggal_gdf["cell_area"] = dggal_gdf.geometry.area
		dggal_gdf["cell_perimeter"] = dggal_gdf.geometry.length
		dggal_gdf["crossed"] = False
	

	mean_area = dggal_gdf["cell_area"].mean()
	dggal_gdf["norm_area"] = dggal_gdf["cell_area"] / mean_area if mean_area and mean_area != 0 else np.nan
	# Robust formulas avoiding division by zero
	dggal_gdf['ipq'] = 4 * np.pi * dggal_gdf['cell_area'] / (dggal_gdf['cell_perimeter'] ** 2)	
	dggal_gdf['zsc'] = np.sqrt(4*np.pi*dggal_gdf['cell_area'] - np.power(dggal_gdf['cell_area'],2)/np.power(6378137,2))/dggal_gdf['cell_perimeter']
	return dggal_gdf

def dggal_norm_area(gdf, dggs_type="DGGAL", crs='proj=moll'):
    fig, ax = plt.subplots(figsize=(10,5))
    divider = make_axes_locatable(ax)
    cax = divider.append_axes("bottom", size="5%", pad=0.1)
    vmin, vmax, vcenter = gdf['norm_area'].min(), gdf['norm_area'].max(), 1
    norm = TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)
    gdf = gdf[~gdf['crossed']] # remove cells that cross the dateline
    gdf.to_crs(crs).plot(column='norm_area', ax=ax, norm=norm, legend=True,cax=cax, cmap='RdYlBu_r', legend_kwds={'label': "cell area/mean cell area",'orientation': "horizontal"})
    world_countries = gpd.read_file('https://raw.githubusercontent.com/opengeoshub/vopendata/refs/heads/main/shape/world_countries.geojson')
    world_countries.boundary.to_crs(crs).plot(color=None, edgecolor='black',linewidth = 0.2,ax=ax)
    ax.axis('off')
    cb_ax = fig.axes[1] 
    cb_ax.tick_params(labelsize=14)
    cb_ax.set_xlabel(xlabel= f"{dggs_type.upper()} Normalized Area",fontsize=14)
    ax.margins(0)
    ax.tick_params(left=False, labelleft=False, bottom=False, labelbottom=False)
    plt.tight_layout()


def dggal_compactness(gdf: gpd.GeoDataFrame, dggs_type: str = "DGGAL", crs: str | None = 'proj=moll'):
	"""
	Plot IPQ compactness map for DGGAL cells (generic visualization).
	"""
	fig, ax = plt.subplots(figsize=(10, 5))
	divider = make_axes_locatable(ax)
	cax = divider.append_axes("bottom", size="5%", pad=0.1)
	
	vmin, vmax, vcenter = VMIN_QUAD, VMAX_QUAD, VCENTER_QUAD
	
	dggs_type_norm = str(dggs_type).strip().lower()
	if dggs_type_norm in ["isea3h", "ivea3h", "rtea3h"]:
		vmin, vmax, vcenter = VMIN_HEX, VMAX_HEX, VCENTER_HEX
	
	norm = TwoSlopeNorm(vmin=vmin, vcenter=vcenter, vmax=vmax)
	# Only filter out antimeridian-crossed cells when plotting in EPSG:4326
	gdf = gdf[~gdf['crossed']]
	gdf_plot = gdf.to_crs(crs) if crs else gdf
	gdf_plot.plot(column='ipq', ax=ax, norm=norm, legend=True, cax=cax,
				  cmap='viridis', legend_kwds={'orientation': "horizontal"})
	world_countries = gpd.read_file('https://raw.githubusercontent.com/opengeoshub/vopendata/refs/heads/main/shape/world_countries.geojson')
	wc_plot = world_countries.boundary.to_crs(crs)
	wc_plot.plot(color=None, edgecolor='black', linewidth=0.2, ax=ax)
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
	parser.add_argument('-t', '--dggs_type', dest='dggs_type', choices=DGGAL_TYPES.keys(), required=True)
	parser.add_argument('-r', '--resolution', dest='resolution', type=int, default=None)
	parser.add_argument('-crs', dest='crs', type=str, default=None, help="CRS to pass to dgg CLI; omit for WGS84")
	args, _ = parser.parse_known_args()
	res = args.resolution if args.resolution is not None else 0
	print(dggalinspect(args.dggs_type, res, crs=args.crs))


if __name__ == "__main__":
	dggalstats_cli()



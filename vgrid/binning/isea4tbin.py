import argparse
import statistics
from collections import defaultdict, Counter
from tqdm import tqdm
import geopandas as gpd
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_isea4t_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS

from vgrid.dggs.eaggr.eaggr import Eaggr
from vgrid.dggs.eaggr.enums.model import Model
from vgrid.conversion.latlon2dggs import latlon2isea4t
from vgrid.conversion.dggs2geo.isea4t2geo import isea4t2geo
isea4t_dggs = Eaggr(Model.ISEA4T)

def isea4t_bin(data, resolution, stats="count", category=None, numeric_field=None, lat_col="lat", lon_col="lon", **kwargs):
	resolution = validate_isea4t_resolution(resolution)
	gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)
	isea4t_bins = defaultdict(lambda: defaultdict(get_default_stats_structure))
	for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
		geom = row.geometry
		props = row.to_dict()
		if geom is None:
			continue
		if geom.geom_type == "Point":
			isea4t_id = latlon2isea4t(geom.y, geom.x, resolution)
			append_stats_value(isea4t_bins, isea4t_id, props, stats, category, numeric_field)
		elif geom.geom_type == "MultiPoint":
			for p in geom.geoms:
				isea4t_id = latlon2isea4t(p.y, p.x, resolution)
				append_stats_value(isea4t_bins, isea4t_id, props, stats, category, numeric_field)
	isea4t_rows = []
	for isea4t_id, categories in isea4t_bins.items():
		cell_polygon = isea4t2geo(isea4t_id)
		num_edges = 3
		if not cell_polygon.is_valid:
			continue
		isea4t_row = {
			"isea4t": isea4t_id,
			"geometry": cell_polygon,
			"resolution": resolution,
		}
		for cat, values in categories.items():
			key_prefix = "" if category is None else f"{cat}_"
			if stats == "count":
				isea4t_row[f"{key_prefix}count"] = values["count"]
			elif stats == "sum":
				isea4t_row[f"{key_prefix}sum"] = sum(values["sum"])
			elif stats == "min":
				isea4t_row[f"{key_prefix}min"] = min(values["min"])
			elif stats == "max":
				isea4t_row[f"{key_prefix}max"] = max(values["max"])
			elif stats == "mean":
				isea4t_row[f"{key_prefix}mean"] = statistics.mean(values["mean"])
			elif stats == "median":
				isea4t_row[f"{key_prefix}median"] = statistics.median(values["median"])
			elif stats == "std":
				isea4t_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
			elif stats == "var":
				isea4t_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
			elif stats == "range":
				isea4t_row[f"{key_prefix}range"] = max(values["range"]) - min(values["range"]) if values["range"] else 0
			elif stats == "minority":
				freq = Counter(values["values"])
				min_item = min(freq.items(), key=lambda x: x[1])[0] if freq else None
				isea4t_row[f"{key_prefix}minority"] = min_item
			elif stats == "majority":
				freq = Counter(values["values"])
				max_item = max(freq.items(), key=lambda x: x[1])[0] if freq else None
				isea4t_row[f"{key_prefix}majority"] = max_item
			elif stats == "variety":
				isea4t_row[f"{key_prefix}variety"] = len(set(values["values"]))
		isea4t_rows.append(isea4t_row)
	result_gdf = gpd.GeoDataFrame(isea4t_rows, geometry="geometry", crs="EPSG:4326")
	return result_gdf


def isea4tbin(
	data,
	resolution,
	stats="count",
	category=None,
	numeric_field=None,
	output_format="gpd",
	**kwargs,
):
	resolution = validate_isea4t_resolution(resolution)
	if stats != "count" and not numeric_field:
		raise ValueError("A numeric_field is required for statistics other than 'count'")
	result_gdf = isea4t_bin(data, resolution, stats, category, numeric_field, **kwargs)
	output_name = None
	if output_format in OUTPUT_FORMATS:
		import os
		if isinstance(data, str):
			base = os.path.splitext(os.path.basename(data))[0]
			output_name = f"{base}_isea4tbin_{resolution}"
		else:
			output_name = f"isea4tbin_{resolution}"
	return convert_to_output_format(result_gdf, output_format, output_name)


def isea4tbin_cli():
	parser = argparse.ArgumentParser(description="Binning point data to ISEA4T DGGS")
	parser.add_argument(
		"-i", "--input",
		type=str,
		required=True,
		help="Input data: GeoJSON file path, URL, or other vector file formats",
	)
	parser.add_argument(
		"-r",
		"--resolution",
		type=int,
		default=13,
		help="Resolution of the grid [0..25]",
	)
	parser.add_argument(
		"-stats",
		"--statistics",
		choices=STATS_OPTIONS,
		default="count",
		help="Statistic option",
	)
	parser.add_argument(
		"-category",	
		"--category",
		required=False,
		help="Optional category field for grouping",
	)
	parser.add_argument(
		"-field", "--field", dest="numeric_field", required=False, help="Numeric field to compute statistics (required if stats != 'count')"
	)
	# Removed -o/--output; output is saved in CWD with predefined name
	parser.add_argument(
		"-f", "--output_format",
		required=False,
		default="gpd",
		choices=OUTPUT_FORMATS,
	)
	args = parser.parse_args()
	try:
		result = isea4tbin(
			data=args.input,
			resolution=args.resolution,
			stats=args.statistics,
			category=args.category,
			numeric_field=args.numeric_field,
			output_format=args.output_format			
		)
		if args.output_format in STRUCTURED_FORMATS:
			print(result)
	except Exception as e:
		print(f"Error: {str(e)}")
		return


def main():
	isea4tbin_cli()


if __name__ == "__main__":
	main()

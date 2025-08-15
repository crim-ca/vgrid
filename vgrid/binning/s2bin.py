import argparse
import statistics
from collections import defaultdict, Counter
from shapely.geometry import Polygon
from tqdm import tqdm
from vgrid.dggs import s2
import geopandas as gpd
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.conversion.latlon2dggs import latlon2s2
from vgrid.utils.antimeridian import fix_polygon
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_s2_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS


def s2_bin(data, resolution, stats="count", category=None, numeric_field=None, lat_col="lat", lon_col="lon", **kwargs):
	"""
	Bin point data into S2 grid cells and compute statistics.
	Args:
		data: Input data in various formats (DataFrame, GeoDataFrame, file path, etc.)
		resolution (int): S2 resolution level [0..30]
		stats (str): Statistic to compute
		category (str, optional): Category field for grouping
		numeric_field (str, optional): Numeric field to compute statistics (required if stats != 'count')
		lat_col (str): Name of latitude column for CSV/DataFrame (default 'lat')
		lon_col (str): Name of longitude column for CSV/DataFrame (default 'lon')
		**kwargs: Additional arguments for pandas/geopandas read functions
	Returns:
		pd.DataFrame: DataFrame with S2 cell stats and geometry
	"""
	# Process input data to GeoDataFrame
	resolution = validate_s2_resolution(resolution)
	gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)
	s2_bins = defaultdict(lambda: defaultdict(get_default_stats_structure))

	for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
		geom = row.geometry
		props = row.to_dict()
		if geom is None:
			continue
		if geom.geom_type == "Point":
			s2_token = latlon2s2(geom.y, geom.x, resolution)
			append_stats_value(s2_bins, s2_token, props, stats, category, numeric_field)
		elif geom.geom_type == "MultiPoint":
			for p in geom.geoms:
				s2_token = latlon2s2(p.y, p.x, resolution)
				append_stats_value(s2_bins, s2_token, props, stats, category, numeric_field)

	s2_rows = []
	for s2_token, categories in s2_bins.items():
		s2_id = s2.CellId.from_token(s2_token)
		s2_cell = s2.Cell(s2_id)
		vertices = [s2_cell.get_vertex(i) for i in range(4)]
		shapely_vertices = []
		for vertex in vertices:
			lat_lng = s2.LatLng.from_point(vertex)
			longitude = lat_lng.lng().degrees
			latitude = lat_lng.lat().degrees
			shapely_vertices.append((longitude, latitude))
		shapely_vertices.append(shapely_vertices[0])
		cell_polygon = fix_polygon(Polygon(shapely_vertices))
		if not cell_polygon.is_valid:
			continue
		s2_row = {
			"s2": s2_token,
			"geometry": cell_polygon,
			"resolution": resolution,
		}
		for cat, values in categories.items():
			key_prefix = "" if category is None else f"{cat}_"
			if stats == "count":
				s2_row[f"{key_prefix}count"] = values["count"]
			elif stats == "sum":
				s2_row[f"{key_prefix}sum"] = sum(values["sum"])
			elif stats == "min":
				s2_row[f"{key_prefix}min"] = min(values["min"])
			elif stats == "max":
				s2_row[f"{key_prefix}max"] = max(values["max"])
			elif stats == "mean":
				s2_row[f"{key_prefix}mean"] = statistics.mean(values["mean"])
			elif stats == "median":
				s2_row[f"{key_prefix}median"] = statistics.median(values["median"])
			elif stats == "std":
				s2_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
			elif stats == "var":
				s2_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
			elif stats == "range":
				s2_row[f"{key_prefix}range"] = max(values["range"]) - min(values["range"]) if values["range"] else 0
			elif stats == "minority":
				freq = Counter(values["values"])
				min_item = min(freq.items(), key=lambda x: x[1])[0] if freq else None
				s2_row[f"{key_prefix}minority"] = min_item
			elif stats == "majority":
				freq = Counter(values["values"])
				max_item = max(freq.items(), key=lambda x: x[1])[0] if freq else None
				s2_row[f"{key_prefix}majority"] = max_item
			elif stats == "variety":
				s2_row[f"{key_prefix}variety"] = len(set(values["values"]))
		s2_rows.append(s2_row)
	result_gdf = gpd.GeoDataFrame(s2_rows, geometry="geometry", crs="EPSG:4326")
	return result_gdf


def s2bin(
	data,
	resolution,
	stats="count",
	category=None,
	numeric_field=None,
	output_format="gpd",
	**kwargs,
):
	resolution = validate_s2_resolution(resolution)
	if stats != "count" and not numeric_field:
		raise ValueError("A numeric_field is required for statistics other than 'count'")
	# Process input data and bin
	result_gdf = s2_bin(data, resolution, stats, category, numeric_field, **kwargs)
	# Convert to output output_format if specified
	output_name = None
	if output_format in OUTPUT_FORMATS:
		import os
		if isinstance(data, str):
			base = os.path.splitext(os.path.basename(data))[0]
			output_name = f"{base}_s2bin_{resolution}"
		else:
			output_name = f"s2bin_{resolution}"
	return convert_to_output_format(result_gdf, output_format, output_name)


def s2bin_cli():
	"""
	Command-line interface for s2bin conversion.

	This function provides a command-line interface for binning point data to S2 grid cells.
	It parses command-line arguments and calls the main s2bin function.

	Usage:
		python s2bin.py -i input.shp -r 10 -stats count -f geojson -o output.geojson

	Arguments:
		-i, --input: Input file path, URL, or other vector file formats
		-r, --resolution: S2 resolution [0..30]
		-stats, --statistics: Statistic to compute (count, min, max, sum, mean, median, std, var, range, minority, majority, variety)
		-category, --category: Optional category field for grouping
		-field, --field: Numeric field to compute statistics (required if stats != 'count')
		-o, --output: Output file path (optional, will auto-generate if not provided)
		-f, --output_format: Output output_format (geojson, gpkg, parquet, csv, shapefile)

	Example:
		>>> # Bin shapefile to S2 cells at resolution 10 with count statistics
		>>> # python s2bin.py -i cities.shp -r 10 -stats count -f geojson
	"""
	parser = argparse.ArgumentParser(description="Binning point data to S2 DGGS")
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
		help="Resolution of the grid [0..30]",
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
		# Use the s2bin function
		result = s2bin(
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


if __name__ == "__main__":
	s2bin_cli()

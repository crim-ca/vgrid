import argparse
import os
import statistics
from collections import defaultdict, Counter
from tqdm import tqdm
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.conversion.latlon2dggs import latlon2geohash
from vgrid.dggs import geohash
import geopandas as gpd
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_geohash_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS
from vgrid.conversion.dggs2geo.geohash2geo import geohash2geo   

def geohash_bin(data, resolution, stats="count", category=None, numeric_field=None, lat_col="lat", lon_col="lon", **kwargs):
    resolution = validate_geohash_resolution(resolution)
    gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)
    geohash_bins = defaultdict(lambda: defaultdict(get_default_stats_structure))
    for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
        geom = row.geometry
        props = row.to_dict()
        if geom is None:
            continue
        if geom.geom_type == "Point":
            geohash_id = latlon2geohash(geom.y, geom.x, resolution)
            append_stats_value(geohash_bins, geohash_id, props, stats, category, numeric_field)
        elif geom.geom_type == "MultiPoint":
            for p in geom.geoms:
                geohash_id = latlon2geohash(p.y, p.x, resolution)
                append_stats_value(geohash_bins, geohash_id, props, stats, category, numeric_field)
    geohash_rows = []
    for geohash_id, categories in geohash_bins.items():
        cell_polygon = geohash2geo(geohash_id)
        if not cell_polygon.is_valid:
            continue
        geohash_row = {
            "geohash": geohash_id,
            "geometry": cell_polygon,
            "resolution": resolution,
        }
        for cat, values in categories.items():
            key_prefix = "" if category is None else f"{cat}_"
            if stats == "count":
                geohash_row[f"{key_prefix}count"] = values["count"]
            elif stats == "sum":
                geohash_row[f"{key_prefix}sum"] = sum(values["sum"])
            elif stats == "min":
                geohash_row[f"{key_prefix}min"] = min(values["min"])
            elif stats == "max":
                geohash_row[f"{key_prefix}max"] = max(values["max"])
            elif stats == "mean":
                geohash_row[f"{key_prefix}mean"] = statistics.mean(values["mean"])
            elif stats == "median":
                geohash_row[f"{key_prefix}median"] = statistics.median(values["median"])
            elif stats == "std":
                geohash_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
            elif stats == "var":
                geohash_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
            elif stats == "range":
                geohash_row[f"{key_prefix}range"] = max(values["range"]) - min(values["range"]) if values["range"] else 0
            elif stats == "minority":
                freq = Counter(values["values"])
                min_item = min(freq.items(), key=lambda x: x[1])[0] if freq else None
                geohash_row[f"{key_prefix}minority"] = min_item
            elif stats == "majority":
                freq = Counter(values["values"])
                max_item = max(freq.items(), key=lambda x: x[1])[0] if freq else None
                geohash_row[f"{key_prefix}majority"] = max_item
            elif stats == "variety":
                geohash_row[f"{key_prefix}variety"] = len(set(values["values"]))
        geohash_rows.append(geohash_row)
    result_gdf = gpd.GeoDataFrame(geohash_rows, geometry="geometry", crs="EPSG:4326")
    return result_gdf

def geohashbin(
    data,
    resolution,
    stats="count",
    category=None,
    numeric_field=None,
    output_format="gpd",
    **kwargs,
):
    resolution = validate_geohash_resolution(resolution)
    if stats != "count" and not numeric_field:
        raise ValueError("A numeric_field is required for statistics other than 'count'")
    result_gdf = geohash_bin(data, resolution, stats, category, numeric_field, **kwargs)
    output_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(data, str):
            base = os.path.splitext(os.path.basename(data))[0]
            output_name = f"{base}_geohashbin_{resolution}"
        else:
            output_name = f"geohashbin_{resolution}"
    return convert_to_output_format(result_gdf, output_format, output_name)

def geohashbin_cli():
    parser = argparse.ArgumentParser(description="Binning point data to Geohash DGGS")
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
        default=6,
        help="Resolution of the grid [1..10]",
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
        result = geohashbin(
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
    geohashbin_cli()

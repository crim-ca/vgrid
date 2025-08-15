import argparse
import re
import statistics
from collections import defaultdict, Counter
from shapely.geometry import Polygon
from tqdm import tqdm
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.conversion.latlon2dggs import latlon2tilecode
from vgrid.dggs import mercantile
import pandas as pd
import geopandas as gpd
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_tilecode_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS

def tilecode_bin(data, resolution, stats="count", category=None, numeric_field=None, lat_col="lat", lon_col="lon", **kwargs):
    resolution = validate_tilecode_resolution(resolution)
    gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)
    tilecode_bins = defaultdict(lambda: defaultdict(get_default_stats_structure))
    for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
        geom = row.geometry
        props = row.to_dict()
        if geom is None:
            continue
        if geom.geom_type == "Point":
            tilecode_id = latlon2tilecode(geom.y, geom.x, resolution)
            append_stats_value(tilecode_bins, tilecode_id, props, stats, category, numeric_field)
        elif geom.geom_type == "MultiPoint":
            for p in geom.geoms:
                tilecode_id = latlon2tilecode(p.y, p.x, resolution)
                append_stats_value(tilecode_bins, tilecode_id, props, stats, category, numeric_field)
    tilecode_rows = []
    for tilecode_id, categories in tilecode_bins.items():
        match = re.match(r"z(\d+)x(\d+)y(\d+)", tilecode_id)
        z = int(match.group(1))
        x = int(match.group(2))
        y = int(match.group(3))
        bounds = mercantile.bounds(x, y, z)
        min_lat, min_lon = bounds.south, bounds.west
        max_lat, max_lon = bounds.north, bounds.east
        cell_polygon = Polygon(
            [
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ]
        )
        if not cell_polygon.is_valid:
            continue
        tilecode_row = {
            "tilecode": tilecode_id,
            "geometry": cell_polygon,
            "resolution": resolution,
        }
        for cat, values in categories.items():
            key_prefix = "" if category is None else f"{cat}_"
            if stats == "count":
                tilecode_row[f"{key_prefix}count"] = values["count"]
            elif stats == "sum":
                tilecode_row[f"{key_prefix}sum"] = sum(values["sum"])
            elif stats == "min":
                tilecode_row[f"{key_prefix}min"] = min(values["min"])
            elif stats == "max":
                tilecode_row[f"{key_prefix}max"] = max(values["max"])
            elif stats == "mean":
                tilecode_row[f"{key_prefix}mean"] = statistics.mean(values["mean"])
            elif stats == "median":
                tilecode_row[f"{key_prefix}median"] = statistics.median(values["median"])
            elif stats == "std":
                tilecode_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
            elif stats == "var":
                tilecode_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
            elif stats == "range":
                tilecode_row[f"{key_prefix}range"] = max(values["range"]) - min(values["range"]) if values["range"] else 0
            elif stats == "minority":
                freq = Counter(values["values"])
                min_item = min(freq.items(), key=lambda x: x[1])[0] if freq else None
                tilecode_row[f"{key_prefix}minority"] = min_item
            elif stats == "majority":
                freq = Counter(values["values"])
                max_item = max(freq.items(), key=lambda x: x[1])[0] if freq else None
                tilecode_row[f"{key_prefix}majority"] = max_item
            elif stats == "variety":
                tilecode_row[f"{key_prefix}variety"] = len(set(values["values"]))
        tilecode_rows.append(tilecode_row)
    result_gdf = gpd.GeoDataFrame(tilecode_rows, geometry="geometry", crs="EPSG:4326")
    return result_gdf

def tilecodebin(
    data,
    resolution,
    stats="count",
    category=None,
    numeric_field=None,
    output_format="gpd",
    **kwargs,
):
    resolution = validate_tilecode_resolution(resolution)
    if stats != "count" and not numeric_field:
        raise ValueError("A numeric_field is required for statistics other than 'count'")
    result_gdf = tilecode_bin(data, resolution, stats, category, numeric_field, **kwargs)
    output_name = None
    if output_format in OUTPUT_FORMATS:
        import os
        if isinstance(data, str):
            base = os.path.splitext(os.path.basename(data))[0]
            output_name = f"{base}_tilecodebin_{resolution}"
        else:
            output_name = f"tilecodebin_{resolution}"
    return convert_to_output_format(result_gdf, output_format, output_name)

def tilecodebin_cli():
    parser = argparse.ArgumentParser(description="Binning point data to Tilecode DGGS")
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
        default=15,
        help="Resolution of the grid [0..29]",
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
        result = tilecodebin(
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
    tilecodebin_cli()

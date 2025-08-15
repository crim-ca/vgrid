import argparse
import statistics
from collections import defaultdict, Counter
from tqdm import tqdm
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.dggs import qtm
import geopandas as gpd
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_qtm_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS

def qtm_bin(data, resolution, stats="count", category=None, numeric_field=None, lat_col="lat", lon_col="lon", **kwargs):
    resolution = validate_qtm_resolution(resolution)
    gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)
    qtm_bins = defaultdict(lambda: defaultdict(get_default_stats_structure))
    for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
        geom = row.geometry
        props = row.to_dict()
        if geom is None:
            continue
        if geom.geom_type == "Point":
            qtm_id = qtm.latlon_to_qtm_id(geom.y, geom.x, resolution)
            append_stats_value(qtm_bins, qtm_id, props, stats, category, numeric_field)
        elif geom.geom_type == "MultiPoint":
            for p in geom.geoms:
                qtm_id = qtm.latlon_to_qtm_id(p.y, p.x, resolution)
                append_stats_value(qtm_bins, qtm_id, props, stats, category, numeric_field)
    qtm_rows = []
    for qtm_id, categories in qtm_bins.items():
        facet = qtm.qtm_id_to_facet(qtm_id)
        cell_polygon = qtm.constructGeometry(facet)
        if not cell_polygon.is_valid:
            continue
        num_edges = 3
        qtm_row = {
            "qtm": qtm_id,
            "geometry": cell_polygon,
            "resolution": resolution,
        }
        for cat, values in categories.items():
            key_prefix = "" if category is None else f"{cat}_"
            if stats == "count":
                qtm_row[f"{key_prefix}count"] = values["count"]
            elif stats == "sum":
                qtm_row[f"{key_prefix}sum"] = sum(values["sum"])
            elif stats == "min":
                qtm_row[f"{key_prefix}min"] = min(values["min"])
            elif stats == "max":
                qtm_row[f"{key_prefix}max"] = max(values["max"])
            elif stats == "mean":
                qtm_row[f"{key_prefix}mean"] = statistics.mean(values["mean"])
            elif stats == "median":
                qtm_row[f"{key_prefix}median"] = statistics.median(values["median"])
            elif stats == "std":
                qtm_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
            elif stats == "var":
                qtm_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
            elif stats == "range":
                qtm_row[f"{key_prefix}range"] = max(values["range"]) - min(values["range"]) if values["range"] else 0
            elif stats == "minority":
                freq = Counter(values["values"])
                min_item = min(freq.items(), key=lambda x: x[1])[0] if freq else None
                qtm_row[f"{key_prefix}minority"] = min_item
            elif stats == "majority":
                freq = Counter(values["values"])
                max_item = max(freq.items(), key=lambda x: x[1])[0] if freq else None
                qtm_row[f"{key_prefix}majority"] = max_item
            elif stats == "variety":
                qtm_row[f"{key_prefix}variety"] = len(set(values["values"]))
        qtm_rows.append(qtm_row)
    result_gdf = gpd.GeoDataFrame(qtm_rows, geometry="geometry", crs="EPSG:4326")
    return result_gdf

def qtmbin(
    data,
    resolution,
    stats="count",
    category=None,
    numeric_field=None,
    output_format="gpd",
    **kwargs,
):
    resolution = validate_qtm_resolution(resolution)
    if stats != "count" and not numeric_field:
        raise ValueError("A numeric_field is required for statistics other than 'count'")
    result_gdf = qtm_bin(data, resolution, stats, category, numeric_field, **kwargs)
    output_name = None
    if output_format in OUTPUT_FORMATS:
        import os
        if isinstance(data, str):
            base = os.path.splitext(os.path.basename(data))[0]
            output_name = f"{base}_qtmbin_{resolution}"
        else:
            output_name = f"qtmbin_{resolution}"
    return convert_to_output_format(result_gdf, output_format, output_name)

def qtmbin_cli():
    parser = argparse.ArgumentParser(description="Binning point data to QTM DGGS")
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
        default=14,
        help="Resolution of the grid [1..24]",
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
        default="gpd",
        choices=OUTPUT_FORMATS,
    )
    args = parser.parse_args()
    try:
        result = qtmbin(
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
    qtmbin_cli()

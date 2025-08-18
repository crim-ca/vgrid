import os
import argparse
import statistics
from collections import defaultdict, Counter
from tqdm import tqdm
import geopandas as gpd
from vgrid.binning.bin_helper import get_default_stats_structure, append_stats_value
from vgrid.conversion.latlon2dggs import latlon2dggal
from vgrid.conversion.dggs2geo.dggal2geo import dggal2geojson
from vgrid.utils.io import process_input_data_bin, convert_to_output_format, validate_dggal_resolution
from vgrid.utils.constants import STATS_OPTIONS, OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES


def dggal_bin(
    data,
    dggs_type: str,
    resolution: int,
    stats: str = "count",
    category: str | None = None,
    numeric_field: str | None = None,
    lat_col: str = "lat",
    lon_col: str = "lon",
    **kwargs,
):
    """
    Bin point data into DGGAL grid cells and compute statistics.

    Args:
        data: Input data in various formats (DataFrame, GeoDataFrame, file path, GeoJSON, etc.)
        dggs_type: DGGAL type, one of DGGAL_TYPES
        resolution: integer resolution for the chosen DGGAL type
        stats: statistic to compute (see STATS_OPTIONS)
        category: optional category field for grouping
        numeric_field: numeric field to compute statistics (required if stats != 'count')
        lat_col: latitude column name for tabular inputs
        lon_col: longitude column name for tabular inputs
        **kwargs: extra options passed to readers

    Returns:
        GeoDataFrame with DGGAL cell stats and geometry
    """
    if dggs_type not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {DGGAL_TYPES}")
    resolution = validate_dggal_resolution(dggs_type, int(resolution))
    if stats != "count" and not numeric_field:
        raise ValueError("A numeric_field is required for statistics other than 'count'")

    # Process input data to GeoDataFrame
    gdf = process_input_data_bin(data, lat_col=lat_col, lon_col=lon_col, **kwargs)

    bins = defaultdict(lambda: defaultdict(get_default_stats_structure))

    for _, row in tqdm(gdf.iterrows(), total=len(gdf), desc="Binning points"):
        geom = row.geometry
        props = row.to_dict()
        if geom is None:
            continue
        # Support Point and MultiPoint
        if geom.geom_type == "Point":
            zone = latlon2dggal(dggs_type, geom.y, geom.x, resolution)
            if zone is not None:
                append_stats_value(bins, zone, props, stats, category, numeric_field)
        elif geom.geom_type == "MultiPoint":
            for p in geom.geoms:
                zone = latlon2dggal(dggs_type, p.y, p.x, resolution)
                if zone is not None:
                    append_stats_value(bins, zone, props, stats, category, numeric_field)

    if not bins:
        return gpd.GeoDataFrame(geometry=gpd.GeoSeries([], crs="EPSG:4326"))

    # Resolve geometries per ZoneID and merge
    zone_ids = list(bins.keys())
    features = []
    for zid in zone_ids:
        fc = dggal2geojson(dggs_type, str(zid))
        if isinstance(fc, dict) and fc.get("type") == "FeatureCollection":
            feats = fc.get("features") or []
            if isinstance(feats, list):
                features.extend(feats)
    if not features:
        raise RuntimeError("Failed to retrieve DGGAL cell geometries via dggal2geojson")
    grid_gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    id_col = "zoneID"
    if id_col not in grid_gdf.columns:
        raise RuntimeError("Could not determine zoneID column from DGGAL grid output")

    # Build geometry lookup
    grid_gdf[id_col] = grid_gdf[id_col].astype(str)
    geom_lookup = {str(row[id_col]): row.geometry for _, row in grid_gdf.iterrows()}

    rows = []
    for zone_id, categories in bins.items():
        try:
            geom = geom_lookup.get(str(zone_id))
            if geom is None or not getattr(geom, "is_valid", True):
                continue
            out_row = {
                "zoneID": str(zone_id),
                "geometry": geom,
                "resolution": resolution,
            }
            for cat, values in categories.items():
                key_prefix = "" if category is None else f"{cat}_"
                if stats == "count":
                    out_row[f"{key_prefix}count"] = values["count"]
                elif stats == "sum":
                    out_row[f"{key_prefix}sum"] = sum(values["sum"])
                elif stats == "min":
                    out_row[f"{key_prefix}min"] = min(values["min"]) if values["min"] else None
                elif stats == "max":
                    out_row[f"{key_prefix}max"] = max(values["max"]) if values["max"] else None
                elif stats == "mean":
                    out_row[f"{key_prefix}mean"] = statistics.mean(values["mean"]) if values["mean"] else 0
                elif stats == "median":
                    out_row[f"{key_prefix}median"] = statistics.median(values["median"]) if values["median"] else 0
                elif stats == "std":
                    out_row[f"{key_prefix}std"] = statistics.stdev(values["std"]) if len(values["std"]) > 1 else 0
                elif stats == "var":
                    out_row[f"{key_prefix}var"] = statistics.variance(values["var"]) if len(values["var"]) > 1 else 0
                elif stats == "range":
                    out_row[f"{key_prefix}range"] = (max(values["range"]) - min(values["range"])) if values["range"] else 0
                elif stats == "minority":
                    freq = Counter(values["values"]) ; out_row[f"{key_prefix}minority"] = (min(freq.items(), key=lambda x: x[1])[0] if freq else None)
                elif stats == "majority":
                    freq = Counter(values["values"]) ; out_row[f"{key_prefix}majority"] = (max(freq.items(), key=lambda x: x[1])[0] if freq else None)
                elif stats == "variety":
                    out_row[f"{key_prefix}variety"] = len(set(values["values"]))
            rows.append(out_row)
        except Exception:
            continue

    result_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")
    return result_gdf


def dggalbin(
    data,
    dggs_type: str,
    resolution: int,
    stats: str = "count",
    category: str | None = None,
    numeric_field: str | None = None,
    output_format: str = "gpd",
    **kwargs,
):
    """
    Bin point data into DGGAL grid cells and compute statistics from various input formats.
    """
    result_gdf = dggal_bin(
        data=data,
        dggs_type=dggs_type,
        resolution=resolution,
        stats=stats,
        category=category,
        numeric_field=numeric_field,
        **kwargs,
    )

    output_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(data, str):
            base = os.path.splitext(os.path.basename(data))[0]
            output_name = f"{base}_{dggs_type}bin_{resolution}"
        else:
            output_name = f"{dggs_type}bin_{resolution}"
    return convert_to_output_format(result_gdf, output_format, output_name)


def dggalbin_cli():
    """Command-line interface for DGGAL binning."""
    parser = argparse.ArgumentParser(description="Binning point data to DGGAL DGGS")
    parser.add_argument(
        "-i", "--input",
        type=str,
        required=True,
        help="Input data: GeoJSON file path, URL, or other vector file formats",
    )
    parser.add_argument(
        "-t", "--dggs_type",
        type=str,
        required=True,
        choices=DGGAL_TYPES.keys(),
        help="DGGAL type",
    )
    parser.add_argument(
        "-r", "--resolution",
        type=int,
        required=True,
        help="Resolution (integer)",
    )
    parser.add_argument(
        "-stats", "--statistics",
        choices=STATS_OPTIONS,
        default="count",
        help="Statistic option",
    )
    parser.add_argument(
        "-category", "--category",
        required=False,
        help="Optional category field for grouping",
    )
    parser.add_argument(
        "-field", "--field", dest="numeric_field", required=False,
        help="Numeric field to compute statistics (required if stats != 'count')",
    )
    parser.add_argument(
        "-f", "--output_format",
        required=False,
        default="gpd",
        choices=OUTPUT_FORMATS,
    )

    args = parser.parse_args()

    try:
        result = dggalbin(
            data=args.input,
            dggs_type=args.dggs_type,
            resolution=args.resolution,
            stats=args.statistics,
            category=args.category,
            numeric_field=args.numeric_field,
            output_format=args.output_format,
        )
        if args.output_format in STRUCTURED_FORMATS:
            print(result)
    except Exception as e:
        print(f"Error: {str(e)}")
        return


if __name__ == "__main__":
    dggalbin_cli()



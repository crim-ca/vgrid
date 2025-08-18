import os
import argparse
from tqdm import tqdm
import rasterio
import numpy as np
from shapely.geometry import shape as shp_shape
from vgrid.utils.io import convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES
import geopandas as gpd
from vgrid.utils.io import validate_dggal_resolution
from vgrid.conversion.latlon2dggs import latlon2dggal
from vgrid.conversion.dggs2geo.dggal2geo import dggal2geojson
from pyproj import Geod


def convert_numpy_types(obj):
    """Recursively convert NumPy types to native Python types"""
    if isinstance(obj, np.generic):
        return obj.item()
    elif isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(v) for v in obj]
    else:
        return obj


def get_nearest_dggal_resolution(raster_path: str, dggs_type: str) -> int:
    """
    Determine the nearest DGGAL resolution by matching the DGGAL cell area
    to the raster pixel area at the raster center.

    Args:
        raster_path: Path to raster file
        dggs_type: One of DGGAL_TYPES keys

    Returns:
        Best-matching integer resolution level for the provided DGGAL type
    """
    if dggs_type not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {list(DGGAL_TYPES.keys())}")

    with rasterio.open(raster_path) as src:
        transform = src.transform
        bounds = src.bounds
        crs = src.crs

    center_lat = (bounds.top + bounds.bottom) / 2
    center_lon = (bounds.right + bounds.left) / 2
    pixel_width = transform.a
    pixel_height = -transform.e

    # Estimate pixel area in square meters
    if crs and crs.is_geographic:
        meter_per_degree_lat = 111_320
        meter_per_degree_lon = meter_per_degree_lat * np.cos(np.radians(center_lat))
        pixel_width_m = pixel_width * meter_per_degree_lon
        pixel_height_m = pixel_height * meter_per_degree_lat
    else:
        pixel_width_m = abs(pixel_width)
        pixel_height_m = abs(pixel_height)
    target_area_m2 = abs(pixel_width_m * pixel_height_m)

    geod = Geod(ellps="WGS84")
    min_res, max_res = DGGAL_TYPES[dggs_type]
    best_res = min_res
    best_diff = float("inf")
    for res in range(min_res, max_res + 1):
        try:
            zid = latlon2dggal(dggs_type, center_lat, center_lon, res)
            fc = dggal2geojson(dggs_type, zid)
            features = (fc or {}).get("features") or []
            if not features:
                continue
            geom = shp_shape(features[0].get("geometry"))
            area_m2 = abs(geod.geometry_area_perimeter(geom)[0])
            diff = abs(area_m2 - target_area_m2)
            if diff < best_diff:
                best_diff = diff
                best_res = res
        except Exception:
            continue
    return best_res

def raster2dggal(raster_path, dggs_type: str, resolution: int | None = None, output_format: str = "gpd"):
    """
    Convert raster data to DGGAL grid cells for a given type and resolution.

    - raster_path: path to raster in geographic CRS (EPSG:4326)
    - dggs_type: one of DGGAL_TYPES
    - resolution: integer resolution understood by the `dgg` CLI for the chosen type. If None, auto-selected
    - output_format: see OUTPUT_FORMATS
    """
    if dggs_type not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {DGGAL_TYPES}")
    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    # Auto-select resolution if not provided
    if resolution is None:
        resolution = get_nearest_dggal_resolution(raster_path, dggs_type)
        print(f"Nearest {dggs_type} resolution determined: {resolution}")
    else:
        resolution = validate_dggal_resolution(dggs_type, resolution)

    # Collect unique ZoneIDs by scanning raster pixels (like raster2h3)
    zone_ids = set()
    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            try:
                zid = latlon2dggal(dggs_type, lat, lon, resolution)
                if zid:
                    zone_ids.add(zid)
            except Exception:
                continue
    print(zone_ids)
    # Build GeoDataFrame from unique ZoneIDs
    # properties = []
    # geometries = []
    # for zid in tqdm(zone_ids, desc="Converting raster to DGGAL", unit=" cells"):
    #     fc = dggal2geojson(dggs_type, zid)
    #     features = (fc or {}).get("features") or []
    #     if not features:
    #         continue
    #     try:
    #         geom = shp_shape(features[0].get("geometry"))
    #     except Exception:
    #         geom = None
    #     if geom is None or geom.is_empty:
    #         continue
    #     # Sample raster at centroid
    #     centroid = geom.centroid
    #     centroid_lon, centroid_lat = centroid.x, centroid.y
    #     col, row = ~transform * (centroid_lon, centroid_lat)
    #     if 0 <= col < width and 0 <= row < height:
    #         values = raster_data[:, int(row), int(col)]
    #         base_props = {"zoneID": str(zid)}
    #         band_properties = {f"band_{i + 1}": values[i] for i in range(band_count)}
    #         base_props.update(convert_numpy_types(band_properties))
    #         geometries.append(geom)
    #         properties.append(base_props)

    # # Build GeoDataFrame
    # if not properties:
    #     gdf = gpd.GeoDataFrame(geometry=gpd.GeoSeries([], crs="EPSG:4326"))
    # else:
    #     # Build from separate records and geometry array to avoid dtype confusion
    #     import pandas as pd
    #     df = pd.DataFrame(properties)
    #     gseries = gpd.GeoSeries(geometries, crs="EPSG:4326")
    #     gdf = gpd.GeoDataFrame(df, geometry=gseries)

    # # Use centralized output utility
    # base_name = os.path.splitext(os.path.basename(raster_path))[0]
    # output_name = f"{base_name}2{dggs_type}" if output_format is not None else None
    # return convert_to_output_format(gdf, output_format, output_name)


def raster2dggal_cli():
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to DGGAL DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")
    parser.add_argument(
        "-dggs",
        "--dggs_type",
        type=str,
        required=True,
        choices=DGGAL_TYPES.keys(),
        help="DGGAL type"
    )
    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution (integer). If omitted, auto-selected",
    )
    parser.add_argument(
        "-f",
        "--output_format",
        type=str,
        choices=OUTPUT_FORMATS,
        default="gpd",
    )
    # No compact option for raster2dggal

    args = parser.parse_args()
    raster = args.raster
    dggs_type = args.dggs_type
    resolution = args.resolution
    output_format = args.output_format

    if not os.path.exists(raster):
        print(f"Error: The file {raster} does not exist.")
        return

    result = raster2dggal(raster, dggs_type, resolution, output_format)
    if output_format in STRUCTURED_FORMATS:
        print(result)


if __name__ == "__main__":
    raster2dggal_cli()



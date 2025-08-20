import os
import argparse
from tqdm import tqdm       
from vgrid.utils.io import convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES, MIN_CELL_AREA
import geopandas as gpd
from vgrid.utils.io import validate_dggal_resolution
from vgrid.stats.dggalstats import dggal_metrics
from vgrid.generator.dggalgen import dggalgen       
from math import cos, radians
from pyproj import datadir
os.environ["PROJ_LIB"] = datadir.get_data_dir()
import rasterio

def get_nearest_dggal_resolution(raster_path, dggs_type):
    """
    Determine the nearest DGGAL resolution based on the raster cell size.
    """
    with rasterio.open(raster_path) as src:
        transform = src.transform
        crs = src.crs
        pixel_width = transform.a
        pixel_height = -transform.e
        cell_size = pixel_width * pixel_height

        if crs.is_geographic:
            # Latitude of the raster center
            center_latitude = (src.bounds.top + src.bounds.bottom) / 2
            # Convert degrees to meters
            meter_per_degree_lat = 111_320  # Roughly 1 degree latitude in meters
            meter_per_degree_lon = meter_per_degree_lat * cos(radians(center_latitude))

            pixel_width_m = pixel_width * meter_per_degree_lon
            pixel_height_m = pixel_height * meter_per_degree_lat
            cell_size = pixel_width_m * pixel_height_m

    min_diff = float("inf")
    min_res, max_res = DGGAL_TYPES[dggs_type]
    nearest_resolution = min_res
    for res in range(min_res, max_res + 1):
        _, _, avg_area = dggal_metrics(dggs_type, res)
        if avg_area < MIN_CELL_AREA:
            break
        diff = abs(avg_area - cell_size)
        # If the difference is smaller than the current minimum, update the nearest resolution
        if diff < min_diff:
            min_diff = diff
            nearest_resolution = res

    return cell_size, nearest_resolution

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
        bounds = src.bounds

    # Auto-select resolution if not provided
    if resolution is None:
        cell_size, resolution = get_nearest_dggal_resolution(raster_path, dggs_type)
        print(f"Cell size: {cell_size} m2")
        print(f"Nearest {dggs_type} resolution determined: {resolution}")
    else:
        resolution = validate_dggal_resolution(dggs_type, resolution)

    bbox = (bounds.left, bounds.bottom, bounds.right, bounds.top)
    grid_gdf = dggalgen(dggs_type=dggs_type, resolution=resolution, output_format="gpd", bbox=bbox)
    
    print(f"Generated {len(grid_gdf)} DGGAL cells")
    
    # Sample raster values for each DGGAL cell
    results = []
    for idx, row in tqdm(grid_gdf.iterrows(), total=len(grid_gdf), desc="Sampling raster values"):
        cell_geom = row.geometry
        cell_centroid = cell_geom.centroid
        
        # Sample raster at cell centroid
        col, row_idx = ~transform * (cell_centroid.x, cell_centroid.y)
        col, row_idx = int(col), int(row_idx)
        
        # Check if the sample point is within raster bounds
        if 0 <= col < width and 0 <= row_idx < height:
            vals = raster_data[:, row_idx, col]
            band_values = [(v.item() if hasattr(v, "item") else v) for v in vals]
            
            # Create properties only for cells with valid raster data
            base_props = {
                "zoneID": row.zoneID,
                "geometry": cell_geom,
            }
            band_properties = {f"band_{i + 1}": band_values[i] for i in range(band_count)}
            base_props.update(band_properties)
            results.append(base_props)
        # Skip cells that don't contain valid raster pixels (nodata)
    
    # Build GeoDataFrame
    gdf = gpd.GeoDataFrame(results, geometry="geometry", crs="EPSG:4326")
    
    # Use centralized output utility
    base_name = os.path.splitext(os.path.basename(raster_path))[0]
    output_name = f"{base_name}2dggal_optimized" if output_format is not None else None
    return convert_to_output_format(gdf, output_format, output_name)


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

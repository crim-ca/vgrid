"""
Raster to QTM DGGS conversion module.

This module provides functionality to convert raster data to QTM (Quaternary Triangular Mesh)
DGGS. It includes automatic resolution detection based on
raster cell size and supports both GeoJSON and CSV output formats.

The module can:
- Automatically determine the optimal QTM resolution based on raster cell size
- Convert raster data to QTM hexagons with band values preserved
- Output results in GeoJSON or CSV output_format
- Handle multi-band raster data
- Provide both programmatic API and command-line interface

Functions:
    get_nearest_qtm_resolution: Determine optimal QTM resolution for a raster
    raster2qtm: Convert raster data to QTM DGGS output_format
    raster2qtm_cli: Command-line interface for raster conversion
"""

import os
import argparse
import json
import csv
import rasterio
import numpy as np
from math import cos, radians
from tqdm import tqdm
from vgrid.stats.qtmstats import qtm_metrics
from vgrid.generator.settings import geodesic_dggs_to_feature
from vgrid.conversion.latlon2dggs import latlon2qtm
from vgrid.dggs.qtm import constructGeometry, qtm_id_to_facet

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False


def get_nearest_qtm_resolution(raster_path):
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

    nearest_resolution = None
    min_diff = float("inf")

    # Check resolutions from 0 to 29
    for res in range(1, 25):
        _, _, avg_area = qtm_metrics(res)
        diff = abs(avg_area - cell_size)
        # If the difference is smaller than the current minimum, update the nearest resolution
        if diff < min_diff:
            min_diff = diff
            nearest_resolution = res

    return nearest_resolution


def convert_numpy_types(obj):
    """Recursively convert NumPy types to native Python types"""
    if isinstance(obj, np.generic):
        return obj.item()  # Convert numpy types like np.uint8 to native Python int
    elif isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(v) for v in obj]
    else:
        return obj


def raster2qtm(raster_path, resolution=None, output_format=None):
    """
    Convert raster data to QTM DGGS output_format.

    Args:
        raster_path (str): Path to the raster file
        resolution (int, optional): QTM resolution level. If None, will be determined automatically.
        output_format (str): Output output_format, see supported formats

    Returns:
        Various formats based on output_format parameter
    """
    # Step 1: Determine the nearest qtm resolution if none is provided
    if resolution is None:
        resolution = get_nearest_qtm_resolution(raster_path)
        print(f"Nearest qtm resolution determined: {resolution}")

    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    qtm_ids = set()

    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            qtm_id = latlon2qtm(lat, lon, resolution)
            qtm_ids.add(qtm_id)

    # Sample the raster values at the centroids of the qtm cells
    qtm_data = []

    for qtm_id in tqdm(qtm_ids, desc="Resampling", unit=" cells"):
        # Get the centroid of the qtm cell
        facet = qtm_id_to_facet(qtm_id)
        cell_polygon = constructGeometry(facet)
        centroid = cell_polygon.centroid
        centroid_lon, centroid_lat = centroid.x, centroid.y

        # Sample the raster values at the centroid (lat, lon)
        col, row = ~transform * (centroid_lon, centroid_lat)

        if 0 <= col < width and 0 <= row < height:
            # Get the values for all bands at this centroid
            values = raster_data[:, int(row), int(col)]
            qtm_data.append(
                {
                    "qtm": qtm_id,
                    **{f"band_{i + 1}": values[i] for i in range(band_count)},
                }
            )

    # Handle different output formats
    if output_format is None:
        return qtm_data

    elif isinstance(output_format, str) and output_format.lower() == "csv":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2qtm.csv"
        if qtm_data and len(qtm_data) > 0:
            fieldnames = list(qtm_data[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(qtm_data)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() == "gpd":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpd' output format")
        geometries = []
        properties = []
        for data in tqdm(qtm_data, desc="Converting to GeoDataFrame", unit=" cells"):
            qtm_id = data["qtm"]
            facet = qtm_id_to_facet(qtm_id)
            cell_polygon = constructGeometry(facet)
            geometries.append(cell_polygon)
            props = {"qtm": qtm_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        return gdf

    elif output_format.lower() == "parquet":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'parquet' output format")
        geometries = []
        properties = []
        for data in tqdm(qtm_data, desc="Converting to GeoParquet format", unit=" cells"):
            qtm_id = data["qtm"]
            facet = qtm_id_to_facet(qtm_id)
            cell_polygon = constructGeometry(facet)
            geometries.append(cell_polygon)
            props = {"qtm": qtm_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2qtm.parquet"
        gdf.to_parquet(output_path)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["shapefile", "shp"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'shapefile' output format")
        geometries = []
        properties = []
        for data in tqdm(qtm_data, desc="Converting to Shapefile format", unit=" cells"):
            qtm_id = data["qtm"]
            facet = qtm_id_to_facet(qtm_id)
            cell_polygon = constructGeometry(facet)
            geometries.append(cell_polygon)
            props = {"qtm": qtm_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2qtm.shp"
        gdf.to_file(output_path, driver="ESRI Shapefile")
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["gpkg", "geopackage"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpkg' output format")
        geometries = []
        properties = []
        for data in tqdm(qtm_data, desc="Converting to GeoPackage format", unit=" cells"):
            qtm_id = data["qtm"]
            facet = qtm_id_to_facet(qtm_id)
            cell_polygon = constructGeometry(facet)
            geometries.append(cell_polygon)
            props = {"qtm": qtm_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2qtm.gpkg"
        gdf.to_file(output_path, driver="GPKG")
        print(f"Output saved as {output_path}")
        return output_path

    # Default: Create the GeoJSON-like structure
    qtm_features = []
    for data in tqdm(qtm_data, desc="Converting to GeoJSON", unit=" cells"):
        qtm_id = data["qtm"]
        facet = qtm_id_to_facet(qtm_id)
        cell_polygon = constructGeometry(facet)
        cell_resolution = len(qtm_id)
        num_edges = 3
        qtm_feature = geodesic_dggs_to_feature(
            "qtm", qtm_id, cell_resolution, cell_polygon, num_edges
        )
        band_properties = {
            f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)
        }
        qtm_feature["properties"].update(convert_numpy_types(band_properties))
        qtm_features.append(qtm_feature)

    geojson_data = {"type": "FeatureCollection", "features": qtm_features}

    if output_format and output_format.lower() == "geojson":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2qtm.geojson"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f)
        print(f"Output saved as {output_path}")
        return output_path
    elif output_format and output_format.lower() == "geojson_dict":
        return geojson_data
    elif output_format is not None:
        raise ValueError(f"Unknown output_format: {output_format}")
    return geojson_data


def raster2qtm_cli():
    """Command line interface for raster2qtm conversion"""
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to QTM DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")
    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution [1..24]",
    )
    parser.add_argument(
        "-f",
        "--output_format",
        type=str,
        required=False,
        default=None,
        choices=["geojson", "geojson_dict", "csv", "parquet", "shapefile", "shp", "gpkg", "geopackage"],
        help="Output format: geojson (file), geojson_dict (Python dict), csv, parquet, shapefile/shp, gpkg/geopackage. Default is csv.",
    )

    args = parser.parse_args()
    raster = args.raster
    resolution = args.resolution
    output_format = args.output_format

    # Set default output format to csv if none specified
    if output_format is None:
        output_format = "csv"

    if not os.path.exists(raster):
        print(f"Error: The file {raster} does not exist.")
        return
    if resolution is not None:
        if resolution < 1 or resolution > 24:
            print("Please select a resolution in [1..24] range and try again ")
            return

    result = raster2qtm(raster, resolution, output_format)
    base_name = os.path.splitext(os.path.basename(raster))[0]

    # Handle different output formats for file saving
    if output_format.lower() == "csv":
        output_path = f"{base_name}2qtm.csv"
        if result and len(result) > 0:
            fieldnames = list(result[0].keys())
            with open(output_path, "w", newline="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(result)
        print(f"Output saved as {output_path}")
    elif output_format.lower() in ["geojson", "parquet", "shapefile", "shp", "gpkg", "geopackage"]:
        pass
    elif output_format.lower() == "geojson_dict":
        if isinstance(result, dict) and "features" in result:
            print(f"GeoJSON dict generated with {len(result['features'])} features.")
        else:
            print("GeoJSON dict generated.")

if __name__ == "__main__":
    raster2qtm_cli()

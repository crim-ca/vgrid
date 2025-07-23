"""
Raster to ISEA4T Conversion Module

This module provides functionality to convert raster data to the ISEA4T DGGS. 

Key Features:
- Automatic resolution determination based on raster cell size
- Support for multi-band raster data
- Output formats: GeoJSON and CSV
- Windows-specific implementation using the EAGGR library
- Antimeridian handling for cells crossing the 180 meridian
- Progress tracking with tqdm for large datasets

Functions:
- get_nearest_isea4t_resolution(): Determines optimal ISEA4T resolution based on raster cell size
- convert_numpy_types(): Converts NumPy data types to native Python types for JSON serialization
- raster2isea4t(): Main conversion function that transforms raster data to ISEA4T cells
- raster2isea4t_cli(): Command-line interface for the conversion tool

Requirements:
- Windows platform (uses EAGGR library)
- Raster data in geographic coordinate reference system (CRS)
- Rasterio for raster file handling
- Shapely for geometric operations

Usage:
    # Programmatic usage
    result = raster2isea4("input_raster.tif", resolution=10, output_format="geojson")
    
    # Command-line usage
    python raster2t.py -raster input_raster.tif -r 10 -f geojson

Output:
    - GeoJSON FeatureCollection with ISEA4T cell geometries and raster values as properties
    - CSV file with ISEA4T cell IDs and corresponding raster band values
"""

import os
import argparse
import json
import csv
import platform
from math import cos, radians
import rasterio
import numpy as np
from shapely.geometry import Polygon
from shapely.wkt import loads
from tqdm import tqdm

from vgrid.stats.isea4tstats import isea4t_metrics
from vgrid.generator.settings import (
    isea4t_res_accuracy_dict,
    fix_isea4t_wkt,
    fix_isea4t_antimeridian_cells,
    geodesic_dggs_metrics,
    geodesic_dggs_to_feature,
)

if platform.system() == "Windows":
    from vgrid.dggs.eaggr.enums.shape_string_format import ShapeStringFormat
    from vgrid.dggs.eaggr.eaggr import Eaggr
    from vgrid.dggs.eaggr.shapes.dggs_cell import DggsCell
    from vgrid.dggs.eaggr.enums.model import Model
    from vgrid.dggs.eaggr.shapes.lat_long_point import LatLongPoint
    isea4t_dggs = Eaggr(Model.ISEA4T)

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False


def get_nearest_isea4t_resolution(raster_path):
    if platform.system() == "Windows":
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
                meter_per_degree_lon = meter_per_degree_lat * cos(
                    radians(center_latitude)
                )

                pixel_width_m = pixel_width * meter_per_degree_lon
                pixel_height_m = pixel_height * meter_per_degree_lat
                cell_size = pixel_width_m * pixel_height_m

        nearest_resolution = None
        min_diff = float("inf")

        # Check resolutions from 0 to 23
        for res in range(24):
            _, _, avg_area = isea4t_metrics(res)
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


def raster2isea4t(raster_path, resolution=None, output_format=None):
    if platform.system() == "Windows":
        # Step 1: Determine the nearest isea4t resolution if none is provided
        if resolution is None:
            resolution = get_nearest_isea4t_resolution(raster_path)
            print(f"Nearest isea4t resolution determined: {resolution}")

        # Open the raster file to get metadata and data
        with rasterio.open(raster_path) as src:
            raster_data = src.read()  # Read all bands
            transform = src.transform
            width, height = src.width, src.height
            band_count = src.count  # Number of bands in the raster

        isea4t_ids = set()

        for row in range(height):
            for col in range(width):
                lon, lat = transform * (col, row)
                max_accuracy = isea4t_res_accuracy_dict[39]
                lat_long_point = LatLongPoint(lat, lon, max_accuracy)
                isea4t_cell_max_accuracy = isea4t_dggs.convert_point_to_dggs_cell(lat_long_point)
                cell_id_len = resolution + 2
                isea4t_cell = DggsCell(isea4t_cell_max_accuracy._cell_id[:cell_id_len])
                isea4t_ids.add(isea4t_cell._cell_id)

        # Sample the raster values at the centroids of the isea4t cells
        isea4t_data = []

        for isea4t_id in tqdm(isea4t_ids, desc="Resampling", unit=" cells"):
            cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                DggsCell(isea4t_id), ShapeStringFormat.WKT
            )
            cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
            if (
                isea4t_id.startswith("00")
                or isea4t_id.startswith("09")
                or isea4t_id.startswith("14")
                or isea4t_id.startswith("04")
                or isea4t_id.startswith("19")
            ):
                cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)

            num_edges = 3
            cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))
            centroid_lat, centroid_lon, avg_edge_len, cell_area = geodesic_dggs_metrics(
                cell_polygon, num_edges
            )
            col, row = ~transform * (centroid_lon, centroid_lat)

            if 0 <= col < width and 0 <= row < height:
                # Get the values for all bands at this centroid
                values = raster_data[:, int(row), int(col)]
                isea4t_data.append(
                    {
                        "isea4t": isea4t_id,
                        **{
                            f"band_{i + 1}": values[i] for i in range(band_count)
                        },
                    }
                )

        # Handle different output formats
        if output_format is None:
            return isea4t_data

        elif isinstance(output_format, str) and output_format.lower() == "csv":
            base_name = os.path.splitext(os.path.basename(raster_path))[0]
            output_path = f"{base_name}2isea4t.csv"
            if isea4t_data and len(isea4t_data) > 0:
                fieldnames = list(isea4t_data[0].keys())
                with open(output_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(isea4t_data)
            print(f"Output saved as {output_path}")
            return output_path

        elif output_format.lower() == "gpd":
            if not GEOPANDAS_AVAILABLE:
                raise ImportError("geopandas is required for 'gpd' output format")
            geometries = []
            properties = []
            for data in tqdm(isea4t_data, desc="Converting to GeoDataFrame", unit=" cells"):
                isea4t_id = data["isea4t"]
                cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                    DggsCell(isea4t_id), ShapeStringFormat.WKT
                )
                cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
                if (
                    isea4t_id.startswith("00")
                    or isea4t_id.startswith("09")
                    or isea4t_id.startswith("14")
                    or isea4t_id.startswith("04")
                    or isea4t_id.startswith("19")
                ):
                    cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)
                cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))
                geometries.append(cell_polygon)
                props = {"isea4t": isea4t_id}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
            gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
            return gdf

        elif output_format.lower() == "parquet":
            if not GEOPANDAS_AVAILABLE:
                raise ImportError("geopandas is required for 'parquet' output format")
            geometries = []
            properties = []
            for data in tqdm(isea4t_data, desc="Converting to GeoParquet format", unit=" cells"):
                isea4t_id = data["isea4t"]
                cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                    DggsCell(isea4t_id), ShapeStringFormat.WKT
                )
                cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
                if (
                    isea4t_id.startswith("00")
                    or isea4t_id.startswith("09")
                    or isea4t_id.startswith("14")
                    or isea4t_id.startswith("04")
                    or isea4t_id.startswith("19")
                ):
                    cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)
                cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))
                geometries.append(cell_polygon)
                props = {"isea4t": isea4t_id}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
            gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
            base_name = os.path.splitext(os.path.basename(raster_path))[0]
            output_path = f"{base_name}2isea4t.parquet"
            gdf.to_parquet(output_path)
            print(f"Output saved as {output_path}")
            return output_path

        elif output_format.lower() in ["shapefile", "shp"]:
            if not GEOPANDAS_AVAILABLE:
                raise ImportError("geopandas is required for 'shapefile' output format")
            geometries = []
            properties = []
            for data in tqdm(isea4t_data, desc="Converting to Shapefile format", unit=" cells"):
                isea4t_id = data["isea4t"]
                cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                    DggsCell(isea4t_id), ShapeStringFormat.WKT
                )
                cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
                if (
                    isea4t_id.startswith("00")
                    or isea4t_id.startswith("09")
                    or isea4t_id.startswith("14")
                    or isea4t_id.startswith("04")
                    or isea4t_id.startswith("19")
                ):
                    cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)
                cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))
                geometries.append(cell_polygon)
                props = {"isea4t": isea4t_id}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
            gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
            base_name = os.path.splitext(os.path.basename(raster_path))[0]
            output_path = f"{base_name}2isea4t.shp"
            gdf.to_file(output_path, driver="ESRI Shapefile")
            print(f"Output saved as {output_path}")
            return output_path

        elif output_format.lower() in ["gpkg", "geopackage"]:
            if not GEOPANDAS_AVAILABLE:
                raise ImportError("geopandas is required for 'gpkg' output format")
            geometries = []
            properties = []
            for data in tqdm(isea4t_data, desc="Converting to GeoPackage format", unit=" cells"):
                isea4t_id = data["isea4t"]
                cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                    DggsCell(isea4t_id), ShapeStringFormat.WKT
                )
                cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
                if (
                    isea4t_id.startswith("00")
                    or isea4t_id.startswith("09")
                    or isea4t_id.startswith("14")
                    or isea4t_id.startswith("04")
                    or isea4t_id.startswith("19")
                ):
                    cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)
                cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))
                geometries.append(cell_polygon)
                props = {"isea4t": isea4t_id}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
            gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
            base_name = os.path.splitext(os.path.basename(raster_path))[0]
            output_path = f"{base_name}2isea4t.gpkg"
            gdf.to_file(output_path, driver="GPKG")
            print(f"Output saved as {output_path}")
            return output_path

        # Default: Create the GeoJSON-like structure
        isea4t_features = []
        for data in tqdm(isea4t_data, desc="Converting to GeoJSON", unit=" cells"):
            isea4t_id = data["isea4t"]
            isea4t_cell = DggsCell(isea4t_id)
            cell_to_shape = isea4t_dggs.convert_dggs_cell_outline_to_shape_string(
                isea4t_cell, ShapeStringFormat.WKT
            )
            cell_to_shape_fixed = loads(fix_isea4t_wkt(cell_to_shape))
            if (
                isea4t_id.startswith("00")
                or isea4t_id.startswith("09")
                or isea4t_id.startswith("14")
                or isea4t_id.startswith("04")
                or isea4t_id.startswith("19")
            ):
                cell_to_shape_fixed = fix_isea4t_antimeridian_cells(cell_to_shape_fixed)

            if cell_to_shape_fixed:
                cell_resolution = len(isea4t_id) - 2
                num_edges = 3
                cell_polygon = Polygon(list(cell_to_shape_fixed.exterior.coords))

                isea4t_feature = geodesic_dggs_to_feature(
                    "isea4t", isea4t_id, cell_resolution, cell_polygon, num_edges
                )
                band_properties = {
                    f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)
                }
                isea4t_feature["properties"].update(convert_numpy_types(band_properties))
                isea4t_features.append(isea4t_feature)

        geojson_data = {"type": "FeatureCollection", "features": isea4t_features}

        if output_format and output_format.lower() == "geojson":
            base_name = os.path.splitext(os.path.basename(raster_path))[0]
            output_path = f"{base_name}2isea4t.geojson"
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(geojson_data, f)
            print(f"Output saved as {output_path}")
            return output_path
        elif output_format and output_format.lower() == "geojson_dict":
            return geojson_data
        elif output_format is not None:
            raise ValueError(f"Unknown output_format: {output_format}")
        return geojson_data


def raster2isea4t_cli():
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to Open-Eaggr ISEA4T DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")

    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution [0..23]",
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

    if platform.system() == "Windows":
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
            if resolution < 0 or resolution > 23:
                print("Please select a resolution in [0..23] range and try again ")
                return

        result = raster2isea4t(raster, resolution, output_format)
        base_name = os.path.splitext(os.path.basename(raster))[0]

        # Handle different output formats for file saving
        if output_format.lower() == "csv":
            output_path = f"{base_name}2isea4t.csv"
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
    raster2isea4t_cli()

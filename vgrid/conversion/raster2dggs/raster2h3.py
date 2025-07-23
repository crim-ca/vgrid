"""
Raster to H3 DGGS Conversion Module

This module provides functionality to convert raster data to H3 (Hierarchical Hexagonal Grid) 
Discrete Global Grid System (DGGS) format. It supports automatic resolution determination 
based on raster cell size and multiple output formats including GeoJSON, CSV, Parquet, 
Shapefile, and GeoPackage.

The module handles:
- Automatic H3 resolution selection based on raster pixel size
- Multi-band raster data processing
- Antimeridian crossing cell correction
- Various output formats for different use cases
- Command-line interface for batch processing

Key Functions:
    raster2h3: Main conversion function with multiple output format options
    get_nearest_h3_resolution: Automatically determines optimal H3 resolution
    raster2h3_cli: Command-line interface for the conversion process

Supported Output Formats:
    - None: Returns H3 IDs + band values
    - "gpd": Returns GeoPandas GeoDataFrame (saved as .gpkg)
    - "csv": Saves as CSV file
    - "geojson": Saves as GeoJSON file
    - "parquet": Saves as Parquet file
    - "shapefile"/"shp": Saves as Shapefile
    - "gpkg"/"geopackage": Saves as GeoPackage

Dependencies:
    - rasterio: For raster data reading
    - h3: For H3 grid operations
    - numpy: For numerical operations
    - shapely: For geometry operations
    - geopandas: For advanced geospatial data handling (optional)
    - tqdm: For progress bars
"""

import os
import argparse
import json
import csv
from math import cos, radians
from tqdm import tqdm
import rasterio
import h3
import numpy as np
from shapely.geometry import Polygon
from vgrid.generator.h3grid import fix_h3_antimeridian_cells
from vgrid.generator.settings import geodesic_dggs_to_feature

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False

def get_nearest_h3_resolution(raster_path):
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

    # Check resolutions from 0 to 15
    for res in range(16):
        avg_area = h3.average_hexagon_area(res, unit="m^2")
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


def raster2h3(raster_path, resolution=None, output_format=None):
    """
    Convert raster data to H3 DGGS format.
    
    Args:
        raster_path (str): Path to the raster file
        resolution (int, optional): H3 resolution [0..15]. If None, automatically determined
        output_format (str, optional): Output format. Options:
            - None: Returns H3 IDs + band values (default)
            - "gpd": Returns GeoPandas GeoDataFrame
            - "csv": Returns CSV string
            - "geojson": Saves as GeoJSON file and returns file path
            - "geojson_dict": Returns GeoJSON FeatureCollection as Python dict
            - "parquet": Returns PyArrow Table
            - "shapefile"/"shp": Returns GeoPandas GeoDataFrame (can be saved as shapefile)
            - "gpkg"/"geopackage": Returns GeoPandas GeoDataFrame (can be saved as geopackage)
    
    Returns:
        Various formats based on output_format parameter
        
    Raises:
        ValueError: If resolution is not in valid range [0..15]
        ImportError: If required dependencies are not available for specific formats
    """
    # Step 1: Determine the nearest H3 resolution if none is provided
    if resolution is None:
        resolution = get_nearest_h3_resolution(raster_path)
        print(f"Nearest H3 resolution determined: {resolution}")

    # Validate resolution is in valid range
    if resolution < 0 or resolution > 15:
        raise ValueError("Resolution must be in range [0..15]")

    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    h3_ids = set()

    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            h3_id = h3.latlng_to_cell(lat, lon, resolution)
            h3_ids.add(h3_id)

    # Sample the raster values at the centroids of the H3 hexagons
    h3_data = []

    for h3_id in tqdm(h3_ids, desc="Resampling", unit=" cells"):
        # Get the centroid of the H3 cell
        centroid_lat, centroid_lon = h3.cell_to_latlng(h3_id)
        # Sample the raster values at the centroid (lat, lon)
        col, row = ~transform * (centroid_lon, centroid_lat)

        if 0 <= col < width and 0 <= row < height:
            # Get the values for all bands at this centroid
            values = raster_data[:, int(row), int(col)]
            h3_data.append(
                {
                    "h3": h3_id,
                    **{
                        f"band_{i + 1}": values[i] for i in range(band_count)
                    },  # Create separate columns for each band
                }
            )

    # Handle different output formats
    if output_format is None:
        # Return full data structure with H3 IDs and band values
        return h3_data
    
    elif isinstance(output_format, str) and output_format.lower() == "csv":
        # Save H3 IDs and band values as CSV file and return the file path
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2h3.csv"
        if h3_data and len(h3_data) > 0:
            fieldnames = list(h3_data[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(h3_data)
        print(f"Output saved as {output_path}")
        return output_path
    

    
    elif output_format.lower() == "gpd":
        # Return GeoPandas GeoDataFrame
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpd' output format")
        
        geometries = []
        properties = []
        
        for data in tqdm(h3_data, desc="Converting to GeoDataFrame", unit=" cells"):
            cell_boundary = h3.cell_to_boundary(data["h3"])
            if cell_boundary:
                filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
                # Reverse lat/lon to lon/lat for GeoJSON compatibility
                reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
                cell_polygon = Polygon(reversed_boundary)
                geometries.append(cell_polygon)
                
                # Prepare properties
                props = {"h3": data["h3"]}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
        
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        return gdf
    
    elif output_format.lower() == "parquet":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'parquet' output format")
        
        # Create GeoDataFrame first, then save it as geoparquet
        geometries = []
        properties = []
        
        for data in tqdm(h3_data, desc="Converting to GeoParquet format", unit=" cells"):
            cell_boundary = h3.cell_to_boundary(data["h3"])
            if cell_boundary:
                filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
                # Reverse lat/lon to lon/lat for GeoJSON compatibility
                reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
                cell_polygon = Polygon(reversed_boundary)
                geometries.append(cell_polygon)
                
                # Prepare properties
                props = {"h3": data["h3"]}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
        
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        
        # Save to file and return the file path
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2h3.parquet"
        
        gdf.to_parquet(output_path)
        
        print(f"Output saved as {output_path}")
        return output_path
    
    elif output_format.lower() in ["shapefile", "shp"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'shapefile' output format")
        
        # Create GeoDataFrame first, then save it as shapefile
        geometries = []
        properties = []
        
        for data in tqdm(h3_data, desc="Converting to Shapefile format", unit=" cells"):
            cell_boundary = h3.cell_to_boundary(data["h3"])
            if cell_boundary:
                filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
                # Reverse lat/lon to lon/lat for GeoJSON compatibility
                reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
                cell_polygon = Polygon(reversed_boundary)
                geometries.append(cell_polygon)
                
                # Prepare properties
                props = {"h3": data["h3"]}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
        
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        
        # Save to file and return the file path
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2h3.shp"
        
        gdf.to_file(output_path, driver="ESRI Shapefile")
        
        print(f"Output saved as {output_path}")
        return output_path
    
    elif output_format.lower() in ["gpkg", "geopackage"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpkg' output format")
        
        # Create GeoDataFrame first, then save it as geopackage
        geometries = []
        properties = []
        
        for data in tqdm(h3_data, desc="Converting to GeoPackage format", unit=" cells"):
            cell_boundary = h3.cell_to_boundary(data["h3"])
            if cell_boundary:
                filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
                # Reverse lat/lon to lon/lat for GeoJSON compatibility
                reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
                cell_polygon = Polygon(reversed_boundary)
                geometries.append(cell_polygon)
                
                # Prepare properties
                props = {"h3": data["h3"]}
                props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
                properties.append(convert_numpy_types(props))
        
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        
        # Save to file and return the file path
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2h3.gpkg"
        
        gdf.to_file(output_path, driver="GPKG")
        
        print(f"Output saved as {output_path}")
        return output_path

    # Default: Create the GeoJSON-like structure
    h3_features = []
    for data in tqdm(h3_data, desc="Converting to GeoJSON", unit=" cells"):
        cell_boundary = h3.cell_to_boundary(data["h3"])
        if cell_boundary:
            filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
            # Reverse lat/lon to lon/lat for GeoJSON compatibility
            reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
            cell_polygon = Polygon(reversed_boundary)
            num_edges = 6
            if h3.is_pentagon(data["h3"]):
                num_edges = 5

            h3_feature = geodesic_dggs_to_feature(
                "h3", data["h3"], resolution, cell_polygon, num_edges
            )

            band_properties = {
                f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)
            }
            h3_feature["properties"].update(convert_numpy_types(band_properties))
            h3_features.append(h3_feature)

    geojson_data = {
        "type": "FeatureCollection",
        "features": h3_features,
    }
    
    # For geojson format, save to file and return the file path
    if output_format and output_format.lower() == "geojson":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2h3.geojson"
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f)
        
        print(f"Output saved as {output_path}")
        return output_path
    
    # For geojson_dict format, return the geojson_data as a Python dict
    elif output_format and output_format.lower() == "geojson_dict":
        return geojson_data

    # If output_format is not recognized, raise an error
    elif output_format is not None:
        raise ValueError(f"Unknown output_format: {output_format}")
    
    # Default: Return the geojson_data as a Python dict (legacy behavior, but now only if output_format is None)
    return geojson_data


def raster2h3_cli():
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to H3 DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")

    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution [0..15]",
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
    
    # Validate resolution range if provided
    if resolution is not None:
        if resolution < 0 or resolution > 15:
            print("Error: Resolution must be in range [0..15]. Please try again.")
            return

    result = raster2h3(raster, resolution, output_format)
    base_name = os.path.splitext(os.path.basename(raster))[0]
    
    # Handle different output formats for file saving
    if output_format.lower() == "csv":
        # Save H3 IDs and band values as CSV file
        output_path = f"{base_name}2h3.csv"
        if result and len(result) > 0:
            fieldnames = list(result[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(result)
        print(f"Output saved as {output_path}")
    
    # For formats that already save files (geojson, parquet, shapefile, gpkg)
    # result is already the file path, no need to save again
    elif output_format.lower() in ["geojson", "parquet", "shapefile", "shp", "gpkg", "geopackage"]:
        # File already saved by the function, result is the file path
        pass
    # For geojson_dict, print a summary
    elif output_format.lower() == "geojson_dict":
        if isinstance(result, dict) and "features" in result:
            print(f"GeoJSON dict generated with {len(result['features'])} features.")
        else:
            print("GeoJSON dict generated.")
if __name__ == "__main__":
    raster2h3_cli()

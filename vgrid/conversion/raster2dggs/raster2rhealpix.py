
"""
Raster to rHEALPix DGGS Conversion Module

This module provides functionality to convert raster data to rHEALPix (Rectified Hierarchical
Equal Area isoLatitude Pixelization) Discrete Global Grid System (DGGS) output_format.

The module supports:
- Automatic resolution determination based on raster cell size
- Multi-band raster processing
- Output in both GeoJSON and CSV formats
- Command-line interface for batch processing

Key Functions:
- raster2rhealpix: Main conversion function
- get_nearest_rhealpix_resolution: Determines optimal rHEALPix resolution
- raster2rhealpix_cli: Command-line interface

The rHEALPix DGGS provides equal-area hierarchical tessellations of the sphere,
making it suitable for global raster data analysis and visualization.

"""

import os
import argparse
import json
from tqdm import tqdm
import rasterio
import numpy as np
import csv
from vgrid.stats.rhealpixstats import rhealpix_metrics
from vgrid.generator.settings import geodesic_dggs_metrics, geodesic_dggs_to_feature
from math import cos, radians
from vgrid.dggs.rhealpixdggs.dggs import RHEALPixDGGS
from vgrid.dggs.rhealpixdggs.ellipsoids import WGS84_ELLIPSOID
from vgrid.generator.settings import rhealpix_cell_to_polygon
E = WGS84_ELLIPSOID
rhealpix_dggs = RHEALPixDGGS(ellipsoid=E, north_square=1, south_square=3, N_side=3)

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False

def get_nearest_rhealpix_resolution(raster_path):
    """
    Determine the nearest rHEALPix resolution based on the raster cell size.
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

    nearest_resolution = None
    min_diff = float("inf")

    # Check resolutions from 0 to 15
    for res in range(16):
        _, _, avg_area = rhealpix_metrics(res)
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


def raster2rhealpix(raster_path, resolution=None, output_format=None):
    """
    Convert raster data to rHEALPix DGGS.
    """
    # Step 1: Determine the nearest rhealpix resolution if none is provided
    if resolution is None:
        resolution = get_nearest_rhealpix_resolution(raster_path)
        print(f"Nearest rhealpix resolution determined: {resolution}")

    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    rhealpix_ids = set()

    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            point = (lon, lat)
            rhealpix_cell = rhealpix_dggs.cell_from_point(
                resolution, point, plane=False
            )
            rhealpix_ids.add(str(rhealpix_cell))

    # Sample the raster values at the centroids of the rhealpix cells
    rhealpix_data = []

    for rhealpix_id in tqdm(rhealpix_ids, desc="Resampling", unit=" cells"):
        rhealpix_uids = (rhealpix_id[0],) + tuple(map(int, rhealpix_id[1:]))
        rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
        cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
        num_edges = 4
        if rhealpix_cell.ellipsoidal_shape() == "dart":
            num_edges = 3
        centroid_lat, centroid_lon, avg_edge_len, cell_area = geodesic_dggs_metrics(
            cell_polygon, num_edges
        )

        col, row = ~transform * (centroid_lon, centroid_lat)

        if 0 <= col < width and 0 <= row < height:
            # Get the values for all bands at this centroid
            values = raster_data[:, int(row), int(col)]
            rhealpix_data.append(
                {
                    "rhealpix": rhealpix_id,
                    **{
                        f"band_{i + 1}": values[i] for i in range(band_count)
                    },
                }
            )

    # Handle different output formats
    if output_format is None:
        return rhealpix_data

    elif isinstance(output_format, str) and output_format.lower() == "csv":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2rhealpix.csv"
        if rhealpix_data and len(rhealpix_data) > 0:
            fieldnames = list(rhealpix_data[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rhealpix_data)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() == "gpd":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpd' output format")
        geometries = []
        properties = []
        for data in tqdm(rhealpix_data, desc="Converting to GeoDataFrame", unit=" cells"):
            rhealpix_uids = (data["rhealpix"][0],) + tuple(map(int, data["rhealpix"][1:]))
            rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
            cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
            geometries.append(cell_polygon)
            props = {"rhealpix": data["rhealpix"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        return gdf

    elif output_format.lower() == "parquet":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'parquet' output format")
        geometries = []
        properties = []
        for data in tqdm(rhealpix_data, desc="Converting to GeoParquet format", unit=" cells"):
            rhealpix_uids = (data["rhealpix"][0],) + tuple(map(int, data["rhealpix"][1:]))
            rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
            cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
            geometries.append(cell_polygon)
            props = {"rhealpix": data["rhealpix"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2rhealpix.parquet"
        gdf.to_parquet(output_path)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["shapefile", "shp"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'shapefile' output format")
        geometries = []
        properties = []
        for data in tqdm(rhealpix_data, desc="Converting to Shapefile format", unit=" cells"):
            rhealpix_uids = (data["rhealpix"][0],) + tuple(map(int, data["rhealpix"][1:]))
            rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
            cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
            geometries.append(cell_polygon)
            props = {"rhealpix": data["rhealpix"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2rhealpix.shp"
        gdf.to_file(output_path, driver="ESRI Shapefile")
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["gpkg", "geopackage"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpkg' output format")
        geometries = []
        properties = []
        for data in tqdm(rhealpix_data, desc="Converting to GeoPackage format", unit=" cells"):
            rhealpix_uids = (data["rhealpix"][0],) + tuple(map(int, data["rhealpix"][1:]))
            rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
            cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
            geometries.append(cell_polygon)
            props = {"rhealpix": data["rhealpix"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2rhealpix.gpkg"
        gdf.to_file(output_path, driver="GPKG")
        print(f"Output saved as {output_path}")
        return output_path

    # Default: Create the GeoJSON-like structure
    rhealpix_features = []
    for data in tqdm(rhealpix_data, desc="Converting to GeoJSON", unit=" cells"):
        rhealpix_uids = (data["rhealpix"][0],) + tuple(map(int, data["rhealpix"][1:]))
        rhealpix_cell = rhealpix_dggs.cell(rhealpix_uids)
        if rhealpix_cell:
            cell_polygon = rhealpix_cell_to_polygon(rhealpix_cell)
            num_edges = 4
            if rhealpix_cell.ellipsoidal_shape() == "dart":
                num_edges = 3
            rhealpix_feature = geodesic_dggs_to_feature(
                "rhealpix", str(rhealpix_cell), resolution, cell_polygon, num_edges
            )
            band_properties = {
                f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)
            }
            rhealpix_feature["properties"].update(convert_numpy_types(band_properties))
            rhealpix_features.append(rhealpix_feature)

    geojson_data = {"type": "FeatureCollection", "features": rhealpix_features}

    if output_format and output_format.lower() == "geojson":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2rhealpix.geojson"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f)
        print(f"Output saved as {output_path}")
        return output_path
    elif output_format and output_format.lower() == "geojson_dict":
        return geojson_data
    elif output_format is not None:
        raise ValueError(f"Unknown output_format: {output_format}")
    return geojson_data


def raster2rhealpix_cli():
    """Command line interface for raster2rhealpix"""
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to rHEALPix DGGS"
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


    # Set default output format to csv if none specified
    output_format = args.output_format
    if output_format is None:
        output_format = "csv"

    if not os.path.exists(args.raster):
        raise FileNotFoundError(f"The file {args.raster} does not exist.")

    if args.resolution is not None and (args.resolution < 0 or args.resolution > 15):
        raise ValueError("Resolution must be in range [0..15]")

    result = raster2rhealpix(args.raster, args.resolution, output_format)
    base_name = os.path.splitext(os.path.basename(args.raster))[0]

    # Handle different output formats for file saving
    if output_format.lower() == "csv":
        output_path = f"{base_name}2rhealpix.csv"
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
    raster2rhealpix_cli()

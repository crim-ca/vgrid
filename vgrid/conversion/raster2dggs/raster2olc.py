import os
import argparse
import json
from tqdm import tqdm
import rasterio
from vgrid.dggs import olc
import numpy as np
from shapely.geometry import Polygon
from vgrid.stats.olcstats import olc_metrics
from vgrid.generator.settings import graticule_dggs_to_feature
from math import cos, radians
from vgrid.conversion.latlon2dggs import latlon2olc
import csv

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False


def get_nearest_olc_resolution(raster_path):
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

    # Find the nearest s2 resolution by comparing the pixel size to the s2 edge lengths
    nearest_resolution = None
    min_diff = float("inf")

    # Check resolutions from 0 to 29
    for res in range(10, 13):
        _, _, avg_area = olc_metrics(res)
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


def raster2olc(raster_path, resolution=None, output_format=None):
    # Step 1: Determine the nearest olc resolution if none is provided
    if resolution is None:
        resolution = get_nearest_olc_resolution(raster_path)
        print(f"Nearest olc resolution determined: {resolution}")

    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    olc_ids = set()

    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            olc_id = latlon2olc(lat, lon, resolution)
            olc_ids.add(olc_id)

    # Sample the raster values at the centroids of the olc cells
    olc_data = []

    for olc_id in tqdm(olc_ids, desc="Resampling", unit=" cells"):
        # Get the centroid of the olc cell
        coord = olc.decode(olc_id)
        centroid_lat, centroid_lon = coord.latitudeCenter, coord.longitudeCenter

        # Sample the raster values at the centroid (lat, lon)
        col, row = ~transform * (centroid_lon, centroid_lat)

        if 0 <= col < width and 0 <= row < height:
            # Get the values for all bands at this centroid
            values = raster_data[:, int(row), int(col)]
            olc_data.append(
                {
                    "olc": olc_id,
                    **{
                        f"band_{i + 1}": values[i] for i in range(band_count)
                    },
                }
            )

    # Handle different output formats
    if output_format is None:
        return olc_data

    elif isinstance(output_format, str) and output_format.lower() == "csv":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2olc.csv"
        if olc_data and len(olc_data) > 0:
            fieldnames = list(olc_data[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(olc_data)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() == "gpd":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpd' output format")
        geometries = []
        properties = []
        for data in tqdm(olc_data, desc="Converting to GeoDataFrame", unit=" cells"):
            olc_id = data["olc"]
            coord = olc.decode(olc_id)
            min_lat, min_lon = coord.latitudeLo, coord.longitudeLo
            max_lat, max_lon = coord.latitudeHi, coord.longitudeHi
            cell_polygon = Polygon([
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ])
            geometries.append(cell_polygon)
            props = {"olc": olc_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        return gdf

    elif output_format.lower() == "parquet":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'parquet' output format")
        geometries = []
        properties = []
        for data in tqdm(olc_data, desc="Converting to GeoParquet format", unit=" cells"):
            olc_id = data["olc"]
            coord = olc.decode(olc_id)
            min_lat, min_lon = coord.latitudeLo, coord.longitudeLo
            max_lat, max_lon = coord.latitudeHi, coord.longitudeHi
            cell_polygon = Polygon([
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ])
            geometries.append(cell_polygon)
            props = {"olc": olc_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2olc.parquet"
        gdf.to_parquet(output_path)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["shapefile", "shp"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'shapefile' output format")
        geometries = []
        properties = []
        for data in tqdm(olc_data, desc="Converting to Shapefile format", unit=" cells"):
            olc_id = data["olc"]
            coord = olc.decode(olc_id)
            min_lat, min_lon = coord.latitudeLo, coord.longitudeLo
            max_lat, max_lon = coord.latitudeHi, coord.longitudeHi
            cell_polygon = Polygon([
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ])
            geometries.append(cell_polygon)
            props = {"olc": olc_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2olc.shp"
        gdf.to_file(output_path, driver="ESRI Shapefile")
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["gpkg", "geopackage"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpkg' output format")
        geometries = []
        properties = []
        for data in tqdm(olc_data, desc="Converting to GeoPackage format", unit=" cells"):
            olc_id = data["olc"]
            coord = olc.decode(olc_id)
            min_lat, min_lon = coord.latitudeLo, coord.longitudeLo
            max_lat, max_lon = coord.latitudeHi, coord.longitudeHi
            cell_polygon = Polygon([
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ])
            geometries.append(cell_polygon)
            props = {"olc": olc_id}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2olc.gpkg"
        gdf.to_file(output_path, driver="GPKG")
        print(f"Output saved as {output_path}")
        return output_path

    # Default: Create the GeoJSON-like structure
    olc_features = []
    for data in tqdm(olc_data, desc="Converting to GeoJSON", unit=" cells"):
        olc_id = data["olc"]
        coord = olc.decode(olc_id)
        if coord:
            min_lat, min_lon = coord.latitudeLo, coord.longitudeLo
            max_lat, max_lon = coord.latitudeHi, coord.longitudeHi
            cell_resolution = coord.codeLength
            cell_polygon = Polygon([
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ])
            olc_feature = graticule_dggs_to_feature(
                "olc", olc_id, cell_resolution, cell_polygon
            )
            band_properties = {
                f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)
            }
            olc_feature["properties"].update(convert_numpy_types(band_properties))
            olc_features.append(olc_feature)

    geojson_data = {
        "type": "FeatureCollection",
        "features": olc_features,
    }

    if output_format and output_format.lower() == "geojson":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2olc.geojson"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f)
        print(f"Output saved as {output_path}")
        return output_path
    elif output_format and output_format.lower() == "geojson_dict":
        return geojson_data
    elif output_format is not None:
        raise ValueError(f"Unknown output_format: {output_format}")
    return geojson_data


def raster2olc_cli():
    """Command line interface for raster to OLC conversion"""
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to OLC/ Google Plus Code DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")

    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution [10..12]",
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
        if resolution < 10 or resolution > 12:
            print("Please select a resolution in [10..12] range and try again ")
            return

    result = raster2olc(raster, resolution, output_format)
    base_name = os.path.splitext(os.path.basename(raster))[0]

    # Handle different output formats for file saving
    if output_format.lower() == "csv":
        output_path = f"{base_name}2olc.csv"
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
    raster2olc_cli()

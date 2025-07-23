import os
import argparse
import json
import csv
from tqdm import tqdm
import rasterio
from vgrid.dggs import s2
import numpy as np
from shapely.geometry import Polygon
from vgrid.stats.s2stats import s2_metrics
from vgrid.utils.antimeridian import fix_polygon
from vgrid.generator.settings import geodesic_dggs_metrics, geodesic_dggs_to_feature
from math import cos, radians

# Optional imports for additional output formats
try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False


def get_nearest_s2_resolution(raster_path):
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

    # Check resolutions from 0 to 24
    for res in range(25):
        _, _, avg_area = s2_metrics(res)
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


def raster2s2(raster_path, resolution=None, output_format=None):
    # Step 1: Determine the nearest s2 resolution if none is provided
    if resolution is None:
        resolution = get_nearest_s2_resolution(raster_path)
        print(f"Nearest s2 resolution determined: {resolution}")

    # Open the raster file to get metadata and data
    with rasterio.open(raster_path) as src:
        raster_data = src.read()  # Read all bands
        transform = src.transform
        width, height = src.width, src.height
        band_count = src.count  # Number of bands in the raster

    s2_tokens = set()

    for row in range(height):
        for col in range(width):
            lon, lat = transform * (col, row)
            lat_lng = s2.LatLng.from_degrees(lat, lon)
            s2_id = s2.CellId.from_lat_lng(lat_lng)  # return S2 cell at max level 30
            s2_id = s2_id.parent(resolution)  # get S2 cell at resolution
            s2_token = s2.CellId.to_token(s2_id)
            s2_tokens.add(s2_token)

    # Sample the raster values at the centroids of the s2 cells
    s2_data = []

    for s2_token in tqdm(s2_tokens, desc="Resampling", unit=" cells"):
        cell_id = s2.CellId.from_token(s2_token)
        s2_cell = s2.Cell(cell_id)
        vertices = [s2_cell.get_vertex(i) for i in range(4)]

        shapely_vertices = []
        for vertex in vertices:
            lat_lng = s2.LatLng.from_point(vertex)
            longitude = lat_lng.lng().degrees
            latitude = lat_lng.lat().degrees
            shapely_vertices.append((longitude, latitude))
        shapely_vertices.append(shapely_vertices[0])
        cell_polygon = fix_polygon(Polygon(shapely_vertices))
        num_edges = 4
        centroid_lat, centroid_lon, _, _ = geodesic_dggs_metrics(cell_polygon, num_edges)

        col, row = ~transform * (centroid_lon, centroid_lat)

        if 0 <= col < width and 0 <= row < height:
            values = raster_data[:, int(row), int(col)]
            s2_data.append(
                {
                    "s2": s2_token,
                    **{f"band_{i + 1}": values[i] for i in range(band_count)},
                }
            )

    # Handle different output formats
    if output_format is None:
        return s2_data

    elif isinstance(output_format, str) and output_format.lower() == "csv":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2s2.csv"
        if s2_data and len(s2_data) > 0:
            fieldnames = list(s2_data[0].keys())
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(s2_data)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() == "gpd":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpd' output format")
        geometries = []
        properties = []
        for data in tqdm(s2_data, desc="Converting to GeoDataFrame", unit=" cells"):
            cell_id = s2.CellId.from_token(data["s2"])
            s2_cell = s2.Cell(cell_id)
            vertices = [s2_cell.get_vertex(i) for i in range(4)]
            shapely_vertices = []
            for vertex in vertices:
                lat_lng = s2.LatLng.from_point(vertex)
                longitude = lat_lng.lng().degrees
                latitude = lat_lng.lat().degrees
                shapely_vertices.append((longitude, latitude))
            shapely_vertices.append(shapely_vertices[0])
            cell_polygon = fix_polygon(Polygon(shapely_vertices))
            geometries.append(cell_polygon)
            props = {"s2": data["s2"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        return gdf

    elif output_format.lower() == "parquet":
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'parquet' output format")
        geometries = []
        properties = []
        for data in tqdm(s2_data, desc="Converting to GeoParquet format", unit=" cells"):
            cell_id = s2.CellId.from_token(data["s2"])
            s2_cell = s2.Cell(cell_id)
            vertices = [s2_cell.get_vertex(i) for i in range(4)]
            shapely_vertices = []
            for vertex in vertices:
                lat_lng = s2.LatLng.from_point(vertex)
                longitude = lat_lng.lng().degrees
                latitude = lat_lng.lat().degrees
                shapely_vertices.append((longitude, latitude))
            shapely_vertices.append(shapely_vertices[0])
            cell_polygon = fix_polygon(Polygon(shapely_vertices))
            geometries.append(cell_polygon)
            props = {"s2": data["s2"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2s2.parquet"
        gdf.to_parquet(output_path)
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["shapefile", "shp"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'shapefile' output format")
        geometries = []
        properties = []
        for data in tqdm(s2_data, desc="Converting to Shapefile format", unit=" cells"):
            cell_id = s2.CellId.from_token(data["s2"])
            s2_cell = s2.Cell(cell_id)
            vertices = [s2_cell.get_vertex(i) for i in range(4)]
            shapely_vertices = []
            for vertex in vertices:
                lat_lng = s2.LatLng.from_point(vertex)
                longitude = lat_lng.lng().degrees
                latitude = lat_lng.lat().degrees
                shapely_vertices.append((longitude, latitude))
            shapely_vertices.append(shapely_vertices[0])
            cell_polygon = fix_polygon(Polygon(shapely_vertices))
            geometries.append(cell_polygon)
            props = {"s2": data["s2"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2s2.shp"
        gdf.to_file(output_path, driver="ESRI Shapefile")
        print(f"Output saved as {output_path}")
        return output_path

    elif output_format.lower() in ["gpkg", "geopackage"]:
        if not GEOPANDAS_AVAILABLE:
            raise ImportError("geopandas is required for 'gpkg' output format")
        geometries = []
        properties = []
        for data in tqdm(s2_data, desc="Converting to GeoPackage format", unit=" cells"):
            cell_id = s2.CellId.from_token(data["s2"])
            s2_cell = s2.Cell(cell_id)
            vertices = [s2_cell.get_vertex(i) for i in range(4)]
            shapely_vertices = []
            for vertex in vertices:
                lat_lng = s2.LatLng.from_point(vertex)
                longitude = lat_lng.lng().degrees
                latitude = lat_lng.lat().degrees
                shapely_vertices.append((longitude, latitude))
            shapely_vertices.append(shapely_vertices[0])
            cell_polygon = fix_polygon(Polygon(shapely_vertices))
            geometries.append(cell_polygon)
            props = {"s2": data["s2"]}
            props.update({f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)})
            properties.append(convert_numpy_types(props))
        gdf = gpd.GeoDataFrame(properties, geometry=geometries, crs="EPSG:4326")
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2s2.gpkg"
        gdf.to_file(output_path, driver="GPKG")
        print(f"Output saved as {output_path}")
        return output_path

    # Default: Create the GeoJSON-like structure
    s2_features = []
    for data in tqdm(s2_data, desc="Converting to GeoJSON", unit=" cells"):
        cell_id = s2.CellId.from_token(data["s2"])
        s2_cell = s2.Cell(cell_id)
        if s2_cell:
            vertices = [s2_cell.get_vertex(i) for i in range(4)]
            shapely_vertices = []
            for vertex in vertices:
                lat_lng = s2.LatLng.from_point(vertex)
                longitude = lat_lng.lng().degrees
                latitude = lat_lng.lat().degrees
                shapely_vertices.append((longitude, latitude))
            shapely_vertices.append(shapely_vertices[0])
            cell_polygon = fix_polygon(Polygon(shapely_vertices))
            num_edges = 4
            band_properties = {f"band_{i + 1}": data[f"band_{i + 1}"] for i in range(band_count)}
            s2_feature = geodesic_dggs_to_feature(
                "s2", data["s2"], resolution, cell_polygon, num_edges
            )
            s2_feature["properties"].update(convert_numpy_types(band_properties))
            s2_features.append(s2_feature)

    geojson_data = {"type": "FeatureCollection", "features": s2_features}

    if output_format and output_format.lower() == "geojson":
        base_name = os.path.splitext(os.path.basename(raster_path))[0]
        output_path = f"{base_name}2s2.geojson"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f)
        print(f"Output saved as {output_path}")
        return output_path
    elif output_format and output_format.lower() == "geojson_dict":
        return geojson_data
    elif output_format is not None:
        raise ValueError(f"Unknown output_format: {output_format}")
    return geojson_data


def raster2s2_cli():
    parser = argparse.ArgumentParser(
        description="Convert Raster in Geographic CRS to S2 DGGS"
    )
    parser.add_argument("-raster", type=str, required=True, help="Raster file path")

    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=False,
        default=None,
        help="Resolution [0..24]",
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
        if resolution < 0 or resolution > 24:
            print("Please select a resolution in [0..24] range and try again")
            return

    result = raster2s2(raster, resolution, output_format)
    base_name = os.path.splitext(os.path.basename(raster))[0]

    # Handle different output formats for file saving
    if output_format.lower() == "csv":
        output_path = f"{base_name}2s2.csv"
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
    raster2s2_cli()

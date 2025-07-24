"""
GEOHASH DGGS Grid Generator Module
Reference: https://geohash.softeng.co/uekkn, https://github.com/vinsci/geohash, https://www.movable-type.co.uk/scripts/geohash.html?geohash=dp3

"""

import argparse
import json
from shapely.geometry import Polygon, shape
from shapely.ops import unary_union
from tqdm import tqdm
from vgrid.generator.settings import MAX_CELLS, INITIAL_GEOHASHES
from vgrid.utils.geometry import graticule_dggs_to_feature
import geopandas as gpd
from vgrid.dggs import geohash
from vgrid.utils.io import convert_to_output_format

def geohash_to_polygon(gh):
    """Convert geohash to a Shapely Polygon."""
    lat, lon = geohash.decode(gh)
    lat_err, lon_err = geohash.decode_exactly(gh)[2:]

    bbox = {
        "w": max(lon - lon_err, -180),
        "e": min(lon + lon_err, 180),
        "s": max(lat - lat_err, -85.051129),
        "n": min(lat + lat_err, 85.051129),
    }

    return Polygon(
        [
            (bbox["w"], bbox["s"]),
            (bbox["w"], bbox["n"]),
            (bbox["e"], bbox["n"]),
            (bbox["e"], bbox["s"]),
            (bbox["w"], bbox["s"]),
        ]
    )


def expand_geohash(gh, target_length, geohashes):
    if len(gh) == target_length:
        geohashes.add(gh)
        return
    for char in "0123456789bcdefghjkmnpqrstuvwxyz":
        expand_geohash(gh + char, target_length, geohashes)


def generate_grid(resolution):
    """Generate GeoJSON for the entire world at the given geohash resolution."""

    geohashes = set()
    for gh in INITIAL_GEOHASHES:
        expand_geohash(gh, resolution, geohashes)

    geohash_features = []
    for gh in tqdm(geohashes, desc="Generating Geohash DGGS", unit=" cells"):
        cell_polygon = geohash_to_polygon(gh)
        geohash_feature = graticule_dggs_to_feature(
            "geohash", gh, resolution, cell_polygon
        )
        geohash_features.append(geohash_feature)

    return {"type": "FeatureCollection", "features": geohash_features}


def expand_geohash_bbox(gh, target_length, geohashes, bbox_polygon):
    """Expand geohash only if it intersects the bounding box."""
    polygon = geohash_to_polygon(gh)
    if not polygon.intersects(bbox_polygon):
        return

    if len(gh) == target_length:
        geohashes.add(gh)  # Add to the set if it reaches the target resolution
        return

    for char in "0123456789bcdefghjkmnpqrstuvwxyz":
        expand_geohash_bbox(gh + char, target_length, geohashes, bbox_polygon)


def generate_grid_within_bbox(resolution, bbox):
    """Generate GeoJSON for geohashes within a bounding box at the given resolution."""
    geohash_features = []
    bbox_polygon = Polygon.from_bounds(*bbox)

    # Compute intersected geohashes using set comprehension
    intersected_geohashes = {
        gh
        for gh in INITIAL_GEOHASHES
        if geohash_to_polygon(gh).intersects(bbox_polygon)
    }

    # Expand geohash bounding box
    geohashes_bbox = set()
    for gh in intersected_geohashes:
        expand_geohash_bbox(gh, resolution, geohashes_bbox, bbox_polygon)

    # Generate GeoJSON features
    geohash_features.extend(
        graticule_dggs_to_feature("geohash", gh, resolution, geohash_to_polygon(gh))
        for gh in tqdm(geohashes_bbox, desc="Generating Geohash DGGS", unit=" cells")
    )

    return {"type": "FeatureCollection", "features": geohash_features}


def generate_grid_resample(resolution, geojson_features):
    """Generate GeoJSON for geohashes within a GeoJSON feature collection at the given resolution."""
    geohash_features = []

    # Union of all input geometries
    geometries = [
        shape(feature["geometry"]) for feature in geojson_features["features"]
    ]
    unified_geom = unary_union(geometries)

    # Compute intersected geohashes from the initial set
    intersected_geohashes = {
        gh
        for gh in INITIAL_GEOHASHES
        if geohash_to_polygon(gh).intersects(unified_geom)
    }

    # Expand geohash coverage within the unified geometry
    geohashes_geom = set()
    for gh in intersected_geohashes:
        expand_geohash_bbox(gh, resolution, geohashes_geom, unified_geom)

    # Generate GeoJSON features
    geohash_features.extend(
        graticule_dggs_to_feature("geohash", gh, resolution, geohash_to_polygon(gh))
        for gh in tqdm(geohashes_geom, desc="Generating Geohash DGGS", unit="cells")
    )

    return {"type": "FeatureCollection", "features": geohash_features}


def geohashgrid(resolution, bbox=None, output_format=None):
    """
    Generate Geohash grid for pure Python usage.

    Args:
        resolution (int): Geohash resolution [1..10]
        bbox (list, optional): Bounding box [min_lon, min_lat, max_lon, max_lat]. Defaults to None (whole world).
        output_format (str, optional): Output format ('geojson', 'csv', 'geo', 'gpd', 'shapefile', 'gpkg', 'parquet', or None for list of Geohash IDs).

    Returns:
        dict, list, or str: Output in the requested format or file path.
    """
    if not (1 <= resolution <= 10):
        raise ValueError("Resolution must be between 1 and 10.")
    from vgrid.generator.settings import MAX_CELLS
    if bbox is None:
        bbox = [-180, -90, 180, 90]
        total_cells = 32 ** resolution
        if total_cells > MAX_CELLS:
            raise ValueError(f"Resolution {resolution} will generate {total_cells} cells which exceeds the limit of {MAX_CELLS}")
        geohash_features = generate_grid(resolution)
    else:
        geohash_features = generate_grid_within_bbox(resolution, bbox)
    features = geohash_features["features"]
    base_name = f"geohash_grid_{resolution}"
    gdf = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326")
    if output_format is None:
        return gdf.to_dict(orient="records")
    elif output_format in ["gpd", "geo"]:
        return gdf
    elif output_format == "geojson_dict":
        return gdf.__geo_interface__
    elif output_format == "geojson":
        output_name = base_name + ".geojson"
        geojson = gdf.__geo_interface__
        with open(output_name, "w", encoding="utf-8") as f:
            json.dump(geojson, f, indent=2)
        print(f"Output file saved as: {output_name}")
        return output_name
    elif output_format == "csv":
        output_name = base_name + ".csv"
        return convert_to_output_format(gdf, output_format, output_name=output_name)
    elif output_format == "shapefile":
        output_name = base_name + ".shp"
        return convert_to_output_format(gdf, output_format, output_name=output_name)
    elif output_format == "gpkg":
        output_name = base_name + ".gpkg"
        return convert_to_output_format(gdf, output_format, output_name=output_name)
    elif output_format in ["geoparquet", "parquet"]:
        output_name = base_name + ".parquet"
        return convert_to_output_format(gdf, output_format, output_name=output_name)
    else:
        return convert_to_output_format(gdf, output_format)


def geohashgrid_cli():
    parser = argparse.ArgumentParser(description="Generate Geohash DGGS.")
    parser.add_argument(
        "-r", "--resolution", type=int, required=True, help="Resolution [1..10]"
    )
    parser.add_argument(
        "-b",
        "--bbox",
        type=float,
        nargs=4,
        help="Bounding box in the format: min_lon min_lat max_lon max_lat (default is the whole world)",
    )
    parser.add_argument(
        "-f",
        "--output_format",
        type=str,
        choices=["geojson", "csv", "geo", "gpd", "shapefile", "gpkg", "parquet", None],
        default=None,
        help="Output format (geojson, csv, geo, gpd, shapefile, gpkg, parquet, or None for list of Geohash IDs)",
    )
    args = parser.parse_args()
    if args.output_format == "None":
        args.output_format = None
    try:
        result = geohashgrid(args.resolution, args.bbox, args.output_format)
        if result is None:
            return
        if args.output_format is None:
            print(result)
        elif args.output_format in ["geo", "gpd"]:
            print(result)
        elif args.output_format in ["csv", "parquet", "gpkg", "shapefile", "geojson"] and isinstance(result, str):
            print(f"Output saved as {result}")
        elif args.output_format == "geojson" and isinstance(result, dict):
            print(json.dumps(result, indent=2))
        else:
            print(f"Output saved in current directory.")
    except ValueError as e:
        print(f"Error: {str(e)}")
        return


if __name__ == "__main__":
    geohashgrid_cli()

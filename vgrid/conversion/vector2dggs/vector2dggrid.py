import argparse
import json
import os
from shapely.geometry import Polygon
from tqdm import tqdm
from shapely.geometry import shape, box, Point, LineString
from pyproj import Geod
import geopandas as gpd
import pandas as pd

from dggrid4py import tool, DGGRIDv7, dggs_types
from dggrid4py.dggrid_runner import output_address_types
from vgrid.utils.io import validate_dggrid_type, validate_dggrid_resolution
from vgrid.conversion.latlon2dggs import latlon2dggrid
from vgrid.conversion.dggs2geo import dggrid2geo

geod = Geod(ellps="WGS84")
from vgrid.utils.io import process_input_data_vector, convert_to_output_format

# Function to generate grid for Point
def point_to_grid(geometry,  dggrid_instance, dggs_type, res, address_type):    
    """
    Generate DGGRID cell(s) for a Point or MultiPoint geometry by delegating to
    latlon2dggrid for ID lookup and dggrid2geo for polygonization.

    Returns GeoJSON FeatureCollection as a JSON string.
    """
    dggs_type = validate_dggrid_type(dggs_type)
    res = validate_dggrid_resolution(dggs_type, res)

    # Collect SEQNUM ids for all points
    if geometry.geom_type == "Point":
        points = [geometry]
    elif geometry.geom_type == "MultiPoint":
        points = list(geometry)
    else:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326").to_json()

    seqnums = []
    for point in points:
        lat = float(point.y)
        lon = float(point.x)
        seqnum = latlon2dggrid(dggrid_instance, dggs_type, lat, lon, res, address_type="SEQNUM")
        seqnums.append(seqnum)

    # Build polygons from SEQNUM ids
    gdf = dggrid2geo(dggrid_instance, dggs_type, seqnums, res)

    # Ensure CRS and geometry
    if 'geometry' in gdf.columns:
        gdf = gdf.set_geometry('geometry')
    if gdf.crs is None:
        gdf.set_crs(epsg=4326, inplace=True)
    elif not gdf.crs.equals("EPSG:4326"):
        gdf = gdf.to_crs(epsg=4326)

    # Rename id column as requested; transform when needed
    try:
        if address_type != "SEQNUM":
            transform_df = dggrid_instance.address_transform(
                seqnums,
                dggs_type=dggs_type,
                resolution=res,
                mixed_aperture_level=None,
                input_address_type="SEQNUM",
                output_address_type=address_type,
            )
            mapping = {str(s): str(v) for s, v in zip(transform_df["SEQNUM"].astype(str), transform_df[address_type].astype(str))} if "SEQNUM" in transform_df.columns else {str(s): str(v) for s, v in zip(seqnums, transform_df[address_type].astype(str))}
            gdf["name"] = gdf["name"].astype(str).map(lambda s: mapping.get(s, s))
            gdf = gdf.rename(columns={"name": address_type.lower()})
        else:
            gdf = gdf.rename(columns={"name": "seqnum"})
    except Exception:
        pass

    return gdf


# Function to generate grid for Polyline
def polyline_to_grid(geometry, dggrid_instance, dggs_type, res, address_type):
    """
    Generate DGGRID cells intersecting with a LineString or MultiLineString geometry.

    Args:
        dggrid_instance: DGGRIDv7 instance for grid operations.
        dggs_type (str): Type of DGGS (e.g., ISEA4H, FULLER, etc.).
        res (int): Resolution for the DGGRID.
        address_type (str): Address type for the output grid cells.
        geometry (shapely.geometry.LineString or MultiLineString): Input geometry.

    Returns:
        geopandas.GeoDataFrame: GeoDataFrame containing DGGRID cells intersecting with the input geometry.
    """
    # Initialize an empty list to store filtered grid cells
    merged_grids = []

    # Check the geometry type
    if geometry.geom_type == "LineString":
        # Handle single LineString
        polylines = [geometry]
    elif geometry.geom_type == "MultiLineString":
        # Handle MultiLineString: process each line separately
        polylines = list(geometry.geoms)

    # Process each polyline
    for polyline in polylines:
        # Get bounding box for the current polyline
        bounding_box = box(*polyline.bounds)

        # Generate grid cells for the bounding box
        dggrid_gdf = dggrid_instance.grid_cell_polygons_for_extent(
            dggs_type,
            res,
            clip_geom=bounding_box,
            split_dateline=True,
            output_address_type=address_type,
        )

        # Keep only grid cells that intersect the polyline
        dggrid_gdf = dggrid_gdf[dggrid_gdf.intersects(polyline)]

        try:
            if address_type != "SEQNUM":

                def address_transform(
                    dggrid_seqnum, dggal_type, resolution, address_type
                ):
                    address_type_transform = dggrid_instance.address_transform(
                        [dggrid_seqnum],
                        dggs_type=dggs_type,
                        resolution=resolution,
                        mixed_aperture_level=None,
                        input_address_type="SEQNUM",
                        output_address_type=address_type,
                    )
                    return address_type_transform.loc[0, address_type]

                dggrid_gdf["name"] = dggrid_gdf["name"].astype(str)
                dggrid_gdf["name"] = dggrid_gdf["name"].apply(
                    lambda val: address_transform(val, dggs_type, res, address_type)
                )
                dggrid_gdf = dggrid_gdf.rename(columns={"name": address_type.lower()})
            else:
                dggrid_gdf = dggrid_gdf.rename(columns={"name": "seqnum"})

        except Exception:
            pass
        # Append the filtered GeoDataFrame to the list
        merged_grids.append(dggrid_gdf)

    # Merge all filtered grids into one GeoDataFrame
    if merged_grids:
        final_grid = gpd.GeoDataFrame(
            pd.concat(merged_grids, ignore_index=True), crs=merged_grids[0].crs
        )
    else:
        final_grid = gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")

    return final_grid


def polygon_to_grid(geometry, dggrid_instance, dggs_type, res, address_type):   
    """
    Generate DGGRID cells intersecting with a given polygon or multipolygon geometry.

    Args:
        dggrid_instance: DGGRIDv7 instance for grid operations.
        dggs_type (str): Type of DGGS (e.g., ISEA4H, FULLER, etc.).
        res (int): Resolution for the DGGRID.
        address_type (str): Address type for the output grid cells.
        geometry (shapely.geometry.Polygon or MultiPolygon): Input geometry.

    Returns:
        geopandas.GeoDataFrame: GeoDataFrame containing DGGRID cells intersecting with the input geometry.
    """
    # Initialize an empty list to store filtered grid cells
    merged_grids = []

    # Check the geometry type
    if geometry.geom_type == "Polygon":
        # Handle single Polygon
        polygons = [geometry]
    elif geometry.geom_type == "MultiPolygon":
        # Handle MultiPolygon: process each polygon separately
        polygons = list(geometry.geoms)  # Use .geoms to get components of MultiPolygon

    # Process each polygon
    for polygon in polygons:
        # Get bounding box for the current polygon
        bounding_box = box(*polygon.bounds)

        # Generate grid cells for the bounding box
        dggrid_gdf = dggrid_instance.grid_cell_polygons_for_extent(
            dggs_type,
            res,
            clip_geom=bounding_box,
            split_dateline=True,
            output_address_type=address_type,
        )

        # Keep only grid cells that intersect the polygon
        dggrid_gdf = dggrid_gdf[dggrid_gdf.intersects(polygon)]
        try:
            if address_type != "SEQNUM":

                def address_transform(
                    dggrid_seqnum, dggal_type, resolution, address_type
                ):
                    address_type_transform = dggrid_instance.address_transform(
                        [dggrid_seqnum],
                        dggs_type=dggs_type,
                        resolution=resolution,
                        mixed_aperture_level=None,
                        input_address_type="SEQNUM",
                        output_address_type=address_type,
                    )
                    return address_type_transform.loc[0, address_type]

                dggrid_gdf["name"] = dggrid_gdf["name"].astype(str)
                dggrid_gdf["name"] = dggrid_gdf["name"].apply(
                    lambda val: address_transform(val, dggs_type, res, address_type)
                )
                dggrid_gdf = dggrid_gdf.rename(columns={"name": address_type.lower()})
            else:
                dggrid_gdf = dggrid_gdf.rename(columns={"name": "seqnum"})

        except Exception:
            pass

        # Append the filtered GeoDataFrame to the list
        merged_grids.append(dggrid_gdf)

    # Merge all filtered grids into one GeoDataFrame
    if merged_grids:
        final_grid = gpd.GeoDataFrame(
            pd.concat(merged_grids, ignore_index=True), crs=merged_grids[0].crs
        )
    else:
        final_grid = gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")

    return final_grid


def geodataframe2dggrid(
    gdf,
    dggs_type,
    resolution,
    address_type="SEQNUM",
    include_properties=True,
):
    """
    Convert a GeoDataFrame to DGGRID grid cells.

    Args:
        gdf: GeoDataFrame with vector geometries
        dggs_type: DGGS type (e.g., ISEA4H, FULLER, etc.)
        resolution: Resolution for the DGGRID
        address_type: Output address type (default: SEQNUM)
        include_properties: Whether to include original feature properties

    Returns:
        GeoDataFrame: GeoDataFrame containing DGGRID cells
    """
    dggrid_exec = tool.get_portable_executable(".")
    dggrid_instance = DGGRIDv7(executable=dggrid_exec, working_dir='.', capture_logs=False, silent=True, has_gdal=False, debug=False)
    
    all_cells = []
    geojson_features = []
    
    for idx, row in tqdm(gdf.iterrows(), desc="Processing features", total=len(gdf)):
        geometry = row.geometry
        if geometry is None:
            continue
            
        # Get properties if requested
        properties = {}
        if include_properties:
            properties = row.drop(labels=["geometry"]).to_dict()
        
        # Process based on geometry type
        if geometry.geom_type in ["Point", "MultiPoint"]:
            cells_gdf = point_to_grid(geometry, dggrid_instance, dggs_type, resolution, address_type)
            if not cells_gdf.empty:
                # Add properties to each cell
                for col, val in properties.items():
                    cells_gdf[col] = val
                all_cells.append(cells_gdf)
                
        elif geometry.geom_type in ["LineString", "MultiLineString"]:
            cells_gdf = polyline_to_grid(geometry, dggrid_instance, dggs_type, resolution, address_type)
            if not cells_gdf.empty:
                # Add properties to each cell
                for col, val in properties.items():
                    cells_gdf[col] = val
                all_cells.append(cells_gdf)
                
        elif geometry.geom_type in ["Polygon", "MultiPolygon"]:
            cells_gdf = polygon_to_grid(geometry, dggrid_instance, dggs_type, resolution, address_type)
            if not cells_gdf.empty:
                # Add properties to each cell
                for col, val in properties.items():
                    cells_gdf[col] = val
                all_cells.append(cells_gdf)
    
    # Merge all collected GeoDataFrames
    if all_cells:
        final_gdf = gpd.GeoDataFrame(
            pd.concat(all_cells, ignore_index=True), crs=all_cells[0].crs
        )
    else:
        final_gdf = gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")
    
    return final_gdf


def vector2dggrid(
    data,
    dggs_type,
    resolution,
    address_type="SEQNUM",
    output_format="gpd",
    include_properties=True,
    **kwargs,
):
    """
    Convert vector data to DGGRID grid cells from various input formats.
    If output_format is a file-based format (csv, geojson, shapefile, gpkg, parquet, geoparquet),
    the output will be saved to a file in the current directory with a default name based on the input.
    Otherwise, returns a Python object (GeoDataFrame, dict, etc.) depending on output_format.
    
    Args:
        data: Input data (file path, URL, GeoDataFrame, GeoJSON, etc.)
        dggs_type: DGGS type (e.g., ISEA4H, FULLER, etc.)
        resolution: Resolution for the DGGRID
        address_type: Output address type (default: SEQNUM)
        output_format: Output format (gpd, geojson, csv, etc.)
        include_properties: Whether to include original feature properties
        **kwargs: Additional arguments passed to process_input_data_vector
        
    Returns:
        GeoDataFrame or file path depending on output_format
    """
    dggs_type = validate_dggrid_type(dggs_type)
    resolution = validate_dggrid_resolution(dggs_type, resolution)
    
    gdf = process_input_data_vector(data, **kwargs)
    result = geodataframe2dggrid(
        gdf, dggs_type, resolution, address_type, include_properties
    )
    
    file_formats = [
        "csv",
        "geojson", 
        "json",
        "shapefile",
        "shp",
        "gpkg",
        "geopackage",
        "parquet",
        "geoparquet",
    ]
    output_name = None
    if output_format in file_formats:
        if isinstance(data, str):
            base = os.path.splitext(os.path.basename(data))[0]
            output_name = f"{base}2dggrid_{dggs_type}_{resolution}_{address_type}"
        else:
            output_name = f"dggrid_{dggs_type}_{resolution}_{address_type}"
    
    return convert_to_output_format(result, output_format, output_name)


def vector2dggrid_cli():
    """
    Command-line interface for converting GeoJSON to DGGRID grid cells.

    Usage:
        python vector2dggrid.py -t <dggs_type> -r <resolution> -a <address_type> -geojson <geojson_file>

    Arguments:
        -t, --dggs_type: DGGS type (e.g., ISEA4H, FULLER, etc.)
        -r, --resolution: Resolution for the DGGRID
        -a, --address_type: Output address type (default: SEQNUM)
        -geojson, --geojson: Path to GeoJSON file with Point, Polyline, or Polygon

    The function reads the input GeoJSON, processes each feature, and writes the output as a new GeoJSON file with grid cells.
    """
    parser = argparse.ArgumentParser(description="Convert GeoJSON to DGGRID")
    parser.add_argument(
        "-dggs",
        "--dggs_type",
        choices=dggs_types,
        help="Select a DGGS type from the available options.",
    )
    parser.add_argument(
        "-r", "--resolution", type=int, required=True, help="resolution"
    )
    parser.add_argument(
        "-a",
        "--address_type",
        choices=output_address_types,
        default="SEQNUM",
        nargs="?",  # This makes the argument optional
        help="Select an output address type from the available options.",
    )

    parser.add_argument(
        "-geojson",
        "--geojson",
        type=str,
        required=True,
        help="GeoJSON string with Point, Polyline or Polygon",
    )
    
    args = parser.parse_args()
    dggs_type = args.dggs_type
    resolution = args.resolution
    address_type = args.address_type
    geojson = args.geojson

    dggrid_exec = tool.get_portable_executable(".")
    dggrid_instance = DGGRIDv7(executable=dggrid_exec, working_dir='.', capture_logs=False, silent=True, has_gdal=False, debug=False)
    
    if not os.path.exists(geojson):
        print(f"Error: The file {geojson} does not exist.")
        return

    with open(geojson, "r", encoding="utf-8") as f:
        geojson_data = json.load(f)

        # Initialize a list to store all grid cells
    all_cells = []
    geojson_features = []
    for feature in tqdm(geojson_data["features"], desc="Processing features"):
        if feature["geometry"]["type"] in ["Point", "MultiPoint"]:
            coordinates = feature["geometry"]["coordinates"]

            if feature["geometry"]["type"] in ["Point", "MultiPoint"]:
                coordinates = feature["geometry"]["coordinates"]

                if feature["geometry"]["type"] == "Point":
                    # Create a Point geometry
                    point = Point(coordinates)
                    point_features_json = point_to_grid(
                        point, dggrid_instance, dggs_type, resolution, address_type
                    )

                    # Parse the GeoJSON string if it's returned as a string
                    point_features = json.loads(point_features_json)

                    # Assuming point_features is a GeoJSON with 'features'
                    geojson_features.extend(point_features["features"])

                elif feature["geometry"]["type"] == "MultiPoint":
                    # Process each coordinate set in MultiPoint
                    for point_coords in coordinates:
                        point = Point(
                            point_coords
                        )  # Create Point for each coordinate set
                        point_features_json = point_to_grid(
                            point, dggrid_instance, dggs_type, resolution, address_type
                        )

                        # Parse the GeoJSON string if it's returned as a string
                        point_features = json.loads(point_features_json)

                        # Append the point features to the list
                        geojson_features.extend(point_features["features"])

        elif feature["geometry"]["type"] in ["LineString", "MultiLineString"]:
            coordinates = feature["geometry"]["coordinates"]
            if feature["geometry"]["type"] == "LineString":
                # Directly process LineString geometry
                polyline = LineString(coordinates)
                cells_gdf = polyline_to_grid(
                    polyline, dggrid_instance, dggs_type, resolution, address_type
                )
                all_cells.append(cells_gdf)
            elif feature["geometry"]["type"] == "MultiLineString":
                # Process each LineString in MultiLineString
                multilines = shape(feature["geometry"])
                cells_gdf = polyline_to_grid(
                    multilines, dggrid_instance, dggs_type, resolution, address_type
                )
                all_cells.append(cells_gdf)

        if feature["geometry"]["type"] in ["Polygon", "MultiPolygon"]:
            coordinates = feature["geometry"]["coordinates"]
            if feature["geometry"]["type"] == "Polygon":
                # Extract exterior and interior rings
                exterior_ring = coordinates[
                    0
                ]  # The first coordinate set is the exterior ring
                interior_rings = coordinates[
                    1:
                ]  # Remaining coordinate sets are interior rings (holes)
                polygon = Polygon(exterior_ring, interior_rings)

                # Process the polygon with interior rings
                cells_gdf = polygon_to_grid(
                    polygon, dggrid_instance, dggs_type, resolution, address_type
                )
                all_cells.append(cells_gdf)

            elif feature["geometry"]["type"] == "MultiPolygon":
                # Process each polygon in MultiPolygon
                multipolygon = shape(
                    feature["geometry"]
                )  # Convert MultiPolygon from GeoJSON to Shapely object

                for (
                    polygon
                ) in multipolygon.geoms:  # Iterate over individual polygons
                    # Extract exterior and interior rings
                    exterior_ring = polygon.exterior.coords
                    interior_rings = [ring.coords for ring in polygon.interiors]
                    polygon_with_holes = Polygon(exterior_ring, interior_rings)

                    # Process the polygon with interior rings
                    cells_gdf = polygon_to_grid(
                        polygon_with_holes, dggrid_instance, dggs_type, resolution, address_type
                    )
                    all_cells.append(cells_gdf)

    # Merge all collected GeoDataFrames
    geojson_path = f"geojson2dggrid_{dggs_type}_{resolution}_{address_type}.geojson"

    if geojson_features:
        with open(geojson_path, "w") as f:
            json.dump(
                {"type": "FeatureCollection", "features": geojson_features}, f
            )
    elif all_cells:
        final_gdf = gpd.GeoDataFrame(
            pd.concat(all_cells, ignore_index=True), crs=all_cells[0].crs
        )
        final_gdf.to_file(geojson_path, driver="GeoJSON")

    print(f"DGGRID GeoJSON saved as {geojson_path}")


if __name__ == "__main__":
    vector2dggrid_cli()

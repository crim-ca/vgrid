import geopandas as gpd
from shapely.geometry import Polygon
import argparse
import h3
from vgrid.generator.h3grid import fix_h3_antimeridian_cells

def _read_input_to_gdf(input_data, input_format=None, id_field=None):
    """
    Utility to read input data into a GeoDataFrame.
    input_data: file path, URL, dict, or GeoDataFrame
    input_format: None, 'geojson', 'shapefile', 'gpkg', 'parquet', etc.
    """
    if isinstance(input_data, gpd.GeoDataFrame):
        gdf = input_data
    elif input_format is None:
        # Assume dict (GeoJSON-like)
        if isinstance(input_data, dict):
            gdf = gpd.GeoDataFrame.from_features(input_data["features"])
        else:
            # Try to read as file
            gdf = gpd.read_file(input_data)
    else:
        if input_format in ["geojson", "geojson_dict"]:
            if isinstance(input_data, dict):
                gdf = gpd.GeoDataFrame.from_features(input_data["features"])
            else:
                gdf = gpd.read_file(input_data)
        elif input_format in ["shapefile", "gpkg", "parquet", "csv"]:
            gdf = gpd.read_file(input_data)
        else:
            raise ValueError(f"Unsupported input_format: {input_format}")
    if id_field and id_field not in gdf.columns:
        raise ValueError(f"ID field '{id_field}' not found in input data.")
    return gdf


def _output_gdf(gdf, output_format=None, output_path=None):
    """
    Utility to output a GeoDataFrame in various formats.
    output_format: None, 'csv', 'geojson', 'shapefile', 'gpd', 'geojson_dict', 'gpkg', 'parquet'
    output_path: if provided, write to file
    """
    if output_format is None:
        # Return list of dicts (attributes + geometry as WKT)
        return gdf.to_dict(orient="records")
    elif output_format in ["gpd", "geopandas"]:
        return gdf
    elif output_format == "csv":
        if output_path:
            gdf.to_csv(output_path, index=False)
            return output_path
        else:
            return gdf.to_csv(index=False)
    elif output_format in ["geojson", "geojson_dict"]:
        geojson = gdf.__geo_interface__
        if output_path:
            import json
            with open(output_path, "w") as f:
                json.dump(geojson, f, indent=2)
            return output_path
        else:
            return geojson
    elif output_format == "shapefile":
        if not output_path:
            output_path = "output.shp"
        gdf.to_file(output_path, driver="ESRI Shapefile")
        return output_path
    elif output_format == "gpkg":
        if not output_path:
            output_path = "output.gpkg"
        gdf.to_file(output_path, driver="GPKG")
        return output_path
    elif output_format == "parquet":
        if not output_path:
            output_path = "output.parquet"
        gdf.to_parquet(output_path)
        return output_path
    else:
        raise ValueError(f"Unsupported output_format: {output_format}")


def h3compact(
    input_data,
    h3_id=None,
    input_format=None,
    output_format=None,
    output_path=None,
):
    """
    Compact H3 cells. Flexible input/output format.
    input_data: file path, URL, or dict
    input_format: None, 'geojson', 'shapefile', etc.
    output_format: None, 'csv', 'geojson', 'shapefile', 'gpd', 'geojson_dict', 'gpkg', 'parquet'
    output_path: if provided, write output to this path
    """
    if not h3_id:
        h3_id = "h3"
    gdf = _read_input_to_gdf(input_data, input_format, h3_id)
    h3_ids = gdf[h3_id].drop_duplicates().tolist()
    if not h3_ids:
        print(f"No H3 IDs found in <{h3_id}> field.")
        return
    try:
        h3_ids_compact = h3.compact_cells(h3_ids)
    except Exception:
        raise Exception("Compact cells failed. Please check your H3 ID field.")
    if not h3_ids_compact:
        return None
    # Build output GeoDataFrame
    features = []
    for h3_id_compact in h3_ids_compact:
        cell_boundary = h3.cell_to_boundary(h3_id_compact)
        if cell_boundary:
            filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
            reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
            cell_polygon = Polygon(reversed_boundary)
            cell_resolution = h3.get_resolution(h3_id_compact)
            num_edges = 6
            if h3.is_pentagon(h3_id_compact):
                num_edges = 5
            feature = {
                "h3": h3_id_compact,
                "resolution": cell_resolution,
                "num_edges": num_edges,
                "geometry": cell_polygon,
            }
            features.append(feature)
    out_gdf = gpd.GeoDataFrame(features, geometry="geometry")
    return _output_gdf(out_gdf, output_format, output_path)


def h3compact_cli():
    """
    Command-line interface for h3compact with flexible input/output.
    """
    parser = argparse.ArgumentParser(description="Compact H3")
    parser.add_argument(
        "-geojson",
        "--geojson",
        type=str,
        required=True,
        help="Input H3 in GeoJSON file path or URL",
    )
    parser.add_argument("-cellid", "--cellid", type=str, help="H3 ID field")
    parser.add_argument("--input-format", type=str, default=None, help="Input format (geojson, shapefile, gpkg, parquet, csv)")
    parser.add_argument("--output-format", type=str, default=None, help="Output format (None, csv, geojson, shapefile, gpd, geojson_dict, gpkg, parquet)")
    parser.add_argument("--output-path", type=str, default=None, help="Output file path (if writing to file)")

    args = parser.parse_args()
    geojson = args.geojson
    cellid = args.cellid
    input_format = args.input_format
    output_format = args.output_format
    output_path = args.output_path

    result = h3compact(
        geojson,
        h3_id=cellid,
        input_format=input_format,
        output_format=output_format,
        output_path=output_path,
    )
    if output_format is None:
        print(result)
    elif output_format in ["csv", "geojson", "geojson_dict", "shapefile", "gpkg", "parquet"]:
        print(f"Output written to {output_path or 'stdout'}")
    elif output_format in ["gpd", "geopandas"]:
        print(result)
    else:
        print("H3 compact completed.")


def h3expand(
    input_data,
    resolution,
    h3_id=None,
    input_format=None,
    output_format=None,
    output_path=None,
):
    """
    Expand (uncompact) H3 cells to a target resolution. Flexible input/output format.
    input_data: file path, URL, or dict
    resolution: target H3 resolution (int)
    input_format: None, 'geojson', 'shapefile', etc.
    output_format: None, 'csv', 'geojson', 'shapefile', 'gpd', 'geojson_dict', 'gpkg', 'parquet'
    output_path: if provided, write output to this path
    """
    if not h3_id:
        h3_id = "h3"
    gdf = _read_input_to_gdf(input_data, input_format, h3_id)
    h3_ids = gdf[h3_id].drop_duplicates().tolist()
    if not h3_ids:
        print(f"No H3 IDs found in <{h3_id}> field.")
        return
    try:
        max_res = max(h3.get_resolution(hid) for hid in h3_ids)
        if resolution <= max_res:
            print(f"Target expand resolution ({resolution}) must > {max_res}.")
            return None
        h3_ids_expand = h3.uncompact_cells(h3_ids, resolution)
    except Exception:
        raise Exception("Expand cells failed. Please check your H3 ID field and resolution.")
    if not h3_ids_expand:
        return None
    # Build output GeoDataFrame
    features = []
    for h3_id_expand in h3_ids_expand:
        cell_boundary = h3.cell_to_boundary(h3_id_expand)
        if cell_boundary:
            filtered_boundary = fix_h3_antimeridian_cells(cell_boundary)
            reversed_boundary = [(lon, lat) for lat, lon in filtered_boundary]
            cell_polygon = Polygon(reversed_boundary)
            cell_resolution = h3.get_resolution(h3_id_expand)
            num_edges = 6
            if h3.is_pentagon(h3_id_expand):
                num_edges = 5
            feature = {
                "h3": h3_id_expand,
                "resolution": cell_resolution,
                "num_edges": num_edges,
                "geometry": cell_polygon,
            }
            features.append(feature)
    out_gdf = gpd.GeoDataFrame(features, geometry="geometry")
    return _output_gdf(out_gdf, output_format, output_path) 
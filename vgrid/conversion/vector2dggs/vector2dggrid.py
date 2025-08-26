import argparse
from shapely.geometry import box
from shapely.geometry import Point, LineString
import geopandas as gpd
import pandas as pd

from dggrid4py import tool, DGGRIDv7, dggs_types
from dggrid4py.dggrid_runner import output_address_types
from vgrid.utils.io import validate_dggrid_type, validate_dggrid_resolution
from vgrid.conversion.latlon2dggs import latlon2dggrid
from vgrid.conversion.dggs2geo import dggrid2geo
from vgrid.utils.io import process_input_data_vector, convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS
from vgrid.utils.geometry import check_predicate


def _get_dggrid_instance():
    dggrid_exec = tool.get_portable_executable(".")
    return DGGRIDv7(
        executable=dggrid_exec,
        working_dir='.',
        capture_logs=False,
        silent=True,
        has_gdal=False,
        debug=False,
    )


def point2dggrid(
    dggs_type: str,
    resolution: int,
    address_type: str,
    point,
    include_properties: bool = True,
    feature_properties: dict | None = None,
):
    dggs_type = validate_dggrid_type(dggs_type)
    resolution = validate_dggrid_resolution(dggs_type, resolution)
    dggrid_instance = _get_dggrid_instance()

    if point is None:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")

    lat = float(point.y)
    lon = float(point.x)
    seqnum = latlon2dggrid(dggrid_instance, dggs_type, lat, lon, resolution, address_type="SEQNUM")
    gdf = dggrid2geo(dggrid_instance, dggs_type, [seqnum], resolution)

    try:
        if address_type != "SEQNUM":
            transform_df = dggrid_instance.address_transform(
                [seqnum],
                dggs_type=dggs_type,
                resolution=resolution,
                mixed_aperture_level=None,
                input_address_type="SEQNUM",
                output_address_type=address_type,
            )
            gdf["name"] = str(transform_df.loc[0, address_type])
            gdf = gdf.rename(columns={"name": address_type.lower()})
        else:
            gdf = gdf.rename(columns={"name": "seqnum"})
    except Exception:
        pass

    if include_properties and feature_properties and not gdf.empty:
        try:
            gdf = gdf.assign(**feature_properties)
        except Exception:
            pass
    return gdf


def polyline2dggrid(
    dggs_type: str,
    resolution: int,
    address_type: str,
    feature,
    predicate: str | None = None,
    include_properties: bool = True,
    feature_properties: dict | None = None,
):
    if feature is None:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")
    dggrid_instance = _get_dggrid_instance()
    bounds = feature.bounds
    bbox = box(*bounds)
    gdf = dggrid_instance.grid_cell_polygons_for_extent(
        dggs_type,
        resolution,
        clip_geom=bbox,
        split_dateline=True,
        output_address_type=address_type,
    )
    try:
        selected = gdf[gdf.intersects(feature)] if not predicate else gdf[gdf.geometry.apply(lambda g: check_predicate(g, feature, predicate))]
    except Exception:
        selected = gdf
    if include_properties and feature_properties and isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
        try:
            selected = selected.assign(**feature_properties)
        except Exception:
            pass
    return selected


def polygon2dggrid(
    dggs_type: str,
    resolution: int,
    address_type: str,
    feature,
    predicate: str | None = None,
    include_properties: bool = True,
    feature_properties: dict | None = None,
):
    if feature is None:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")
    dggrid_instance = _get_dggrid_instance()
    bounds = feature.bounds
    bbox = box(*bounds)
    gdf = dggrid_instance.grid_cell_polygons_for_extent(
        dggs_type,
        resolution,
        clip_geom=bbox,
        split_dateline=True,
        output_address_type=address_type,
    )
    if predicate:
        try:
            selected = gdf[gdf.geometry.apply(lambda g: check_predicate(g, feature, predicate))]
        except Exception:
            selected = gdf
    else:
        try:
            selected = gdf[gdf.intersects(feature)]
        except Exception:
            selected = gdf
    if include_properties and feature_properties and isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
        try:
            selected = selected.assign(**feature_properties)
        except Exception:
            pass
    return selected


def vector2dggrid(
    data,
    dggs_type: str,
    resolution: int,
    address_type: str = "SEQNUM",
    predicate: str | None = None,
    include_properties: bool = True,
    output_format: str = "gpd",
    **kwargs,
):
    gdf_input = process_input_data_vector(data, **kwargs)

    gdfs = []
    for _, row in gdf_input.iterrows():
        geom = row.geometry
        if geom is None:
            continue
        props = row.drop(labels=[c for c in row.index if c == "geometry"], errors="ignore").to_dict()
        if geom.geom_type == "Point":
            selected = point2dggrid(dggs_type, resolution, address_type, geom, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)
        elif geom.geom_type == "MultiPoint":
            for pt in geom.geoms:
                selected = point2dggrid(dggs_type, resolution, address_type, pt, include_properties=include_properties, feature_properties=props)
                if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                    gdfs.append(selected)
        elif geom.geom_type in ("LineString", "MultiLineString"):
            selected = polyline2dggrid(dggs_type, resolution, address_type, geom, predicate=predicate, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)
        elif geom.geom_type in ("Polygon", "MultiPolygon"):
            selected = polygon2dggrid(dggs_type, resolution, address_type, geom, predicate=predicate, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)

    if gdfs:
        merged = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    else:
        merged = gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")

    output_name = None
    if output_format not in STRUCTURED_FORMATS:
        output_name = f"{dggs_type}_grid_{resolution}"
    return convert_to_output_format(merged, output_format, output_name)


def geometry2dggrid(
    geometries,
    dggs_type: str,
    resolution: int,
    address_type: str = "SEQNUM",
    properties_list=None,
    predicate: str | None = None,
    include_properties: bool = True,
):
    if not isinstance(geometries, list):
        geometries = [geometries]
    if properties_list is None:
        properties_list = [{} for _ in geometries]
    elif not isinstance(properties_list, list):
        properties_list = [properties_list for _ in geometries]

    gdfs = []
    for idx, geom in enumerate(geometries):
        if geom is None:
            continue
        props = properties_list[idx] if include_properties else {}
        if geom.geom_type == "Point":
            selected = point2dggrid(dggs_type, resolution, address_type, geom, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)
        elif geom.geom_type == "MultiPoint":
            for pt in geom.geoms:
                selected = point2dggrid(dggs_type, resolution, address_type, pt, include_properties=include_properties, feature_properties=props)
                if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                    gdfs.append(selected)
        elif geom.geom_type in ("LineString", "MultiLineString"):
            selected = polyline2dggrid(dggs_type, resolution, address_type, geom, predicate=predicate, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)
        elif geom.geom_type in ("Polygon", "MultiPolygon"):
            selected = polygon2dggrid(dggs_type, resolution, address_type, geom, predicate=predicate, include_properties=include_properties, feature_properties=props)
            if isinstance(selected, gpd.GeoDataFrame) and not selected.empty:
                gdfs.append(selected)
    if gdfs:
        return gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    else:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")


def vector2dggrid_cli():
    parser = argparse.ArgumentParser(description="Convert vector data to DGGRID cells")
    parser.add_argument("-i", "--input", help="Input file path or URL")
    parser.add_argument(
        "-dggs",
        dest="dggs_type",
        type=str,
        choices=dggs_types,
        required=True,
        help="DGGRID type",
    )
    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=True,
        help="Resolution (integer)",
    )
    parser.add_argument(
        "-a",
        "--address_type",
        choices=output_address_types,
        default="SEQNUM",
        help="Output address type",
    )
    parser.add_argument(
        "-p",
        "--predicate",
        choices=["intersect", "within", "centroid_within", "largest_overlap"],
        help="Spatial predicate for polygon/line conversion",
    )
    parser.add_argument(
        "-np",
        "-no-props",
        dest="include_properties",
        action="store_false",
        help="Do not include original feature properties.",
    )
    parser.add_argument(
        "-f",
        "--output_format",
        type=str,
        choices=OUTPUT_FORMATS,
        default="gpd",
    )
    args = parser.parse_args()

    result = vector2dggrid(
        args.input,
        args.dggs_type,
        args.resolution,
        address_type=args.address_type,
        predicate=args.predicate,
        include_properties=args.include_properties,
        output_format=args.output_format,
    )
    if args.output_format in STRUCTURED_FORMATS:
        print(result)


if __name__ == "__main__":
    vector2dggrid_cli()

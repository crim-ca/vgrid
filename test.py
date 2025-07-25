from shapely.geometry import box
from vgrid.dggs.easedggs.dggs.grid_addressing import geo_polygon_to_grid_ids
from vgrid.dggs.easedggs.constants import geo_crs, ease_crs, levels_specs

# Define bounding box coordinates
minx, miny, maxx, maxy = 106.699007, 10.762811, 106.717674, 10.778649
poly_bbox = box(minx, miny, maxx, maxy)
polygon_bbox_wkt = poly_bbox.wkt
resolution = 0

print("WKT:", polygon_bbox_wkt)
cells_bbox = geo_polygon_to_grid_ids(
    polygon_bbox_wkt,
    resolution,
    geo_crs,
    ease_crs,
    levels_specs,
    return_centroids=True,
    wkt_geom=True,
)
print("Result:", cells_bbox)
print("EASE cell IDs:", cells_bbox["result"]["data"]) 
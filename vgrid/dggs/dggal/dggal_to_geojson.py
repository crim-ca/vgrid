#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from dggal import *
import json

app = Application(appGlobals=globals())
pydggal_setup(app)

def _build_zone_geometry(dggrs, zone, crs, centroids: bool):
   """
   Build and return a GeoJSON geometry dict for the given zone.
   """
   if not crs or crs == CRS(ogc, 84) or crs == CRS(epsg, 4326):
      if centroids:
         centroid = dggrs.getZoneWGS84Centroid(zone)
         return {
            "type": "Point",
            "coordinates": [float(centroid.lon), float(centroid.lat)]
         }
      else:
         vertices = dggrs.getZoneRefinedWGS84Vertices(zone, 0)
         if vertices and vertices.count:
            count = vertices.count
            ring = [[float(vertices[i].lon), float(vertices[i].lat)] for i in range(count)]
            # Close the ring
            ring.append([float(vertices[0].lon), float(vertices[0].lat)])
            return {
               "type": "Polygon",
               "coordinates": [ring]
            }
         # Fallback to empty polygon when no vertices are available
         return {"type": "Polygon", "coordinates": []}
   else:
      if centroids:
         centroid = dggrs.getZoneCRSCentroid(zone, crs)
         return {
            "type": "Point",
            "coordinates": [float(centroid.x), float(centroid.y)]
         }
      else:
         vertices = dggrs.getZoneRefinedCRSVertices(zone, crs, 0)
         if vertices and vertices.count:
            count = vertices.count
            ring = [[float(vertices[i].x), float(vertices[i].y)] for i in range(count)]
            # Close the ring
            ring.append([float(vertices[0].x), float(vertices[0].y)])
            return {
               "type": "Polygon",
               "coordinates": [ring]
            }
         return {"type": "Polygon", "coordinates": []}

def _build_zone_feature(dggrs, zone, crs, id_value, centroids: bool, properties):
   """
   Build and return a GeoJSON Feature dict for the given zone.
   """
   zoneID = dggrs.getZoneTextID(zone)
   feature = {
      "type": "Feature",
      "id": id_value if id_value else zoneID,
      "geometry": _build_zone_geometry(dggrs, zone, crs, centroids),
      "properties": {"zoneID": zoneID}
   }
   if properties:
      feature["properties"].update(properties)
   return feature

def generateGeometry(dggrs, zone, options):
   """
   Return a GeoJSON FeatureCollection for the provided zone.

   options keys:
   - 'centroids' (bool): if True, return Point geometries; otherwise Polygon
   - 'crs' (str | None): "5x6" or "isea" to select alternate CRS; default WGS84
   """
   if zone != nullZone:
      centroids = options.get('centroids') if options else None
      crsOption = options.get('crs') if options else None
      crs = 0

      if crsOption:
         if crsOption == "5x6":    crs = CRS(ogc, 153456)
         elif crsOption == "isea": crs = CRS(ogc, 1534)

      feature = _build_zone_feature(dggrs, zone, crs, 0, centroids, None)
      return {"type": "FeatureCollection", "features": [feature]}
   else:
      # Return a structured error instead of printing
      return None

if __name__ == "__main__":
   dggrs = ISEA3H()

   # TODO: Parse arguments

   options = { }
   #options['crs'] = 'isea'

   zoneID = 'A4-0-A'
   zone = dggrs.getZoneFromTextID(zoneID)
   import json
   print(json.dumps(generateGeometry(dggrs, zone, options)))

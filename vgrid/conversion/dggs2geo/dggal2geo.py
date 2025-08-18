"""
Convert DGGAL ZoneID(s) to GeoJSON using the external `dgg` CLI.

Usage (CLI):
  dggal2geo <dggs_type> <ZoneID> [ZoneID ...]

Notes:
- Requires the `dgg` command (from the `dggal` package) to be installed and on PATH.
- Resolution is inferred from each `ZoneID` (e.g., "8-E1-32F" -> res=8). Grids
  are fetched per unique resolution and merged.
"""

import argparse
import json
import shutil
import subprocess
import sys
from shapely.geometry import shape
from vgrid.utils.geometry import dggal_to_feature

from vgrid.utils.constants import DGGAL_TYPES


def dggal2geojson(dggs_type: str, zone_id: str) -> dict | None:
    """
    Return a GeoJSON FeatureCollection for the given DGGAL ZoneID(s) by
    delegating directly to the external `dgg` CLI:

      dgg <dggs_type> geom <ZoneID>

    The CLI is expected to emit a GeoJSON FeatureCollection on stdout.
    """
    dggs_type_norm = str(dggs_type).strip().lower()
    if dggs_type_norm not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {list(DGGAL_TYPES.keys())}")

    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print(
            "Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.",
            file=sys.stderr,
        )
        return None

    cmd = [dgg_exe, dggs_type_norm, "geom", str(zone_id).strip()]
    try:
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        stdout = completed.stdout
        if not stdout:
            return {"type": "FeatureCollection", "features": []}
        data = json.loads(stdout)
        # Normalize to FeatureCollection
        if isinstance(data, dict) and data.get("type") == "FeatureCollection":
            features = data.get("features") or []
        elif isinstance(data, dict) and data.get("type") == "Feature":
            features = [data]
        else:
            features = []

        # Build enriched features
        # out_features = []
        # for feat in features:
        #     try:
        #         geom = shape(feat.get("geometry"))
        #     except Exception:
        #         continue
        #     enriched = dggal_to_feature(dggs_type_norm, zone_id, geom)
        #     if isinstance(enriched, dict) and enriched.get("type") == "Feature":
        #         out_features.append(enriched)

        return {"type": "FeatureCollection", "features": features}
    except Exception as exc:
        print(f"Failed to run {' '.join(cmd)}: {exc}", file=sys.stderr)
        return None


def dggal2geo(dggs_type: str, zone_id: str, res: int | None = None):
    """
    Return Shapely geometry or list of geometries for the given DGGAL ZoneID(s).

    If `res` is None, infer resolution from ZoneID(s). Supports mixed resolutions.
    Returns a single geometry when a single ZoneID is supplied; otherwise a list.
    """
    # Resolution is inferred inside dggal2geojson; `res` is ignored for compatibility
    geojson = dggal2geojson(dggs_type, zone_id)
    if not geojson or "features" not in geojson:
        return None
    geoms = [shape(feat["geometry"]) for feat in geojson["features"]]
    return geoms[0] if len(geoms) == 1 else geoms


def dggal2geo_cli():
    parser = argparse.ArgumentParser(
        description=(
            "Convert DGGAL ZoneID to Shapely geometry. "
            "Usage: dggal2geo <dggs_type> <ZoneID>"
        )
    )
    parser.add_argument("dggs_type", type=str, choices=DGGAL_TYPES.keys(), help="DGGAL DGGS type")
    parser.add_argument("zone_id", help="ZoneID string")
    args = parser.parse_args()

    # For consistency with other *2geo CLIs, return geometry (not printed)
    return dggal2geo(args.dggs_type, str(args.zone_id))


def dggal2geojson_cli():
    parser = argparse.ArgumentParser(
        description=(
            "Convert DGGAL ZoneID to GeoJSON. "
            "Usage: dggal2geojson <dggs_type> <ZoneID>"
        )
    )
    parser.add_argument("dggs_type", type=str, choices=DGGAL_TYPES.keys(), help="DGGAL DGGS type")
    parser.add_argument("zone_id", help="ZoneID string")
    args = parser.parse_args()

    result = dggal2geojson(args.dggs_type, str(args.zone_id))
    if result is None:
        sys.exit(1)
    print(json.dumps(result))
    sys.exit(0)


if __name__ == "__main__":
    dggal2geo_cli()



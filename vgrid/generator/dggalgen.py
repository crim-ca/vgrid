import argparse
import json
import shutil
import subprocess
import sys
import geopandas as gpd
from vgrid.utils.io import dggal_convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES
from vgrid.utils.io import validate_dggal_resolution

def dggalgen(
    dggs_type: str = "gnosis",
    resolution: int = 1,
    output_format: str = "gpd",
    bbox: tuple[float, float, float, float] | None = None,
    compact: bool = False,
    crs: str | None = None,
):
    """
    Wrap the external `dgg` CLI (from the `dggal` package) to generate a grid.

    Equivalent shell usage:
      dgg <dggs_type> -crs <crs> grid <resolution>

    When output_format is provided, save to the current folder using a predefined
    name (e.g., "<dggs_type>_grid_<resolution>.*"), mirroring h3grid behavior.
    Returns either a GeoDataFrame, a path/string, a dict, or a list depending on output_format.
    """
    dggs_type_norm = str(dggs_type).strip().lower()
    if dggs_type_norm not in DGGAL_TYPES:
        raise ValueError(f"dggs_type must be one of {list(DGGAL_TYPES.keys())}")

    # Validate resolution against per-type bounds
    resolution = validate_dggal_resolution(dggs_type_norm, int(resolution))

    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print(
            "Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.",
            file=sys.stderr,
        )
        return None

    cmd = [dgg_exe, dggs_type_norm]
    if crs:
        cmd.extend(["-crs", crs])
    cmd.extend(["grid", str(resolution)])
    if compact:
        cmd.append("-compact")
    if bbox is not None:
        # bbox is (min_lon, min_lat, max_lon, max_lat); CLI expects minLat,minLon,maxLat,maxLon
        min_lon, min_lat, max_lon, max_lat = bbox
        bbox_arg = f"{min_lat},{min_lon},{max_lat},{max_lon}"
        cmd.extend(["-bbox", bbox_arg])
    try:
        try:
            completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as cpe:
            # Some dgg builds accept "-crs isea", others delegate to PROJ and reject it.
            # If we attempted 'isea' and it failed due to invalid projection, retry without -crs.
           raise
        stdout = completed.stdout
        if not stdout:
            print("Error: dgg produced no output on stdout.", file=sys.stderr)
            return None
        data = json.loads(stdout)
        if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
            print("Error: dgg output is not a GeoJSON FeatureCollection.", file=sys.stderr)
            return None
        # Convert directly to GeoDataFrame; set CRS if provided or default to WGS84
        features = data.get("features") or []
        gdf = gpd.GeoDataFrame.from_features(features)
        base_name = f"{dggs_type}_grid_{resolution}"
        return dggal_convert_to_output_format(
            gdf, output_format, crs=crs, output_name=base_name
        )
    except Exception as exc:
        print(f"Failed to run {' '.join(cmd)}: {exc}", file=sys.stderr)
        return None


def dggalgen_cli():
    parser = argparse.ArgumentParser(description="Generate grid via dggal (dgg CLI) wrapper.")
    parser.add_argument(
        "-dggs",
        "--dggs_type",
        required=True,
        type=str,
        choices=DGGAL_TYPES.keys()
    )
    parser.add_argument(
        "-r",
        "--resolution",
        required=True,
        type=int,
        help="Resolution (integer)",
    )
    parser.add_argument(
        "-crs",
        dest="crs",
        required=False,
        type=str,
        help="CRS/projection for grid generation (e.g., 'isea'). If omitted, defaults to WGS84.",
    )
    parser.add_argument(
        "-f",
        "--output_format",
        type=str,
        choices=OUTPUT_FORMATS,
        help=f"Output format: {', '.join(OUTPUT_FORMATS)}",
    )
    # No custom output path; files are saved in current folder with predefined names
    args = parser.parse_args()

    result = dggalgen(args.dggs_type, args.resolution, args.output_format, crs=args.crs)
    if result is None:
        sys.exit(1)
    # Structured formats print to console; file outputs are announced by the IO helper
    if args.output_format in STRUCTURED_FORMATS:
        print(result)
    sys.exit(0)


if __name__ == "__main__":
    dggalgen_cli()



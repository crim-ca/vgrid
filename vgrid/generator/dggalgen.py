import argparse
import json
import shutil
import subprocess
import sys
import geopandas as gpd
from vgrid.utils.io import convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES


def dggalgen(dggs_type: str="gnosis", resolution: int=1, output_format="gpd"):      
    """
    Wrap the external `dgg` CLI (from the `dggal` package) to generate a grid.

    Equivalent shell usage:
      dgg <dggs_type> -crs isea grid <resolution>

    When output_format is provided, save to the current folder using a predefined
    name (e.g., "<dggs_type>_grid_<resolution>.*"), mirroring h3grid behavior.
    Returns either a GeoDataFrame, a path/string, a dict, or a list depending on output_format.
    """
    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print(
            "Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.",
            file=sys.stderr,
        )
        return None

    cmd = [dgg_exe, dggs_type, "grid", str(resolution)]
    try:
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        stdout = completed.stdout
        if not stdout:
            print("Error: dgg produced no output on stdout.", file=sys.stderr)
            return None
        data = json.loads(stdout)
        if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
            print("Error: dgg output is not a GeoJSON FeatureCollection.", file=sys.stderr)
            return None
        gdf = gpd.GeoDataFrame.from_features(data["features"], crs="EPSG:4326")
        base_name = f"{dggs_type}_grid_{resolution}"
        return convert_to_output_format(gdf, output_format, output_name=base_name)
    except Exception as exc:
        print(f"Failed to run {' '.join(cmd)}: {exc}", file=sys.stderr)
        return None


def dggalgen_cli():
    parser = argparse.ArgumentParser(description="Generate grid via dggal (dgg CLI) wrapper.")
    parser.add_argument(
        "-t",
        "--dggs_type",
        required=True,
        type=str,
        choices=DGGAL_TYPES
    )
    parser.add_argument(
        "-r",
        "--resolution",
        required=True,
        type=int,
        help="Resolution (integer)",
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

    result = dggalgen(args.dggs_type, args.resolution, args.output_format)
    if result is None:
        sys.exit(1)
    # Structured formats print to console; file outputs are announced by the IO helper
    if args.output_format in STRUCTURED_FORMATS:
        print(result)
    sys.exit(0)


if __name__ == "__main__":
    dggalgen_cli()



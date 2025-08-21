"""
dggalcompact.py - DGGAL Cell Compaction Utilities

This module provides functions and command-line interfaces for compacting and expanding DGGAL cells.
It supports flexible input and output formats, including file paths (GeoJSON, Shapefile, CSV, Parquet),
GeoDataFrames, lists of cell IDs, and GeoJSON dictionaries. Outputs can be written to various formats or
returned as Python objects. The main functions are:

- dggalcompact: Compact a set of DGGAL cells to their minimal covering set.
- dggalexpand: Expand (uncompact) a set of DGGAL cells to a target resolution.
- dggalcompact_cli: Command-line interface for compaction.
- dggalexpand_cli: Command-line interface for expansion.

Dependencies: geopandas, pandas, shapely, vgrid.dggs.dggal, vgrid DGGS.
"""
import os
import argparse
import geopandas as gpd
import shutil
import subprocess
import re
import json
from tqdm import tqdm
from vgrid.conversion.dggs2geo.dggal2geo import dggal2geo
from vgrid.utils.io import process_input_data_compact, convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES
from collections import defaultdict

# --- DGGAL Compaction/Expansion Logic ---
def get_dggal_cell_info(dggs_type, zone_id):
    """
    Get cell information including resolution and parents using the external dgg CLI.
    Uses: dgg <dggs_type> info <zoneID>
    
    Returns a dict with:
    - resolution: int (extracted from "Level X zone" line)
    - parents: list of parent cell IDs
    - children: list of child cell IDs
    """
    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print("Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.")
        return {"resolution": 0, "parents": [], "children": []}
    
    try:
        # Use the dgg CLI to get cell info
        cmd = [dgg_exe, dggs_type, "info", zone_id]
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        stdout = completed.stdout.strip()
        
        if not stdout:
            return {"resolution": 0, "parents": [], "children": []}
        
        # Parse the output
        resolution = 0
        parents = []
        children = []
        
        lines = stdout.split('\n')
        in_parents_section = False
        in_children_section = False
        
        for line in lines:
            line = line.strip()
            
            # Extract resolution from "Level X zone" line
            if "Level" in line and "zone" in line:
                match = re.search(r'Level (\d+) zone', line)
                if match:
                    resolution = int(match.group(1))
            
            # Detect start of sections
            elif re.match(r'^(Parent|Parents)\b', line):
                in_parents_section = True
                in_children_section = False
            elif re.match(r'^Children\b', line):
                in_children_section = True
                in_parents_section = False
            # If another header appears, end any active section
            elif (in_parents_section or in_children_section) and line.endswith(':'):
                in_parents_section = False
                in_children_section = False
            # Parse parents section
            elif in_parents_section and line and not re.match(r'^(Parent|Parents)\b', line):
                # Extract parent IDs like "   J7-1F1DFA0-A" or "   9-1C2-65F"
                # Pattern matches: letter+digit-digit+hex-hex OR digit-hex-hex
                match = re.search(r'\b(?:[A-Z]\d+|[0-9]+)-[A-Z0-9]+-[A-Z0-9]+\b', line)
                if match:
                    parent_id = match.group(0)
                    if parent_id != zone_id:
                        parents.append(parent_id)
            # Parse children section
            elif in_children_section and line and not line.startswith("Children"):
                # Extract child IDs like "   K7-117F96A2-A (centroid)" or "   B-70A-197C"
                # More flexible pattern to match various DGGAL ID formats
                match = re.search(r'\b[A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+\b', line)
                if match:
                    child_id = match.group(0)
                    if child_id != zone_id:
                        children.append(child_id)
                # Check if line indicates no children (like "No children" or empty section)
                elif line.lower() in ['', 'none', 'no children', 'no child']:
                    # This is expected for leaf cells
                    pass
        

        
        return {
            "resolution": resolution,
            "parents": parents,
            "children": children
        }
        
    except Exception as e:
        print(f"Error getting info for {zone_id}: {e}")
        return {"resolution": 0, "parents": [], "children": []}

def get_dggal_resolution(dggs_type, zone_id):
    """
    Extract resolution from DGGAL cell ID.
    If dggs_type is provided, uses the CLI for accurate resolution.
    Otherwise falls back to string parsing.
    """
    if dggs_type:
        info = get_dggal_cell_info(dggs_type, zone_id)
        return info["resolution"]
    
    # Fallback to string parsing
    parts = zone_id.split('-')
    if len(parts) >= 1:
        first_part = parts[0]
        if first_part.isdigit():
            return int(first_part)
        elif len(first_part) > 1 and first_part[0].isalpha() and first_part[1:].isdigit():
            return int(first_part[1:])
        else:
            return len(zone_id)
    return len(zone_id)

def get_dggal_cell_parent(dggs_type, zone_id):
    """
    Get the parent cell ID for a given DGGAL cell ID using the external dgg CLI.
    Returns the first parent (typically the immediate parent).
    """
    info = get_dggal_cell_info(dggs_type, zone_id)
    if info["parents"]:
        return info["parents"][0]  # Return first parent
    return zone_id



def get_dggal_cell_children(dggs_type, zone_id, depth=1):
    """
    Get all children of a DGGAL cell using the external dgg CLI.
    Uses: dgg <dggs_type> sub <zoneID> -depth <depth>
    """
    dgg_exe = shutil.which("dgg")
    if dgg_exe is None:
        print("Error: `dgg` command not found. Please ensure the `dggal` package is installed and `dgg` is on PATH.")
        return []
    
    try:
        # Use the dgg CLI to get children using sub command with depth
        cmd = [dgg_exe, dggs_type, "sub", zone_id, "-depth", str(depth)]
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        stdout = completed.stdout.strip()
        
        if not stdout:
            return []
        
        # Parse the JSON output directly - dgg CLI returns a JSON array
        children = json.loads(stdout)       
        
        return children
    except Exception as e:
        print(f"Error getting children for {zone_id}: {e}")
        return []

def dggal_compact(dggs_type, zone_ids):
    zone_ids = set(zone_ids)  # Remove duplicates
    # Main loop for compaction
    while True:
        grouped_zone_ids = defaultdict(set)

        # Group cells by their parent
        for zone_id in zone_ids:
            parent = get_dggal_cell_parent(dggs_type, zone_id)
            grouped_zone_ids[parent].add(zone_id)

        new_zone_ids = set(zone_ids)
        changed = False

        # Check if we can replace children with parent
        for parent, children in grouped_zone_ids.items():
            
            # Generate the subcells for the parent at the next resolution
            subcells_at_next_res = set(
                str(subcell) for subcell in get_dggal_cell_children(dggs_type, parent)
            )  # Collect subcells as strings

            # Check if the current children match the subcells at the next resolution
            if children == subcells_at_next_res:    
                new_zone_ids.difference_update(children)  # Remove children
                new_zone_ids.add(parent)  # Add the parent
                changed = True  # A change occurred

        if not changed:
            break  # Stop if no more compaction is possible
        zone_ids = new_zone_ids  # Continue compacting

    return sorted(zone_ids)  # Sorted for consistency


def dggalcompact(
    dggs_type,
    input_data,
    zone_id=None,
    output_format="gpd",         
):
    if not zone_id:
        zone_id = "zoneID"
    
    gdf = process_input_data_compact(input_data, zone_id)
    dggal_ids = gdf[zone_id].drop_duplicates().tolist()
    
    if not dggal_ids:
        print(f"No DGGAL IDs found in <{zone_id}> field.")
        return
    
    try:
        dggal_ids_compact = dggal_compact(dggs_type, dggal_ids)
    except Exception as e:
        raise Exception(f"Compact cells failed: {e}. Please check your DGGAL ID field.")
    
    if not dggal_ids_compact:
        return None
    
    rows = []
    for dggal_id_compact in dggal_ids_compact:
        try:
            cell_polygon = dggal2geo(dggs_type, dggal_id_compact)
            cell_resolution = get_dggal_resolution(dggs_type, dggal_id_compact)
            rows.append({"zone_id": dggal_id_compact,"resolution": cell_resolution, "geometry": cell_polygon})
        except Exception:
            continue
    
    out_gdf = gpd.GeoDataFrame(rows, geometry="geometry",crs="EPSG:4326")
    
    output_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(input_data, str):
            base = os.path.splitext(os.path.basename(input_data))[0]
            output_name = f"{base}_dggal_compacted"
        else:
            output_name = f"dggal_compacted"
    
    return convert_to_output_format(out_gdf, output_format, output_name)

def dggalcompact_cli():
    parser = argparse.ArgumentParser(description="DGGAL Compact")
    parser.add_argument(
        "-dggs",
        "--dggs_type",
        type=str,
        required=True,
        choices=DGGAL_TYPES.keys(),
        help="DGGAL DGGS type"
    )
    parser.add_argument(
        "-i",
        "--input",
        type=str,
        required=True,
        help="Input DGGAL (GeoJSON, Shapefile, CSV, Parquet, or pickled GeoDataFrame .gpd/.geopandas)",
    )
    parser.add_argument("-zoneid", "--zoneid", type=str, help="DGGAL ID field")
    parser.add_argument("-f", "--output_format", type=str, default="gpd", choices=OUTPUT_FORMATS, help="Output format")

    args = parser.parse_args()
    input_data = args.input
    dggs_type = args.dggs_type
    zoneid = args.zoneid
    output_format = args.output_format
    
    result = dggalcompact(
        dggs_type,
        input_data,
        zone_id=zoneid,
        output_format=output_format,
    )
    if output_format in STRUCTURED_FORMATS:
        print(result)

def dggal_expand(dggs_type, zone_ids, resolution): 
    """
    Expand a list of DGGAL cell IDs to the target resolution.
    In DGGAL, higher resolution = lower level number (e.g., level 0 is coarser than level 1).
    Only returns children cells, not the parent cells themselves.
    """
    expanded_cells = []
    for zone_id in zone_ids:
        current_res = get_dggal_resolution(dggs_type, zone_id)
        expanded_cells.extend(
            get_dggal_cell_children(dggs_type, zone_id, resolution - current_res)
        )
    return expanded_cells


def dggalexpand(
    dggs_type,
    input_data,
    resolution,
    zone_id=None,
    output_format="gpd", 
):
    if zone_id is None:
        zone_id = "zoneID"
    
    gdf = process_input_data_compact(input_data, zone_id)
    zone_ids = gdf[zone_id].drop_duplicates().tolist()
    
    if not zone_ids:
        print(f"No Zone IDs found in <{zone_id}> field.")
        return
    
    try:
        max_res = max(get_dggal_resolution(dggs_type, zone_id) for zone_id in zone_ids)
        if resolution < max_res:
            print(f"Target expand resolution ({resolution}) must >= {max_res}.")
            return None
        zone_ids_expand = dggal_expand(dggs_type, zone_ids, resolution)
    except Exception:
        raise Exception("Expand cells failed. Please check your Zone ID field and resolution.")
    if not zone_ids_expand:
        return None
    
    rows = []
    for zone_id_expand in zone_ids_expand:
        try:
            cell_polygon = dggal2geo(dggs_type, zone_id_expand)
            cell_resolution = get_dggal_resolution(dggs_type, zone_id_expand)
            rows.append({"zone_id": zone_id_expand,"resolution": cell_resolution, "geometry": cell_polygon})
        except Exception:
            continue
    out_gdf = gpd.GeoDataFrame(rows, geometry="geometry",crs="EPSG:4326")

    # If output_format is file-based, set ouput_name as just the filename in current directory
    ouput_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(input_data, str):
            base = os.path.splitext(os.path.basename(input_data))[0]
            ouput_name = f"{base}_dggal_expanded"
        else:
            ouput_name = f"dggal_expanded"

    return convert_to_output_format(out_gdf, output_format, ouput_name)

def dggalexpand_cli():
    parser = argparse.ArgumentParser(description="DGGAL Expand (Uncompact)")
    parser.add_argument(
        "-dggs",
        "--dggs_type",
        type=str,
        required=True,
        choices=DGGAL_TYPES.keys(),
        help="DGGAL DGGS type"
    )
    parser.add_argument(
        "-i",
        "--input",
        type=str,
        required=True,
        help="Input DGGAL (GeoJSON, Shapefile, CSV, Parquet, or pickled GeoDataFrame .gpd/.geopandas)",
    )
    parser.add_argument(
        "-r",
        "--resolution",
        type=int,
        required=True,
        help="Target DGGAL resolution to expand to (must be greater than input cells)",
    )
    
    parser.add_argument("-zoneid", "--zoneid", type=str, help="DGGAL ID field")
    parser.add_argument("-f", "--output_format", type=str, default="gpd", choices=OUTPUT_FORMATS, help="Output format")

    args = parser.parse_args()
    input_data = args.input
    resolution = args.resolution
    dggs_type = args.dggs_type
    zoneid = args.zoneid
    output_format = args.output_format
    
    result = dggalexpand(
        dggs_type,
        input_data,
        resolution,
        zone_id=zoneid,
        output_format=output_format,
    )
    if output_format in STRUCTURED_FORMATS:
        print(result)

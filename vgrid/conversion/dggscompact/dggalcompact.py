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
from tqdm import tqdm

from vgrid.conversion.dggs2geo.dggal2geo import dggal2geo
from vgrid.utils.geometry import geodesic_dggs_to_geoseries
from vgrid.utils.io import process_input_data_compact, convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES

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
            
            # Parse parents section
            elif "Parents" in line:
                in_parents_section = True
                in_children_section = False
            elif in_parents_section and line.startswith("Children"):
                in_parents_section = False
                in_children_section = True
            elif in_parents_section and line and not line.startswith("Parents"):
                # Extract parent IDs from lines like "   A2-0-A (centroid child)"
                match = re.search(r'([A-Z0-9\-]+)', line)
                if match:
                    parent_id = match.group(1)
                    if parent_id != zone_id:  # Don't include self
                        parents.append(parent_id)
            
            # Parse children section
            elif in_children_section and line and not line.startswith("Children"):
                # Extract child IDs from lines like "   B2-7-A (centroid)"
                match = re.search(r'([A-Z0-9\-]+)', line)
                if match:
                    child_id = match.group(1)
                    if child_id != zone_id:  # Don't include self
                        children.append(child_id)
        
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
        
        # Parse the output to extract child IDs
        # The exact format depends on the dgg CLI output
        children = []
        for line in stdout.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                # Extract cell ID from the line
                # This is a simplified parser - adjust based on actual dgg output format
                match = re.search(r'([A-Z0-9\-]+)', line)
                if match:
                    child_id = match.group(1)
                    # Only include children (not the parent itself)
                    if child_id != zone_id:
                        children.append(child_id)
        
        return children
    except Exception as e:
        print(f"Error getting children for {zone_id}: {e}")
        return []

def dggal_compact(dggs_type, dggal_ids):
    """
    Compact a list of DGGAL cell IDs to their minimal covering set.
    """
    dggal_ids = set(dggal_ids)
    iteration = 0
    
    with tqdm(desc="Compacting cells", unit="iteration") as pbar:
        while True:
            iteration += 1
            pbar.set_description(f"Compacting cells (iteration {iteration})")
            
            grouped_dggal_ids = {}
            for zone_id in tqdm(dggal_ids, desc=f"Finding parents (iter {iteration})", leave=False):
                parent = get_dggal_cell_parent(dggs_type, zone_id)
                if parent != zone_id:
                    grouped_dggal_ids.setdefault(parent, set()).add(zone_id)
            
            new_dggal_ids = set(dggal_ids)
            changed = False
            
            for parent, children in tqdm(grouped_dggal_ids.items(), desc=f"Checking completeness (iter {iteration})", leave=False):
                # Get all children of the parent
                all_children = set(get_dggal_cell_children(dggs_type, parent))
                if children == all_children:
                    new_dggal_ids.difference_update(children)
                    new_dggal_ids.add(parent)
                    changed = True
            
            pbar.update(1)
            pbar.set_postfix({"cells": len(dggal_ids), "groups": len(grouped_dggal_ids)})
            
            if not changed:
                break
            dggal_ids = new_dggal_ids
    
    return sorted(dggal_ids)

def dggal_expand(dggs_type, dggal_ids, resolution): 
    """
    Expand a list of DGGAL cell IDs to the target resolution.
    In DGGAL, higher resolution = lower level number (e.g., level 0 is coarser than level 1).
    Only returns children cells, not the parent cells themselves.
    """
    expanded_cells = []
    for zone_id in tqdm(dggal_ids, desc="Expanding cells", unit="cell"):
        current_res = get_dggal_resolution(dggs_type, zone_id)
        if current_res <= resolution:
            # Cell is already at or finer than target resolution
            # For expansion, we want to get children at the target resolution
            # Calculate how many levels we need to expand to reach target
            depth_needed = resolution - current_res
            if depth_needed > 0:
                # Get children at the target depth
                children = get_dggal_cell_children(dggs_type, zone_id, depth=depth_needed)
                for child in children:
                    child_res = get_dggal_resolution(dggs_type, child)
                    if child_res <= resolution:
                        expanded_cells.append(child)
                    else:
                        # Recursively expand children that are still coarser than target resolution
                        expanded_cells.extend(dggal_expand(dggs_type, [child], resolution))
            else:
                # Cell is exactly at target resolution, but we want children
                # Get immediate children
                children = get_dggal_cell_children(dggs_type, zone_id, depth=1)
                for child in children:
                    child_res = get_dggal_resolution(dggs_type, child)
                    if child_res <= resolution:
                        expanded_cells.append(child)
        else:
            # Calculate how many levels we need to expand
            depth_needed = current_res - resolution
            if depth_needed > 0:
                # Get children at the target depth
                children = get_dggal_cell_children(dggs_type, zone_id, depth=depth_needed)
                for child in children:
                    child_res = get_dggal_resolution(dggs_type, child)
                    if child_res <= resolution:
                        expanded_cells.append(child)
                    else:
                        # Recursively expand children that are still coarser than target resolution
                        expanded_cells.extend(dggal_expand(dggs_type, [child], resolution))
                
    return expanded_cells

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
    
    # Create a mapping from original IDs to compacted IDs and their geometries
    compacted_mapping = {}
    for dggal_id_compact in tqdm(dggal_ids_compact, desc="Converting compacted cells to geometry", unit="cell"):
        try:
            cell_polygon = dggal2geo(dggs_type, dggal_id_compact)
            compacted_mapping[dggal_id_compact] = cell_polygon
        except Exception as e:
            print(f"Warning: Could not process cell {dggal_id_compact}: {e}")
            continue
    
    # Create a new GeoDataFrame with compacted results
    # Group by compacted zone_id and keep original properties
    rows = []
    for dggal_id_compact in compacted_mapping:
        # Get all rows that belong to this compacted cell
        mask = gdf[zone_id].isin([dggal_id_compact])
        if mask.any():
            # Take the first row's properties and update with compacted geometry
            row = gdf[mask].iloc[0].copy()
            row[zone_id] = dggal_id_compact
            row['geometry'] = compacted_mapping[dggal_id_compact]
            rows.append(row)
    
    out_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")
    output_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(input_data, str):
            base = os.path.splitext(os.path.basename(input_data))[0]
            output_name = f"{base}_{dggs_type}_compacted"
        else:
            output_name = f"{dggs_type}_compacted"
    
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
    dggal_ids = gdf[zone_id].drop_duplicates().tolist()
    
    if not dggal_ids:
        print(f"No Zone IDs found in <{zone_id}> field.")
        return
    
    try:
        min_res = min(get_dggal_resolution(dggs_type, zone_id) for zone_id in dggal_ids)
        if resolution < min_res:
            print(f"Target expand resolution ({resolution}) must be <= {min_res} (higher resolution = lower number).")
            return None
        
        expanded_cells = dggal_expand(dggs_type, dggal_ids, resolution)
        dggal_ids_expand = list(set(expanded_cells))  # Remove duplicates
        
    except Exception as e:
        raise Exception(f"Expand cells failed: {e}. Please check your Zone ID field and resolution.")
    
    if not dggal_ids_expand:
        return None
    
    # Create a mapping from expanded IDs to their geometries
    expanded_mapping = {}
    for dggal_id_expand in tqdm(dggal_ids_expand, desc="Converting expanded cells to geometry", unit="cell"):
        try:
            cell_polygon = dggal2geo(dggs_type, dggal_id_expand)
            expanded_mapping[dggal_id_expand] = cell_polygon
        except Exception as e:
            print(f"Warning: Could not process cell {dggal_id_expand}: {e}")
            continue
    
    # Create a new GeoDataFrame with expanded results
    # For each original cell, create rows for all its expanded children
    rows = []
    for original_id in dggal_ids:
        # Find which expanded cells belong to this original cell
        # This is a simplified approach - in practice you might need more sophisticated logic
        for expanded_id in expanded_mapping:
            if expanded_id in dggal_ids_expand:
                # Get the original row data
                original_rows = gdf[gdf[zone_id] == original_id]
                if not original_rows.empty:
                    # Create a new row for each expanded cell
                    row = original_rows.iloc[0].copy()
                    row[zone_id] = expanded_id
                    row['geometry'] = expanded_mapping[expanded_id]
                    rows.append(row)
    
    out_gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")
    output_name = None
    if output_format in OUTPUT_FORMATS:
        if isinstance(input_data, str):
            base = os.path.splitext(os.path.basename(input_data))[0]
            output_name = f"{base}_{dggs_type}_expanded"
        else:
            output_name = f"{dggs_type}_expanded"
    
    return convert_to_output_format(out_gdf, output_format, output_name)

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

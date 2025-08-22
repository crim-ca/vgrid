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
from collections import defaultdict
from vgrid.conversion.dggs2geo.dggal2geo import dggal2geo
from vgrid.utils.io import process_input_data_compact,validate_dggal_type, convert_to_output_format
from vgrid.utils.constants import OUTPUT_FORMATS, STRUCTURED_FORMATS, DGGAL_TYPES
from vgrid.utils.geometry import geodesic_dggs_to_geoseries     

from dggal import *
# Initialize dggal application
app = Application(appGlobals=globals())
pydggal_setup(app)
# --- DGGAL Compaction/Expansion Logic ---

def dggal_compact(dggs_type, zone_ids):
    """
    Compact a set of DGGAL cells to their minimal covering set.
    
    This function tries built-in compaction, and if that fails,
    returns the original zones (no manual compaction due to DGGAL API issues).
    
    Args:
        dggs_type (str): DGGAL DGGS type
        zone_ids (list): List of DGGAL zone IDs to compact
        
    Returns:
        list: Sorted list of compacted DGGAL zone IDs
    """
    # Create the appropriate DGGS instance
    dggs_type = validate_dggal_type(dggs_type)
    dggs_class_name = DGGAL_TYPES[dggs_type]["class_name"]
    dggrs = getattr(dggal, dggs_class_name)()
    
    zone_ids = set(zone_ids)  # Remove duplicates
    print(f"Starting compaction with {len(zone_ids)} unique zones")
    
    # Try built-in compaction only
    try:
        print("Trying built-in compactZones method...")
        compacted_result = _builtin_dggal_compact(dggrs, zone_ids)
        
        # Check if built-in compaction actually reduced the number of zones
        if len(compacted_result) < len(zone_ids):
            print(f"Built-in compaction successful: {len(zone_ids)} -> {len(compacted_result)} zones")
            return compacted_result
        elif len(compacted_result) == len(zone_ids):
            # Check if the zones are actually different (different resolutions)
            original_resolutions = set()
            compacted_resolutions = set()
            
            for zone_id in zone_ids:
                try:
                    zone = dggrs.getZoneFromTextID(zone_id)
                    original_resolutions.add(dggrs.getZoneLevel(zone))
                except:
                    pass
            
            for zone_id in compacted_result:
                try:
                    zone = dggrs.getZoneFromTextID(zone_id)
                    compacted_resolutions.add(dggrs.getZoneLevel(zone))
                except:
                    pass
            
            # If resolutions are different, compaction was successful
            if original_resolutions != compacted_resolutions:
                print(f"Built-in compaction successful: different resolutions {original_resolutions} -> {compacted_resolutions}")
                return compacted_result
            else:
                print("Built-in compaction did not reduce zones or change resolutions, returning original zones")
                return sorted(zone_ids)
        else:
            print("Built-in compaction increased zones, returning original zones")
            return sorted(zone_ids)
            
    except Exception as e:
        print(f"Built-in compaction failed: {e}")
        print("Returning original zones (manual compaction disabled due to DGGAL API issues)")
        return sorted(zone_ids)


def _manual_dggal_compact(dggrs, zone_ids):
    """
    Manual compaction implementation that groups cells by their parents.
    """
    print("Implementing manual compaction...")
    
    # Convert all zone IDs to strings and create a set for efficient lookup
    zone_ids_set = {str(zone_id) for zone_id in zone_ids}
    original_count = len(zone_ids_set)
    
    # Try to compact by finding parent zones
    compacted_zones = set()
    processed_zones = set()
    
    for zone_id in zone_ids_set:
        if zone_id in processed_zones:
            continue
            
        try:
            # Get the zone object
            zone = dggrs.getZoneFromTextID(zone_id)
            
            # Try to get parent zones
            try:
                parent_zones = dggrs.getZoneParents(zone)
            except Exception as e:
                print(f"Warning: Could not get parents for zone {zone_id}: {e}")
                parent_zones = None
            
            if parent_zones is not None:
                # Handle both single parent and multiple parents
                if isinstance(parent_zones, list):
                    parent_list = parent_zones
                else:
                    parent_list = [parent_zones]
                
                # Check each parent to see if we can compact
                for parent_zone in parent_list:
                    if parent_zone is not None:
                        try:
                            parent_id = dggrs.getZoneTextID(parent_zone)
                            
                            # Get all children of this parent
                            # Use getSubZones with depth 1 to get immediate children
                            try:
                                children_zones = dggrs.getSubZones(parent_zone, 1)
                            except Exception as e:
                                print(f"Warning: Could not get children for parent {parent_id}: {e}")
                                children_zones = None
                            
                            if children_zones:
                                if isinstance(children_zones, list):
                                    children_list = children_zones
                                else:
                                    children_list = [children_zones]
                                
                                # Get all child IDs
                                child_ids = set()
                                for child_zone in children_list:
                                    try:
                                        child_id = dggrs.getZoneTextID(child_zone)
                                        child_ids.add(child_id)
                                    except:
                                        continue
                                
                                # Check if all children are in our input set
                                if child_ids.issubset(zone_ids_set):
                                    # We can compact to this parent
                                    compacted_zones.add(parent_id)
                                    processed_zones.update(child_ids)
                                    print(f"Compacting {len(child_ids)} children to parent {parent_id}")
                                    break
                        except Exception as e:
                            print(f"Warning: Could not process parent zone: {e}")
                            continue
            
            # If we couldn't compact this zone, keep it as is
            if zone_id not in processed_zones:
                compacted_zones.add(zone_id)
                processed_zones.add(zone_id)
                
        except Exception as e:
            print(f"Warning: Could not process zone {zone_id}: {e}")
            # Keep the zone as is if we can't process it
            compacted_zones.add(zone_id)
            processed_zones.add(zone_id)
    
    final_count = len(compacted_zones)
    print(f"Manual compaction: {original_count} -> {final_count} zones")
    
    # If manual compaction didn't reduce zones, return original
    if final_count >= original_count:
        print("Manual compaction did not reduce zones, returning original")
        return sorted(zone_ids)
    
    return sorted(compacted_zones)


def _builtin_dggal_compact(dggrs, zone_ids):
    """
    Built-in compaction using the DGGAL compactZones method.
    """
    # Check if compactZones method exists
    if not hasattr(dggrs, 'compactZones'):
        print("Warning: compactZones method not found in DGGAL library")
        return sorted(zone_ids)
    
    # Convert zone IDs to zone objects
    zone_objects = []
    for zone_id in zone_ids:
        try:
            zone_id_str = str(zone_id)
            # Try to get zone object - the DGGAL library should handle the zone ID format
            zone = dggrs.getZoneFromTextID(zone_id_str)
            zone_objects.append(zone)
        except Exception as e:
            print(f"Warning: Could not convert zone ID {zone_id}: {e}")
            continue
    
    if not zone_objects:
        return []
    
    # Use the built-in compactZones method
    try:
        # Call compactZones with the zone objects
        # The DGGAL library expects an array-like object, not a Python list
        compacted_zones = dggrs.compactZones(zone_objects)
        
        # Check if compaction was successful
        if compacted_zones is None:
            print("Warning: compactZones returned None")
            return sorted(zone_ids)  # Return original IDs if compaction fails
        
        # Convert back to zone IDs
        compacted_zone_ids = []
        
        # Handle the result - it might be a single zone or an array
        if hasattr(compacted_zones, '__iter__') and not hasattr(compacted_zones, 'impl'):
            # It's an iterable (like a list or array)
            for zone in compacted_zones:
                try:
                    zone_id = dggrs.getZoneTextID(zone)
                    compacted_zone_ids.append(zone_id)
                except Exception as e:
                    print(f"Warning: Could not get text ID for compacted zone: {e}")
                    continue
        else:
            # It's a single zone object
            try:
                zone_id = dggrs.getZoneTextID(compacted_zones)
                compacted_zone_ids.append(zone_id)
            except Exception as e:
                print(f"Warning: Could not get text ID for compacted zone: {e}")
        
        if not compacted_zone_ids:
            print("Warning: No valid zone IDs after compaction")
            return sorted(zone_ids)  # Return original IDs if no valid results
        
        return sorted(compacted_zone_ids)  # Sorted for consistency
        
    except Exception as e:
        print(f"Warning: Built-in compaction failed: {e}")
        return sorted(zone_ids)  # Return original IDs if compaction fails


def dggalcompact(
    dggs_type,
    input_data,
    zone_id=None,
    output_format="gpd",         
):
    dggs_type = validate_dggal_type(dggs_type)
    if not zone_id:
        zone_id = f"dggal_{dggs_type}"
    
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
        print("Warning: Compaction returned no results, returning original data")
        # Return the original data if compaction fails
        return convert_to_output_format(gdf, output_format, f"{dggs_type}_original")
    
    # Create the appropriate DGGS instance
    dggs_class_name = DGGAL_TYPES[dggs_type]["class_name"]
    dggrs = getattr(dggal, dggs_class_name)()
    
    rows = []
    for dggal_id_compact in dggal_ids_compact:
        try:
            # Get zone object to get resolution directly
            zone = dggrs.getZoneFromTextID(dggal_id_compact)
            cell_resolution = dggrs.getZoneLevel(zone)
            cell_polygon = dggal2geo(dggs_type, dggal_id_compact)
            num_edges = dggrs.countZoneEdges(zone)
            row = geodesic_dggs_to_geoseries(
                f"dggal_{dggs_type}", dggal_id_compact, cell_resolution, cell_polygon, num_edges
            )
            rows.append(row)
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
    Expand a list of DGGAL cell IDs to the target resolution using dggrs methods.
    In DGGAL, higher resolution = lower level number (e.g., level 0 is coarser than level 1).
    Only returns children cells, not the parent cells themselves.
    """
    # Create the appropriate DGGS instance
    dggs_class_name = DGGAL_TYPES[dggs_type]["class_name"]
    dggrs = getattr(dggal, dggs_class_name)()
    
    expanded_cells = []
    for zone_id in zone_ids:
        try:
            zone = dggrs.getZoneFromTextID(zone_id)
            current_res = dggrs.getZoneLevel(zone)
            
            if resolution < current_res:
                print(f"Warning: Target resolution {resolution} is lower than current resolution {current_res} for zone {zone_id}")
                continue
                
            # If already at target resolution, keep the zone
            if resolution == current_res:
                expanded_cells.append(zone_id)
            else:
                # Get sub-zones at the target resolution
                depth = resolution - current_res
                sub_zones = dggrs.getSubZones(zone, depth)
                
                for sub_zone in sub_zones:
                    sub_zone_id = dggrs.getZoneTextID(sub_zone)
                    expanded_cells.append(sub_zone_id)
                
        except Exception as e:
            print(f"Warning: Could not expand zone {zone_id}: {e}")
            continue
            
    return expanded_cells


def dggalexpand(
    dggs_type,
    input_data,
    resolution,
    zone_id=None,
    output_format="gpd", 
):
    dggs_type = validate_dggal_type(dggs_type)
    if zone_id is None:
        zone_id = f"dggal_{dggs_type}"
    
    gdf = process_input_data_compact(input_data, zone_id)
    zone_ids = gdf[zone_id].drop_duplicates().tolist()
    
    if not zone_ids:
        print(f"No Zone IDs found in <{zone_id}> field.")
        return
    
    # Create the appropriate DGGS instance
    dggs_class_name = DGGAL_TYPES[dggs_type]["class_name"]
    dggrs = getattr(dggal, dggs_class_name)()
    
    try:
        # Get max resolution using zone objects
        max_res = 0
        for zone_id in zone_ids:
            try:
                zone = dggrs.getZoneFromTextID(zone_id)
                zone_res = dggrs.getZoneLevel(zone)
                max_res = max(max_res, zone_res)
            except Exception:
                continue
        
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
            # Get zone object to get resolution directly
            zone = dggrs.getZoneFromTextID(zone_id_expand)
            cell_resolution = dggrs.getZoneLevel(zone)
            cell_polygon = dggal2geo(dggs_type, zone_id_expand)
            num_edges = dggrs.countZoneEdges(zone)
            row = geodesic_dggs_to_geoseries(
                f"dggal_{dggs_type}", zone_id_expand, cell_resolution, cell_polygon, num_edges
            )
            rows.append(row)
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

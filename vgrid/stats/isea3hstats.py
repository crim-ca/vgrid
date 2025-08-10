"""
This module provides functions for generating statistics for ISEA3H DGGS cells.
"""
import platform
import math
import pandas as pd
import argparse
from vgrid.utils.constants import AUTHALIC_AREA

if platform.system() == "Windows":
    from vgrid.dggs.eaggr.enums.shape_string_format import ShapeStringFormat
    from vgrid.dggs.eaggr.eaggr import Eaggr
    from vgrid.dggs.eaggr.shapes.dggs_cell import DggsCell
    from vgrid.dggs.eaggr.enums.model import Model
    isea3h_dggs = Eaggr(Model.ISEA3H)


def isea3h_metrics(res, unit: str = "m"):
    """
    Calculate metrics for ISEA3H DGGS cells at a given resolution.
    
    Args:
        res: Resolution level (0-40)
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        tuple: (num_cells, edge_length_in_unit, cell_area_in_unit_squared)
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")
    
    num_cells = 20 * (7**res)
    avg_cell_area_km2 = AUTHALIC_AREA / num_cells
    avg_edge_len_km = math.sqrt((2 * avg_cell_area_km2) / (3 * math.sqrt(3)))

    if res == 0: # icosahedron faces
        avg_edge_len_km = math.sqrt((4 * avg_cell_area_km2) / math.sqrt(3))

    # Convert to requested unit
    if unit == "m":
        avg_edge_len = avg_edge_len_km * 1000
        avg_cell_area = avg_cell_area_km2 * (10**6)
    else:  # unit == "m"
        avg_edge_len = avg_edge_len_km
        avg_cell_area = avg_cell_area_km2

    return num_cells, avg_edge_len, avg_cell_area 


def isea3hstats(unit: str = "m"):
    """
    Generate statistics for ISEA3H DGGS cells.
    
    Args:
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        pandas.DataFrame: DataFrame containing ISEA3H DGGS statistics with columns:
            - Resolution: Resolution level (0-40)
            - Number_of_Cells: Number of cells at each resolution
            - Avg_Edge_Length_{unit}: Average edge length in the given unit
            - Avg_Cell_Area_{unit}2: Average cell area in the squared unit
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    min_res = 0
    max_res = 40
    
    # Initialize lists to store data
    resolutions = []
    num_cells_list = []
    avg_edge_lens = []
    avg_cell_areas = []
    
    for res in range(min_res, max_res + 1):
        num_cells, avg_edge_len, avg_cell_area = isea3h_metrics(res, unit=unit)
        resolutions.append(res)
        num_cells_list.append(num_cells)
        avg_edge_lens.append(avg_edge_len)
        avg_cell_areas.append(avg_cell_area)
    
    # Create DataFrame
    # Build column labels with unit awareness
    avg_edge_len = f"avg_edge_len_{unit}"
    unit_area_label = {"m": "m2", "km": "km2"}[unit]
    avg_cell_area = f"avg_cell_area_{unit_area_label}"

    df = pd.DataFrame({
        'resolution': resolutions,
        'number_of_cells': num_cells_list,
        avg_edge_len: avg_edge_lens,
        avg_cell_area: avg_cell_areas
    })
    
    return df


def isea3hstats_cli(unit: str = "m"):
    """
    Command-line interface for generating ISEA3H DGGS statistics.

    CLI options:
      -unit, --unit {m,km}
    """
    if platform.system() == "Windows":
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument('-unit', '--unit', dest='unit', choices=['m', 'km'], default=None)
        args, _ = parser.parse_known_args()

        unit = args.unit if args.unit is not None else unit

        # Get the DataFrame
        df = isea3hstats(unit=unit)
        
        # Display the DataFrame
        print(df.to_string(index=False))


if __name__ == "__main__":
    isea3hstats_cli()

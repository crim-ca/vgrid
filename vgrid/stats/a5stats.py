"""
This module provides functions for generating statistics for A5 DGGS cells.
"""
import math
import pandas as pd
import argparse
from a5.core.cell_info import get_num_cells, cell_area

def a5_metrics(res, unit: str = "m"):
    """
    Calculate metrics for A5 DGGS cells at a given resolution.
    
    Args:
        res: Resolution level (0-29)
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        tuple: (num_cells, edge_length_in_unit, cell_area_in_unit_squared)
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")
    
    num_cells = get_num_cells(res)
    avg_cell_area_m2 = cell_area(res)  # Assuming cell_area returns area in m²
    
    # Calculate edge length in meters
    k = math.sqrt(5*(5+2*math.sqrt(5)))
    avg_edge_len_m = round(math.sqrt(4*avg_cell_area_m2/k), 3)
    
    # Convert to requested unit
    if unit == "km":
        avg_edge_len = avg_edge_len_m / 1000.0
        avg_cell_area = avg_cell_area_m2 / (1000.0 ** 2)
    else:  # unit == "m"
        avg_edge_len = avg_edge_len_m
        avg_cell_area = avg_cell_area_m2
    
    return num_cells, avg_edge_len, avg_cell_area


def a5stats(unit: str = "m"):
    """
    Generate statistics for A5 DGGS cells.
    
    Args:
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        pandas.DataFrame: DataFrame containing A5 DGGS statistics with columns:
            - Resolution: Resolution level (0-29)
            - Number_of_Cells: Number of cells at each resolution
            - Avg_Edge_Length_{unit}: Average edge length in the given unit
            - Avg_Cell_Area_{unit}2: Average cell area in the squared unit
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    min_res = 0
    max_res = 29
    
    # Initialize lists to store data
    resolutions = []
    num_cells_list = []
    avg_edge_lens = []
    avg_cell_areas = []
    
    for res in range(min_res, max_res + 1):
        num_cells, avg_edge_len, avg_cell_area = a5_metrics(res, unit=unit)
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
        'number_of_Cells': num_cells_list,
        avg_edge_len: avg_edge_lens,
        avg_cell_area: avg_cell_areas
    }, index=None)
    
    return df


def a5stats_cli(unit: str = "m"):
    """
    Command-line interface for generating A5 DGGS statistics.

    CLI options:
      -unit, --unit {m,km}
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-unit', '--unit', dest='unit', choices=['m', 'km'], default=None)
    args, _ = parser.parse_known_args()

    unit = args.unit if args.unit is not None else unit

    # Get the DataFrame
    df = a5stats(unit=unit)    
    # Display the DataFrame
    print(df)


if __name__ == "__main__":
    a5stats_cli()

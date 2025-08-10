"""
This module provides functions for generating statistics for EASE-DGGS cells.
"""
import pandas as pd
import argparse
from vgrid.dggs.easedggs.constants import levels_specs


def ease_metrics(res, unit: str = "m"):
    """
    Calculate metrics for EASE-DGGS cells at a given resolution.
    
    Args:
        res: Resolution level (0-6)
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        tuple: (num_cells, edge_length_in_unit, cell_area_in_unit_squared)
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")
    
    num_cells = levels_specs[res]["n_row"] * levels_specs[res]["n_col"]
    
    # Get edge lengths in meters from constants
    edge_length_m = levels_specs[res]["x_length"]  # Assuming x_length and y_length are equal
    cell_area_m2 = edge_length_m * levels_specs[res]["y_length"]
    
    # Convert to requested unit
    if unit == "km":
        edge_length = edge_length_m / 1000.0
        cell_area = cell_area_m2 / (1000.0 ** 2)
    else:  # unit == "m"
        edge_length = edge_length_m
        cell_area = cell_area_m2
    
    return num_cells, edge_length, cell_area

def easestats(unit: str = "m"):
    """
    Generate statistics for EASE-DGGS cells.
    
    Args:
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'
    
    Returns:
        pandas.DataFrame: DataFrame containing EASE-DGGS statistics with columns:
            - Resolution: Resolution level (0-6)
            - Number_of_Cells: Number of cells at each resolution
            - Avg_Edge_Length_{unit}: Average edge length in the given unit
            - Avg_Cell_Area_{unit}2: Average cell area in the squared unit
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    min_res = 0
    max_res = 6
    
    # Initialize lists to store data
    resolutions = []
    num_cells_list = []
    avg_edge_lens = []
    avg_cell_areas = []
    
    for res in range(min_res, max_res + 1):
        num_cells_at_res, edge_length, cell_area = ease_metrics(res, unit)            
        resolutions.append(res)
        num_cells_list.append(num_cells_at_res)
        avg_edge_lens.append(edge_length)
        avg_cell_areas.append(cell_area)
    
    # Create DataFrame
    # Build column labels with unit awareness
    avg_edge_len = f"avg_edge_len_{unit}"
    unit_area_label = {"m": "m2", "km": "km2"}[unit]
    avg_cell_area = f"avg_cell_area_{unit_area_label}"

    df = pd.DataFrame({
        'Resolution': resolutions,
        'Number_of_Cells': num_cells_list,
        avg_edge_len: avg_edge_lens,
        avg_cell_area: avg_cell_areas
    })
    
    return df


def easestats_cli(unit: str = "m"):
    """
    Command-line interface for generating EASE-DGGS statistics.

    CLI options:
      -unit, --unit {m,km}
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-unit', '--unit', dest='unit', choices=['m', 'km'], default=None)
    args, _ = parser.parse_known_args()

    unit = args.unit if args.unit is not None else unit

    # Get the DataFrame
    df = easestats(unit=unit)
    
    # Display the DataFrame
    print(df.to_string(index=False))


if __name__ == "__main__":
    easestats_cli()

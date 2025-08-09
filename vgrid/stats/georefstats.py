"""
This module provides functions for generating statistics for GEOREF DGGS cells.
"""
import math
import pandas as pd


def _georef_grid_size(resolution: int) -> float:
    """
    Return GEOREF grid size in degrees for a given resolution.
    Resolution mapping:
      - 0 -> 15 degrees
      - 1 -> 1 degree
      - >1 -> 1 / (6 * 10**(resolution - 1)) degrees
    """
    if resolution == 0:
        return 15.0
    if resolution == 1:
        return 1.0
    return 1.0 / (6 * (10 ** (resolution - 1)))


def georef_metrics(res: int):
    """
    Calculate metrics for GEOREF DGGS cells.

    Returns:
        (num_cells, avg_edge_length_m, avg_area_sq_m)
    """
    if res < 0:
        raise ValueError("Resolution must be >= 0")

    earth_surface_area_km2 = 510_065_621.724  # 510.1 million square kilometers

    # Compute grid size in degrees per your formula
    grid_size_deg = _georef_grid_size(res)

    # Number of cells across longitude and latitude
    num_lon = int(round(360.0 / grid_size_deg))
    num_lat = int(round(180.0 / grid_size_deg))
    num_cells = num_lon * num_lat

    # Average area (very rough, assumes equal-area partitioning)
    avg_area = (earth_surface_area_km2 / num_cells) * (10 ** 6)

    # Edge length approximated from area (square cell approximation)
    avg_edge_length = math.sqrt(avg_area)

    return num_cells, avg_edge_length, avg_area


def georefstats():
    """
    Generate statistics for GEOREF DGGS cells.
    
    Returns:
        pandas.DataFrame: DataFrame containing GEOREF DGGS statistics with columns:
            - Resolution: Resolution level (0-10)
            - Number_of_Cells: Number of cells at each resolution
            - Avg_Edge_Length_m: Average edge length in meters
            - Avg_Cell_Area_sq_m: Average cell area in square meters
    """
    min_res = 0
    max_res = 7
    
    # Initialize lists to store data
    resolutions = []
    num_cells_list = []
    avg_edge_lengths = []
    avg_areas = []
    
    for res in range(min_res, max_res + 1):
        num_cells, avg_edge_length, avg_area = georef_metrics(res)
        resolutions.append(res)
        num_cells_list.append(num_cells)
        avg_edge_lengths.append(avg_edge_length)
        avg_areas.append(avg_area)
    
    # Create DataFrame
    df = pd.DataFrame({
        'Resolution': resolutions,
        'Number_of_Cells': num_cells_list,
        'Avg_Edge_Length_m': avg_edge_lengths,
        'Avg_Cell_Area_sq_m': avg_areas
    })
    
    return df


def georefstats_cli():
    """
    Command-line interface for generating GEOREF DGGS statistics.
    """
    # Get the DataFrame
    df = georefstats()
    
    # Display the DataFrame
    print(df.to_string(index=False))


if __name__ == "__main__":
    georefstats_cli()

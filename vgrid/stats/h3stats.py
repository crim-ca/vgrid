"""
This module provides functions for generating statistics for H3 DGGS cells.
"""

import pandas as pd
import argparse
import h3

def h3_metrics(res, unit: str = "m"):
    """
    Return number of cells, average edge length, and average area for a resolution,
    using the provided unit for lengths. Area will use the squared unit.

    Args:
        res: H3 resolution (0-15)
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'

    Returns:
        tuple: (num_cells, avg_edge_length_in_unit, avg_area_in_unit_squared)
    """
    length_unit = unit
    if length_unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    area_unit = {"m": "m^2", "km": "km^2"}[length_unit]

    num_cells = h3.get_num_cells(res)
    avg_edge_length = h3.average_hexagon_edge_length(res, unit=length_unit)
    avg_area = h3.average_hexagon_area(res, unit=area_unit)
    return num_cells, avg_edge_length, avg_area

def h3stats(unit: str = "m"):
    """
    Generate statistics for H3 DGGS cells.
    
    Returns:
        pandas.DataFrame: DataFrame containing H3 DGGS statistics with columns:
            - resolution: Resolution level (0-15)
            - number_of_cells: Number of cells at each resolution
            - avg_edge_length_{unit}: Average edge length in the given unit
            - avg_cell_area_sq_{unit}2: Average cell area in the squared unit
    """
    # normalize and validate unit
    unit = unit.strip().lower()
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    min_res = 0
    max_res = 15
    
    # Initialize lists to store data
    resolutions = []
    num_cells_list = []
    avg_edge_lengths = []
    avg_areas = []
    
    for res in range(min_res, max_res + 1):
        num_cells_at_res, cell_width, cell_area = h3_metrics(res, unit=unit)
        
        resolutions.append(res)
        num_cells_list.append(num_cells_at_res)
        avg_edge_lengths.append(cell_width)
        avg_areas.append(cell_area)
    
    # Create DataFrame
    # Build column labels with unit awareness (lower case)
    length_col = f"avg_edge_length_{unit}"
    unit_area_label = {"m": "m2", "km": "km2"}[unit]
    area_col = f"avg_cell_area_sq_{unit_area_label}"

    df = pd.DataFrame({
        'resolution': resolutions,
        'number_of_cells': num_cells_list,
        length_col: avg_edge_lengths,
        area_col: avg_areas
    })
    
    return df

def h3stats_cli(unit: str = "m"):
    """
    Command-line interface for generating H3 DGGS statistics.

    CLI options:
      -unit, --unit {m,km}
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-unit', '--unit', dest='unit', choices=['m', 'km'], default=None)
    args, _ = parser.parse_known_args()

    effective_unit = args.unit if args.unit is not None else unit

    # Get the DataFrame
    df = h3stats(unit=effective_unit)
    
    # Display the DataFrame
    print(df.to_string(index=False))

def h3_inpsect(res: int, unit: str = 'm'):
    """
    Compute area extrema and ratios at a single resolution.

    Args:
        res: H3 resolution (0-15)
        unit: length unit for results: 'm' or 'km' (area uses squared unit)

    Returns:
        dict with keys matching the aggregated DataFrame columns (lower case).
    """
    if unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    # Precompute base (resolution 0) hex cells (exclude pentagons)
    base_hex_cells = [idx for idx in h3.get_res0_cells() if not h3.is_pentagon(idx)]

    pentagons = list(h3.get_pentagons(res))

    # All hex neighbors of pentagons (exclude the pentagon cell itself)
    pentagon_neighbors = []
    for p in pentagons:
        neighbors = [n for n in h3.grid_disk(p, 1) if n != p]
        pentagon_neighbors.extend(neighbors)

    # Compute areas
    # Smallest hex area among pentagon neighbors
    area_unit = {"m": "m^2", "km": "km^2"}[unit]
    min_hex_area = min((h3.cell_area(idx, unit=area_unit) for idx in pentagon_neighbors), default=float('nan'))

    # Largest hex area among center children of base hex cells
    center_children = [idx if res == 0 else h3.cell_to_center_child(idx, res) for idx in base_hex_cells]
    max_hex_area = max((h3.cell_area(idx, unit=area_unit) for idx in center_children), default=float('nan'))

    # Smallest pentagon area
    min_pent_area = min((h3.cell_area(idx, unit=area_unit) for idx in pentagons), default=float('nan'))

    # Ratios
    hex_ratio = (max_hex_area / min_hex_area) if (min_hex_area not in (0.0, float('nan'))) else float('nan')
    hex_pent_ratio = (max_hex_area / min_pent_area) if (min_pent_area not in (0.0, float('nan'))) else float('nan')

    unit_label = {"m": "m2", "km": "km2"}[unit]
    return {
        'resolution': res,
        f'min_area_{unit_label}_hex': min_hex_area,
        f'max_area_{unit_label}_hex': max_hex_area,
        'max_min_ratio_hex': hex_ratio,
        f'min_area_{unit_label}_pent': min_pent_area,
        'max_min_ratio_hex_pent': hex_pent_ratio,
    }


def h3inspect(unit: str = 'km'):
    """
    Compute per-resolution area extrema and ratios for H3 cells.

    For each resolution 0..15, this computes:
      - Minimum hexagon area among all neighbors of pentagons
      - Maximum hexagon area among center-children of non-pentagon base cells
      - Ratio of max/min for hexagons
      - Minimum pentagon area
      - Ratio of hexagon max to pentagon min

    Returns:
        pandas.DataFrame with lower-case columns, e.g. for unit='km':
            - resolution
            - min_area_km2_hex
            - max_area_km2_hex
            - max_min_ratio_hex
            - min_area_km2_pent
            - max_min_ratio_hex_pent
    """
    rows = []
    for res in range(0, 16):
        rows.append(h3_inpsect(res, unit=unit))

    df = pd.DataFrame(rows)
    return df

def h3inspect_cli(unit: str = 'km'):
    """
    Command-line interface for generating H3 DGGS statistics.

    CLI options:
      -unit, --unit {m,km}
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-unit', '--unit', dest='unit', choices=['m', 'km'], default=None)
    args, _ = parser.parse_known_args()

    effective_unit = args.unit if args.unit is not None else unit

    # Get the DataFrame
    df = h3inspect(unit=effective_unit)
    
    # Display the DataFrame
    print(df.to_string(index=False))


if __name__ == "__main__":
    h3stats_cli()

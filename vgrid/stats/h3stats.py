"""
This module provides functions for generating statistics for H3 DGGS cells.
"""

import pandas as pd
import argparse
import h3
from vgrid.utils.geometry import zsc_calculation
from vgrid.generator.h3grid import h3_grid
def h3_metrics(res, unit: str = "m"):
    """
    Return comprehensive metrics for a resolution including number of cells, 
    average edge length, average area, and area extrema analysis.

    Args:
        res: H3 resolution (0-15)
        unit: 'm' or 'km' for length; area will be 'm^2' or 'km^2'

    Returns:
        dict: Dictionary containing all metrics for the resolution
    """
    length_unit = unit
    if length_unit not in {"m", "km"}:
        raise ValueError("unit must be one of {'m','km'}")

    area_unit = {"m": "m^2", "km": "km^2"}[length_unit]

    # Basic metrics
    num_cells = h3.get_num_cells(res)
    avg_edge_len = h3.average_hexagon_edge_length(res, unit=length_unit)
    avg_cell_area = h3.average_hexagon_area(res, unit=area_unit)
    
    # Area extrema analysis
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
        'number_of_cells': num_cells,
        'avg_edge_len': avg_edge_len,
        'avg_cell_area': avg_cell_area,
        f'min_area_{unit_label}': min_pent_area,
        f'max_area_{unit_label}': max_hex_area,
        'max_min_ratio': hex_pent_ratio,
    }

def h3stats(unit: str = "m"):
    """
    Generate comprehensive statistics for H3 DGGS cells.
    
    This function combines basic H3 statistics (number of cells, edge lengths, areas)
    with area extrema analysis (min/max areas and ratios).
    
    Returns:
        pandas.DataFrame: DataFrame containing comprehensive H3 DGGS statistics with columns:
            - resolution: Resolution level (0-15)
            - number_of_cells: Number of cells at each resolution
            - avg_edge_len_{unit}: Average edge length in the given unit
            - avg_cell_area_{unit}2: Average cell area in the squared unit
            - min_area_{unit}2: Minimum pentagon area
            - max_area_{unit}2: Maximum hexagon area
            - max_min_ratio: Ratio of max hexagon area to min pentagon area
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
    avg_edge_lens = []
    avg_cell_areas = []
    min_areas = []
    max_areas = []
    max_min_ratios = []
    
    for res in range(min_res, max_res + 1):
        # Get comprehensive metrics
        metrics_data = h3_metrics(res, unit=unit)
        
        resolutions.append(res)
        num_cells_list.append(metrics_data['number_of_cells'])
        avg_edge_lens.append(metrics_data['avg_edge_len'])
        avg_cell_areas.append(metrics_data['avg_cell_area'])
        min_areas.append(metrics_data[f'min_area_{unit}2'])
        max_areas.append(metrics_data[f'max_area_{unit}2'])
        max_min_ratios.append(metrics_data['max_min_ratio'])
    
    # Create DataFrame
    # Build column labels with unit awareness (lower case)
    avg_edge_len = f"avg_edge_len_{unit}"
    unit_area_label = {"m": "m2", "km": "km2"}[unit]
    avg_cell_area = f"avg_cell_area_{unit_area_label}"
    min_area = f"min_area_{unit_area_label}"
    max_area = f"max_area_{unit_area_label}"

    df = pd.DataFrame({
        'resolution': resolutions,
        'number_of_cells': num_cells_list,
        avg_edge_len: avg_edge_lens,
        avg_cell_area: avg_cell_areas,
        min_area: min_areas,
        max_area: max_areas,
        'max_min_ratio': max_min_ratios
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

    unit = args.unit if args.unit is not None else unit

    # Get the DataFrame
    df = h3stats(unit=unit)
    
    # Display the DataFrame
    print(df.to_string(index=False))

def h3_inspect(df, res):
    # Filter out invalid geometry
    try:
        # Create a copy to avoid SettingWithCopyWarning
        df_filtered = df.copy()
        
        # Calculate quantiles for filtering
        q_low = df_filtered['cell_area'].quantile(0.005)
        q_high = df_filtered['cell_area'].quantile(0.995)
        
        # Count anomalies before filtering
        geom_anomalies = len(df_filtered[(df_filtered['cell_area'] < q_low) | (df_filtered['cell_area'] > q_high)])
        
        # Filter the data
        df_filtered = df_filtered[(df_filtered['cell_area'] > q_low) & (df_filtered['cell_area'] < q_high)]
        
        if len(df_filtered) == 0:
            # Return empty DataFrame if no data after filtering
            stats_pd = pd.DataFrame({'resolution':[],'min_area':[],'max_area':[],\
                                    'std':[],'mean':[],'num_cells':[], 'std_area_std':[],\
                                    'std_area_range':[], 'zsc_std':[], 'zsc_std_range':[],\
                                    'geom_anomalies':[]})
            return stats_pd
        
        # Add new columns to the filtered DataFrame using .loc to avoid warnings
        df_filtered.loc[:, 'std_area'] = df_filtered['cell_area'] / df_filtered['cell_area'].mean()
        df_filtered.loc[:, 'zsc'] = df_filtered.apply(zsc_calculation, axis=1)

        area_min = df_filtered['cell_area'].min()
        area_max = df_filtered['cell_area'].max()
        area_std = df_filtered['cell_area'].std()
        area_mean = df_filtered['cell_area'].mean()
        std_area_std = df_filtered['std_area'].std()
        std_area_range = df_filtered['std_area'].max() - df_filtered['std_area'].min()
        zsc_std = df_filtered['zsc'].std()
        zsc_std_range = df_filtered['zsc'].max() - df_filtered['zsc'].min()
        num_cells = len(df_filtered)

        stats_pd = pd.DataFrame({'resolution':[res],'min_area':[area_min],'max_area':[area_max],\
                                'std':[area_std],'mean':[area_mean],'num_cells':[num_cells], 'std_area_std':[std_area_std],\
                                'std_area_range':[std_area_range], 'zsc_std':[zsc_std], 'zsc_std_range':[zsc_std_range],\
                                'geom_anomalies':[geom_anomalies]})

        return stats_pd
    except Exception as ex:
        print(ex)
        print(len(df))
        stats_pd = pd.DataFrame({'resolution':[],'min_area':[],'max_area':[],\
                                'std':[],'mean':[],'num_cells':[], 'std_area_std':[],\
                                'std_area_range':[], 'zsc_std':[], 'zsc_std_range':[],\
                                'geom_anomalies':[]})
        return stats_pd

def h3inspect(res):
    h3_grid_gdf = h3_grid(res, output_format='gpd')
    return h3_inspect(h3_grid_gdf, res)

def h3inspect_cli():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-r', '--resolution', dest='resolution', type=int, default=None)
    args, _ = parser.parse_known_args()
    res = args.resolution if args.resolution is not None else 0
    print(h3inspect(res))

if __name__ == "__main__":
    h3stats_cli()

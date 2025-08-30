"""
This module provides functions for generating comprehensive statistics across multiple DGGS types.
"""
import argparse
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import seaborn as sns

# Import all the individual inspect functions
from vgrid.stats.h3stats import h3inspect
from vgrid.stats.s2stats import s2inspect
from vgrid.stats.a5stats import a5inspect
from vgrid.stats.isea4tstats import isea4tinspect
from vgrid.stats.rhealpixstats import rhealpixinspect
from vgrid.stats.dggalstats import dggalinspect
from vgrid.stats.dggridstats import dggridinspect

# Import utilities
from vgrid.utils.constants import DGGS_INSPECT
from vgrid.utils.io import create_dggrid_instance


def dggsinspect() -> gpd.GeoDataFrame:
    """
    Generate comprehensive inspection data for multiple DGGS types using DGGS_INSPECT configuration.
    
    This function calls the individual inspect functions for all DGGS types defined in DGGS_INSPECT
    and combines them into a single unique GeoDataFrame with a dggs_type column
    to distinguish between different DGGS implementations.
    
    Returns:
        geopandas.GeoDataFrame: Combined DataFrame containing inspection data from all DGGS types
            with columns:
            - dggs_type: Type of DGGS (h3, s2, a5, rhealpix, isea4t, etc.)
            - resolution: Resolution level
            - cell_id: Cell identifier
            - geometry: Cell geometry
            - cell_area: Cell area in square meters
            - cell_perimeter: Cell perimeter in meters
            - crossed: Whether cell crosses the dateline
            - norm_area: Normalized area (cell_area / mean_area)
            - ipq: Isoperimetric Quotient compactness
            - zsc: Zonal Standardized Compactness
    
    Raises:
        ValueError: If no valid DGGS data could be generated
    """
    
    # Define DGGS type configurations with their inspect functions and parameter mappings
    dggs_configs = {
        'h3': {
            'inspect_func': h3inspect,
            'param_name': 'res',
            'cell_id_col': 'h3'
        },
        's2': {
            'inspect_func': s2inspect,
            'param_name': 'res',
            'cell_id_col': 's2'
        },
        'a5': {
            'inspect_func': a5inspect,
            'param_name': 'res',
            'cell_id_col': 'a5'
        },
        'isea4t': {
            'inspect_func': isea4tinspect,
            'param_name': 'res',
            'cell_id_col': 'isea4t'
        },
        'rhealpix': {
            'inspect_func': rhealpixinspect,
            'param_name': 'res',
            'cell_id_col': 'rhealpix'
        },
        'dggrid_isea7h': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'ISEA7H'
        },
        'dggrid_fuller7h': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'FULLER7H'
        },
        'dggrid_isea4d': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'ISEA4D'
        },
        'dggrid_fuller4d': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'FULLER4D'
        },
        'dggrid_isea4t': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'ISEA4T'
        },
        'dggrid_fuller4t': {
            'inspect_func': dggridinspect,
            'param_name': 'resolution',
            'cell_id_col': 'global_id',
            'dggs_type': 'FULLER4T'
        },
        'dggal_isea3h': {
            'inspect_func': dggalinspect,
            'param_name': 'res',
            'cell_id_col': 'dggal_isea3h',
            'dggs_type': 'isea3h'
        },
        'dggal_isea9r': {
            'inspect_func': dggalinspect,
            'param_name': 'res',
            'cell_id_col': 'dggal_isea9r',
            'dggs_type': 'isea9r'
        }
    }
    
    all_gdfs = []
    
    # Create dggrid instance once for all dggrid operations
    dggrid_instance = create_dggrid_instance()
    
    for dggs_type, config in dggs_configs.items():
        if dggs_type not in DGGS_INSPECT:
            print(f"Warning: {dggs_type} not found in DGGS_INSPECT configuration")
            continue
            
        inspect_config = DGGS_INSPECT[dggs_type]
        min_res = inspect_config['min_res']
        max_res = inspect_config['max_res']
        
        print(f"Processing {dggs_type} for resolutions {min_res}-{max_res}")
        
        for res in range(min_res, max_res + 1):
            try:
                # Call the specific inspect function with appropriate parameters
                if dggs_type.startswith('dggrid_'):
                    # For dggrid functions that need dggrid_instance and dggs_type parameters
                    gdf = config['inspect_func'](dggrid_instance, dggs_type=config['dggs_type'], **{config['param_name']: res})
                if 'dggs_type' in config:
                    # For dggal functions that need dggs_type parameter
                    gdf = config['inspect_func'](dggs_type=config['dggs_type'], **{config['param_name']: res})
                else:
                    # For standard inspect functions
                    gdf = config['inspect_func'](**{config['param_name']: res})
                
                # Add dggs_type column
                gdf['dggs_type'] = dggs_type
                
                # Rename the cell ID column to a generic name
                cell_id_col = config['cell_id_col']
                if cell_id_col in gdf.columns:
                    gdf = gdf.rename(columns={cell_id_col: 'cell_id'})
                
                # Ensure all expected columns exist, add NaN for missing ones
                expected_columns = [
                    'dggs_type', 'resolution', 'cell_id', 'geometry', 
                    'cell_area', 'cell_perimeter', 'crossed', 'norm_area', 
                    'ipq', 'zsc'
                ]
                
                for col in expected_columns:
                    if col not in gdf.columns:
                        gdf[col] = None
                
                # Reorder columns to match expected format
                gdf = gdf[expected_columns]
                
                all_gdfs.append(gdf)
                
            except Exception as e:
                print(f"Error processing {dggs_type} at resolution {res}: {e}")
                continue
    
    if not all_gdfs:
        raise ValueError("No valid DGGS data could be generated for the specified resolution range")
    
    # Combine all GeoDataFrames
    combined_gdf = pd.concat(all_gdfs, ignore_index=True)
    
    # Ensure it's a GeoDataFrame
    if not isinstance(combined_gdf, gpd.GeoDataFrame):
        combined_gdf = gpd.GeoDataFrame(combined_gdf, geometry='geometry')
    
    return combined_gdf


def dggsinspect_cli():
    """
    Command-line interface for multi-DGGS cell inspection using DGGS_INSPECT configuration.
    
    CLI options:
      --output: Output file path for GeoParquet file (default: dggs_inspection.parquet)
    """
    
    parser = argparse.ArgumentParser(description="Multi-DGGS inspection tool using DGGS_INSPECT configuration")
    parser.add_argument('--output', type=str, default=None,
                       help='Output file path for GeoParquet file (default: dggs_inspection_{timestamp}.parquet)')
    
    args = parser.parse_args()
    
    try:
        result = dggsinspect()
        print(f"Generated inspection data for {len(result)} cells across multiple DGGS types")
        print(f"DGGS types included: {result['dggs_type'].unique()}")
        print(f"Resolution range: {result['resolution'].min()}-{result['resolution'].max()}")
        
        # Generate output filename if not provided
        if args.output is None:
            args.output = f"dggs_inspect.parquet"
        
        # Save as GeoParquet file
        print(f"Saving GeoDataFrame to: {args.output}")
        result.to_parquet(args.output, index=False)
        print(f"Successfully saved {len(result)} records to {args.output}")
        
        return result
    except Exception as e:
        print(f"Error: {e}")
        return None


def dggsbox(parquet_file: str, output_file: str = "box_plot_area.png", 
                y_column: str = "norm_area", y_lim: tuple = (0.5, 1.3)) -> None:
    """
    Create a seaborn boxplot from an existing DGGS inspection parquet file.
    
    Args:
        parquet_file (str): Path to the input parquet file containing DGGS inspection data
        output_file (str): Path for the output PNG file (default: "box_plot_area.png")
        y_column (str): Column name to plot on y-axis (default: "norm_area")
        y_lim (tuple): Y-axis limits as (min, max) tuple (default: (0.5, 1.3))
    
    Returns:
        None: Saves the plot to the specified output file and displays it
    """
    
    # Read the existing parquet file
    gdf = gpd.read_parquet(parquet_file)
    
    # Convert to regular DataFrame (drop geometry column for plotting)
    df = pd.DataFrame(gdf.drop(columns=['geometry']))
    
    # Convert dggs_type to uppercase for display
    df['dggs_type'] = df['dggs_type'].str.upper()
    
    print(f"Loaded data with {len(df)} cells across DGGS types: {df['dggs_type'].unique()}")
    print(f"Resolution range: {df['resolution'].min()}-{df['resolution'].max()}")
    
    # Create the boxplot
    plt.figure(figsize=(9,9))
    
    # Use modern seaborn style
    plt.style.use('default')
    sns.set_style("whitegrid")
    
    # Define design of the outliers
    outlier_design = dict(marker='o', markerfacecolor='black', markersize=1,
                      linestyle='none', markeredgecolor='black')
    
    # Plot the boxplots
    chart = sns.boxplot(x='dggs_type', y=y_column, data=df, palette="viridis", 
                       saturation=0.9, showfliers=True, flierprops=outlier_design)
    
    plt.xticks(
        rotation=90,
        horizontalalignment='center',
        fontweight='light',
        fontsize='xx-large', 
    )
    
    plt.xlabel('', fontsize='x-large')
    
    plt.yticks(
        rotation=0, 
        horizontalalignment='right',
        fontweight='light',
        fontsize='xx-large',
    )
    
    plt.ylabel(y_column, fontsize='xx-large')
    
    # Set min and max values for y-axis
    plt.ylim(y_lim)
    
    plt.tight_layout()
    plt.savefig(output_file, bbox_inches="tight", dpi=300)
    
    plt.show()
    
    print("Boxplot created successfully!")
    print(f"Data contains {len(df)} cells across DGGS types: {df['dggs_type'].unique()}")
    print(f"Resolution range: {df['resolution'].min()}-{df['resolution'].max()}")
    
    # Print some summary statistics
    print("\nSummary statistics by DGGS type:")
    summary = df.groupby('dggs_type')[y_column].agg(['count', 'mean', 'std', 'min', 'max'])
    print(summary)


def dggsbox_cli():
    """
    Command-line interface for creating DGGS boxplots from inspection data.
    
    CLI options:
      --input: Input parquet file path (required)
      --output: Output PNG file path (default: box_plot_area.png)
      --y-column: Column name to plot on y-axis (default: norm_area)
      --y-min: Minimum y-axis value (default: 0.5)
      --y-max: Maximum y-axis value (default: 1.3)
    """
    
    parser = argparse.ArgumentParser(description="Create boxplots from DGGS inspection data")
    parser.add_argument('--input', type=str, required=True,
                       help='Input parquet file path containing DGGS inspection data')
    parser.add_argument('--output', type=str, default="box_plot_area.png",
                       help='Output PNG file path (default: box_plot_area.png)')
    parser.add_argument('--y-column', type=str, default="norm_area",
                       help='Column name to plot on y-axis (default: norm_area)')
    parser.add_argument('--y-min', type=float, default=0.5,
                       help='Minimum y-axis value (default: 0.5)')
    parser.add_argument('--y-max', type=float, default=1.3,
                       help='Maximum y-axis value (default: 1.3)')
    
    args = parser.parse_args()
    
    try:
        dggsbox(
            parquet_file=args.input,
            output_file=args.output,
            y_column=args.y_column,
            y_lim=(args.y_min, args.y_max)
        )
    except Exception as e:
        print(f"Error: {e}")
        return None

if __name__ == "__main__":
    dggsinspect_cli()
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
import warnings
warnings.filterwarnings("ignore", message="driver ESRI Shapefile does not support open option DRIVER", category=RuntimeWarning)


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
    """
    
    parser = argparse.ArgumentParser(description="Multi-DGGS inspection tool using DGGS_INSPECT configuration")
    
    args = parser.parse_args()
    
    try:
        result = dggsinspect()
        print(f"Generated inspection data for {len(result)} cells across multiple DGGS types")
        print(f"DGGS types included: {result['dggs_type'].unique()}")
        print(f"Resolution range: {result['resolution'].min()}-{result['resolution'].max()}")
        
        # Save to current directory with predefined filename
        output_file = "dggs_inspect.parquet"
        print(f"Saving GeoDataFrame to: {output_file}")
        result.to_parquet(output_file, index=False)
        print(f"Successfully saved {len(result)} records to {output_file}")
        
        return result
    except Exception as e:
        print(f"Error: {e}")
        return None


def dggsboxplot(parquet_file: str, y_column: str = "norm_area", y_lim: tuple = (0.5, 1.3)) -> None:
    """
    Create a seaborn boxplot from an existing DGGS inspection parquet file.
    
    Args:
        parquet_file (str): Path to the input parquet file containing DGGS inspection data
        y_column (str): Column name to plot on y-axis (default: "norm_area")
        y_lim (tuple): Y-axis limits as (min, max) tuple (default: (0.5, 1.3))
    
    Returns:
        None: Saves the plot to the current directory with predefined filename and displays it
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
    
    # Save to current directory with predefined filename
    output_file = "box_plot_area.png"
    plt.savefig(output_file, bbox_inches="tight", dpi=300)
    
    plt.show()
    
    print("Boxplot created successfully!")
    print(f"Data contains {len(df)} cells across DGGS types: {df['dggs_type'].unique()}")
    print(f"Resolution range: {df['resolution'].min()}-{df['resolution'].max()}")
    
    # Print some summary statistics
    print("\nSummary statistics by DGGS type:")
    summary = df.groupby('dggs_type')[y_column].agg(['count', 'mean', 'std', 'min', 'max'])
    print(summary)


def dggsboxplot_cli():
    """
    Command-line interface for creating DGGS boxplots from inspection data.
    
    CLI options:
      --input: Input parquet file path (required)
      --y-column: Column name to plot on y-axis (default: norm_area)
      --y-min: Minimum y-axis value (default: 0.5)
      --y-max: Maximum y-axis value (default: 1.3)
    """
    
    parser = argparse.ArgumentParser(description="Create boxplots from DGGS inspection data")
    parser.add_argument('-input','--input', type=str, required=True,
                       help='Input parquet file path containing DGGS inspection data')
    parser.add_argument('-y','--y-column', type=str, default="norm_area",
                       help='Column name to plot on y-axis (default: norm_area)')
    parser.add_argument('-ymin','--ymin', type=float, default=0.5,
                       help='Minimum y-axis value (default: 0.5)')
    parser.add_argument('-ymax','--ymax', type=float, default=1.3,
                       help='Maximum y-axis value (default: 1.3)')
    
    args = parser.parse_args()
    
    try:
        dggsboxplot(
            parquet_file=args.input,
            y_column=args.y_column,
            y_lim=(args.ymin, args.ymax)
        )
    except Exception as e:
        print(f"Error: {e}")
        return None


def dggs_dggridinspect() -> gpd.GeoDataFrame:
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
                # For dggridinspect, pass parameters in correct order: dggrid_instance, dggs_type, resolution
                gdf = config['inspect_func'](dggrid_instance, config['dggs_type'], res)
                    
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


def dggs_dggridinspect_cli():
    """
    Command-line interface for multi-DGGS cell inspection using DGGS_INSPECT configuration.
    """
    
    parser = argparse.ArgumentParser(description="Multi-DGGS inspection tool using DGGS_INSPECT configuration")
    
    args = parser.parse_args()
    
    try:
        result = dggs_dggridinspect()
        print(f"Generated inspection data for {len(result)} cells across multiple DGGS types")
        print(f"DGGS types included: {result['dggs_type'].unique()}")
        print(f"Resolution range: {result['resolution'].min()}-{result['resolution'].max()}")
        
        # Save to current directory with predefined filename
        output_file = "dggs_dggrid_inspect.parquet"
        print(f"Saving GeoDataFrame to: {output_file}")
        result.to_parquet(output_file, index=False)
        print(f"Successfully saved {len(result)} records to {output_file}")
        
        return result
    except Exception as e:
        print(f"Error: {e}")
        return None


def merge_parquet(parquet1: str, parquet2: str) -> pd.DataFrame:
    """
    Merge two parquet files with the same column structure.
    
    This function reads two parquet files, validates that they have the same column structure,
    and merges them into a single DataFrame. The function handles both regular DataFrames
    and GeoDataFrames automatically. The merged data is saved to the current directory
    with a predefined filename.
    
    Args:
        parquet1 (str): Path to the first parquet file
        parquet2 (str): Path to the second parquet file
    
    Returns:
        pd.DataFrame or gpd.GeoDataFrame: Merged DataFrame containing data from both input files
    
    Raises:
        FileNotFoundError: If either input parquet file doesn't exist
        ValueError: If the parquet files have different column structures
        Exception: For other file reading or merging errors
    """
    
    try:
        # Read the first parquet file
        print(f"Reading first parquet file: {parquet1}")
        try:
            df1 = gpd.read_parquet(parquet1)
        except:
            df1 = pd.read_parquet(parquet1)
        
        # Read the second parquet file
        print(f"Reading second parquet file: {parquet2}")
        try:
            df2 = gpd.read_parquet(parquet2)
        except:
            df2 = pd.read_parquet(parquet2)
        
        # Check if both are GeoDataFrames
        is_geodf1 = isinstance(df1, gpd.GeoDataFrame)
        is_geodf2 = isinstance(df2, gpd.GeoDataFrame)
        
        print(f"File 1: {len(df1)} rows, {len(df1.columns)} columns, {'GeoDataFrame' if is_geodf1 else 'DataFrame'}")
        print(f"File 2: {len(df2)} rows, {len(df2.columns)} columns, {'GeoDataFrame' if is_geodf2 else 'DataFrame'}")
        
        # Validate column structure
        if set(df1.columns) != set(df2.columns):
            missing_in_2 = set(df1.columns) - set(df2.columns)
            missing_in_1 = set(df2.columns) - set(df1.columns)
            raise ValueError(f"Column structure mismatch:\n"
                           f"Columns in file 1 but not in file 2: {missing_in_2}\n"
                           f"Columns in file 2 but not in file 1: {missing_in_1}")
        
        # Ensure column order is the same
        df2 = df2[df1.columns]
        
        # Merge the DataFrames
        print("Merging DataFrames...")
        merged_df = pd.concat([df1, df2], ignore_index=True)
        
        print(f"Merged DataFrame: {len(merged_df)} rows, {len(merged_df.columns)} columns")
        
        # Save to current directory with predefined filename
        output_file = "merged_parquet.parquet"
        print(f"Saving merged data to: {output_file}")
        merged_df.to_parquet(output_file, index=False)
        print(f"Successfully saved merged data to {output_file}")
        
        return merged_df
        
    except FileNotFoundError as e:
        print(f"File not found error: {e}")
        raise
    except ValueError as e:
        print(f"Value error: {e}")
        raise
    except Exception as e:
        print(f"Unexpected error: {e}")
        raise


def merge_parquet_cli():
    """
    Command-line interface for merging two parquet files with the same column structure.
    
    CLI options:
      --parquet1: First parquet file path (required)
      --parquet2: Second parquet file path (required)
    """
    
    parser = argparse.ArgumentParser(description="Merge two parquet files with the same column structure")
    parser.add_argument('-parquet1','--parquet1', type=str, required=True,
                       help='Path to the first parquet file')
    parser.add_argument('-parquet2','--parquet2', type=str, required=True,
                       help='Path to the second parquet file')
    
    args = parser.parse_args()
    
    try:
        result = merge_parquet(
            parquet1=args.parquet1,
            parquet2=args.parquet2
        )
        
        print(f"Total rows: {len(result)}")
        print(f"Columns: {list(result.columns)}")
        
        return result
        
    except Exception as e:
        print(f"Error: {e}")
        return None


if __name__ == "__main__":
    dggsinspect_cli()
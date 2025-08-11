#!/usr/bin/env python3
"""
Example script showing how to plot h3_inspect data by cell_area_norm_log

This script demonstrates various ways to visualize H3 cell area distributions
using the cell_area_norm_log column from h3_inspect function.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from vgrid.stats.h3stats import h3_inspect

def plot_h3_inspect_by_cell_area_norm_log(resolution=3, save_plot=False):
    """
    Plot H3 inspection data colored by cell_area_norm_log
    
    Args:
        resolution (int): H3 resolution (0-15)
        save_plot (bool): Whether to save the plot to file
    """
    
    # Get H3 inspection data
    print(f"Generating H3 grid at resolution {resolution}...")
    h3_gdf = h3_inspect(resolution)
    
    print(f"Generated {len(h3_gdf)} cells")
    print(f"cell_area_norm_log range: {h3_gdf['cell_area_norm_log'].min():.4f} to {h3_gdf['cell_area_norm_log'].max():.4f}")
    
    # Create the plot
    fig, ax = plt.subplots(1, 1, figsize=(12, 8))
    
    # Plot the H3 cells colored by cell_area_norm_log
    plot = h3_gdf.plot(
        column='cell_area_norm_log',
        ax=ax,
        legend=True,
        legend_kwds={
            'label': 'Log Normalized Cell Area',
            'orientation': 'vertical',
            'shrink': 0.8
        },
        cmap='viridis',  # You can change this to other colormaps like 'plasma', 'coolwarm', etc.
        edgecolor='white',
        linewidth=0.5
    )
    
    # Customize the plot
    ax.set_title(f'H3 Grid at Resolution {resolution} - Colored by Log Normalized Cell Area', 
                fontsize=14, fontweight='bold')
    ax.set_xlabel('Longitude')
    ax.set_ylabel('Latitude')
    
    # Add statistics text
    stats_text = f"""
    Resolution: {resolution}
    Total Cells: {len(h3_gdf):,}
    Mean Log Area: {h3_gdf['cell_area_norm_log'].mean():.4f}
    Std Log Area: {h3_gdf['cell_area_norm_log'].std():.4f}
    Min Log Area: {h3_gdf['cell_area_norm_log'].min():.4f}
    Max Log Area: {h3_gdf['cell_area_norm_log'].max():.4f}
    """
    
    # Position text in upper left corner
    ax.text(0.02, 0.98, stats_text, transform=ax.transAxes, 
            verticalalignment='top', fontsize=10,
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    plt.tight_layout()
    
    if save_plot:
        filename = f'h3_inspect_res{resolution}_cell_area_norm_log.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"Plot saved as {filename}")
    
    plt.show()
    
    return h3_gdf

def plot_multiple_resolutions(resolutions=[0, 1, 2, 3], save_plot=False):
    """
    Plot H3 inspection data for multiple resolutions
    
    Args:
        resolutions (list): List of H3 resolutions to plot
        save_plot (bool): Whether to save the plot to file
    """
    
    n_res = len(resolutions)
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    axes = axes.flatten()
    
    for i, res in enumerate(resolutions):
        if i >= 4:  # Limit to 4 subplots
            break
            
        print(f"Processing resolution {res}...")
        h3_gdf = h3_inspect(res)
        
        # Plot the H3 cells colored by cell_area_norm_log
        plot = h3_gdf.plot(
            column='cell_area_norm_log',
            ax=axes[i],
            legend=True,
            legend_kwds={
                'label': 'Log Norm Area',
                'orientation': 'vertical',
                'shrink': 0.6
            },
            cmap='viridis',
            edgecolor='white',
            linewidth=0.3
        )
        
        axes[i].set_title(f'Resolution {res} (n={len(h3_gdf):,})', fontsize=12)
        axes[i].set_xlabel('Longitude')
        axes[i].set_ylabel('Latitude')
    
    # Hide unused subplots
    for i in range(n_res, 4):
        axes[i].set_visible(False)
    
    plt.suptitle('H3 Grids by Resolution - Colored by Log Normalized Cell Area', 
                fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    if save_plot:
        filename = f'h3_inspect_multiple_resolutions.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"Plot saved as {filename}")
    
    plt.show()

def plot_area_distribution(resolution=3, save_plot=False):
    """
    Plot the distribution of cell_area_norm_log values
    
    Args:
        resolution (int): H3 resolution (0-15)
        save_plot (bool): Whether to save the plot to file
    """
    
    h3_gdf = h3_inspect(resolution)
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    
    # Histogram
    ax1.hist(h3_gdf['cell_area_norm_log'], bins=50, alpha=0.7, color='skyblue', edgecolor='black')
    ax1.set_xlabel('Log Normalized Cell Area')
    ax1.set_ylabel('Frequency')
    ax1.set_title(f'Distribution of Log Normalized Cell Areas (Resolution {resolution})')
    ax1.grid(True, alpha=0.3)
    
    # Box plot
    ax2.boxplot(h3_gdf['cell_area_norm_log'], vert=True)
    ax2.set_ylabel('Log Normalized Cell Area')
    ax2.set_title(f'Box Plot of Log Normalized Cell Areas (Resolution {resolution})')
    ax2.grid(True, alpha=0.3)
    
    plt.suptitle(f'H3 Cell Area Distribution Analysis - Resolution {resolution}', 
                fontsize=14, fontweight='bold')
    plt.tight_layout()
    
    if save_plot:
        filename = f'h3_area_distribution_res{resolution}.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"Plot saved as {filename}")
    
    plt.show()
    
    return h3_gdf

def plot_comparison_with_compactness(resolution=3, save_plot=False):
    """
    Plot both cell_area_norm_log and cell_compactness for comparison
    
    Args:
        resolution (int): H3 resolution (0-15)
        save_plot (bool): Whether to save the plot to file
    """
    
    h3_gdf = h3_inspect(resolution)
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
    
    # Plot by cell_area_norm_log
    plot1 = h3_gdf.plot(
        column='cell_area_norm_log',
        ax=ax1,
        legend=True,
        legend_kwds={
            'label': 'Log Normalized Area',
            'orientation': 'vertical',
            'shrink': 0.8
        },
        cmap='viridis',
        edgecolor='white',
        linewidth=0.5
    )
    ax1.set_title(f'Log Normalized Cell Area (Resolution {resolution})')
    ax1.set_xlabel('Longitude')
    ax1.set_ylabel('Latitude')
    
    # Plot by cell_compactness
    plot2 = h3_gdf.plot(
        column='cell_compactness',
        ax=ax2,
        legend=True,
        legend_kwds={
            'label': 'Cell Compactness',
            'orientation': 'vertical',
            'shrink': 0.8
        },
        cmap='plasma',
        edgecolor='white',
        linewidth=0.5
    )
    ax2.set_title(f'Cell Compactness (Resolution {resolution})')
    ax2.set_xlabel('Longitude')
    ax2.set_ylabel('Latitude')
    
    plt.suptitle(f'H3 Grid Comparison - Resolution {resolution}', 
                fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    if save_plot:
        filename = f'h3_comparison_res{resolution}.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"Plot saved as {filename}")
    
    plt.show()
    
    return h3_gdf

if __name__ == "__main__":
    # Example usage
    
    print("=== H3 Inspection Plotting Examples ===\n")
    
    # Example 1: Basic plot by cell_area_norm_log
    print("1. Basic plot by cell_area_norm_log:")
    h3_data = plot_h3_inspect_by_cell_area_norm_log(resolution=3)
    
    # Example 2: Multiple resolutions
    print("\n2. Multiple resolutions comparison:")
    plot_multiple_resolutions(resolutions=[0, 1, 2, 3])
    
    # Example 3: Area distribution analysis
    print("\n3. Area distribution analysis:")
    plot_area_distribution(resolution=3)
    
    # Example 4: Comparison with compactness
    print("\n4. Comparison with compactness:")
    plot_comparison_with_compactness(resolution=3)
    
    print("\n=== All examples completed ===")

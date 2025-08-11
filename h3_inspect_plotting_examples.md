# H3 Inspection - Plotting by cell_area_norm_log

This document provides code examples for plotting H3 grid cells colored by their log-normalized area values using the `h3_inspect` function.

## Basic Setup

```python
# Import required libraries
import matplotlib.pyplot as plt
import numpy as np
from vgrid.stats.h3stats import h3_inspect

# Set up plotting style
plt.style.use('default')
plt.rcParams['figure.figsize'] = (12, 8)
```

## Example 1: Basic Plot by cell_area_norm_log

The `h3_inspect` function returns a GeoDataFrame with several columns including:
- `cell_area_norm`: Cell area normalized by the mean area
- `cell_area_norm_log`: Log of the normalized cell area
- `cell_compactness`: Compactness index of each cell

```python
# Generate H3 inspection data at resolution 3
resolution = 3
h3_gdf = h3_inspect(resolution)

print(f"Generated {len(h3_gdf)} H3 cells at resolution {resolution}")
print(f"\nColumns available: {list(h3_gdf.columns)}")
print(f"\ncell_area_norm_log statistics:")
print(f"  Min: {h3_gdf['cell_area_norm_log'].min():.4f}")
print(f"  Max: {h3_gdf['cell_area_norm_log'].max():.4f}")
print(f"  Mean: {h3_gdf['cell_area_norm_log'].mean():.4f}")
print(f"  Std: {h3_gdf['cell_area_norm_log'].std():.4f}")

# Create a basic plot colored by cell_area_norm_log
fig, ax = plt.subplots(1, 1, figsize=(12, 8))

# Plot H3 cells colored by cell_area_norm_log
plot = h3_gdf.plot(
    column='cell_area_norm_log',
    ax=ax,
    legend=True,
    legend_kwds={
        'label': 'Log Normalized Cell Area',
        'orientation': 'vertical',
        'shrink': 0.8
    },
    cmap='viridis',
    edgecolor='white',
    linewidth=0.5
)

# Customize the plot
ax.set_title(f'H3 Grid at Resolution {resolution} - Colored by Log Normalized Cell Area', 
            fontsize=14, fontweight='bold')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')

plt.tight_layout()
plt.show()
```

## Example 2: Multiple Resolutions Comparison

Compare how cell area distributions vary across different H3 resolutions.

```python
# Plot multiple resolutions
resolutions = [0, 1, 2, 3]
fig, axes = plt.subplots(2, 2, figsize=(16, 12))
axes = axes.flatten()

for i, res in enumerate(resolutions):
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

plt.suptitle('H3 Grids by Resolution - Colored by Log Normalized Cell Area', 
            fontsize=16, fontweight='bold')
plt.tight_layout()
plt.show()
```

## Example 3: Area Distribution Analysis

Analyze the statistical distribution of cell_area_norm_log values.

```python
# Get data for analysis
h3_gdf = h3_inspect(3)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))

# Histogram
ax1.hist(h3_gdf['cell_area_norm_log'], bins=50, alpha=0.7, color='skyblue', edgecolor='black')
ax1.set_xlabel('Log Normalized Cell Area')
ax1.set_ylabel('Frequency')
ax1.set_title(f'Distribution of Log Normalized Cell Areas (Resolution 3)')
ax1.grid(True, alpha=0.3)

# Box plot
ax2.boxplot(h3_gdf['cell_area_norm_log'], vert=True)
ax2.set_ylabel('Log Normalized Cell Area')
ax2.set_title(f'Box Plot of Log Normalized Cell Areas (Resolution 3)')
ax2.grid(True, alpha=0.3)

plt.suptitle('H3 Cell Area Distribution Analysis - Resolution 3', 
            fontsize=14, fontweight='bold')
plt.tight_layout()
plt.show()
```

## Example 4: Comparison with Cell Compactness

Compare the log-normalized area with cell compactness to see how they relate.

```python
# Plot comparison
h3_gdf = h3_inspect(3)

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
ax1.set_title('Log Normalized Cell Area (Resolution 3)')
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
ax2.set_title('Cell Compactness (Resolution 3)')
ax2.set_xlabel('Longitude')
ax2.set_ylabel('Latitude')

plt.suptitle('H3 Grid Comparison - Resolution 3', 
            fontsize=16, fontweight='bold')
plt.tight_layout()
plt.show()
```

## Example 5: Correlation Analysis

Check if there's a correlation between log-normalized area and compactness.

```python
# Scatter plot to show correlation
fig, ax = plt.subplots(1, 1, figsize=(10, 8))

scatter = ax.scatter(h3_gdf['cell_area_norm_log'], h3_gdf['cell_compactness'], 
                    alpha=0.6, s=20, c=h3_gdf['cell_area_norm_log'], cmap='viridis')

ax.set_xlabel('Log Normalized Cell Area')
ax.set_ylabel('Cell Compactness')
ax.set_title('Correlation: Log Normalized Area vs Cell Compactness')
ax.grid(True, alpha=0.3)

# Add correlation coefficient
correlation = h3_gdf['cell_area_norm_log'].corr(h3_gdf['cell_compactness'])
ax.text(0.05, 0.95, f'Correlation: {correlation:.4f}', 
        transform=ax.transAxes, fontsize=12,
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

plt.colorbar(scatter, label='Log Normalized Area')
plt.tight_layout()
plt.show()
```

## Example 6: Different Colormaps

Try different colormaps to see which works best for your visualization needs.

```python
# Try different colormaps
colormaps = ['viridis', 'plasma', 'coolwarm', 'RdYlBu', 'Spectral']
fig, axes = plt.subplots(2, 3, figsize=(18, 12))
axes = axes.flatten()

for i, cmap in enumerate(colormaps):
    if i < len(colormaps):
        plot = h3_gdf.plot(
            column='cell_area_norm_log',
            ax=axes[i],
            legend=True,
            legend_kwds={
                'label': 'Log Norm Area',
                'orientation': 'vertical',
                'shrink': 0.6
            },
            cmap=cmap,
            edgecolor='white',
            linewidth=0.3
        )
        axes[i].set_title(f'Colormap: {cmap}', fontsize=12)
        axes[i].set_xlabel('Longitude')
        axes[i].set_ylabel('Latitude')
    else:
        axes[i].set_visible(False)

plt.suptitle('H3 Grid with Different Colormaps - cell_area_norm_log', 
            fontsize=16, fontweight='bold')
plt.tight_layout()
plt.show()
```

## CLI Usage

You can also use the CLI tool to inspect H3 data:

```bash
# Basic inspection
h3inspect -r 3

# This will print the GeoDataFrame with all columns including cell_area_norm_log
```

## Key Points

1. **cell_area_norm_log**: This is the natural logarithm of the cell area normalized by the mean area. It helps visualize area variations on a log scale.

2. **Interpretation**: 
   - Values close to 0 indicate cells with areas close to the mean
   - Positive values indicate cells larger than the mean
   - Negative values indicate cells smaller than the mean

3. **Visualization**: The log scale makes it easier to see relative differences in cell areas, especially when there are large variations.

4. **Colormaps**: Choose colormaps that work well with your data:
   - `viridis`: Good for sequential data, colorblind-friendly
   - `plasma`: Alternative sequential colormap
   - `coolwarm`: Good for diverging data (positive/negative values)
   - `RdYlBu`: Another diverging colormap

5. **Resolution Considerations**: Lower resolutions (0-3) show global patterns, while higher resolutions (4+) show more detailed local variations.

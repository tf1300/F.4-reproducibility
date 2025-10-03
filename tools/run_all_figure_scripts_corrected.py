
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import beta
import sys
sys.path.append('.')
from thesis_visualizations import run_monte_carlo_summary

# Set font to Times New Roman
plt.rcParams['font.family'] = 'Times New Roman'

# Generate margins data
_, _, margins = run_monte_carlo_summary()

## Fix for Figure 4.5 (Transform Margins)

# Data
transforms = ['Clean', 'MP3-320', 'MP3-128', 'Noise', 'EQ ±6dB', 
              'Baseline Mixture', 'Operational Adversarial', 'Pure Tempo (boundary)']
margins_fig4_5 = [3.01, 2.95, 2.89, 2.83, 2.83, 2.67, 1.66, 0.00]
colors = ['#2d7f2d', '#2d7f2d', '#2d7f2d', '#2d7f2d', '#2d7f2d', '#2d7f2d', '#ffd700', 'white']
hatches = ['', '', '', '', '', '///', '', '']

fig, ax = plt.subplots(figsize=(10, 6))

# Create bars
bars = ax.barh(transforms, margins_fig4_5, color=colors, edgecolor='black', linewidth=1.5)

# Add hatching to baseline
bars[5].set_hatch('///')

# Add margin labels INSIDE bars (left-aligned) for >2×, outside for <2×
for i, (transform, margin) in enumerate(zip(transforms, margins_fig4_5)):
    if margin > 2.0:
        ax.text(0.1, i, f'{margin:.2f}×', va='center', ha='left', 
                fontsize=11, fontweight='bold', color='white')
    elif margin > 0:
        ax.text(margin + 0.05, i, f'{margin:.2f}×', va='center', ha='left',
                fontsize=11, fontweight='bold')
    else:
        ax.text(0.05, i, f'{margin:.2f}×', va='center', ha='left',
                fontsize=11, fontweight='bold')

# Threshold lines
ax.axvline(1.0, color='black', linestyle='--', linewidth=2, label='Compliance Threshold (1.0×)')
ax.axvline(2.0, color='blue', linestyle='--', linewidth=2, label='Design Target (2.0×)')

# Formatting
ax.set_xlabel('Safety Margin (p/p*)', fontsize=13, fontweight='bold')
ax.set_ylabel('Transform', fontsize=13, fontweight='bold')
ax.set_title('Transform-Specific Safety Margins', fontsize=15, fontweight='bold')
ax.set_xlim(0, 3.3)  # Extended to prevent clipping
ax.grid(axis='x', alpha=0.3, linestyle=':', linewidth=0.5)
ax.set_axisbelow(True)

# Legend in upper-right with white background
ax.legend(loc='upper right', frameon=True, fancybox=True, shadow=True, 
          fontsize=10, facecolor='white', edgecolor='black', framealpha=0.95)

plt.tight_layout()
plt.savefig('generated_figures_v5/figure_4_5_corrected.png', dpi=300, bbox_inches='tight')
# plt.show()

## Fix for Figure 4.3 (IC Distribution)

# Beta(2,8) in [0,1] space
ic_normalized = np.linspace(0, 1, 1000)
pdf_normalized = beta.pdf(ic_normalized, 2, 8)

# Scale to [0,4%] for plotting
ic_values = ic_normalized * 4  # X-axis in percentage points

fig, ax = plt.subplots(figsize=(10, 6))

# Plot distribution
ax.fill_between(ic_values, pdf_normalized, alpha=0.6, color='#4472C4', 
                edgecolor='navy', linewidth=2)
ax.plot(ic_values, pdf_normalized, color='navy', linewidth=2.5)

# Threshold lines
ax.axvline(3.21, color='#2d7f2d', linestyle='--', linewidth=3, 
           label='Baseline Threshold (p=0.8875): 3.21%')
ax.axvline(1.99, color='#ff8c00', linestyle='--', linewidth=3, 
           label='Tempo Threshold (p=0.55): 1.99%')

# Calculate actual compliance percentages
baseline_compliance = beta.cdf(3.21/4, 2, 8) * 100  # Should be ~100%
tempo_compliance = beta.cdf(1.99/4, 2, 8) * 100      # Should be ~98%

# Annotations
ax.text(0.5, 0.9, f'Baseline Compliance:\n{baseline_compliance:.1f}% of firms',
        bbox=dict(boxstyle='round,pad=0.5', facecolor='lightgreen', 
                  edgecolor='black', alpha=0.9),
        fontsize=11, fontweight='bold', ha='center')

ax.text(2.9, 0.6, f'Tempo-stressed Compliance:\n{tempo_compliance:.1f}% of firms',
        bbox=dict(boxstyle='round,pad=0.5', facecolor='lightyellow', 
                  edgecolor='black', alpha=0.9),
        fontsize=11, fontweight='bold', ha='center')

# Formatting
ax.set_xlabel('Implementation Cost (IC%)', fontsize=13, fontweight='bold')
ax.set_ylabel('Probability Density', fontsize=13, fontweight='bold')
ax.set_title('Distribution of Implementation Costs Across Firms\nwith Compliance Thresholds',
             fontsize=15, fontweight='bold')
ax.set_xlim(0, 4)
ax.set_ylim(0, max(pdf_normalized) * 1.1)  # Auto-scale y-axis
ax.grid(axis='both', alpha=0.3, linestyle=':', linewidth=0.5)
ax.set_axisbelow(True)

# Legend
ax.legend(loc='upper right', frameon=True, fancybox=True, shadow=True,
          fontsize=10, facecolor='white', edgecolor='black', framealpha=0.95)

plt.tight_layout()
plt.savefig('generated_figures_v5/figure_4_3_final.png', dpi=300, bbox_inches='tight')
# plt.show()

## Fix for Figure 4.1 (Heatmap) - Color-blind Safe Version

# Create compliance decision grid
p_values = np.linspace(0.1, 1.0, 100)
ic_values = np.linspace(0.1, 4.0, 100)
P, IC = np.meshgrid(p_values, ic_values)

# Parameters
tau = 0.04
mu_eff = 0.904
b = 1.0

# Compliance decision (1 = comply, 0 = don\'t comply)
p_star = IC / (tau * mu_eff * b)
compliance = (P >= p_star).astype(float)

fig, ax = plt.subplots(figsize=(10, 8))

# Use blue-orange diverging colormap (color-blind safe)
cmap = plt.cm.RdYlGn  # Keep this since green/red is standard, or use:
# from matplotlib.colors import LinearSegmentedColormap
# colors = ['#d73027', '#fee090', '#1a9850']  # Red-Yellow-Green
# cmap = LinearSegmentedColormap.from_list('compliance', colors)

im = ax.contourf(P, IC, compliance, levels=[0, 0.5, 1.0], 
                 cmap=cmap, alpha=0.8)

# Current operating point
ax.axvline(0.8875, color='green', linewidth=3, linestyle='-', label='Current p = 0.887')
ax.axhline(1.2, color='blue', linewidth=3, linestyle='--', label='Baseline IC% = 1.2%')
ax.plot(0.8875, 1.2, 'ko', markersize=12, markeredgewidth=2, markerfacecolor='yellow')

# Threshold boundary
p_boundary = np.linspace(0.1, 1.0, 100)
ic_boundary = p_boundary * tau * mu_eff * b
ax.plot(p_boundary, ic_boundary, 'r--', linewidth=2.5, label='Threshold p* = 0.332')

# Formatting
ax.set_xlabel('Detection Probability (p)', fontsize=13, fontweight='bold')
ax.set_ylabel('Implementation Cost (IC%)', fontsize=13, fontweight='bold')
ax.set_title('Compliance Decision Space: Detection vs. Implementation Cost\n(τ=4%, μ_eff=0.904)',
             fontsize=15, fontweight='bold')
ax.set_xlim(0.1, 1.0)
ax.set_ylim(0.1, 4.0)
ax.grid(True, alpha=0.3, linestyle=':', linewidth=0.5)
ax.set_axisbelow(True)

# Legend
ax.legend(loc='upper right', frameon=True, fancybox=True, shadow=True,
          fontsize=10, facecolor='white', edgecolor='black', framealpha=0.95)

# Add text annotations
ax.text(0.7, 3.5, 'NON-COMPLIANCE\nZONE', fontsize=12, fontweight='bold',
        ha='center', color='darkred', bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
ax.text(0.7, 0.5, 'COMPLIANCE\nZONE', fontsize=12, fontweight='bold',
        ha='center', color='darkgreen', bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

plt.tight_layout()
plt.savefig('generated_figures_v5/figure_4_1_corrected.png', dpi=300, bbox_inches='tight')
# plt.show()

## Fix for Figure 4.2 (Monte Carlo) - Extended X-axis

fig, ax = plt.subplots(figsize=(10, 6))

# Histogram
ax.hist(margins, bins=55, color='#4472C4', edgecolor='black', alpha=0.7)

# Threshold lines
ax.axvline(1.0, color='red', linestyle='--', linewidth=3, label='Compliance Threshold (Margin=1)')
ax.axvline(2.67, color='green', linestyle='-', linewidth=3, label='Baseline Margin (2.67×)')

# Formatting
ax.set_xlabel('Safety Margin (p/p*)', fontsize=13, fontweight='bold')
ax.set_ylabel('Frequency', fontsize=13, fontweight='bold')
ax.set_title('Distribution of Safety Margins\nMonte Carlo Simulation (N=10000)',
             fontsize=15, fontweight='bold')
ax.set_xlim(0, 12)  # Extended to show spike fully
ax.grid(axis='y', alpha=0.3, linestyle=':', linewidth=0.5)
ax.set_axisbelow(True)

# Add more ticks to the x-axis
ax.set_xticks(np.arange(0, 12, 1))
ax.set_xticks(np.arange(0, 11.5, 0.5), minor=True)

# Legend
ax.legend(loc='upper right', frameon=True, fancybox=True, shadow=True,
          fontsize=11, facecolor='white', edgecolor='black', framealpha=0.95)

plt.tight_layout()
plt.savefig('generated_figures_v5/figure_4_2_corrected.png', dpi=300, bbox_inches='tight')
# plt.show()

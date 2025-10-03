
import matplotlib.pyplot as plt
import numpy as np
import sys
sys.path.append('.')
from thesis_visualizations import run_monte_carlo_summary

# Your Monte Carlo margin data
_, _, margins = run_monte_carlo_summary()
margins = np.array(margins)

# Separate continuous from spike
continuous_mask = margins < 9.5
spike_mask = margins >= 9.5

margins_continuous = margins[continuous_mask]
margins_spike = margins[spike_mask]
spike_count = len(margins_spike)

fig, ax = plt.subplots(figsize=(10, 6))

# Continuous distribution: bins from 0 to 10 (no gap)
ax.hist(margins_continuous, bins=60, range=(0, 10), 
        color='#4472C4', edgecolor='black', alpha=0.7, 
        label=f'Continuous distribution (n={len(margins_continuous)})')

# Spike at exactly 10 (no gap before it)
if spike_count > 0:
    # Place spike bar at x=10 with small width so it touches the histogram
    ax.bar(10.0, spike_count, width=0.2, color='#ff6b6b', 
           edgecolor='black', linewidth=1.5, alpha=0.9,
           label=f'Boundary spike (n={spike_count}, {spike_count/100:.1f}%)')

# Threshold lines
ax.axvline(1.0, color='red', linestyle='--', linewidth=3, 
           label='Compliance Threshold (1.0×)', zorder=5)
ax.axvline(2.67, color='green', linestyle='-', linewidth=3, 
           label='Baseline Margin (2.67×)', zorder=5)

# Formatting
ax.set_xlabel('Safety Margin (p/p*)', fontsize=13, fontweight='bold')
ax.set_ylabel('Frequency', fontsize=13, fontweight='bold')
ax.set_title('Distribution of Safety Margins\nMonte Carlo Simulation (N=10,000)',
             fontsize=15, fontweight='bold')
ax.set_xlim(0, 10.5)  # End at 10.5, not 11
ax.grid(axis='y', alpha=0.3, linestyle=':', linewidth=0.5)
ax.set_axisbelow(True)

ax.set_xticks(np.arange(0, 11, 1))
ax.set_xticks(np.arange(0, 10.5, 0.5), minor=True)

# Legend
ax.legend(loc='upper left', frameon=True, fancybox=True, shadow=True,
          fontsize=10, facecolor='white', edgecolor='black', framealpha=0.95)

# Annotation on spike explaining boundary condition
if spike_count > 0:
    ax.annotate(f'{spike_count/10000*100:.1f}% hit\nparameter bounds',
                xy=(10.0, spike_count), xytext=(9.0, spike_count * 1.2),
                fontsize=9, ha='center',
                bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.7),
                arrowprops=dict(arrowstyle='->', lw=1.5))

plt.tight_layout()
plt.savefig('generated_figures_v7/figure_4_2_final.png', dpi=300, bbox_inches='tight')
# plt.show()

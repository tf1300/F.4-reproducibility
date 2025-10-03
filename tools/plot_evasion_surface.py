import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Load your robustness results
df = pd.read_csv('artifacts/robustness.csv')

# Create evasion surface plot
plt.figure(figsize=(12, 8))

# Color code: green=robust, orange=vulnerable, red=broken
colors = []
for recall in df['recall']:
    if recall > 0.9:
        colors.append('green')
    elif recall > 0.5:
        colors.append('orange') 
    else:
        colors.append('red')

# Create bar plot
bars = plt.bar(range(len(df)), df['recall'], color=colors, alpha=0.7, edgecolor='black')

# Customize plot
plt.title('AI Music Watermark Evasion Surface\n(Critical Tempo Vulnerability Exposed)', fontsize=16, fontweight='bold')
plt.ylabel('Detection Recall Rate', fontsize=14)
plt.xlabel('Audio Transformation Type', fontsize=14)

# Set x-axis labels
transform_labels = [f"{row['transform']}\n{row['param']}" for _, row in df.iterrows()]
plt.xticks(range(len(df)), transform_labels, rotation=45, ha='right')

# Add threshold lines
plt.axhline(y=0.9, color='blue', linestyle='--', alpha=0.7, label='Target Threshold (90%)')
plt.axhline(y=0.5, color='orange', linestyle='--', alpha=0.7, label='Vulnerability Threshold (50%)')

# Add value labels on bars
for i, (bar, recall) in enumerate(zip(bars, df['recall'])):
    plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02, 
             f'{recall:.1%}', ha='center', va='bottom', fontweight='bold')

# Add critical vulnerability annotation
tempo_indices = [i for i, transform in enumerate(df['transform']) if 'tempo' in transform.lower()]
if tempo_indices:
    plt.annotate('CRITICAL EVASION\nSURFACE', 
                xy=(tempo_indices[0], 0.1),
                xytext=(tempo_indices[0]-1, 0.6),
                arrowprops=dict(arrowstyle='->', color='red', lw=2),
                fontsize=12, fontweight='bold', color='red',
                bbox=dict(boxstyle="round,pad=0.3", facecolor='yellow', alpha=0.7))

plt.legend(loc='upper right')
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig('docs/figs/evasion_surface.png', dpi=300, bbox_inches='tight')
print("✅ Evasion surface plot saved to docs/figs/evasion_surface.png")

# Also create a summary table
print("\n📊 ROBUSTNESS SUMMARY:")
print("=" * 50)
for _, row in df.iterrows():
    status = "🟢 ROBUST" if row['recall'] > 0.9 else "🔴 VULNERABLE" if row['recall'] < 0.5 else "🟡 DEGRADED"
    print(f"{row['transform']} ({row['param']}): {row['recall']:.1%} {status}")

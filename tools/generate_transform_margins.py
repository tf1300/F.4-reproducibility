
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

def generate_transform_margins():
    """Generate a horizontal bar chart of transform-specific safety margins."""

    # Read the robustness data
    df = pd.read_csv('artifacts/robustness.csv')

    # Calculate p_star
    ic_pct = 0.012
    tau = 0.04
    mu_eff = 0.904
    p_star = ic_pct / (tau * mu_eff)

    # Calculate safety margin for each transform
    df['safety_margin'] = df['recall'] / p_star

    # Create the horizontal bar chart
    plt.figure(figsize=(10, 6))
    bars = plt.barh(df['transform'], df['safety_margin'])

    # Add labels and title
    plt.xlabel('Safety Margin (p/p*)')
    plt.ylabel('Transform')
    plt.title('Transform-Specific Safety Margins')

    # Add value labels to the bars
    for bar in bars:
        plt.text(bar.get_width() + 0.1, bar.get_y() + bar.get_height()/2,
                 f'{bar.get_width():.2f}x',
                 va='center')

    # Save the figure
    plt.tight_layout()
    plt.savefig('generated_figures/transform_specific_margins.png', dpi=300)
    print("Saved: generated_figures/transform_specific_margins.png")

if __name__ == "__main__":
    generate_transform_margins()

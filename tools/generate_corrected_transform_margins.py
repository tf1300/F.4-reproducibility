
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

def generate_corrected_transform_margins():
    """Generate a corrected horizontal bar chart of transform-specific safety margins."""

    # Data provided by the user
    data = {
        'transform': [
            'Pure Tempo (boundary)',
            'Operational Adversarial',
            'EQ ±6dB',
            'Noise',
            'MP3-128',
            'MP3-320',
            'Clean',
            'Baseline Mixture'
        ],
        'recall': [0.0, 0.55, 0.94, 0.94, 0.96, 0.98, 1.0, 0.8875],
        'margin': [0.00, 1.66, 2.83, 2.83, 2.89, 2.95, 3.01, 2.67]
    }
    df = pd.DataFrame(data)
    df = df.sort_values(by='margin', ascending=True)

    # Create the horizontal bar chart
    plt.figure(figsize=(12, 8))
    bars = plt.barh(df['transform'], df['margin'])

    # Add color gradient
    for bar in bars:
        if bar.get_width() < 1.5:
            bar.set_color('red')
        elif 1.5 <= bar.get_width() < 2:
            bar.set_color('yellow')
        else:
            bar.set_color('green')

    # Make the "Baseline Mixture" bar bold and a different color
    for bar, transform in zip(bars, df['transform']):
        if transform == 'Baseline Mixture':
            bar.set_hatch('//')
            bar.set_edgecolor('black')

    # Add vertical lines
    plt.axvline(x=1.0, color='black', linestyle='--', label='Compliance Threshold (1.0x)')
    plt.axvline(x=2.0, color='blue', linestyle='--', label='Design Target (2.0x)')

    # Add labels and title
    plt.xlabel('Safety Margin (p/p*)')
    plt.ylabel('Transform')
    plt.title('Transform-Specific Safety Margins')

    # Add value labels to the bars
    for bar in bars:
        plt.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height()/2,
                 f'{bar.get_width():.2f}x',
                 va='center')

    plt.legend()
    plt.tight_layout()
    plt.savefig('generated_figures/corrected_transform_specific_margins.png', dpi=300)
    print("Saved: generated_figures/corrected_transform_specific_margins.png")

if __name__ == "__main__":
    generate_corrected_transform_margins()

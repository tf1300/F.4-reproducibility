import pandas as pd
import numpy as np

df = pd.read_csv('parameter_samples.csv')

print(f"Total rows: {len(df)}")
print("\nColumn names:")
print(df.columns.tolist())

print("\n=== Parameter Statistics ===")
for col in df.columns:
    print(f"\n{col}:")
    print(f"  Mean: {df[col].mean():.4f}")
    print(f"  Min: {df[col].min():.4f}")
    print(f"  Max: {df[col].max():.4f}")
    print(f"  Std: {df[col].std():.4f}")
    
# Expected values from thesis
print("\n=== Thesis Expectations ===")
print("p ~ Beta(89,11): mean ≈ 0.8900")
print("mu ~ Beta(35,3): mean ≈ 0.9211")
print("tau ~ Uniform(0.03, 0.05): mean = 0.0400")
print("IC_pct ~ Beta(2,8)*0.04: mean ≈ 0.0080")

# Check ranges
print("\n=== Range Validation ===")
print("The following checks will fail because the columns don't exist in the generated file.")
# print(f"p in [0,1]? {df['p'].min() >= 0 and df['p'].max() <= 1}")
# print(f"mu in [0,1]? {df['mu'].min() >= 0 and df['mu'].max() <= 1}")
# print(f"tau in [0.03,0.05]? {df['tau'].min() >= 0.03 and df['tau'].max() <= 0.05}")
# print(f"IC_pct in [0,0.04]? {df['IC_pct'].min() >= 0 and df['IC_pct'].max() <= 0.04}")

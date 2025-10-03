import pandas as pd
import numpy as np
import json

print("=" * 60)
print("THESIS REPLICATION OUTPUT VERIFICATION")
print("=" * 60)

# 1. Check compliance_distribution.csv
print("\n1. COMPLIANCE DISTRIBUTION")
print("-" * 60)
try:
    comp_df = pd.read_csv('compliance_distribution.csv')
    print(f"✓ Rows: {len(comp_df)}")
    # The column is named 'clean_compliance_dominates' not 'compliant'
    compliance_rate = comp_df.iloc[:, 1].mean()
    print(f"✓ Compliance rate: {compliance_rate:.4f} ({compliance_rate*100:.2f}%)")
    
    expected = 0.973
    diff = abs(compliance_rate - expected)
    status = "✓ PASS" if diff < 0.005 else "✗ FAIL"
    print(f"{status} Difference from thesis (97.3%): {diff*100:.3f}%")
except Exception as e:
    print(f"✗ ERROR: {e}")

# 2. Check parameter_samples.csv
print("\n2. PARAMETER SAMPLES")
print("-" * 60)
try:
    param_df = pd.read_csv('parameter_samples.csv')
    print(f"✓ Rows: {len(param_df)}")
    print(f"✓ Columns: {param_df.columns.tolist()}")
    
    expected_means = {
        'p': 0.89,
        'mu': 0.92,
        'tau': 0.04,
        'IC_pct': 0.008
    }
    
    print("\nParameter Statistics:")
    for col, expected in expected_means.items():
        if col in param_df.columns:
            actual = param_df[col].mean()
            diff = abs(actual - expected)
            status = "✓" if diff < 0.01 else "✗"
            print(f"{status} {col}: {actual:.4f} (expected ~{expected:.4f}, diff={diff:.4f})")
        else:
            print(f"✗ {col}: MISSING COLUMN")
            
except Exception as e:
    print(f"✗ ERROR: {e}")

# 3. Check summary_stats.json
print("\n3. SUMMARY STATISTICS")
print("-" * 60)
try:
    with open('summary_stats.json', 'r') as f:
        stats = json.load(f)
    
    print("Contents:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    if 'compliance_rate_clean' in stats:
        rate = stats['compliance_rate_clean']
        diff = abs(rate - 0.973)
        status = "✓ PASS" if diff < 0.005 else "✗ FAIL"
        print(f"\n{status} Compliance rate validation: {diff*100:.3f}% difference from thesis")
    else:
        print("\n✗ MISSING compliance_rate_clean field")
        
except Exception as e:
    print(f"✗ ERROR: {e}")

print("\n" + "=" * 60)
print("VERIFICATION COMPLETE")
print("=" * 60)


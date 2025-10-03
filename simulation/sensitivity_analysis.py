import pandas as pd
import numpy as np

def run_sensitivity_analysis(baseline_params: dict) -> pd.DataFrame:
    """
    Test how ±10% changes in each parameter affect compliance threshold.
    """
    results = []
    
    # Baseline calculation
    p_star_base = baseline_params['ic_pct'] / (
        baseline_params['tau'] * baseline_params['mu'] * baseline_params['pi']
    )
    
    # Test each parameter
    for param_name in ['p', 'mu', 'tau', 'ic_pct', 'pi']:
        for delta in [-0.10, 0.10]:  # ±10%
            # Create modified parameters
            modified = baseline_params.copy()
            modified[param_name] *= (1 + delta)
            
            # Recalculate threshold
            p_star_new = modified['ic_pct'] / (
                modified['tau'] * modified['mu'] * modified['pi']
            )
            
            # Calculate safety margin
            safety_margin = modified['p'] / p_star_new if p_star_new > 0 else np.inf
            
            results.append({
                'parameter': param_name,
                'change': f"{delta:+.0%}",
                'original_value': baseline_params[param_name],
                'new_value': modified[param_name],
                'p_star': p_star_new,
                'complies': modified['p'] >= p_star_new,
                'safety_margin': safety_margin,
                'margin_change': safety_margin - (baseline_params['p']/p_star_base)
            })
    
    df = pd.DataFrame(results)
    
    print("\nH2: Parameter Uncertainty (Sensitivity Analysis)")
    print("=================================================")
    for param in ['p', 'mu', 'tau', 'ic_pct', 'pi']:
        subset = df[df['parameter'] == param]
        print(f"\n{param.upper()}:")
        for _, row in subset.iterrows():
            print(f"  {row['change']:>4}: p* = {row['p_star']:.4f}, Complies = {row['complies']}, Safety Margin = {row['safety_margin']:.2f}×")
    print("=================================================")

    return df

if __name__ == '__main__':
    baseline = {
        'p': 0.8875,
        'mu': 0.913,
        'pi': 0.99,
        'tau': 0.04,
        'ic_pct': 0.012
    }
    sensitivity_df = run_sensitivity_analysis(baseline)
    sensitivity_df.to_csv('sensitivity_analysis.csv', index=False)

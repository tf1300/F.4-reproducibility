import numpy as np
import pandas as pd
from parameter_priors import (
    get_detection_samples,
    get_credibility_samples,
    get_cost_samples,
    get_penalty_samples,
)

def run_monte_carlo_simulation(n_iterations=10000):
    """
    Runs the H2 (Parameter Uncertainty) Monte Carlo simulation.
    Samples all four parameters to test the robustness of the compliance decision.
    """
    # Sample all four parameters
    p_samples = get_detection_samples(size=n_iterations)
    mu_samples = get_credibility_samples(size=n_iterations)
    tau_samples = get_penalty_samples(size=n_iterations)
    ic_pct_samples = get_cost_samples(size=n_iterations)

    # Set fixed parameters
    pi = 0.99  # precision
    b = 1.0    # revenue exposure

    # Calculate mu_eff and p_star for each iteration
    mu_eff_samples = mu_samples * pi
    p_star_samples = ic_pct_samples / (tau_samples * mu_eff_samples * b)

    # Determine compliance for each iteration
    compliant = p_samples >= p_star_samples

    # Create a results DataFrame
    results_df = pd.DataFrame({
        'p': p_samples,
        'mu': mu_samples,
        'tau': tau_samples,
        'IC_pct': ic_pct_samples,
        'mu_eff': mu_eff_samples,
        'p_star': p_star_samples,
        'compliant': compliant.astype(int),
    })

    # Calculate and print the overall compliance rate
    compliance_rate = results_df['compliant'].mean()
    
    print("\nH2: Parameter Uncertainty (Monte Carlo Simulation)")
    print("===================================================")
    print(f"Overall compliance rate across {n_iterations} iterations: {compliance_rate:.4f}")
    print("===================================================")

    return results_df, compliance_rate

if __name__ == '__main__':
    results_df, compliance_rate = run_monte_carlo_simulation(n_iterations=10000)
    results_df.to_csv('monte_carlo_results.csv', index=False)

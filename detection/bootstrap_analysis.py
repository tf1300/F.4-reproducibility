import numpy as np
from typing import Tuple

def bootstrap_confidence_intervals(data: np.ndarray, 
                                  n_bootstrap: int = 1000,
                                  confidence: float = 0.95) -> Tuple[float, float, float]:
    """
    Calculate bootstrap confidence intervals for a given dataset.
    
    Returns: (mean, lower_ci, upper_ci)
    """
    alpha = 1 - confidence
    bootstrap_means = []
    
    for _ in range(n_bootstrap):
        sample = np.random.choice(data, size=len(data), replace=True)
        bootstrap_means.append(np.mean(sample))
    
    lower = np.percentile(bootstrap_means, alpha/2 * 100)
    upper = np.percentile(bootstrap_means, (1 - alpha/2) * 100)
    
    return np.mean(data), lower, upper

def run_bootstrap_analysis():
    """
    Run bootstrap analysis on the project's actual measurements.
    """
    # Detection rates across transforms (from thesis)
    detection_rates = np.array([0.96, 0.94, 0.95, 0.96, 0.55, 0.94, 0.95])
    p_mean, p_lower, p_upper = bootstrap_confidence_intervals(detection_rates)
    
    # Pipeline success (35/36)
    pipeline_success = np.array([1]*35 + [0])
    mu_mean, mu_lower, mu_upper = bootstrap_confidence_intervals(pipeline_success)
    
    # Gas costs (from thesis)
    gas_costs_pct = np.array([0.011, 0.012, 0.013, 0.012, 0.011, 0.012, 0.014, 0.012, 0.011, 0.012])
    ic_mean, ic_lower, ic_upper = bootstrap_confidence_intervals(gas_costs_pct)
    
    print("Bootstrap Confidence Intervals:")
    print("==================================================")
    print(f"Detection p: {p_mean:.4f} [95% CI: {p_lower:.4f}, {p_upper:.4f}]")
    print(f"Credibility μ: {mu_mean:.4f} [95% CI: {mu_lower:.4f}, {mu_upper:.4f}]")
    print(f"IC%: {ic_mean:.4f} [95% CI: {ic_lower:.4f}, {ic_upper:.4f}]")
    
    return {
        'p': (p_mean, p_lower, p_upper),
        'mu': (mu_mean, mu_lower, mu_upper),
        'ic_pct': (ic_mean, ic_lower, ic_upper)
    }

if __name__ == '__main__':
    run_bootstrap_analysis()

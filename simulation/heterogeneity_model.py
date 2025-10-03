import numpy as np
import json
from royalty_game_engine import RoyaltyGameSimulator
from parameter_priors import get_cost_samples

def load_params(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def run_heterogeneity_analysis(params):
    """
    Runs the H3 (Population Heterogeneity) analysis.
    """
    sim = RoyaltyGameSimulator(params)

    p = params["detection_parameters"].get("p_detects", [0.858])[0]
    mu = params['enforcement_parameters']['mu_enforce']
    tau = params["penalty_structure"].get("penalty_rates", [0.04])[0]

    ic_samples = get_cost_samples(size=10000)

    share = sim.heterogeneous_compliance_share(p, mu, tau, ic_samples)
    
    print("H3: Population Heterogeneity Analysis")
    print("======================================")
    print(f"Baseline detection probability (p): {p}")
    print(f"Baseline credibility (μ): {mu}")
    print(f"Baseline penalty rate (τ): {tau}")
    print(f"Compliance share across population with varying IC%: {share:.2%}")
    print("======================================")
    
    return share

if __name__ == '__main__':
    # Note: The path to the config file assumes this script is run from the 'simulation' directory.
    # We will adjust this when we create the final runner scripts.
    params = load_params("../sim/config/model_params.json")
    run_heterogeneity_analysis(params)

def welfare_analysis(p=0.8875, tau=0.04, mu_eff=0.90387, ic_pct=0.012, theta=0.003):
    """
    Welfare analysis with uncompensated harm externality
    """
    # Private decision (ignores externality)
    p_star_private = ic_pct / (tau * mu_eff)
    tau_min_private = ic_pct / (p * mu_eff)
    
    # Social optimum (internalizes externality)
    p_star_social = (ic_pct - theta) / (tau * mu_eff)
    tau_min_social = (ic_pct - theta) / (p * mu_eff)
    
    # Welfare comparison
    welfare_gap = tau_min_private - tau_min_social
    
    print(f"Private threshold: τ* = {tau_min_private:.3%}")
    print(f"Social optimum: τ* = {tau_min_social:.3%}")
    print(f"EU policy (4%) exceeds private threshold by {0.04 - tau_min_private:.2%}")
    
    return {
        'private': tau_min_private,
        'social': tau_min_social,
        'policy_surplus': 0.04 - tau_min_private
    }

if __name__ == "__main__":
    print("Running welfare analysis with default parameters...")
    results = welfare_analysis()
    print("\nReturned dictionary:")
    print(results)

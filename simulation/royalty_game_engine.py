import numpy as np
import pandas as pd
import json
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Tuple, Any, Optional
import logging
import argparse
import os
from scipy.stats import t



# === NEW: governance + decision result ===
@dataclass
class GovernanceTriggers:
    revenue_threshold_eur: float = 50_000_000
    compute_threshold_pf_days: float = 50
    grace_period_days: int = 180
    exposure_threshold_rightsholders: int = 1000

@dataclass
class DecisionResult:
    revenue: float
    ic_pct: float
    penalty_rate: float
    p_detect: float
    p_star: float
    implementation_cost: float
    expected_penalty: float
    decision: str  # "Comply" or "Delay"

class AttackerType:
    """Define different adversary capability levels"""
    def __init__(self, name, available_attacks, technical_skill=1.0, risk_tolerance=0.5):
        self.name = name
        self.available_attacks = available_attacks  # list of attack methods they can use
        self.technical_skill = technical_skill      # 0-1 scale
        self.risk_tolerance = risk_tolerance        # 0-1 scale

def define_attacker_types():
    """Create constrained attacker archetypes based on document analysis"""
    return {
        'basic': AttackerType(
            name='basic',
            available_attacks=['ignore_optout', 'tempo'],
            technical_skill=0.2,
            risk_tolerance=0.3
        ),
        'intermediate': AttackerType(
            name='intermediate', 
            available_attacks=['ignore_optout', 'tempo', 'paraphrasing', 'simple_AI'],
            technical_skill=0.6,
            risk_tolerance=0.5
        ),
        'advanced': AttackerType(
            name='advanced',
            available_attacks=['ignore_optout', 'tempo', 'paraphrasing', 'simple_AI', 'jailbreaking', 'adaptive_attacks'],
            technical_skill=0.9,
            risk_tolerance=0.7
        )
    }

class RoyaltyGameSimulator:
    """Monte Carlo simulation engine for royalty game theory analysis"""
    
    def __init__(self, params: dict, random_seed: int = 42):
        self.params = params
        self.rng = np.random.RandomState(random_seed)
        self.logger = self._setup_logging()
        
    def _setup_logging(self) -> logging.Logger:
        """Configure logging for simulation tracking"""
        logger = logging.getLogger('RoyaltyGameSimulator')
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            
        return logger
    
    def calculate_gas_cost_usd(self, num_sources: int, network: str = 'l2') -> float:
        """Calculate transaction cost in USD based on measured Sepolia data"""
        total_gas = self.params['economic_parameters']['_gas']['base_gas_units'] + (num_sources * self.params['economic_parameters']['_gas']['per_source_gas_units'])
        
        # Base calculation using Sepolia measurements
        gas_cost_eth = total_gas * 20e-9  # 20 gwei in ETH
        gas_cost_usd = gas_cost_eth * 1600  # ETH to USD
        
        if network == 'mainnet':
            return gas_cost_usd
        elif network == 'l2':
            return gas_cost_usd / 10 # self.params.l2_reduction
        else:
            raise ValueError(f"Unknown network: {network}")
    
    def expected_penalty(self, revenue, penalty_rate, p_detect):
        mu = self.params['enforcement_parameters']['mu_enforce']
        pi = self.params['detection_parameters'].get("precision_target", 1.0)
        mu_eff = mu * pi
        return revenue * penalty_rate * p_detect * mu_eff
    
    def compliance_payoff(self, royalty_usd: float, num_sources: int, 
                         network: str = 'l2') -> float:
        """Calculate net payoff for compliance strategy"""
        gas_cost = self.calculate_gas_cost_usd(num_sources, network)
        return royalty_usd - gas_cost
    
    def evasion_payoff(self, royalty_usd: float, detection_prob: float, 
                      penalty_multiplier: float) -> float:
        """Calculate expected payoff for evasion strategy"""
        expected_penalty = self.expected_penalty(royalty_usd, detection_prob, penalty_multiplier)
        evasion_cost = royalty_usd * self.params['penalty_structure']['evasion_cost_percentage']
        return royalty_usd - expected_penalty - evasion_cost
    
    def find_nash_equilibrium(self, royalty_usd: float, penalty_multiplier: float,
                             num_sources: int = 1, network: str = 'l2') -> Dict[str, bool]:
        """Determine Nash equilibrium for given parameters"""
        
        # Calculate payoffs for both scenarios
        compliance_clean = self.compliance_payoff(royalty_usd, num_sources, network)
        compliance_tempo = self.compliance_payoff(royalty_usd, num_sources, network)

        # Bimodal detection
        # Map to Beta distributions for Monte Carlo
        p_tempo = self.rng.beta(a=55, b=45) # Centers around 0.55
        p_clean = self.rng.beta(a=99, b=1)   # Centers around 0.99
        
        evasion_clean = self.evasion_payoff(royalty_usd, p_clean, penalty_multiplier)
        evasion_tempo = self.evasion_payoff(royalty_usd, p_tempo, penalty_multiplier)
        
        return {
            'clean_compliance_dominates': compliance_clean > evasion_clean,
            'tempo_compliance_dominates': compliance_tempo > evasion_tempo,
            'compliance_payoff': compliance_clean,  # Same for both scenarios
            'evasion_payoff_clean': evasion_clean,
            'evasion_payoff_tempo': evasion_tempo
        }
    
    def calculate_attack_costs(self, attack_method, attacker_type):
        """Calculate effective attack cost including capability constraints"""
        base_costs = {
            'ignore_optout': {'success_rate': 0.95, 'effort_cost': 0},
            'tempo': {'success_rate': 0.45, 'effort_cost': 0.001},
            'paraphrasing': {'success_rate': 0.60, 'effort_cost': 0.003},
            'simple_AI': {'success_rate': 0.50, 'effort_cost': 0.01},
            'jailbreaking': {'success_rate': 0.76, 'effort_cost': 0.05},
            'adaptive_attacks': {'success_rate': 0.47, 'effort_cost': 0.15}
        }
        
        if attack_method not in attacker_type.available_attacks:
            return None  # Cannot use this attack
        
        base = base_costs[attack_method]
        
        # Adjust success rate based on technical skill
        skill_multiplier = 0.5 + (0.5 * attacker_type.technical_skill)
        adjusted_success_rate = base['success_rate'] * skill_multiplier
        
        # Adjust effort cost based on skill (more skilled = lower effort)
        effort_multiplier = 2.0 - attacker_type.technical_skill
        adjusted_effort_cost = base['effort_cost'] * effort_multiplier
        
        return {
            'success_rate': min(adjusted_success_rate, 0.95),  # Cap at 95%
            'effort_cost': adjusted_effort_cost
        }

    def find_constrained_equilibrium(self, royalty_usd, penalty_multiplier, attacker_distribution):
        """Find equilibrium accounting for different attacker capabilities"""
        
        attacker_types = define_attacker_types()
        results_by_type = {}
        
        for type_name, proportion in attacker_distribution.items():
            attacker = attacker_types[type_name]
            
            # Calculate costs for all available attacks
            attack_options = {}
            for attack in attacker.available_attacks:
                costs = self.calculate_attack_costs(attack, attacker)
                if costs:
                    # Expected deterrence cost = (1-success_rate) * penalty + effort_cost
                    deterrence_cost = (1 - costs['success_rate']) * penalty_multiplier * royalty_usd + costs['effort_cost']
                    attack_options[attack] = {
                        'deterrence_cost': deterrence_cost,
                        'success_rate': costs['success_rate'],
                        'effort_cost': costs['effort_cost']
                    }
            
            # Choose lowest cost attack (rational choice within constraints)
            best_attack = min(attack_options.keys(), key=lambda x: attack_options[x]['deterrence_cost'])
            
            # Compare with compliance cost
            compliance_cost = royalty_usd + self.calculate_gas_cost_usd(1, 'l2')
            
            results_by_type[type_name] = {
                'proportion': proportion,
                'best_attack': best_attack,
                'best_attack_cost': attack_options[best_attack]['deterrence_cost'],
                'compliance_cost': compliance_cost,
                'chooses_compliance': attack_options[best_attack]['deterrence_cost'] >= compliance_cost,
                'attack_success_rate': attack_options[best_attack]['success_rate']
            }
        
        return results_by_type

    def monte_carlo_simulation(self, iterations: int, royalty_range: List[float],
                              penalty_range: List[float]) -> pd.DataFrame:
        """Run Monte Carlo simulation across parameter space"""
        
        self.logger.info(f"Starting Monte Carlo simulation with {iterations} iterations")
        
        results = []
        
        for i in range(iterations):
            royalty = self.rng.choice(royalty_range)
            penalty_mult = self.rng.choice(penalty_range)

            if i % 1000 == 0:
                self.logger.info(f"Progress: {i}/{iterations} iterations")
            
            # Run single parameter combination
            equilibrium = self.find_nash_equilibrium(royalty, penalty_mult)
            
            # Add noise for Monte Carlo variation
            noise_factor = self.rng.normal(1.0, 0.05)  # 5% variation
            
            results.append({
                'royalty_usd': royalty,
                'penalty_multiplier': penalty_mult,
                'clean_compliance_dominates': equilibrium['clean_compliance_dominates'],
                'tempo_compliance_dominates': equilibrium['tempo_compliance_dominates'],
                'compliance_payoff': equilibrium['compliance_payoff'] * noise_factor,
                'evasion_payoff_clean': equilibrium['evasion_payoff_clean'] * noise_factor,
                'evasion_payoff_tempo': equilibrium['evasion_payoff_tempo'] * noise_factor,
                'deterrence_gap': (equilibrium['compliance_payoff'] - 
                                 equilibrium['evasion_payoff_tempo']),
                'iteration': i
            })
        
        self.logger.info("Monte Carlo simulation completed")
        return pd.DataFrame(results)

    def calculate_deterrence_thresholds(self, royalty_usd, attacker_distribution, target_compliance_rate=0.8):
        """Calculate minimum penalty multipliers needed for deterrence by attacker type"""
        
        attacker_types = define_attacker_types()
        thresholds = {}
        
        for type_name, proportion in attacker_distribution.items():
            attacker = attacker_types[type_name]
            
            # Find cheapest attack for this attacker type
            min_deterrence_cost = float('inf')
            cheapest_attack = None
            
            for attack in attacker.available_attacks:
                costs = self.calculate_attack_costs(attack, attacker)
                if costs:
                    # Pure deterrence cost without penalty
                    base_deterrence = costs['effort_cost']
                    if base_deterrence < min_deterrence_cost:
                        min_deterrence_cost = base_deterrence
                        cheapest_attack = attack
                        cheapest_success_rate = costs['success_rate']
            
            # Calculate k* threshold: deterrence_cost >= compliance_cost
            # (1 - success_rate) * k * royalty + effort_cost >= royalty + gas_cost
            compliance_cost = royalty_usd + self.calculate_gas_cost_usd(1, 'l2')
            
            # Solve for k*: k >= (compliance_cost - effort_cost) / ((1 - success_rate) * royalty)
            numerator = compliance_cost - min_deterrence_cost
            denominator = (1 - cheapest_success_rate) * royalty_usd
            
            k_threshold = numerator / denominator if denominator > 0 else float('inf')
            
            thresholds[type_name] = {
                'k_threshold': k_threshold,
                'cheapest_attack': cheapest_attack,
                'attack_success_rate': cheapest_success_rate,
                'population_share': proportion
            }
        
        return thresholds

    def find_compliance_equilibrium(self, royalty_usd, penalty_rate_pct, detection_probability):
        """
        Model AI company decision: implement royalty system vs continue unlicensed use
        
        Args:
            royalty_usd: Per-use royalty payment
            penalty_rate_pct: Penalty as % of global turnover (3-4% from EU research)
            detection_probability: Enforcement detection rate
        """
        
        # Compliance costs (implementing your system)
        compliance_cost = royalty_usd + self.calculate_gas_cost_usd(1, 'l2')
        implementation_overhead = 0.01  # System integration costs
        total_compliance_cost = compliance_cost + implementation_overhead
        
        # Non-compliance expected cost
        # Assume company annual turnover (vary this for different company sizes)
        annual_turnover_usd = 1_000_000_000  # $1B example
        penalty_amount = annual_turnover_usd * (penalty_rate_pct / 100)
        expected_penalty = detection_probability * penalty_amount
        
        # Reputational cost of non-compliance
        reputational_cost = 0.001 * annual_turnover_usd  # 0.1% turnover estimate
        
        total_noncompliance_cost = expected_penalty + reputational_cost
        
        return {
            'compliance_cost': total_compliance_cost,
            'noncompliance_expected_cost': total_noncompliance_cost,
            'rational_choice': 'comply' if total_noncompliance_cost >= total_compliance_cost else 'ignore',
            'cost_difference': abs(total_noncompliance_cost - total_compliance_cost),
            'penalty_rate_pct': penalty_rate_pct,
            'detection_probability': detection_probability
        }

    def compliance_monte_carlo(self, iterations=1000):
        """Test compliance decisions across parameter ranges"""
        
        penalty_rates = [3.0, 3.5, 4.0]  # EU AI Act range
        detection_probs = [0.1, 0.3, 0.6, 0.9]  # Phase 1 → Phase 2 progression
        royalty_amounts = [0.001, 0.01, 0.1]
        
        results = []
        
        for penalty in penalty_rates:
            for detection in detection_probs:
                for royalty in royalty_amounts:
                    result = self.find_compliance_equilibrium(royalty, penalty, detection)
                    results.append({
                        **result,
                        'royalty_usd': royalty
                    })
        
        return pd.DataFrame(results)

    # === NEW: compliance economics ===
    def aggregate_p(self, recalls: dict[str, float], weights: dict[str, float]) -> float:
        # assumes keys align; renormalize weights just in case
        s = sum(weights.values()) or 1.0
        return sum(weights[k]/s * recalls.get(k, 0.0) for k in weights)

    def p_star(self, ic_pct, penalty_rate):
        mu = self.params['enforcement_parameters']['mu_enforce']
        pi = self.params['detection_parameters'].get("precision_target", 1.0)
        mu_eff = mu * pi
        return ic_pct / (penalty_rate * mu_eff)

    def calculate_compliance_decision(self, revenue_usd, ic_pct, penalty_rate, p_detect_eff, mu_enforce):
       p_star = ic_pct / (penalty_rate * mu_enforce)
       return {
           'p_star': p_star,
           'decision': 'comply' if p_detect_eff >= p_star else 'delay',
           'margin': p_detect_eff - p_star
       }

    def compliance_decision(self, revenue: float, ic_pct: float, penalty_rate: float, p_detect: float) -> DecisionResult:
        """
        One-period decision: compare expected penalty to implementation cost.
        """
        ic_amount = revenue * ic_pct
        ev_noncomp = revenue * penalty_rate * p_detect
        decision = "Comply" if ev_noncomp >= ic_amount else "Delay"
        return DecisionResult(
            revenue=revenue,
            ic_pct=ic_pct,
            penalty_rate=penalty_rate,
            p_detect=p_detect,
            p_star=round(self.p_star(ic_pct, penalty_rate), 6),
            implementation_cost=ic_amount,
            expected_penalty=ev_noncomp,
            decision=decision,
        )

    def sensitivity_grid(self, ic_pcts: Optional[List[float]] = None, penalty_rates: Optional[List[float]] = None) -> pd.DataFrame:
        """
        Returns a p* grid for sets of IC% and penalty rates.
        """
        if ic_pcts is None:
            ic_pcts = self.params.get("economic_parameters", {}).get("ic_pcts", [0.008, 0.010, 0.012, 0.015, 0.020])
        if penalty_rates is None:
            penalty_rates = self.params.get("penalty_structure", {}).get("penalty_rates", [0.03, 0.04, 0.05, 0.07])
        rows = []
        for ic in ic_pcts:
            row = {"IC%": ic}
            for pr in penalty_rates:
                row[f"{int(pr*100)}%"] = round(self.p_star(ic, pr), 4)
            rows.append(row)
        df = pd.DataFrame(rows).set_index("IC%")
        return df

    def scenario_grid(self,
                      revenues: Optional[List[float]] = None,
                      penalty_rates: Optional[List[float]] = None,
                      p_detects: Optional[List[float]] = None,
                      ic_pct: Optional[float] = None) -> pd.DataFrame:
        """
        Tabulates EV(non-compliance) vs IC across scenarios and labels decision.
        """
        if revenues is None:
            revenues = self.params.get("economic_parameters", {}).get("revenues", [1e7, 5e7, 1e8])
        if penalty_rates is None:
            penalty_rates = self.params.get("penalty_structure", {}).get("penalty_rates", [0.03, 0.04, 0.05, 0.07])
        if p_detects is None:
            p_detects = self.params.get("detection_parameters", {}).get("p_detects", [0.1, 0.2, 0.3, 0.4, 0.5])
        if ic_pct is None:
            ic_pct = self.params.get("economic_parameters", {}).get("ic_pct", 0.012)

        rows = []
        for R in revenues:
            ic_amount = R * ic_pct
            for pr in penalty_rates:
                thr = self.p_star(ic_pct, pr)
                for p in p_detects:
                    ev = R * pr * p
                    decision = "Comply" if ev >= ic_amount else "Delay"
                    rows.append({
                        "revenue": R,
                        "penalty_rate": pr,
                        "p_detect": p,
                        "p_star": round(thr, 4),
                        "ev_noncompliance": ev,
                        "implementation_cost": ic_amount,
                        "decision": decision
                    })
        return pd.DataFrame(rows)

    # === NEW: governance trigger mode (voluntary → mandatory) ===
    def two_period_thresholds(self, revenue, p0, ic0, tau, mu0, delta_ic, delta_p, delta_mu, beta):
        pstar0 = ic0/(tau*mu0)
        ic1 = ic0 + delta_ic
        
        # Option to wait value
        ev_delay = revenue * tau * p0 * mu0
        ic_now = revenue * ic0
        ic_later = revenue * ic1
        value_of_waiting = beta * (ic_now - ic_later)
        
        wait_is_better = ev_delay < ic_now - value_of_waiting

        return {
            "pstar0": pstar0,
            "ic1": ic1,
            "p1_delta": delta_p,
            "mu1_delta": delta_mu,
            "wait_is_better": wait_is_better
        }

    def heterogeneous_compliance_share(self, p, mu, tau, ic_samples):
        pstar_samples = ic_samples/(tau*mu)
        return float((p >= pstar_samples).mean())

    def info_asymmetry_decision(self, alpha, beta, p_star, gamma=0.5):
        from scipy.stats import beta as beta_dist
        q = 1 - beta_dist.cdf(p_star, alpha, beta)
        return {"Pr(p>=p*)": q, "decision": "Comply" if q>=gamma else "Delay"}

    def welfare(self, revenue, ic_pct, tau, p, mu, theta):
        ev = revenue*tau*p*mu
        ic = revenue*ic_pct
        return {"comply": revenue-ic, "delay": revenue - theta*ev}

    def welfare_grid(self, revenues, penalty_rates, p_detects, ic_pct, theta):
        rows = []
        for R in revenues:
            for pr in penalty_rates:
                for p in p_detects:
                    mu = self.params['enforcement_parameters']['mu_enforce']
                    w = self.welfare(R, ic_pct, pr, p, mu, theta)
                    rows.append({
                        "revenue": R,
                        "penalty_rate": pr,
                        "p_detect": p,
                        "welfare_comply": w['comply'],
                        "welfare_delay": w['delay'],
                        "comply_is_better": w['comply'] > w['delay']
                    })
        return pd.DataFrame(rows)

    def adoption_threshold_creator(
        self,
        rho_auto: float | None = None,
        rho_trad: float | None = None,
        fee_trad: float | None = None,
        ic_pct: float | None = None,
        mu: float | None = None,
    ) -> float:
        """
        Threshold for adoption at the creator level:
          Adopt if p_detect >= p_star_adopt,
          where p_star_adopt = (rho_trad - fee_trad + ic_pct) / (rho_auto * mu).

        All rates are fractions of unit value U*q (e.g., 0.01 = 1%).
        """
        # Pull defaults from config if not provided
        ap = self.params.get("adoption_parameters", {})
        
        rho_auto = rho_auto if rho_auto is not None else ap.get("rho_auto", 0.01)
        rho_trad = rho_trad if rho_trad is not None else ap.get("rho_trad", 0.01)
        fee_trad = fee_trad if fee_trad is not None else ap.get("fee_trad", 0.02)
        ic_pct   = ic_pct   if ic_pct   is not None else ap.get("ic_pct", 0.012)
        mu       = mu       if mu       is not None else ap.get("mu", self.params.get("enforcement_parameters", {}).get("mu_enforce", 0.923))

        denom = rho_auto * max(mu, 1e-12)
        if denom <= 0:
            return float("inf")
        p_star = (rho_trad - fee_trad + ic_pct) / denom
        # For readability in outputs, clamp to [0, 1], but return the raw as well if needed
        return float(max(0.0, min(1.0, p_star)))


    def adoption_decision_creator(
        self,
        p_detect: float | None = None,
        rho_auto: float | None = None,
        rho_trad: float | None = None,
        fee_trad: float | None = None,
        ic_pct: float | None = None,
        mu: float | None = None,
    ) -> dict:
        """
        Returns a small dict: thresholds and 'Adopt' / 'Delay'.
        """
        ap = self.params.get("adoption_parameters", {})
        p = p_detect if p_detect is not None else ap.get("p_detect", 0.858)

        p_star = self.adoption_threshold_creator(rho_auto=rho_auto, rho_trad=rho_trad,
                                                 fee_trad=fee_trad, ic_pct=ic_pct, mu=mu)
        return {
            "p_detect": float(p),
            "p_star_adopt": float(p_star),
            "decision": "Adopt" if p >= p_star else "Delay"
        }


    def adoption_grid(
        self,
        p_values: list[float],
        rho_auto: float | None = None,
        rho_trad: float | None = None,
        fee_trad: float | None = None,
        ic_pct: float | None = None,
        mu: float | None = None,
    ):
        """
        Returns a pandas DataFrame with p, p_star_adopt, decision.
        """
        import pandas as pd
        rows = []
        p_star = self.adoption_threshold_creator(rho_auto=rho_auto, rho_trad=rho_trad,
                                                 fee_trad=fee_trad, ic_pct=ic_pct, mu=mu)
        for p in p_values:
            rows.append({
                "p_detect": p,
                "p_star_adopt": p_star,
                "decision": "Adopt" if p >= p_star else "Delay"
            })
        return pd.DataFrame(rows)

    def adoption_sweep(
        self,
        rho_auto_list,
        rho_trad_list,
        fee_trad_list,
        ic_pct_list=None,
        mu: float | None = None,
        use_mu_eff: bool = False,
        precision_target: float | None = None,
    ):
        """
        Builds a grid of p*_adopt thresholds across payout parameters.
        Returns a pandas DataFrame with one row per combination.
        If use_mu_eff=True, uses mu_eff = mu * precision_target.
        """
        import itertools
        import pandas as pd

        # Pull defaults from config
        ap = self.params.get("adoption_parameters", {})
        econ = self.params.get("economic_parameters", {})
        enf = self.params.get("enforcement_parameters", {})
        det = self.params.get("detection_parameters", {})

        mu_cfg = mu if mu is not None else ap.get("mu", enf.get("mu_enforce"))
        pi = (
            precision_target
            if precision_target is not None
            else det.get("precision_target", 1.0)
        )
        mu_eff = mu_cfg * pi if use_mu_eff else mu_cfg

        if not ic_pct_list:
            # fall back to single value from adoption.ic_pct or economic.ic_pct_base
            ic_default = ap.get("ic_pct", econ.get("ic_pct_base"))
            ic_pct_list = [ic_default]

        rows = []
        for ra, rt, ft, ic in itertools.product(rho_auto_list, rho_trad_list, fee_trad_list, ic_pct_list):
            denom = ra * max(mu_eff, 1e-12)
            raw_star = float("inf") if denom <= 0 else (rt - ft + ic) / denom
            p_star = max(0.0, min(1.0, raw_star))
            rows.append({
                "rho_auto": ra, "rho_trad": rt, "fee_trad": ft, "ic_pct": ic,
                "mu_used": mu_eff, "use_mu_eff": use_mu_eff, "precision_target": pi,
                "p_star_adopt": p_star
            })
        return pd.DataFrame(rows)


    # --- Adoption: two-period option to wait -------------------------------------
    def adoption_dynamic(
        self,
        p_detect: float | None = None,
        rho_auto: float | None = None,
        rho_trad: float | None = None,
        fee_trad: float | None = None,
        ic_pct: float | None = None,
        mu: float | None = None,
        # deltas for next period (absolute changes)
        delta_p: float = 0.0,
        delta_mu: float = 0.0,
        delta_ic: float = 0.0,
        delta_rho_auto: float = 0.0,
        beta: float = 0.95,
        use_mu_eff: bool = True,
        precision_target: float | None = None,
        improvements_if_wait_only: bool = False,
    ):
        """
        Compare 'Adopt now' vs 'Wait one period then adopt' (discount beta).
        Returns a dict including wait_is_better boolean and both net benefits.
        """
        ap = self.params.get("adoption_parameters", {})
        det = self.params.get("detection_parameters", {})
        econ = self.params.get("economic_parameters", {})
        enf = self.params.get("enforcement_parameters", {})

        # defaults from config
        p0 = p_detect if p_detect is not None else ap.get("p_detect", det.get("p", 0.0))
        ra0 = rho_auto if rho_auto is not None else ap.get("rho_auto", 0.01)
        rt  = rho_trad if rho_trad is not None else ap.get("rho_trad", 0.01)
        ft  = fee_trad if fee_trad is not None else ap.get("fee_trad", 0.02)
        ic0 = ic_pct   if ic_pct   is not None else ap.get("ic_pct", econ.get("ic_pct_base"))
        mu0 = mu       if mu       is not None else ap.get("mu", enf.get("mu_enforce"))

        pi = (
            precision_target
            if precision_target is not None
            else det.get("precision_target", 1.0)
        )
        mu_eff0 = mu0 * pi if use_mu_eff else mu0

        # t0: adopt now (net benefit per unit value U*q)
        net_trad = rt - ft
        benefit_now = ra0 * p0 * mu_eff0 - ic0 - net_trad

        # t1: adopt later after deltas (discounted by beta)
        p1  = p0 + delta_p
        mu1 = mu0 + delta_mu
        ic1 = ic0 + delta_ic
        ra1 = ra0 + delta_rho_auto
        mu_eff1 = mu1 * pi if use_mu_eff else mu1
        benefit_later = ra1 * p1 * mu_eff1 - ic1 - net_trad
        
        if improvements_if_wait_only:
            # If adopting now means you do NOT get the deltas at t1
            benefit_later_if_adopt_now = ra0 * p0 * mu_eff0 - ic1 - net_trad
        else:
            # Improvements are exogenous; both paths get deltas at t1
            benefit_later_if_adopt_now = benefit_later

        PV_now  = benefit_now + beta * benefit_later_if_adopt_now
        PV_wait = 0.0         + beta * benefit_later

        wait_is_better = PV_wait > PV_now

        # informative thresholds
        denom0 = ra0 * max(mu_eff0, 1e-12)
        pstar0 = float("inf") if denom0 <= 0 else (net_trad + ic0) / denom0
        denom1 = ra1 * max(mu_eff1, 1e-12)
        pstar1 = float("inf") if denom1 <= 0 else (net_trad + ic1) / denom1

        return {
            "p_detect_now": float(p0),
            "p_detect_next": float(p1),
            "mu_eff_now": float(mu_eff0),
            "mu_eff_next": float(mu_eff1),
            "rho_auto_now": float(ra0),
            "rho_auto_next": float(ra1),
            "ic_pct_now": float(ic0),
            "ic_pct_next": float(ic1),
            "net_trad": float(net_trad),
            "beta": float(beta),
            "benefit_now": float(benefit_now),
            "benefit_next_disc": float(beta * benefit_later),
            "PV_now": float(PV_now),
            "PV_wait": float(PV_wait),
            "wait_is_better": bool(wait_is_better),
            "improvements_if_wait_only": bool(improvements_if_wait_only),
            "p_star_adopt_now": float(max(0.0, min(1.0, pstar0))),
            "p_star_adopt_next": float(max(0.0, min(1.0, pstar1))),
            "use_mu_eff": bool(use_mu_eff),
            "precision_target": float(pi),
        }

    def trigger_mode(self,
                     truth: Dict[str, float],
                     triggers_cfg: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        """
        Evaluate governance triggers. Returns mode + which thresholds were crossed.
        """
        cfg = triggers_cfg or self.params.get('governance_triggers', {})
        rev = truth.get("revenue_eur", 0.0)
        compute = truth.get("compute_pf_days", 0.0)
        exposure = truth.get("exposure_rightsholders", 0)
        days = truth.get("days_since_program_start", 99999)

        crossed = []
        if rev >= cfg["revenue_threshold_eur"]:
            crossed.append("revenue")
        if compute >= cfg["compute_threshold_pf_days"]:
            crossed.append("compute")
        if exposure >= cfg["exposure_rightsholders"]:
            crossed.append("exposure")

        mode = "mandatory" if (crossed or days >= cfg["grace_period_days"]) else "voluntary"
        return {
            "mode": mode,
            "crossed": crossed,
            "inputs": truth,
            "thresholds": cfg
        }

def load_params(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def main():
    parser = argparse.ArgumentParser(description="Run Royalty Game Monte Carlo Simulation")
    parser.add_argument("--mode", type=str, default="monte_carlo", help="Simulation mode")
    parser.add_argument("--iterations", type=int, default=10000, help="Number of iterations")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--config", default="../config/model_params.json", help="Path to config file")
    parser.add_argument("--out", default=".", help="Output directory")
    args = parser.parse_args()

    if args.mode == "monte_carlo":
        params = load_params(os.path.join(os.path.dirname(__file__), args.config))
        
        sim = RoyaltyGameSimulator(params, random_seed=args.seed)
        
        results_df = sim.monte_carlo_simulation(
            iterations=args.iterations,
            royalty_range=params['simulation_parameters']['royalty_range_usd'],
            penalty_range=params['penalty_structure']['deterrence_multipliers']
        )
        
        # Ensure output directory exists
        os.makedirs(args.out, exist_ok=True)

        # Save compliance distribution
        compliance_df = results_df[['iteration', 'clean_compliance_dominates', 'tempo_compliance_dominates']]
        compliance_df.to_csv(os.path.join(args.out, "compliance_distribution.csv"), index=False)

        # Save parameter samples
        params_df = results_df[['iteration', 'royalty_usd', 'penalty_multiplier']]
        params_df.to_csv(os.path.join(args.out, "parameter_samples.csv"), index=False)

        # Calculate summary stats
        compliance_rate_clean = results_df['clean_compliance_dominates'].mean()
        compliance_rate_tempo = results_df['tempo_compliance_dominates'].mean()
        
        # Confidence interval
        confidence_level = 0.95
        n = len(results_df)
        mean_clean = np.mean(results_df['clean_compliance_dominates'])
        std_err_clean = np.std(results_df['clean_compliance_dominates'], ddof=1) / np.sqrt(n)
        ci_clean = t.interval(confidence_level, n-1, loc=mean_clean, scale=std_err_clean)

        mean_tempo = np.mean(results_df['tempo_compliance_dominates'])
        std_err_tempo = np.std(results_df['tempo_compliance_dominates'], ddof=1) / np.sqrt(n)
        ci_tempo = t.interval(confidence_level, n-1, loc=mean_tempo, scale=std_err_tempo)

        summary_stats = {
            "compliance_rate_clean": compliance_rate_clean,
            "compliance_rate_tempo": compliance_rate_tempo,
            "confidence_interval_clean": ci_clean,
            "confidence_interval_tempo": ci_tempo,
            "convergence_metrics": "not_implemented"
        }

        with open(os.path.join(args.out, "summary_stats.json"), "w") as f:
            json.dump(summary_stats, f, indent=4)

        print(f"Simulation complete. Output files saved in {args.out}")

if __name__ == "__main__":
    main()

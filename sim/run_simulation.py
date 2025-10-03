import argparse
import json
import os
from models.royalty_game_engine import RoyaltyGameSimulator
from models.analysis_pipeline import GameTheoryAnalyzer
import pandas as pd
import numpy as np
from dataclasses import asdict

def load_params(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def print_effective_params(params, args, exclude=None):
    if exclude is None:
        exclude = []
        
    tau = (args.penalty_rates or params.get("penalty_structure", {}).get("penalty_rates", [0.04]))[0]
    mu = params.get("enforcement_parameters", {}).get("mu_enforce", 0.923)
    p = (args.p_detects[0] if args.p_detects else params.get("detection_parameters", {}).get("p_detects", [0.3])[0])
    theta = args.theta
    
    print("Effective parameters:")
    if 'tau' not in exclude:
        print(f"  τ (penalty_rate): {tau}")
    if 'mu' not in exclude:
        print(f"  μ (mu_enforce): {mu}")
    if 'p' not in exclude:
        print(f"  p (p_detect): {p}")
    if 'theta' not in exclude:
        print(f"  θ (theta): {theta}")


def main():
    import pandas as pd
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="sim/config/model_params.json")
    parser.add_argument('--mode', choices=['compliance', 'sensitivity', 'scenario', 'triggers', 'dynamic2', 'heterogeneity', 'info', 'welfare', 'adoption', 'adoption_sweep', 'adoption_dynamic', 'precision_sensitivity', 'monte_carlo'])
    parser.add_argument('--ic_dist', nargs='+', type=str, default=['beta', '2', '8'])
    parser.add_argument('--p_alpha', type=float, default=86)
    parser.add_argument('--p_beta', type=float, default=14)
    parser.add_argument('--gamma', type=float, default=0.6)
    parser.add_argument('--theta', type=float, default=0.4)
    parser.add_argument('--ic_pct', type=float)
    parser.add_argument('--delta_ic', type=float, default=-0.002)
    parser.add_argument('--delta_p', type=float, default=0.03)
    parser.add_argument('--delta_mu', type=float, default=0.02)
    parser.add_argument('--beta', type=float, default=0.95)
    parser.add_argument('--revenues', nargs='+', type=float, default=[50000000])
    parser.add_argument('--penalty_rates', nargs='+', type=float, default=[0.04])
    parser.add_argument('--p_detects', nargs='+', type=float)
    ad = parser.add_argument_group('adoption')
    ad.add_argument("--rho_auto", type=float)
    ad.add_argument("--rho_trad", type=float)
    ad.add_argument("--fee_trad", type=float)
    ad.add_argument("--mu", type=float)
    ad.add_argument("--p_detect", type=float)
    # Adoption sweep
    ad.add_argument("--rho_auto_list", nargs="+", type=float, help="List of rho_auto values (e.g., 0.008 0.01 0.012)")
    ad.add_argument("--rho_trad_list", nargs="+", type=float, help="List of rho_trad values")
    ad.add_argument("--fee_trad_list", nargs="+", type=float, help="List of fee_trad values")
    ad.add_argument("--ic_pct_list", nargs="+", type=float, help="Optional list of ic_pct values")
    ad.add_argument("--use_mu_eff", action="store_true", help="Use mu_eff = mu * precision_target in adoption calculations")
    ad.add_argument("--precision_target", type=float, help="Override precision target for mu_eff")

    # Adoption dynamic
    ad.add_argument("--delta_rho_auto", type=float, default=0.0)
    ad.add_argument("--improvements_if_wait_only", action="store_true")

    # Precision sensitivity (compliance)
    ad.add_argument("--pis", nargs="+", type=float, help="List of precision targets to test, e.g., 0.95 0.97 0.99")
    parser.add_argument("--out", default="sim/outputs")
    # trigger inputs
    parser.add_argument("--revenue_eur", type=float)
    parser.add_argument("--compute_pf_days", type=float)
    parser.add_argument("--exposure_rightsholders", type=int)
    parser.add_argument("--days_since_program_start", type=int)

    args = parser.parse_args()
    params = load_params(args.config)

    sim = RoyaltyGameSimulator(params)
    analyzer = GameTheoryAnalyzer()

    os.makedirs(args.out, exist_ok=True)

    if args.mode == "monte_carlo":
        result = sim.monte_carlo_simulation(
            iterations=params['simulation_parameters']['monte_carlo_iterations'],
            royalty_range=params['simulation_parameters']['royalty_range_usd'],
            penalty_range=params['penalty_structure']['deterrence_multipliers']
        )
        print(result)

    elif args.mode == "compliance":
        print_effective_params(params, args, exclude=['theta'])
        # one-off decision (board-level what-if)
        revenue = args.revenue_eur if args.revenue_eur is not None else (args.revenues or params["economic_parameters"].get("revenues", [5e7]))[0]
        ic_pct = args.ic_pct if args.ic_pct is not None else params["economic_parameters"].get("ic_pct", 0.012)
        pr = (args.penalty_rates or params["penalty_structure"].get("penalty_rates", [0.04]))[0]
        
        p = params.get("detection_parameters", {}).get("p")
        if p is None:
            recalls = {
                'clean': 1.0, 'mp3_128': 1.0, 'mp3_256': 1.0,
                'eq_hs+6': 1.0, 'eq_hs-6': 1.0, 'tempo_1.03': 0.55, 'tempo_0.97': 0.55
            }
            weights = params['detection_parameters']['mix_weights']
            p = sim.aggregate_p(recalls, weights)
        
        mu = sim.params['enforcement_parameters']['mu_enforce']
        pi = sim.params['detection_parameters'].get("precision_target", 1.0)
        mu_eff = mu * pi
        
        row = {
            "revenue": revenue,
            "ic_pct": ic_pct,
            "penalty_rate": pr,
            "p_detect": p,
            "mu_enforce": mu,
            "mu_eff": mu_eff,
            "p_star": sim.p_star(ic_pct, pr),
            "expected_penalty": sim.expected_penalty(revenue, pr, p),
            "implementation_cost": revenue * ic_pct,
            "decision": "Comply" if sim.expected_penalty(revenue, pr, p) >= revenue * ic_pct else "Delay"
        }

        currency = params.get("economic_parameters", {}).get("currency")
        if currency == "EUR":
            print(f"Revenue: €{row['revenue']:,.2f}")
            print(f"Implementation Cost: €{row['implementation_cost']:,.2f}")
            print(f"Expected Penalty: €{row['expected_penalty']:,.2f}")
            print(f"Decision: {row['decision']}")
        else:
            print(json.dumps(row))

    elif args.mode == "sensitivity":
        print_effective_params(params, args)
        grid = sim.sensitivity_grid(
            ic_pcts=[0.008, 0.010, 0.012, 0.015, 0.020],
            penalty_rates=[0.03, 0.04, 0.05, 0.07]
        )
        print(grid)

    elif args.mode == "scenario":
        print_effective_params(params, args)
        df = sim.scenario_grid(
            revenues=args.revenues or params["economic_parameters"].get("revenues"),
            penalty_rates=args.penalty_rates or params["penalty_structure"].get("penalty_rates"),
            p_detects=args.p_detects or params["detection_parameters"].get("p_detects"),
            ic_pct=args.ic_pct if args.ic_pct is not None else params["economic_parameters"].get("ic_pct", 0.012)
        )
        path = analyzer.export_scenario_table(df, args.out)
        print(f"saved: {path}")

    elif args.mode == "dynamic2":
        print_effective_params(params, args)
        ic0 = args.ic_pct if args.ic_pct is not None else params["economic_parameters"].get("ic_pct", 0.012)
        tau = (args.penalty_rates or params["penalty_structure"].get("penalty_rates", [0.04]))[0]
        mu0 = params['enforcement_parameters']['mu_enforce']
        revenue = (args.revenues or params["economic_parameters"].get("revenues", [5e7]))[0]
        p0 = (args.p_detects[0] if args.p_detects is not None else params["detection_parameters"].get("p_detects", [0.3])[0])

        result = sim.two_period_thresholds(
            revenue=revenue,
            p0=p0,
            ic0=ic0,
            tau=tau,
            mu0=mu0,
            delta_ic=args.delta_ic,
            delta_p=args.delta_p,
            delta_mu=args.delta_mu,
            beta=args.beta
        )
        print(json.dumps(result))

    elif args.mode == "heterogeneity":
        p = (args.p_detects[0] if args.p_detects is not None else params["detection_parameters"].get("p_detects", [0.858])[0])
        mu = params['enforcement_parameters']['mu_enforce']
        tau = (args.penalty_rates or params["penalty_structure"].get("penalty_rates", [0.04]))[0]

        if args.ic_dist[0] == 'beta':
            a, b = float(args.ic_dist[1]), float(args.ic_dist[2])
            ic_support_max = 0.04
            ic_samples = np.random.beta(a, b, size=10000) * ic_support_max
        else:
            ic_samples = np.array([float(x) for x in args.ic_dist])
            ic_support_max = ic_samples.max()

        share = sim.heterogeneous_compliance_share(p, mu, tau, ic_samples)
        dist_params = f"Beta(α={args.ic_dist[1]}, β={args.ic_dist[2]})" if args.ic_dist[0] == 'beta' else f"empirical list: {args.ic_dist}"
        ic_threshold = tau * mu * p
        
        mean_ic = (float(args.ic_dist[1]) / (float(args.ic_dist[1]) + float(args.ic_dist[2]))) * ic_support_max
        p_star_mean = sim.p_star(mean_ic, tau)
        
        z = ic_threshold / ic_support_max

        print_effective_params(params, args)
        print(f"  - IC% distribution: {dist_params}, support: [0, {ic_support_max:.2%}]")
        print(f"  - p_star (for mean IC%={mean_ic:.4f}): {p_star_mean:.4f}")
        print(f"  - Implied IC% threshold for compliance: {ic_threshold:.4f} (z={z:.3f})")
        print(f"Compliance share ≈ {share:.2%}")

    elif args.mode == "info":
        print_effective_params(params, args)
        ic_pct = args.ic_pct if args.ic_pct is not None else params["economic_parameters"].get("ic_pct", 0.012)
        tau = (args.penalty_rates or params["penalty_structure"].get("penalty_rates", [0.04]))[0]
        mu = params['enforcement_parameters']['mu_enforce']
        p_star = sim.p_star(ic_pct, tau)
        
        result = sim.info_asymmetry_decision(
            alpha=args.p_alpha,
            beta=args.p_beta,
            p_star=p_star,
            gamma=args.gamma
        )
        
        confidence = result['Pr(p>=p*)']
        decision = result['decision']
        print(f"{decision} with {confidence:.1%} belief mass (from Beta(α={args.p_alpha}, β={args.p_beta})) above p*={p_star:.3f}")

    elif args.mode == "welfare":
        print_effective_params(params, args)
        revenues = args.revenues or params["economic_parameters"].get("revenues", [1e7, 5e7, 1e8])
        penalty_rates = args.penalty_rates or params["penalty_structure"].get("penalty_rates", [0.04])
        p_detects = args.p_detects or params["detection_parameters"].get("p_detects", [0.858])
        ic_pct = args.ic_pct if args.ic_pct is not None else params["economic_parameters"].get("ic_pct", 0.012)
        
        grid = sim.welfare_grid(
            revenues=revenues,
            penalty_rates=penalty_rates,
            p_detects=p_detects,
            ic_pct=ic_pct,
            theta=args.theta
        )
        print(grid.to_string())

    elif args.mode == "adoption":
        # Pull defaults from config; allow optional overrides via CLI for quick what-ifs
        ap = params.get("adoption_parameters", {})
        rho_auto = args.rho_auto if args.rho_auto is not None else ap.get("rho_auto", 0.01)
        rho_trad = args.rho_trad if args.rho_trad is not None else ap.get("rho_trad", 0.01)
        fee_trad = args.fee_trad if args.fee_trad is not None else ap.get("fee_trad", 0.02)
        ic_pct   = args.ic_pct   if args.ic_pct   is not None else ap.get("ic_pct", params["economic_parameters"].get("ic_pct_base", 0.012))
        mu       = args.mu       if args.mu       is not None else ap.get("mu", params["enforcement"].get("mu_enforce", 0.923))

        # Single p or a sweep
        p_values = args.p_detects if args.p_detects else None
        if p_values:
            df = sim.adoption_grid(p_values, rho_auto=rho_auto, rho_trad=rho_trad,
                                   fee_trad=fee_trad, ic_pct=ic_pct, mu=mu)
            timestamp = pd.Timestamp.now().strftime('%Y%m%dT%H%M%SZ')
            out = f"sim/outputs/adoption_grid_{timestamp}.csv"
            df.to_csv(out, index=False)
            print(f"saved: {out}")
        else:
            p_detect = args.p_detect if args.p_detect is not None else ap.get("p_detect", params.get("detection_parameters", {}).get("p", 0.858))
            res = sim.adoption_decision_creator(p_detect=p_detect, rho_auto=rho_auto, rho_trad=rho_trad,
                                                fee_trad=fee_trad, ic_pct=ic_pct, mu=mu)
            eff = {
                "rho_auto": rho_auto, "rho_trad": rho_trad, "fee_trad": fee_trad,
                "ic_pct": ic_pct, "mu": mu, "p_detect": p_detect
            }
            print("Effective parameters:", eff)
            print(res)

    elif args.mode == "adoption_sweep":
        ra_list = args.rho_auto_list or [0.01]
        rt_list = args.rho_trad_list or [0.01]
        ft_list = args.fee_trad_list or [0.02]
        ic_list = args.ic_pct_list
        df = sim.adoption_sweep(
            rho_auto_list=ra_list,
            rho_trad_list=rt_list,
            fee_trad_list=ft_list,
            ic_pct_list=ic_list,
            mu=None,  # use config
            use_mu_eff=args.use_mu_eff,
            precision_target=args.precision_target
        )
        timestamp = pd.Timestamp.now().strftime('%Y%m%dT%H%M%SZ')
        out = f"sim/outputs/adoption_sweep_{timestamp}.csv"
        df.to_csv(out, index=False)
        print(f"saved: {out}")

    elif args.mode == "adoption_dynamic":
        res = sim.adoption_dynamic(
            p_detect=args.p_detect,
            rho_auto=args.rho_auto,
            rho_trad=args.rho_trad,
            fee_trad=args.fee_trad,
            ic_pct=args.ic_pct,
            mu=args.mu,
            delta_p=args.delta_p,
            delta_mu=args.delta_mu,
            delta_ic=args.delta_ic,
            delta_rho_auto=args.delta_rho_auto,
            beta=args.beta,
            use_mu_eff=args.use_mu_eff,
            precision_target=args.precision_target,
            improvements_if_wait_only=getattr(args, 'improvements_if_wait_only', False)
        )
        print(res)

    elif args.mode == "precision_sensitivity":
        # simple table of p* for compliance as π varies
        pis = args.pis or [0.95, 0.97, 0.99]
        mu = sim.params['enforcement_parameters']['mu_enforce']
        ic = args.ic_pct if args.ic_pct is not None else sim.params['economic_parameters']['ic_pct_base']
        pr = (args.penalty_rates or sim.params['penalty_structure']['penalty_rates'])[0]

        import pandas as pd
        rows = []
        for pi in pis:
            mu_eff = mu * pi
            p_star = ic / (pr * mu_eff)
            rows.append({"precision": pi, "mu_eff": mu_eff, "p_star": p_star, "penalty_rate": pr, "ic_pct": ic})
        df = pd.DataFrame(rows)
        timestamp = pd.Timestamp.now().strftime('%Y%m%dT%H%M%SZ')
        out = f"sim/outputs/precision_sensitivity_{timestamp}.csv"
        df.to_csv(out, index=False)
        print(df.to_string(index=False))
        print(f"saved: {out}")

    elif args.mode == "triggers":
        truth = {
            "revenue_eur": args.revenue_eur or 0.0,
            "compute_pf_days": args.compute_pf_days or 0.0,
            "exposure_rightsholders": args.exposure_rightsholders or 0,
            "days_since_program_start": args.days_since_program_start or 0
        }
        res = sim.trigger_mode(truth, params.get("governance_triggers"))
        print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()

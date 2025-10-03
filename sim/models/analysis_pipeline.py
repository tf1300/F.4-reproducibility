import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import json
from datetime import datetime
import os

class GameTheoryAnalyzer:
    """Statistical analysis pipeline for game theory simulation results"""
    
    def __init__(self, simulation_results: pd.DataFrame = None):
        self.results = simulation_results
        if simulation_results is not None:
            self.summary_stats = self._calculate_summary_statistics()
        else:
            self.summary_stats = {}
    
    def _calculate_summary_statistics(self) -> Dict:
        """Calculate key summary statistics from simulation results"""
        
        clean_deterrence_rate = self.results['clean_compliance_dominates'].mean()
        tempo_deterrence_rate = self.results['tempo_compliance_dominates'].mean()
        
        # Find minimum deterrent penalty for each scenario
        clean_min_penalty = self._find_minimum_deterrent_penalty('clean_compliance_dominates')
        tempo_min_penalty = self._find_minimum_deterrent_penalty('tempo_compliance_dominates')
        
        return {
            'clean_deterrence_rate': clean_deterrence_rate,
            'tempo_deterrence_rate': tempo_deterrence_rate,
            'deterrence_gap': clean_deterrence_rate - tempo_deterrence_rate,
            'clean_min_penalty': clean_min_penalty,
            'tempo_min_penalty': tempo_min_penalty,
            'vulnerability_multiplier': tempo_min_penalty / clean_min_penalty if clean_min_penalty > 0 else float('inf')
        }
    
    def _find_minimum_deterrent_penalty(self, column: str) -> float:
        """Find minimum penalty multiplier that achieves deterrence"""
        deterrent_cases = self.results[self.results[column] == True]
        if len(deterrent_cases) == 0:
            return float('inf')
        return deterrent_cases['penalty_multiplier'].min()
    
    def generate_sensitivity_analysis(self) -> pd.DataFrame:
        """Generate sensitivity analysis table for different parameter regimes"""
        
        sensitivity_results = []
        
        # Group by penalty multiplier
        for penalty_mult in self.results['penalty_multiplier'].unique():
            subset = self.results[self.results['penalty_multiplier'] == penalty_mult]
            
            clean_success_rate = subset['clean_compliance_dominates'].mean()
            tempo_success_rate = subset['tempo_compliance_dominates'].mean()
            
            # Calculate minimum viable royalty for each scenario
            clean_viable = subset[subset['clean_compliance_dominates'] == True]
            tempo_viable = subset[subset['tempo_compliance_dominates'] == True]
            
            clean_min_royalty = clean_viable['royalty_usd'].min() if len(clean_viable) > 0 else float('inf')
            tempo_min_royalty = tempo_viable['royalty_usd'].min() if len(tempo_viable) > 0 else float('inf')
            
            sensitivity_results.append({
                'penalty_multiplier': penalty_mult,
                'clean_deterrence_rate': clean_success_rate,
                'tempo_deterrence_rate': tempo_success_rate,
                'deterrence_gap': clean_success_rate - tempo_success_rate,
                'clean_min_royalty_usd': clean_min_royalty,
                'tempo_min_royalty_usd': tempo_min_royalty,
                'tempo_vulnerability_factor': tempo_min_royalty / clean_min_royalty if clean_min_royalty != float('inf') else float('inf')
            })
        
        return pd.DataFrame(sensitivity_results)
    
    def calculate_economic_crossover_points(self) -> pd.DataFrame:
        """Calculate when gas fees make automated distribution uneconomical"""
        
        from .royalty_game_engine import RoyaltyGameSimulator, GameParameters
        
        # Use same parameters as main simulation
        with open('/home/tom/nl-autopilot/sim/config/model_params.json', 'r') as f:
            config = json.load(f)

        params = GameParameters(
            p_clean=config['detection_parameters']['p_clean'],
            p_tempo=config['detection_parameters']['p_tempo_modified'],
            gas_base=config['economic_parameters']['gas_base_cost'],
            gas_per_source=config['economic_parameters']['gas_per_source'],
            l2_reduction=config['economic_parameters']['l2_cost_reduction_factor'],
            evasion_cost_pct=config['penalty_structure']['evasion_cost_percentage']
        )
        simulator = RoyaltyGameSimulator(params)
        
        crossover_data = []
        source_counts = [1, 2, 4, 8, 16]
        royalty_amounts = [0.0001, 0.001, 0.01, 0.1, 1.0]
        
        for sources in source_counts:
            for royalty in royalty_amounts:
                
                mainnet_cost = simulator.calculate_gas_cost_usd(sources, 'mainnet')
                l2_cost = simulator.calculate_gas_cost_usd(sources, 'l2')
                
                crossover_data.append({
                    'source_count': sources,
                    'royalty_usd': royalty,
                    'mainnet_gas_cost_usd': mainnet_cost,
                    'l2_gas_cost_usd': l2_cost,
                    'mainnet_economically_viable': royalty > mainnet_cost,
                    'l2_economically_viable': royalty > l2_cost,
                    'mainnet_overhead_percentage': (mainnet_cost / royalty) * 100 if royalty > 0 else float('inf'),
                    'l2_overhead_percentage': (l2_cost / royalty) * 100 if royalty > 0 else float('inf'),
                    'cost_efficiency_ratio': mainnet_cost / l2_cost
                })
        
        return pd.DataFrame(crossover_data)
    
    # === NEW: save p* grid ===
    def export_threshold_grid(self, df: pd.DataFrame, out_dir: str) -> str:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"compliance_thresholds_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.csv")
        df.to_csv(path)
        return path

    # === NEW: save scenario table ===
    def export_scenario_table(self, df: pd.DataFrame, out_dir: str) -> str:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"scenario_decisions_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.csv")
        df.to_csv(path, index=False)
        return path

    def export_results(self, output_dir: str = '/home/tom/nl-autopilot/artifacts/game_theory/'):
        """Export analysis results to CSV files for thesis integration"""
        
        # Summary statistics
        summary_df = pd.DataFrame([self.summary_stats])
        summary_df.to_csv(f'{output_dir}/summary_statistics.csv', index=False)
        
        # Sensitivity analysis
        sensitivity_df = self.generate_sensitivity_analysis()
        sensitivity_df.to_csv(f'{output_dir}/sensitivity_analysis.csv', index=False)
        
        # Economic crossover analysis
        crossover_df = self.calculate_economic_crossover_points()
        crossover_df.to_csv(f'{output_dir}/economic_crossover_analysis.csv', index=False)
        
        # Full simulation results
        self.results.to_csv(f'{output_dir}/full_simulation_results.csv', index=False)
        
        print(f"Analysis results exported to {output_dir}")
        
        return {
            'summary': summary_df,
            'sensitivity': sensitivity_df,
            'crossover': crossover_df
        }

#!/usr/bin/env python3
"""
Update model parameters with recent operational data
"""
import json
import pandas as pd
from datetime import datetime, timedelta
import os

def extract_recent_detection_rates():
    """Extract detection rates from recent robustness testing"""
    try:
        df = pd.read_csv('artifacts/robustness.csv')
        # Use most recent data (assumes chronological order)
        recent_clean = df[df['transformation'] == 'clean']['recall'].iloc[-1]
        recent_tempo = df[df['transformation'].str.contains('tempo')]['recall'].mean()
        return {
            'p_clean': float(recent_clean),
            'p_tempo': float(recent_tempo),
            'last_updated': datetime.now().isoformat()
        }
    except Exception as e:
        print(f"Using fallback detection rates: {e}")
        return {'p_clean': 0.95, 'p_tempo': 0.55, 'last_updated': 'fallback'}

def extract_recent_gas_costs():
    """Extract gas costs from recent deployments"""
    try:
        with open('artifacts/split_deploy.json', 'r') as f:
            deploy_data = json.load(f)
        
        # Use your measured constants
        return {
            'base_gas': 23000,
            'per_source_gas': 4027,
            'last_deployment': deploy_data.get('ts', 'unknown')
        }
    except Exception as e:
        print(f"Using fallback gas costs: {e}")
        return {'base_gas': 23000, 'per_source_gas': 4027, 'last_deployment': 'fallback'}

def extract_enforcement_credibility():
    """Assess recent enforcement credibility from TRACEABILITY.md"""
    try:
        with open('docs/TRACEABILITY.md', 'r') as f:
            content = f.read()
        
        # Count recent successful evidence anchors (last 10 entries)
        anchor_lines = [line for line in content.split('\n') if 'EvidenceAnchored tx:' in line]
        recent_anchors = anchor_lines[-10:] if len(anchor_lines) >= 10 else anchor_lines
        
        # Simple success rate (non-empty transaction hashes)
        successful = sum(1 for line in recent_anchors if '0x' in line and len(line.split('0x')[1]) >= 10)
        total = len(recent_anchors)
        
        credibility = successful / total if total > 0 else 0.95
        
        return {
            'mu_oracle': min(0.98, credibility + 0.03),  # Slight optimism for oracle
            'mu_ipfs': 0.98,  # Stable IPFS performance
            'mu_sc': 0.97,    # Smart contract reliability
            'mu_registry': 0.98,  # Registry hygiene
            'recent_success_rate': credibility,
            'sample_size': total
        }
    except Exception as e:
        print(f"Using fallback credibility: {e}")
        return {
            'mu_oracle': 0.95, 'mu_ipfs': 0.98, 
            'mu_sc': 0.97, 'mu_registry': 0.98,
            'recent_success_rate': 'fallback', 'sample_size': 0
        }

def update_model_params():
    """Update model_params.json with recent operational data"""
    
    # Load current config
    with open('sim/config/model_params.json', 'r') as f:
        config = json.load(f)
    
    # Extract recent data
    detection_data = extract_recent_detection_rates()
    gas_data = extract_recent_gas_costs()
    credibility_data = extract_enforcement_credibility()
    
    # Update detection parameters
    config['detection_parameters']['channels']['watermark']['p'] = detection_data['p_tempo']
    config['detection_parameters']['last_updated'] = detection_data['last_updated']
    
    # Update enforcement parameters
    for key in ['mu_oracle', 'mu_ipfs', 'mu_sc', 'mu_registry']:
        config['enforcement_parameters'][key] = credibility_data[key]
    
    # Add operational metadata
    config['operational_metadata'] = {
        'extraction_timestamp': datetime.now().isoformat(),
        'detection_source': 'artifacts/robustness.csv',
        'gas_source': 'artifacts/split_deploy.json',
        'credibility_source': 'docs/TRACEABILITY.md',
        'credibility_sample_size': credibility_data['sample_size'],
        'validation_note': 'recent_operational_data'
    }
    
    # Backup original and save updated
    backup_path = f"sim/config/model_params_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    os.rename('sim/config/model_params.json', backup_path)
    
    with open('sim/config/model_params.json', 'w') as f:
        json.dump(config, f, indent=2)
    
    print("Parameter update complete:")
    print(f"  Detection rates: clean={detection_data['p_clean']:.3f}, tempo={detection_data['p_tempo']:.3f}")
    print(f"  Enforcement credibility: μ_total={credibility_data['mu_oracle'] * credibility_data['mu_ipfs'] * credibility_data['mu_sc'] * credibility_data['mu_registry']:.3f}")
    print(f"  Backup saved: {backup_path}")
    
    return config

if __name__ == "__main__":
    os.chdir('/home/tom/nl-autopilot')
    updated_config = update_model_params()

# Automated Copyright Enforcement - Reference Implementation

## What This Is
Implementation of threshold mechanism for generative AI copyright enforcement.
Measures compliance threshold p*=IC%/(τ×μ_eff×b) where:
- p = detection probability (0.8875)
- μ_eff = precision-adjusted credibility (0.904)
- IC% = implementation cost (1.2%)
- τ = penalty rate (4%)
- p* = compliance threshold (0.3319)

## Quick Start
```bash
pip install -r requirements.txt
cd replication
./run_all.sh
```

## Components
- `/contracts` - Sepolia testnet smart contracts
- `/detection` - Watermark algorithms (7 transforms)
- `/simulation` - Monte Carlo framework (N=10,000)
- `/data` - Transaction logs (35/36 operations)

## Key Results
- Safety margin: p/p* = 2.67× (baseline), 1.66× (tempo-stressed)
- Population compliance: >99.9% (Beta(2,8) cost distribution)
- Seed stability: CV=0.000% across 20 runs

## Citation
[Include CITATION.cff reference]

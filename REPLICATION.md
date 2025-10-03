# Replication Instructions

## Environment Setup
```bash
python3.9 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## H1: Baseline Threshold (§4.2.1)
```bash
cd simulation
python royalty_game_engine.py --mode baseline --seed 42
```
Expected: p/p* = 2.67, p*=0.3319

## H2: Parameter Robustness (§4.2.2)
```bash
python validation_analysis.py --perturbation 0.1 --iterations 10000
```
Expected: margins 2.59×-2.70×, >95% scenarios pass

## H3: Population Compliance (§4.2.3)
```bash
python run_simulation.py --mode heterogeneity --seed 42
```
Expected: >99.9% compliance

## Determinism Check
```bash
python run_simulation.py --seed 42 > out1.txt
python run_simulation.py --seed 42 > out2.txt
diff out1.txt out2.txt  # Should be identical
```

## Seed Stability (CV=0.000% claim)
```bash
for seed in {1..20}; do
python run_simulation.py --seed $seed | grep "Compliance"
done > seed_stability.txt
```
Calculate CV from outputs

## Runtime Estimates
- H1: ~5 seconds
- H2: ~45 seconds (N=10,000)
- H3: ~30 seconds
- All tests: ~2 minutes total

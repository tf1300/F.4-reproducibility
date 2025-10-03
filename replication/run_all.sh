#!/bin/bash
echo "Running H1: Baseline Threshold..."
python ../simulation/royalty_game_engine.py --mode baseline --seed 42 > ../replication/expected_outputs/h1_baseline.csv

echo "Running H2: Parameter Robustness..."
python ../simulation/sensitivity_analysis.py > ../replication/expected_outputs/h2_sensitivity.csv

echo "Running H3: Population Compliance..."
python ../simulation/heterogeneity_model.py > ../replication/expected_outputs/h3_heterogeneity.csv

echo "All replication scripts have been run. Check the expected_outputs/ directory."

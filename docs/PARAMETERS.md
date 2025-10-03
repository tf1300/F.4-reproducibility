# Parameter Reference

## Baseline Configuration
| Parameter | Value | Bootstrap CI |
|-----------|-------|--------------|
| p (detection) | 0.8875 | [0.862, 0.908] |
| μ (credibility) | 0.913 | 35/36, 6% buffer |
| π (precision) | 0.99 | 1% FPR fixed |
| μ_eff | 0.904 | μ × π |
| τ (penalty) | 0.04 | EU AI Act |
| IC% (cost) | 0.012 | Measured + operational |
| p* (threshold) | 0.3319 | Derived |
| Margin | 2.67× | p/p* |

## Transform Weights
| Scenario | Clean | Compressed | EQ | Tempo | Result p |
|----------|-------|------------|----|----|----------|
| Boundary | 0.20 | 0.45 | 0.15 | 0.10 | 0.926 |
| Economic | 0.60 | 0.20 | 0.15 | 0.05 | 0.8875 |

## Distributions (Monte Carlo)
- Detection: Beta(89, 11)
- Credibility: Beta(35, 3)
- Cost: Beta(2, 8) scaled [0%, 4%]
- Penalty: Uniform(0.03, 0.05)

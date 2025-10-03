import json

with open('summary_stats.json', 'r') as f:
    stats = json.load(f)

print("=== Summary Statistics ===")
print(f"Compliance rate: {stats.get('compliance_rate_clean', 'MISSING')}")
print(f"Standard error: {stats.get('standard_error', 'MISSING')}")
print(f"95% CI: {stats.get('confidence_interval_clean', 'MISSING')}")

# Check against thesis
expected_rate = 0.973
expected_se = 0.0016

actual_rate = stats.get('compliance_rate_clean')
if actual_rate is not None:
    diff = abs(actual_rate - expected_rate)
    print(f"\n=== Validation ===")
    print(f"Rate difference from thesis: {diff:.4f}")
    print(f"Within 0.5%? {diff < 0.005}")

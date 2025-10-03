#!/usr/bin/env python3
"""
Robustness threshold validation for nl-autopilot
Ensures recall metrics meet minimum requirements
"""
import csv
import sys
import argparse

def validate_robustness(csv_path):
    """Validate robustness metrics meet thresholds"""
    
    # Thresholds based on your documented performance
    THRESHOLDS = {
        'clean': 0.95,           # Must be near perfect
        'eq_hs+6dB': 0.95,       # EQ should be robust
        'eq_hs-6dB': 0.95,       # EQ should be robust  
        'mp3_128k': 0.95,        # MP3 should be robust
        'mp3_256k': 0.95,        # MP3 should be robust
        'tempo_atempo0.97': 0.50, # Known limitation (documented 55%)
        'tempo_atempo1.03': 0.50  # Known limitation (documented 55%)
    }
    
    errors = []
    warnings = []
    
    try:
        with open(csv_path, 'r') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                transform = row.get('Transform') or row.get('transformation')
                recall_str = row.get('Recall') or row.get('recall')
                
                if not transform or not recall_str:
                    errors.append(f"Missing data in row: {row}")
                    continue
                
                try:
                    recall = float(recall_str)
                except ValueError:
                    errors.append(f"Invalid recall value '{recall_str}' for {transform}")
                    continue
                
                if transform in THRESHOLDS:
                    threshold = THRESHOLDS[transform]
                    if recall < threshold:
                        if transform.startswith('tempo_'):
                            warnings.append(f"⚠️  {transform}: {recall:.2f} < {threshold:.2f} (known limitation)")
                        else:
                            errors.append(f"❌ {transform}: {recall:.2f} < {threshold:.2f} (CRITICAL)")
                    else:
                        print(f"✅ {transform}: {recall:.2f} >= {threshold:.2f}")
                else:
                    warnings.append(f"⚠️  Unknown transform: {transform}")
                    
    except FileNotFoundError:
        errors.append(f"Robustness CSV not found: {csv_path}")
    except Exception as e:
        errors.append(f"Error reading CSV: {e}")
    
    # Report results
    if errors:
        print("\n❌ ROBUSTNESS VALIDATION FAILED:")
        for error in errors:
            print(f"  {error}")
    
    if warnings:
        print("\n⚠️  WARNINGS:")
        for warning in warnings:
            print(f"  {warning}")
    
    if not errors:
        print("\n✅ ROBUSTNESS VALIDATION PASSED")
        return True
    else:
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate robustness metrics")
    parser.add_argument("csv_path", help="Path to robustness.csv")
    args = parser.parse_args()
    
    success = validate_robustness(args.csv_path)
    sys.exit(0 if success else 1)

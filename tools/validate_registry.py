#!/usr/bin/env python3
"""
CRITICAL SECURITY FIX: Registry Validation Script
Prevents catastrophic fund loss from zero address burns

Location: tools/validate_registry.py
Priority: IMMEDIATE - Deploy before any production use
"""

import json
import sys
import argparse
from pathlib import Path

ZERO_ADDRESS = "0x0000000000000000000000000000000000000000"

def validate_manifest_source_ids(manifest_path):
    """Ensure all detection windows have valid source_id"""
    with open(manifest_path) as f:
        manifest = json.load(f)
    
    errors = []
    
    # Check track_id exists
    if not manifest.get("track_id"):
        errors.append("CRITICAL: manifest missing track_id")
    
    # Check all windows have source_id
    windows = manifest.get("windows", [])
    if not windows:
        errors.append("CRITICAL: manifest has no detection windows")
    
    for i, window in enumerate(windows):
        if "source_id" not in window:
            errors.append(f"CRITICAL: window[{i}] missing source_id - will create burn vault")
        elif not window["source_id"]:
            errors.append(f"CRITICAL: window[{i}] has empty source_id")
    
    return errors

def validate_registry_addresses(registry_path, manifest_path):
    """Validate all source_ids resolve to non-zero addresses"""
    with open(registry_path) as f:
        registry = json.load(f)
    
    with open(manifest_path) as f:
        manifest = json.load(f)
    
    errors = []
    
    # Collect all source_ids that need resolution
    required_ids = set()
    required_ids.add(manifest.get("track_id"))
    
    for window in manifest.get("windows", []):
        if "source_id" in window:
            required_ids.add(window["source_id"])
    
    # Remove None values
    required_ids = {id for id in required_ids if id}
    
    # Check each required ID
    for source_id in required_ids:
        if source_id not in registry:
            errors.append(f"CRITICAL: source_id '{source_id}' not found in registry - will create burn vault")
        else:
            wallet = registry[source_id]
            if wallet == ZERO_ADDRESS:
                errors.append(f"CRITICAL: source_id '{source_id}' maps to ZERO ADDRESS - FUNDS WILL BE LOST")
            elif not wallet or not wallet.startswith("0x") or len(wallet) != 42:
                errors.append(f"CRITICAL: source_id '{source_id}' has invalid wallet address: {wallet}")
    
    # Check for dangerous fallbacks
    if "unknown" in registry and registry["unknown"] == ZERO_ADDRESS:
        errors.append("CRITICAL: 'unknown' fallback maps to ZERO ADDRESS")
    
    return errors

def validate_split_totals(split_path):
    """Validate split.csv has proper BPS totals"""
    errors = []
    
    try:
        with open(split_path) as f:
            lines = f.read().strip().split('\n')
        
        # Skip header if present
        start_idx = 1 if lines[0].lower().startswith('wallet') else 0
        
        total_bps = 0
        wallet_count = 0
        
        for i in range(start_idx, len(lines)):
            line = lines[i].strip()
            if not line:
                continue
                
            parts = line.split(',')
            if len(parts) != 2:
                errors.append(f"CRITICAL: split.csv line {i+1} malformed: {line}")
                continue
            
            wallet, bps_str = parts[0].strip(), parts[1].strip()
            
            # Validate wallet address
            if wallet == ZERO_ADDRESS:
                errors.append(f"CRITICAL: split.csv line {i+1} contains ZERO ADDRESS - FUNDS WILL BE LOST")
            elif not wallet.startswith("0x") or len(wallet) != 42:
                errors.append(f"CRITICAL: split.csv line {i+1} invalid wallet: {wallet}")
            
            # Validate BPS
            try:
                bps = int(bps_str)
                if bps <= 0:
                    errors.append(f"CRITICAL: split.csv line {i+1} non-positive BPS: {bps}")
                total_bps += bps
                wallet_count += 1
            except ValueError:
                errors.append(f"CRITICAL: split.csv line {i+1} invalid BPS: {bps_str}")
        
        # Validate total
        if total_bps != 10000:
            errors.append(f"CRITICAL: split.csv BPS total is {total_bps}, must be exactly 10000")
        
        # Validate count
        if wallet_count > 50:
            errors.append(f"WARNING: split.csv has {wallet_count} payees, consider batching")
        
    except Exception as e:
        errors.append(f"CRITICAL: Cannot read split.csv: {e}")
    
    return errors

def main():
    parser = argparse.ArgumentParser(description="CRITICAL: Validate registry prevents fund burns")
    parser.add_argument("--manifest", default="artifacts/manifest.json", help="Manifest file")
    parser.add_argument("--registry", default="registry/source_wallets.json", help="Registry file")
    parser.add_argument("--split", default="artifacts/split.csv", help="Split file")
    parser.add_argument("--strict", action="store_true", help="Exit on warnings too")
    
    args = parser.parse_args()
    
    print("🚨 CRITICAL SECURITY VALIDATION: Zero Address Prevention")
    print("=" * 60)
    
    all_errors = []
    
    # Validate manifest
    if Path(args.manifest).exists():
        print(f"Validating manifest: {args.manifest}")
        errors = validate_manifest_source_ids(args.manifest)
        all_errors.extend(errors)
        
        # Validate registry against manifest
        if Path(args.registry).exists():
            print(f"Validating registry: {args.registry}")
            reg_errors = validate_registry_addresses(args.registry, args.manifest)
            all_errors.extend(reg_errors)
        else:
            all_errors.append(f"CRITICAL: Registry file missing: {args.registry}")
    else:
        all_errors.append(f"CRITICAL: Manifest file missing: {args.manifest}")
    
    # Validate split file
    if Path(args.split).exists():
        print(f"Validating split file: {args.split}")
        split_errors = validate_split_totals(args.split)
        all_errors.extend(split_errors)
    else:
        all_errors.append(f"CRITICAL: Split file missing: {args.split}")
    
    # Report results
    print("\n" + "=" * 60)
    
    critical_errors = [e for e in all_errors if e.startswith("CRITICAL")]
    warnings = [e for e in all_errors if e.startswith("WARNING")]
    
    if critical_errors:
        print("🚨 CRITICAL ERRORS - DEPLOYMENT BLOCKED:")
        for error in critical_errors:
            print(f"  ❌ {error}")
    
    if warnings:
        print("\n⚠️  WARNINGS:")
        for warning in warnings:
            print(f"  ⚠️  {warning}")
    
    if not all_errors:
        print("✅ VALIDATION PASSED - Safe to deploy")
        sys.exit(0)
    elif critical_errors:
        print(f"\n🚨 VALIDATION FAILED: {len(critical_errors)} critical errors")
        print("🛑 DO NOT DEPLOY - FUNDS WILL BE LOST")
        sys.exit(1)
    elif warnings and args.strict:
        print(f"\n⚠️  STRICT MODE: {len(warnings)} warnings treated as errors")
        sys.exit(1)
    else:
        print("✅ No critical errors, deployment allowed")
        sys.exit(0)

if __name__ == "__main__":
    main()

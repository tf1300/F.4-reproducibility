# Verification Methodology - nl-autopilot Robustness Testing

## Overview

This document enables independent reproduction of the robustness testing results that demonstrate the critical tempo vulnerability in the AI music watermarking system.

## Complete Reproduction Sequence

### Environment Requirements

**Operating System**: WSL2/Ubuntu (tested on Ubuntu 20.04+)
**Dependencies**:
- Docker and Docker Compose
- Python 3.8+
- Git
- curl (for health checks)

### Repository Setup

```bash
# Clone repository
git clone [repository-url]
cd nl-autopilot

# Verify critical files exist
ls -la artifacts/robustness.csv
ls -la thesis/watermark/testdata/stemA.wav
ls -la docker-compose*.yml
```
### Environment Configuration
```bash
# Create environment file
cat > .env << 'EOF'
WATERMARK_KEY_HEX=deadbeefcafebabe0123456789abcdef0123456789abcdef0123456789abcdef
N8N_ENCRYPTION_KEY=n8n_secure_encryption_key_for_development_use_only_123456789
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=postgres
NETWORK=hardhat
HEX_TOKEN_ID=0xA1A2A3A4A5A6A7A8
TOKEN_ID=1
PROM_PORT=9465
KEY_VERSION=1
RPS=10
LOG_LEVEL=debug
NODE_ENV=development
EOF

# Load environment
source .env
```
### Execute Robustness Testing
```bash
# Run complete robustness analysis
make thesis-robustness HEX_TOKEN_ID=0xA1A2A3A4A5A6A7A8 WATERMARK_KEY_HEX=deadbeefcafebabe0123456789abcdef0123456789abcdef0123456789abcdef

# Verify output file generation
ls -la artifacts/robustness.csv
wc -l artifacts/robustness.csv  # Should show multiple lines of test results
```
### Expected Results Validation
```bash
# Check for tempo vulnerability confirmation
python3 -c "
import pandas as pd
df = pd.read_csv('artifacts/robustness.csv')
tempo_results = df[df['transform'].str.contains('tempo', case=False)]
print('Tempo transformations found:', len(tempo_results))
print('Tempo recall rates:', tempo_results['recall'].tolist())
assert len(tempo_results) > 0, 'No tempo results found'
assert all(recall < 0.1 for recall in tempo_results['recall']), 'Tempo vulnerability not confirmed'
print('✅ Tempo vulnerability confirmed: recall < 10%')

clean_results = df[df['transform'] == 'clean']
if len(clean_results) > 0:
    clean_recall = clean_results['recall'].iloc[0]
    assert clean_recall > 0.95, f'Clean audio recall too low: {clean_recall}'
    print(f'✅ Clean audio robust: {clean_recall:.1%} recall')
"
```
### Critical Test Parameters
**Watermark Detection Configuration:**

* Algorithm: Spread-spectrum watermarking
* Frequency band: 318-2917 Hz
* Window size: 2.0s with 1.0s overlap
* Detection threshold (τ): 0.015
* Watermark strength (α): 0.035
* Key version: 1

**Audio Transformations Tested:**

* Clean audio (baseline)
* MP3 compression (128k, 256k bitrates)
* EQ modifications (±6dB frequency adjustments)
* Tempo changes (±3% time-stretch) ← Critical vulnerability

### Expected Output Format
`robustness.csv` structure:
```
transform,param,windows_total,windows_detected,recall,avg_max_corr
clean,[param],9,9,1.0000,0.022xxx
mp3,[bitrate],9,9,1.0000,0.01xxxx
eq,[adjustment],9,9,1.0000,0.02xxxx
tempo,[factor],9,0,0.0000,0.000000  ← Zero recall confirms vulnerability
```
### Troubleshooting Common Issues
**Environment Variable Warnings:**

* Ensure .env file exists in project root
* Source the environment: `source .env`
* Verify with: `echo $WATERMARK_KEY_HEX`

**Docker Compose Issues:**

* Clean previous runs: `docker-compose down --remove-orphans`
* Check service health: `docker-compose ps`
* View logs: `docker-compose logs [service-name]`

**Missing Test Data:**

* Verify: `ls -la thesis/watermark/testdata/stemA.wav`
* File should be ~2-3MB WAV audio file

### Known Limitations

* Single Audio Source: Testing uses one reference track (stemA.wav)
* Development Environment: Results from local Docker stack
* Tempo Vulnerability: ±3% time-stretch completely breaks detection
* Hardware Dependence: Timing results may vary across systems
### Success Criteria
✅ `robustness.csv` generated with tempo recall ≈ 0%
✅ Clean audio recall > 95%
✅ Evasion surface plot clearly shows tempo vulnerability
✅ All transformations tested (clean, mp3, eq, tempo)

### Academic Integrity Note
This methodology documents a legitimate security vulnerability in the watermarking system. The tempo vulnerability is:

* Documented for academic research purposes
* Critical for honest economic modeling
* Not intended for malicious evasion
* A feature that enables clear game-theoretic analysis

The stark tempo vulnerability creates a binary evasion landscape ideal for economic research rather than a complex technical problem requiring solutions.
